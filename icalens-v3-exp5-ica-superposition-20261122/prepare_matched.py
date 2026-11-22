import sys,os,json,time,subprocess,gc
from pathlib import Path
import torch
from safetensors.torch import load_file
R=Path(__file__).resolve().parent;H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp5_ica_superposition/ica_cache')
if __name__=='__main__':
 subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid()),str(R/'memory_watch_prepare_matched.json')]);torch.set_num_threads(8);torch.set_float32_matmul_precision('highest');torch.manual_seed(0);m=json.loads((H/'icalens.json').read_text());stats=[]
 with torch.inference_mode():
  for l in [l for l in range(2,63,4) if l!=10]:
   t=time.time();st=load_file(str(H/m['layers'][str(l)]['file']),device='cuda');C=st['reading_matrix'].float();center=st['center'].float();inv=torch.linalg.inv(C.T)
   h=torch.randn(32,5120,device='cuda');r=h.norm(dim=-1,keepdim=True);u=h/r;z=(u-center)@C.T;recon=(z@inv+center)*r;err=((recon-h).norm(dim=-1)/h.norm(dim=-1)).max().item();dtype='float32';err_fp32=err
   if err>=1e-5:
    C=C.double();center=center.double();inv=torch.linalg.inv(C.T);hd=h.double();r=hd.norm(dim=-1,keepdim=True);z=(hd/r-center)@C.T;recon=(z@inv+center)*r;err=((recon-hd).norm(dim=-1)/hd.norm(dim=-1)).max().item();dtype='float64'
   assert err<1e-5,(l,err)
   torch.save(dict(C=C.cpu(),center=center.cpu(),inv_CT=inv.cpu(),dtype=dtype),D/f'L{l:02d}.pt')
   row=dict(layer=l,dtype=dtype,max_float32_roundtrip_relative_error=err_fp32,max_random_roundtrip_relative_error=err,seconds=time.time()-t,source=m['layers'][str(l)]['file']);stats.append(row);(R/'inverse_validation_matched.json').write_text(json.dumps(stats,indent=2));print(row,flush=True)
   del st,C,center,inv,h,z,recon;gc.collect();torch.cuda.empty_cache()
