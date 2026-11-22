import torch
from ica_merge import context,merge
torch.manual_seed(0);C=torch.eye(8,dtype=torch.float64);center=torch.zeros(8,dtype=torch.float64);tr=dict(C=C,center=center,inv_CT=C)
h=torch.eye(8,dtype=torch.float64)[:4];ctx=context(h,[list(range(4))],tr,k=1)
for method in ['maxabs','topk','power','mean','radius_mean']:
 out,s=merge(ctx,method)
 assert s['actual_roundtrip_max_relative_error']<1e-5
 if method!='mean':assert torch.allclose(out.norm(dim=-1),torch.ones(1,dtype=out.dtype))
 if method in ['maxabs','topk','power']:assert torch.allclose(out[0,:4],torch.ones(4,dtype=out.dtype)*.5)
 print(method,out.tolist(),s['post_norm_signed_peak_ratio'])
print('PASS exact inverse,unit radius,MaxAbs/TopK/Power; four orthogonal unit peaks become 0.5 after fixed-radius normalization')
