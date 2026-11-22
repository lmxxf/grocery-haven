import torch
import torch.nn.functional as F
from collections import Counter

def groups_for(start,end,clue):
 groups=[]
 for lo,hi in zip(sorted(set([start,end]+list(clue))),sorted(set([start,end]+list(clue)))[1:]):
  count=(hi-lo)//4
  for j in range(count):groups.append(list(range(lo+4*j,hi if j==count-1 else lo+4*j+4)))
 return groups

def context(h,groups,transform,k=256):
 C=transform['C'];center=transform['center'];inv=transform['inv_CT'];x=h.to(C.dtype);r=x.norm(dim=-1,keepdim=True).clamp_min(1e-12);z=(x/r-center)@C.T
 restored=(z[:32]@inv+center)*r[:32];error=float(((restored-x[:32]).norm(dim=-1)/r[:32,0]).max());assert error<1e-5,error
 m=len(groups);width=max(map(len,groups));idx=torch.tensor([g+[g[-1]]*(width-len(g))for g in groups],device=h.device);valid=torch.arange(width,device=h.device)[None,:]<torch.tensor(list(map(len,groups)),device=h.device)[:,None]
 zg=z[idx];size=valid.sum(1).to(C.dtype);peakidx=zg.abs().masked_fill(~valid[:,:,None],-1).argmax(1);peaks=zg.gather(1,peakidx[:,None]).squeeze(1)
 selected=torch.zeros_like(z,dtype=torch.bool);selected.scatter_(1,z.abs().topk(min(k,z.shape[-1]),dim=-1).indices,True);union=(selected[idx]&valid[:,:,None]).any(1)
 meanz=(zg*valid[:,:,None]).sum(1)/size[:,None];meanr=r[idx][:,:,0].mul(valid).sum(1)/size
 meanh=((h[idx].float()*valid[:,:,None]).sum(1)/size.float()[:,None]).to(C.dtype)
 return dict(h=h,x=x,z=z,r=r,groups=groups,idx=idx,valid=valid,size=size,zg=zg,peaks=peaks,union=union,meanz=meanz,meanr=meanr,meanh=meanh,C=C,center=center,inv=inv,roundtrip=error)

def merge(ctx,method):
 dtype=ctx['h'].dtype;meanr=ctx['meanr'];C=ctx['C'];center=ctx['center'];peaks=ctx['peaks'];union=ctx['union'];pre=None
 if method in ['mean','radius_mean']:
  raw=ctx['meanh'];rawnorm=raw.norm(dim=-1)/meanr
  out=raw if method=='mean'else F.normalize(raw,dim=-1)*meanr[:,None]
 else:
  if method=='maxabs':pre=peaks
  elif method=='topk':pre=torch.where(union,peaks,ctx['meanz'])
  elif method=='power':
   energy=ctx['zg'].square()*ctx['valid'][:,:,None];pre=(energy*ctx['zg']).sum(1)/(energy.sum(1)+1e-8)
  else:raise ValueError(method)
  raw=pre@ctx['inv']+center;rawnorm=raw.norm(dim=-1);out=F.normalize(raw,dim=-1)*meanr[:,None]
 out=out.to(dtype);count=min(8,len(out));actual=(F.normalize(out[:count].to(C.dtype),dim=-1)-center)@C.T;target=peaks[:count];mask=union[:count]&(target.abs()>1e-9)
 ratio=actual[mask]/target[mask];pre_ratio=None if pre is None else float((pre[:count][mask]/target[mask]).mean())
 samples=[]
 for i in range(min(2,len(out))):
  axes=peaks[i].abs().topk(min(8,peaks.shape[-1])).indices.tolist()
  samples.append(dict(members=ctx['groups'][i],raw_unit_norm=float(rawnorm[i]),axes=[dict(axis=c,source_z=ctx['z'][ctx['groups'][i],c].tolist(),desired_peak=float(peaks[i,c]),merged_before_normalization=None if pre is None else float(pre[i,c]),actual_after_cast_and_normalization=float(actual[i,c]))for c in axes]))
 stats=dict(actual_roundtrip_max_relative_error=ctx['roundtrip'],raw_unit_norm_mean=float(rawnorm.mean()),raw_unit_norm_min=float(rawnorm.min()),raw_unit_norm_max=float(rawnorm.max()),mean_output_radius_ratio=float((out.to(C.dtype).norm(dim=-1)/meanr).mean()),topk_union_mean=float(union.sum(-1).float().mean()),pre_norm_signed_peak_ratio=pre_ratio,post_norm_signed_peak_ratio=float(ratio.mean()),post_norm_abs_peak_ratio=float(ratio.abs().mean()),post_norm_peak_sign_agreement=float((ratio>0).float().mean()),peak_audit_groups=count,group_size_histogram=dict(Counter(map(len,ctx['groups']))),samples=samples)
 return out,stats

def assemble(h,groups,merged,start):
 positions=torch.tensor(list(range(start))+[max(g)for g in groups],device=h.device)
 return torch.cat([h[:start],merged],0),positions
