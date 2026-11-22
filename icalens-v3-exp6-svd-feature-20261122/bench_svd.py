import torch,time,json
from pathlib import Path
torch.set_num_threads(8);torch.manual_seed(0);rows=[]
for width in [256,1024]:
 x=torch.randn(1402,width,device='cuda',dtype=torch.float64)
 for method in ['svd','gram_eigh']:
  torch.cuda.synchronize();start=time.time()
  if method=='svd':u,s,b=torch.linalg.svd(x,full_matrices=False,driver='gesvd');right=b.T;energy=s.square()
  else:energy,right=torch.linalg.eigh(x.T@x);energy=energy.flip(0).clamp_min(0);right=right.flip(1)
  torch.cuda.synchronize();row=dict(width=width,method=method,seconds=time.time()-start);rows.append(row);print(row,flush=True)
Path(__file__).with_name('svd_benchmark.json').write_text(json.dumps(rows,indent=2))
