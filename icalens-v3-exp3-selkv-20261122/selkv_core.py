"""SelKV requested variant; tensors [1,Hkv,N,D], query [1,Hq,W,D]."""
import torch
import torch.nn.functional as F

def compress(k,v,q,background_start,background_end,mode,alpha=0.):
    n=k.shape[-2]; h=k.shape[1]; group=q.shape[1]//h
    kr=k.repeat_interleave(group,1)
    scores=q.float()@kr.float().transpose(-1,-2)/k.shape[-1]**.5
    positions=torch.arange(n,device=k.device)
    qp=torch.arange(n-q.shape[-2],n,device=k.device)
    scores.masked_fill_(positions[None,None,None,:]>qp[None,None,:,None],float('-inf'))
    a=scores.softmax(-1).sum(-2).reshape(1,h,group,n).mean(2)[0]
    c=F.avg_pool1d((a*v[0].float().norm(dim=-1))[:,None],5,stride=1,padding=2)[:,0]
    bg=torch.arange(background_start,background_end,device=k.device)
    protected=positions[(positions<background_start)|(positions>=background_end)]
    budget=max(1,len(bg)//4)
    ks=[];vs=[];bias=[];audit=[]
    for head in range(h):
        selected=bg[c[head,bg].topk(budget).indices].sort().values
        keep=torch.cat([selected,protected]).sort().values
        dropped=bg[~torch.isin(bg,selected)]
        weights=a[head,keep].clamp_min(1e-20)
        den=weights.clone();vm=v[0,head,keep].float()*weights[:,None]
        gates=[];routed=0
        if mode!='eviction':
            for bucket in (dropped//32).unique():
                ds=dropped[dropped//32==bucket]; candidates=selected[selected//32==bucket]
                if not len(candidates):continue # explicitly drop empty buckets
                target=candidates[a[head,candidates].argmax()]; ti=(keep==target).nonzero()[0,0]
                gate=F.cosine_similarity(v[0,head,ds].float(),v[0,head,target].float()[None],dim=-1).clamp_min(0)
                w=gate*a[head,ds];den[ti]+=w.sum();vm[ti]+=(v[0,head,ds].float()*w[:,None]).sum(0)
                gates.extend(gate.tolist());routed+=len(ds)
        ratio=den/weights
        ks.append(k[0,head,keep].clone());vs.append((vm/den[:,None]).to(v.dtype));bias.append(alpha*ratio.log())
        audit.append(dict(head=head,original_background=len(bg),retained_background=budget,protected=len(protected),routed=routed,positive_gates=sum(x>0 for x in gates),max_ratio=ratio.max().item(),mean_ratio=ratio.mean().item(),kept_indices=keep.tolist()))
    return torch.stack(ks)[None],torch.stack(vs)[None],torch.stack(bias)[None,:,None],audit
