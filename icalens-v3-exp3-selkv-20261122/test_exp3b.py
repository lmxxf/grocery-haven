import torch
from selkv_exp3b_core import compress
from run_exp3b import attention,S
from types import SimpleNamespace
torch.manual_seed(5)
k=torch.randn(1,4,180,8);v=torch.randn_like(k);q=torch.randn(1,24,32,8)
for forced in [False,True]:
 a,b,bias,aud=compress(k,v,q,8,180,'merge',.5,forced,(40,81),8)
 for h,x in enumerate(aud):
  assert torch.equal(a[0,h],k[0,h,x['kept_indices']])
  assert x['max_effective_R']<=8
  if forced:assert x['kept_clue']==41//4
 Q=5;query=torch.randn(1,24,Q,8);key=torch.randn(1,4,50,8);value=torch.randn_like(key)
 S.update(phase='measure',bias={});mod=SimpleNamespace(layer_idx=3,num_key_value_groups=6)
 out,_=attention(mod,query,key,value,None,8**-.5)
 # A future appended token's value must not affect the first query.
 value2=value.clone();value2[:,:,-1]+=1000
 out2,_=attention(mod,query,key,value2,None,8**-.5)
 assert torch.allclose(out[:,0],out2[:,0])
print('PASS forced clue floor(41/4), exact keys, R clip, appended-question causal mask')
