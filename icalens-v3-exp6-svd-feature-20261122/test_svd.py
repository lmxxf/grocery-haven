import torch,sys,subprocess
from pathlib import Path
from svd_core import *
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp6_svd_feature/tests');D.mkdir(exist_ok=True)
subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(__import__('os').getpid()),str(R/'memory_watch_test.json')]);torch.manual_seed(0);torch.set_float32_matmul_precision('highest')
with torch.inference_mode():
 S=260;z=torch.randn(S,1024,device='cuda',dtype=torch.bfloat16);identity=pack(z,torch.eye(1024,device='cuda'),S,'joint');assert torch.equal(reconstruct(identity)[0].transpose(0,1).reshape(S,1024),z)
 for layout,x in [('joint',z),('perhead',heads(z))]:
  d=x.shape[-1];rank=rank_for(S,d);p,m=factor_raw(x,layout,rank,D/(layout+'.pt'));assert p['S']==S;assert(tensor_bytes(p['A'])+tensor_bytes(p['B']))/(tensor_bytes(x))<=.25;assert m['raw_frobenius_relative_error_after_BF16']<1
 kfull=torch.randn(1,4,S+11,256,device='cuda',dtype=torch.bfloat16);v=torch.randn(S,1024,device='cuda',dtype=torch.bfloat16);q=torch.randn(1,24,32,256,device='cuda',dtype=torch.bfloat16);k=flatten(kfull,11)
 pk,pv,mk,mv=factor_weighted(k,v,q,kfull,11,rank_for(S,256),D/'weighted');assert mk['qr_reparameterization_relative_error']<1e-8
 assert reconstruct(pk).shape==(1,4,S,256) and torch.isfinite(reconstruct(pv)).all()
 print('PASS identity backend rows exact; strict BF16 A+B bytes<=25%; weighted GQA shapes; QR algebra unchanged; no token removed')
