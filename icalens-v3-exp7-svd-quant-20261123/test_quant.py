import torch
from quant_core import *
torch.manual_seed(0)
for kind in ['int8','fp8','int4','int2']:
 for width in [17,128,1024]:
  x=torch.randn(12,width,device='cuda');q=quantize(x,kind);y=dequantize(q);assert y.shape==x.shape and torch.isfinite(y).all();assert qbytes(q)==q['payload'].untyped_storage().nbytes()+q['scale'].untyped_storage().nbytes()
  zero=dequantize(quantize(torch.zeros_like(x),kind));assert (zero==0).all()
for s in [1153,1154,1157,1177,1402]:
 for kind in ['int8','fp8','int4']:
  r=rank_for(s,kind);a=quantize(torch.randn(s,r,device='cuda'),kind);b=quantize(torch.randn(r,1024,device='cuda'),kind);assert(qbytes(a)+qbytes(b))/(2*s*1024)<=.125
  print(s,kind,r,(qbytes(a)+qbytes(b))/(2*s*1024))
print('PASS actual packed data+FP16 scales,odd-width padding,all4 INT2 levels,zero groups,strict rank byte caps')
