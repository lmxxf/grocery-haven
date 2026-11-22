import torch
from selkv_core import compress
# Identical keys/values: weighted merging must preserve vectors and R>=1.
torch.manual_seed(7)
k=torch.ones(1,4,160,8);v=torch.ones_like(k);q=torch.ones(1,24,32,8)
for mode,alpha in [('eviction',0),('merge',0),('merge',.5),('merge',1)]:
 a,b,bias,audit=compress(k,v,q,0,128,mode,alpha)
 assert a.shape==(1,4,64,8)
 assert torch.allclose(a,torch.ones_like(a)) and torch.allclose(b,torch.ones_like(b))
 assert (bias>=0).all()
 assert all(x['retained_background']==32 and x['protected']==32 for x in audit)
# Four identical entries versus one merged slot: +ln4 exactly restores group mass.
s=torch.tensor([1.,1.,1.,1.,0.]); full=s.softmax(0)[:4].sum()
merged=torch.tensor([1.,0.]); corrected=merged+torch.tensor([4.0,1.0]).log()
assert torch.allclose(full,corrected.softmax(0)[0])
print('PASS: budget, protected window, convex merge, nonnegative bias, ideal four-vote identity')
k=torch.randn(1,4,160,8);v=torch.randn_like(k);q=torch.randn(1,24,32,8)
a,b,bias,audit=compress(k,v,q,0,128,'merge',1)
for h,r in enumerate(audit):
 ix=torch.tensor(r['kept_indices'])
 assert torch.equal(a[0,h],k[0,h,ix]),'Keys must retain exact original RoPE phases'
 assert torch.allclose(b[0,h,-32:],v[0,h,-32:],atol=1e-6),'Protected V changed'
print('PASS: random keys preserved bit-for-bit; protected tail unchanged')
