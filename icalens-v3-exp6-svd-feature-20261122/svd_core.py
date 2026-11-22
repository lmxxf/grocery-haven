import torch,time,hashlib
from pathlib import Path

def tensor_bytes(x):return x.numel()*x.element_size()
def flatten(x,start):return x[0,:,start:,:].transpose(0,1).contiguous().reshape(x.shape[-2]-start,-1)
def heads(x):return x.reshape(len(x),4,256).permute(1,0,2).contiguous()
def reconstruct(p):
 if p['layout']=='joint':
  z=(p['A'].float()@p['B'].float()).to(torch.bfloat16);return z.reshape(p['S'],4,256).permute(1,0,2)[None].contiguous()
 return torch.bmm(p['A'].float(),p['B'].float()).to(torch.bfloat16)[None]
def rank_for(S,d):return int(.25*S*d//(S+d))
def svd(x,cache_file,keep=256):
 """Exact FP64 gesvd. Disk cache contains right basis/spectrum, not live inference KV."""
 cache_file=Path(cache_file);digest=hashlib.sha256(x.contiguous().view(torch.uint8).cpu().numpy().tobytes()).hexdigest();t=time.time()
 if cache_file.exists():
  item=torch.load(cache_file,map_location=x.device,weights_only=True)
  if item['source_sha256']==digest:return item['B'],item['sigma'],True,time.time()-t
 u,s,b=torch.linalg.svd(x,full_matrices=False,driver='gesvd');b=b[...,:keep,:].contiguous();cache_file.parent.mkdir(exist_ok=True,parents=True);torch.save(dict(B=b.cpu(),sigma=s.cpu(),source_sha256=digest),cache_file)
 return b,s,False,time.time()-t

def pack(A,B,S,layout,global_basis=False):
 A=A.to(torch.bfloat16).contiguous();B=B.to(torch.bfloat16).contiguous()
 assert A.untyped_storage().nbytes()==tensor_bytes(A)
 assert B.untyped_storage().nbytes()==tensor_bytes(B)
 return dict(A=A,B=B,S=S,layout=layout,global_basis=global_basis)

def stats(x,p,sigma,r,weighted_reference=None,weighted_reconstruction=None):
 recon=reconstruct(p)[0]
 y=recon.transpose(0,1).reshape(p['S'],1024).double()if p['layout']=='joint'else recon.double()
 total=x.double().square().sum();error=(x.double()-y).square().sum();singular_energy=sigma.square()
 ratio=singular_energy[...,:r].sum(-1)/singular_energy.sum(-1).clamp_min(1e-30)
 out=dict(rank=r,layout=p['layout'],S=p['S'],A_elements=p['A'].numel(),B_elements=p['B'].numel(),A_bytes=tensor_bytes(p['A']),B_bytes=tensor_bytes(p['B']),A_storage_bytes=p['A'].untyped_storage().nbytes(),B_storage_bytes=p['B'].untyped_storage().nbytes(),global_basis=p['global_basis'],stored_dtype=str(p['A'].dtype),singular_energy_capture=ratio.cpu().tolist(),singular_values=sigma.cpu().tolist(),raw_frobenius_relative_error_after_BF16=float((error/total.clamp_min(1e-30)).sqrt()),raw_explained_energy_after_BF16=float(1-error/total.clamp_min(1e-30)),original_energy=float(total))
 if weighted_reference is not None:
  out['weighted_metric_relative_error_after_BF16']=float((weighted_reference-weighted_reconstruction(y)).norm()/weighted_reference.norm().clamp_min(1e-30))
 return out

def factor_raw(x,layout,r,path):
 z=x.double();b,s,hit,secs=svd(z,path);B=b[...,:r,:];A=z@B.transpose(-1,-2);p=pack(A,B,len(x)if layout=='joint'else x.shape[1],layout);m=stats(z,p,s,r);m.update(svd_cache_hit=hit,svd_seconds=secs);return p,m

def factor_offline(x,basis):
 B=basis['B'].to(x.device);z=x.double();A=z@B.T;p=pack(A,B,len(x),'joint',True);m=stats(z,p,basis['sigma'].to(x.device),256)
 m['energy_scope']='singular values are independent calibration corpus, raw error is current document';m['prompt_projected_energy_FP64']=float(A.square().sum()/z.square().sum().clamp_min(1e-30));return p,m

def observation(q,k,start):
 # Shared KV-head group: mean over its six query heads, sum over32 document queries.
 H=4;G=6;W=q.shape[-2];N=k.shape[-2]
 score=(q.float()@k.repeat_interleave(G,1).float().transpose(-1,-2))/256**.5
 qp=torch.arange(N-W,N,device=q.device);kp=torch.arange(N,device=q.device);score.masked_fill_(kp[None,None,None,:]>qp[None,None,:,None],-torch.inf)
 mass=score.softmax(-1).sum(-2).reshape(1,H,G,N).mean(2)[0,:,start:].double()
 qw=q[0].reshape(H,G*W,256).double();cov=qw.transpose(-1,-2)@qw/(G*W)+1e-4*torch.eye(256,device=q.device,dtype=torch.float64)
 e,u=torch.linalg.eigh(cov);e=e.clamp_min(1e-4);root=(u*e.sqrt()[:,None,:])@u.transpose(-1,-2);invroot=(u*e.rsqrt()[:,None,:])@u.transpose(-1,-2)
 return mass,root,invroot

def factor_weighted(k,v,q,kfull,start,r,directory):
 mass,root,invroot=observation(q,kfull,start);kh=heads(k).double();vh=heads(v).double();S=len(k);kw=kh@root
 bk,sk,hitk,seck=svd(kw,Path(directory)/'weighted_K.pt');B0=bk[:,:r]@invroot;A0=(kw@bk[:,:r].transpose(-1,-2))
 # QR is only a factor reparameterization: same FP64 weighted optimum, stable BF16 store.
 orth,tri=torch.linalg.qr(B0.transpose(-1,-2),mode='reduced');AK=A0@tri.transpose(-1,-2);BK=orth.transpose(-1,-2)
 balance_error=float((AK@BK-A0@B0).norm()/(A0@B0).norm().clamp_min(1e-30));assert balance_error<1e-8,balance_error
 pk=pack(AK,BK,S,'perhead');mk=stats(kh,pk,sk,r,kw,lambda z:z@root);mk.update(qr_reparameterization_relative_error=balance_error,svd_cache_hit=hitk,svd_seconds=seck,query_covariance_normalization='mean over6*32 query vectors',query_covariance_regularizer=1e-4)
 weight=(mass+1e-6).sqrt();vw=vh*weight[:,:,None];bv,sv,hitv,secv=svd(vw,Path(directory)/'weighted_V.pt');BV=bv[:,:r];AV=(vw@BV.transpose(-1,-2))/weight[:,:,None]
 pv=pack(AV,BV,S,'perhead');mv=stats(vh,pv,sv,r,vw,lambda z:z*weight[:,:,None]);mv.update(svd_cache_hit=hitv,svd_seconds=secv,attention_mass_min=float(mass.min()),attention_mass_max=float(mass.max()),weight_epsilon=1e-6)
 return pk,pv,mk,mv

def ledger(docpacks,prefix_tokens,S):
 A=B=G=0;stored=[]
 for p in docpacks.values():
  for key in ['K','V']:
   obj=p[key];A+=tensor_bytes(obj['A'])
   if obj['global_basis']:G+=tensor_bytes(obj['B'])
   else:B+=tensor_bytes(obj['B'])
   stored.append((obj['A'].data_ptr(),obj['A'].untyped_storage().nbytes()));stored.append((obj['B'].data_ptr(),obj['B'].untyped_storage().nbytes()))
 original=16*2*S*1024*2;prefix=16*2*prefix_tokens*1024*2
 return dict(original_document_KV_bytes=original,latent_A_bytes=A,document_B_bytes=B,fixed_global_B_bytes=G,document_factor_bytes=A+B,document_factor_ratio=(A+B)/original,latent_only_ratio=A/original,document_basis_ratio=B/original,global_basis_ratio_if_one_document=G/original,prefix_exact_bytes=prefix,prequestion_dynamic_KV_ratio=(A+B+prefix)/(original+prefix),prequestion_KV_with_global_basis_ratio=(A+B+G+prefix)/(original+prefix),actual_unique_live_factor_storage_bytes=sum(dict(stored).values()),logical_document_rows=S,all_document_positions_preserved=True,storage_dtype='BF16')
