import torch,math,hashlib,time
from pathlib import Path

def tensor_bytes(t):return t.numel()*t.element_size()
def flat(k,p):return k[0,:,p:].transpose(0,1).contiguous().reshape(k.shape[-2]-p,1024)
def quantize(x,kind,group=None):
 x=x.float();rows,cols=x.shape;g=cols if group is None else group;ng=math.ceil(cols/g);padded=torch.nn.functional.pad(x,(0,ng*g-cols)).reshape(rows,ng,g);mx=padded.abs().amax(-1)
 if kind=='int8':rawscale=mx/127;bits=8
 elif kind=='fp8':rawscale=mx/448;bits=8
 elif kind=='int4':
  peak=padded.gather(-1,padded.abs().argmax(-1,keepdim=True)).squeeze(-1);rawscale=peak/-8;bits=4
 elif kind=='int2':rawscale=mx/3;bits=2
 else:raise ValueError(kind)
 scale=(torch.sign(rawscale)*rawscale.abs().clamp_min(2**-24)).to(torch.float16);assert torch.isfinite(scale).all();den=torch.where(scale==0,torch.ones_like(scale),scale).float();y=padded/den[:,:,None]
 if kind=='int8':payload=y.round().clamp(-127,127).to(torch.int8)
 elif kind=='fp8':payload=y.clamp(-448,448).to(torch.float8_e4m3fn)
 else:
  codes=((y.round().clamp(-8,7)+8)if kind=='int4'else((y+3)/2).round().clamp(0,3)).to(torch.uint8);per=8//bits;codes=torch.nn.functional.pad(codes,(0,math.ceil(g/per)*per-g));payload=torch.zeros(rows,ng,codes.shape[-1]//per,device=x.device,dtype=torch.uint8)
  for j in range(per):payload|=codes[:,:,j::per]<<(j*bits)
 payload=payload.contiguous();scale=scale.contiguous();assert payload.untyped_storage().nbytes()==tensor_bytes(payload);assert scale.untyped_storage().nbytes()==tensor_bytes(scale)
 return dict(payload=payload,scale=scale,rows=rows,cols=cols,group=g,groups=ng,kind=kind,bits=bits)

