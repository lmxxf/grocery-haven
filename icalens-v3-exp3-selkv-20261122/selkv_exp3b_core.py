import torch
import torch.nn.functional as F

def compress(k,v,q,start,end,mode,alpha=0.,forced=False,clue=None,clip=None):
 n=k.shape[-2];h=k.shape[1];group=q.shape[1]//h;positions=torch.arange(n,device=k.device)
 scores=q.float()@k.repeat_interleave(group,1).float().transpose(-1,-2)/k.shape[-1]**.5
 qp=torch.arange(n-q.shape[-2],n,device=k.device)
 scores.masked_fill_(positions[None,None,None,:]>qp[None,None,:,None],-torch.inf)
 a=scores.softmax(-1).sum(-2).reshape(1,h,group,n).mean(2)[0]
 c=F.avg_pool1d((a*v[0].float().norm(dim=-1))[:,None],5,1,2)[:,0]
 bg=positions[start:end];protected=positions[(positions<start)|(positions>=end)]
 ks=[];vs=[];bs=[];audit=[]
 for head in range(h):
  groups=[]
  if forced:
   cuts=sorted(set([start,end]+list(clue)))
   for lo,hi in zip(cuts,cuts[1:]):
    count=(hi-lo)//4
    if not count:continue
    # Last group absorbs remainder so each segment keeps exactly floor(length/4).
    for j in range(count):groups.append(positions[lo+4*j:hi if j==count-1 else lo+4*j+4])
   selected=torch.stack([g[c[head,g].argmax()]for g in groups]).sort().values
  else:selected=bg[c[head,bg].topk(max(1,len(bg)//4)).indices].sort().values
  keep=torch.cat([selected,protected]).sort().values;dropped=bg[~torch.isin(bg,selected)]
  weights=a[head,keep].clamp_min(1e-20);den=weights.clone();vm=v[0,head,keep].float()*weights[:,None]
  if not forced:groups=[bg[bg//32==bucket]for bucket in (bg//32).unique()]
  routed=0;positive=0
  if mode!='eviction':
   for g in groups:
    candidates=selected[torch.isin(selected,g)];ds=g[~torch.isin(g,selected)]
    if not len(candidates) or not len(ds):continue
    target=candidates[a[head,candidates].argmax()];ti=(keep==target).nonzero()[0,0]
    gate=F.cosine_similarity(v[0,head,ds].float(),v[0,head,target].float()[None],dim=-1).clamp_min(0)
    w=gate*a[head,ds];den[ti]+=w.sum();vm[ti]+=(v[0,head,ds].float()*w[:,None]).sum(0)
    routed+=len(ds);positive+=int((gate>0).sum())
  ratio=den/weights;effective=ratio.clamp(max=clip) if clip else ratio
  ks.append(k[0,head,keep].clone());vs.append((vm/den[:,None]).to(v.dtype));bs.append(alpha*effective.log())
  cs,ce=clue;num=int(((selected>=cs)&(selected<ce)).sum())
  audit.append(dict(head=head,background_tokens=len(bg),kept_background=len(selected),clue_tokens=ce-cs,kept_clue=num,clue_fraction=num/(ce-cs),max_R=float(ratio.max()),max_effective_R=float(effective.max()),mean_R=float(ratio.mean()),clipped_slots=int((ratio>clip).sum()) if clip else 0,routed=routed,positive_gates=positive,kept_indices=keep.tolist()))
 return torch.stack(ks)[None],torch.stack(vs)[None],torch.stack(bs)[None,:,None],audit
