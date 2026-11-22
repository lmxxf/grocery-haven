"""ASTC transfer; adaptive_pool from RISE-X-Lab commit cbb6eef (MIT)."""
import torch,math,re
import torch.nn.functional as F
def adaptive_pool(hidden, position, slots, tolerance, members_per_slot):
    """Trim outliers once, then accept only groups passing the ACTUAL BF16 mean error bound.

    Return original member indices, their compact groups, actual soft states/positions.
    At most slots groups; singletons and rejected/outlier positions remain explicit.
    This is a hidden reconstruction bound, not an Attention or decision guarantee.
    """
    n = len(hidden)
    m = min(slots, max(1, n // members_per_slot))
    if n <= m:
        raise ValueError("candidate count must exceed slots")
    labels = torch.arange(n, device=hidden.device) * m // n
    x = hidden.float()
    den = torch.linalg.vector_norm(x, dim=-1).clamp_min(1e-6)

    def center(ids, groups):
        mass = torch.bincount(groups, minlength=m)
        z = x.new_zeros((m, x.shape[-1])).index_add_(0, groups, x[ids]) / mass.clamp_min(1)[:, None]
        return z.to(hidden.dtype).float(), mass

    ids = torch.arange(n, device=x.device)
    # Use an existing member nearest the mean direction as the first center.
    # A large-norm outlier must not drag the preliminary arithmetic mean away
    # from a coherent majority and cause that majority to be discarded.
    unit = x / den[:, None]
    direction = x.new_zeros((m, x.shape[-1])).index_add_(0, labels, unit)
    affinity = (unit * direction[labels]).sum(-1)
    best = x.new_full((m,), -float("inf")).scatter_reduce_(
        0, labels, affinity, reduce="amax", include_self=True
    )
    possible = torch.where(affinity == best[labels], ids, n)
    anchors = ids.new_full((m,), n).scatter_reduce_(
        0, labels, possible, reduce="amin", include_self=True
    )
    z = x[anchors]
    err = torch.linalg.vector_norm(x - z[labels], dim=-1) / den
    ids = ids[err <= tolerance]
    groups = labels[ids]
    z, mass = center(ids, groups)
    err = torch.linalg.vector_norm(x[ids] - z[groups], dim=-1) / den[ids]
    worst = x.new_zeros(m).scatter_reduce_(0, groups, err, reduce="amax", include_self=True)
    accepted = (mass >= 2) & (worst <= tolerance)
    keep = accepted[groups]
    ids = ids[keep]
    groups = groups[keep]
    active = accepted.nonzero().flatten()
    remap = torch.full((m,), -1, device=x.device, dtype=torch.long)
    remap[active] = torch.arange(len(active), device=x.device)
    endpoint = position.new_full((m,), -1).scatter_reduce_(
        0, groups, position[ids], reduce="amax", include_self=True
    )
    return ids, remap[groups], z[active].to(hidden.dtype), endpoint[active], worst[active]

def protection(tok,case,pre_count):
 encoded=tok(case['document'],add_special_tokens=False,return_offsets_mapping=True)
 pattern=re.compile(r'[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\b[A-Za-z_]\w*[_\d]\w*\b|#[0-9A-Fa-f]{3,8}\b')
 spans=[m.span()for m in pattern.finditer(case['document'])]
 mask=[True]*pre_count+[any(a<y and b>x for x,y in spans)for a,b in encoded['offset_mapping']]
 mask[pre_count]=True;mask[-1]=True
 return torch.tensor(mask,device='cuda'),encoded

def digest_signals(signals,basis):
 k,v,g,beta,final=signals
 # Match Transformers' FP32 L2 normalization and [head,key,value] state layout.
 k=k[0].float();k=k*torch.rsqrt(k.square().sum(-1,keepdim=True)+1e-6)
 v=v[0].float();g=g[0].float();beta=beta[0].float()
 state=torch.zeros_like(final[0],dtype=torch.float32);chi=[]
 for i in range(len(k)):
  prior=state*g[i].exp()[:,None,None]
  delta=v[i]-(prior*k[i,:, :,None]).sum(-2)
  chi.append(delta.square().mean().sqrt()/(v[i].square().mean().sqrt()+1e-6))
  state=prior+k[i,:,:,None]*(beta[i,:,None]*delta)[:,None,:]
 replay_error=(state-final[0].float()).norm()/final[0].float().norm().clamp_min(1e-12)
 Q=basis.float();gram=Q.transpose(-1,-2)@Q+1e-4*torch.eye(Q.shape[-1],device=Q.device)
 proj=Q@torch.linalg.solve(gram,Q.transpose(-1,-2))
 # Native state is [H,K,V]; predict value by projected key times state.
 projected_key=torch.einsum('hkm,nhk->nhm',proj,k)
 predicted=torch.einsum('nhk,hkv->nhv',projected_key,final[0].float())
 psi=(v-predicted).square().mean((-1,-2)).sqrt()/(v.square().mean((-1,-2)).sqrt()+1e-6)
 return torch.stack(chi),psi,float(replay_error)

def forced_groups(start,end,clue):
 cuts=sorted(set([start,end]+list(clue)));groups=[]
 for lo,hi in zip(cuts,cuts[1:]):
  count=(hi-lo)//4
  for j in range(count):groups.append(list(range(lo+4*j,hi if j==count-1 else lo+4*j+4)))
 return groups

def plan(hidden,chi,psi,protected,start,end,clue,branch):
 n=hidden.shape[0];device=hidden.device;allidx=torch.arange(n,device=device);doc=allidx[start:end];groups=[];dropped=[];thresholds_overridden=False;protect_overridden=False;eligible=(~protected)&(allidx>=start)&(allidx<end)
 score=torch.maximum(chi/.55,psi/.75)
 minimum=max(math.ceil(256/53),math.ceil(.05*int(eligible.sum())))
 native_candidates=(eligible&(chi<.55)&(psi<.75)).nonzero().flatten()
 if branch=='Full-KV':pass
 elif branch=='ASTC-Native':
  if len(native_candidates)>=minimum+1:
   ids,labels,z,pos,worst=adaptive_pool(hidden[native_candidates],native_candidates,16,.50,2)
   if len(ids)-len(z)>=minimum:
    groups=[native_candidates[ids[labels==j]].tolist()for j in range(len(z))]
 elif branch in ['L10-Forced-4to1-Merge','L10-Eviction-25%']:
  groups=forced_groups(start,end,clue)
  if branch=='L10-Eviction-25%':
   dropped=[i for group in groups for i in group[:-1]]
   # Segment remainders without a complete 4-block are dropped in both variants.
   members={i for group in groups for i in group};dropped+=list(set(range(start,end))-members);groups=[]
  else:
   members={i for group in groups for i in group};dropped=list(set(range(start,end))-members)
  thresholds_overridden=True;protect_overridden=True
 elif branch=='ASTC-GDN-25%':
  target=max(1,(end-start)//4);slots=min(16,target);migrate_count=end-start-target+slots
  # Unprotected positions first; protected positions only when quota is infeasible.
  order=sorted(range(start,end),key=lambda i:(bool(protected[i]),float(score[i])))
  selected=sorted(order[:migrate_count]);groups=[x.tolist()for x in torch.tensor(selected).tensor_split(slots)]
  thresholds_overridden=True;protect_overridden=any(bool(protected[i])for g in groups for i in g)
 else:raise ValueError(branch)
 removed={i for g in groups for i in g}|set(dropped);entries=[];errors=[]
 for i in range(n):
  if i not in removed:entries.append((i,hidden[i]))
 for group in groups:
  z=hidden[group].float().mean(0).to(hidden.dtype);entries.append((max(group),z))
  errors.append(float(((hidden[group].float()-z.float()).norm(dim=-1)/hidden[group].float().norm(dim=-1).clamp_min(1e-6)).max()))
 entries.sort(key=lambda x:x[0]);positions=torch.tensor([i for i,_ in entries],device=device);out=torch.stack([h for _,h in entries]);cs,ce=clue
 hard_clue=sum(cs<=i<ce for i in range(n)if i not in removed)
 representatives=sum(any(cs<=i<ce for i in g)for g in groups)
 protected_violations=sum(bool(protected[i])for i in removed)
 info=dict(branch=branch,document_tokens=end-start,retained_document_slots=len(entries)-start,document_retention=(len(entries)-start)/(end-start),total_tokens_before=n,total_tokens_after=len(entries),protected_document_tokens=int(protected[start:end].sum()),protected_floor=int(protected[start:end].sum())/(end-start),protected_members_merged_or_dropped=protected_violations,protected_override=protect_overridden,selector_or_error_bound_override=thresholds_overridden,clue_tokens=ce-cs,clue_original_hard_tokens=hard_clue,clue_hard_retention=hard_clue/(ce-cs),clue_soft_groups=representatives,clue_effective_slots=hard_clue+representatives,clue_effective_retention=(hard_clue+representatives)/(ce-cs),native_candidates=len(native_candidates),eligible=int(eligible.sum()),minimum_net_removal=minimum,groups=len(groups),merged_members=sum(map(len,groups)),dropped_without_pooling=len(dropped),max_group_relative_error=max(errors,default=0.),positions=positions.tolist(),group_members=groups)
 return out,positions,info