def dequantize(q):
 p=q['payload'];kind=q['kind'];g=q['group']
 if kind in ['int8','fp8']:v=p.float()
 else:
  bits=q['bits'];mask=(1<<bits)-1;v=torch.stack([(p>>(j*bits))&mask for j in range(8//bits)],-1).reshape(q['rows'],q['groups'],-1)[:,:,:g].float();v=v-8 if kind=='int4'else 2*v-3
 return(v*q['scale'].float()[:,:,None]).reshape(q['rows'],-1)[:,:q['cols']].contiguous()
def qbytes(q):return tensor_bytes(q['payload'])+tensor_bytes(q['scale'])
def qstats(q):return dict(kind=q['kind'],rows=q['rows'],cols=q['cols'],group=q['group'],payload_bytes=tensor_bytes(q['payload']),scale_bytes=tensor_bytes(q['scale']),total_bytes=qbytes(q),scale_dtype=str(q['scale'].dtype),payload_dtype=str(q['payload'].dtype),packed_bits=q['bits'])
def reconstruct(p):
 z=dequantize(p['Q'])if p['layout']=='raw'else dequantize(p['A'])@dequantize(p['B'])
 return z.to(torch.bfloat16).reshape(p['S'],4,256).permute(1,0,2)[None].contiguous()
def rank_for(S,kind):
 def bytes_(r):
  data=S*r+r*1024 if kind!='int4'else S*math.ceil(r/2)+r*512
  return data+2*(S+r)
 return max(r for r in range(1,1025)if bytes_(r)<=.125*(2*S*1024))
def source_sha(x):return hashlib.sha256(x.contiguous().view(torch.uint8).cpu().numpy().tobytes()).hexdigest()
def get_basis(x,needed,oldpath,newpath):
 item=torch.load(oldpath,map_location='cuda',weights_only=True);assert item['source_sha256']==source_sha(x),str(oldpath);b=item['B'];sigma=item['sigma'];extended=False
 if needed>b.shape[0]:
  if Path(newpath).exists():
   extra=torch.load(newpath,map_location='cuda',weights_only=True)
   if extra['source_sha256']==item['source_sha256']and len(extra['B'])>=needed:return extra['B'],sigma,True
  residual=x-(x@b.T)@b;gram=residual.T@residual;values,vectors=torch.linalg.eigh(gram);add=vectors[:,-(needed-len(b)):].T;add=add-(add@b.T)@b;orth,_=torch.linalg.qr(add.T,mode='reduced');b=torch.cat([b,orth.T],0).contiguous();actual=(x@b.T).square().sum()/x.square().sum();expected=sigma[:needed].square().sum()/sigma.square().sum();assert abs(float(actual-expected))<1e-8,(actual,expected)
  Path(newpath).parent.mkdir(parents=True,exist_ok=True);torch.save(dict(B=b.cpu(),source_sha256=item['source_sha256']),newpath);extended=True
 return b,sigma,extended

def make_pack(x,mode,oldpath=None,newpath=None):
 S=len(x)
 if mode.startswith('Quant-Only'):
  kind,group={'Quant-Only-INT8':('int8',128),'Quant-Only-INT4':('int4',32),'Quant-Only-INT2':('int2',128)}[mode];q=quantize(x,kind,group);p=dict(layout='raw',Q=q,S=S);m=dict(quant=qstats(q),rank=1024)
 else:
  kind={'SVD-INT8-Strict12.5%':'int8','SVD-FP8-Strict12.5%':'fp8','SVD-INT4-Strict12.5%':'int4'}[mode];rank=rank_for(S,kind);z=x.double();b,sigma,extended=get_basis(z,rank,oldpath,newpath);B=b[:rank];A=z@B.T;qa=quantize(A,kind);qb=quantize(B,kind);p=dict(layout='svd',A=qa,B=qb,S=S);m=dict(A=qstats(qa),B=qstats(qb),rank=rank,extended_basis=extended,svd_energy_capture=float(sigma[:rank].square().sum()/sigma.square().sum()))
 recon=reconstruct(p)[0].transpose(0,1).reshape(S,1024).float();m['raw_relative_frobenius_error']=float((recon-x.float()).norm()/x.float().norm().clamp_min(1e-20));m['stored_bytes']=sum(qbytes(p[k])for k in(['Q']if p['layout']=='raw'else['A','B']));m['byte_ratio']=m['stored_bytes']/(S*1024*2)
 if mode.startswith('SVD'):assert m['byte_ratio']<=.125
 return p,m

def codecs(p):return[p['Q']]if p['layout']=='raw'else[p['A'],p['B']]
def ledger(docpacks,prefix_tokens,S):
 payload=scales=0;A=B=0;actual=[]
 for pair in docpacks.values():
  for p in pair.values():
   for q in codecs(p):
    payload+=tensor_bytes(q['payload']);scales+=tensor_bytes(q['scale']);actual.extend([(q['payload'].data_ptr(),q['payload'].untyped_storage().nbytes()),(q['scale'].data_ptr(),q['scale'].untyped_storage().nbytes())])
   if p['layout']=='svd':A+=qbytes(p['A']);B+=qbytes(p['B'])
 original=16*2*S*1024*2;prefix=16*2*prefix_tokens*1024*2;total=payload+scales
 assert sum(dict(actual).values())==total
 return dict(original_document_KV_bytes=original,payload_bytes=payload,scale_bytes=scales,document_factor_bytes=total,document_factor_ratio=total/original,latent_A_bytes=A,document_B_bytes=B,fixed_global_B_bytes=0,latent_only_ratio=A/original,document_basis_ratio=B/original,global_basis_ratio_if_one_document=0.,prefix_exact_bytes=prefix,prequestion_dynamic_KV_ratio=(total+prefix)/(original+prefix),prequestion_KV_with_global_basis_ratio=(total+prefix)/(original+prefix),actual_unique_live_factor_storage_bytes=total,logical_document_rows=S,all_document_positions_preserved=True,scale_dtype='FP16')
