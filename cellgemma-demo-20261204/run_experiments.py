from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""CellGemma experiment runner. Official reconstruction, fixed controls, blind IDs.
Run: ./run.sh (or use CELLGEMMA_PYTHON for a compatible interpreter)
Each completed batch is saved; reruns skip completed conditions.
"""
import os
os.environ.setdefault('TOKENIZERS_PARALLELISM','false')
import argparse, hashlib, json, time, platform, random, threading
import psutil
from pathlib import Path
import numpy as np
import torch
from torch import nn
import safetensors.torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer
ROOT=Path(__file__).resolve().parent
OUT=ARTIFACT_ROOT/'outputs'; OUT.mkdir(exist_ok=True)
MODEL=model_path()
PREAMBLE=("Examine how the single-cell sample, captured in 'Source:', responds "
 "transcriptionally to the perturbation under the stated experimental "
 "conditions. You are given the dataset-wide average prediction in 'Mean "
 "Global prediction:' and you need to predict the residual from that mean "
 "to the true final expression.")
def read(p): return json.loads(Path(p).read_text())
def save(p,x):
 tmp=Path(str(p)+'.tmp'); tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2)); tmp.replace(p)
class ExpressionDecoder(nn.Module):
 def __init__(self,input_dim,hidden_dims,max_exp_arg=88.):
  super().__init__(); self.max_exp_arg=max_exp_arg; self.bn0=nn.BatchNorm1d(input_dim+1)
  layers=[self.bn0]; d=input_dim+1
  for h in hidden_dims: layers += [nn.Linear(d,h),nn.ReLU()]; d=h
  self.mlp=nn.Sequential(*layers,nn.Linear(d,1))
 def forward(self,features,control_expression):
  eps=1e-6; ctrl=control_expression.view(-1,1)
  x=self.mlp(torch.cat([features,ctrl],dim=1)); safe=ctrl-torch.where(x>=0,eps,-eps)
  neg=safe*(torch.exp((x/safe).clamp(max=self.max_exp_arg))-1.)
  return torch.where(x>0,x,neg)+eps
controls=read(MODEL/'controls_sample.json'); data={}
for dataset in ['tahoe','k562']:
 cfg=read(MODEL/f'decoders/{dataset}/config.json')
 dec=ExpressionDecoder(cfg['input_dim'],cfg['hidden_dims'])
 dec.load_state_dict(safetensors.torch.load_file(str(MODEL/f'decoders/{dataset}/model.safetensors'))); dec.eval()
 genes=[g.upper() for g in controls[dataset]['genes']]
 ctrl=np.array(controls[dataset]['cells'][0]['expression'],dtype=np.float32)
 mean=read(MODEL/f'decoders/{dataset}/mean_delta_global.json'); mean={k.upper():float(v) for k,v in mean.items()}
 base=np.maximum(0.,ctrl+np.array([mean[g] for g in genes],dtype=np.float32))
 data[dataset]=(genes,ctrl,base,dec)
 save(ARTIFACT_ROOT/f'input_{dataset}.json',dict(dataset=dataset,cell_index=0,cell_id=controls[dataset]['cells'][0]['cell_id'],genes=genes,control_expression=ctrl.tolist(),mean_delta=[mean[g] for g in genes],baseline_expression=base.tolist(),note='Official preprocessed expression, not raw sequencing counts.'))
def top(v,genes): return [genes[i] for i in np.argsort(v)[::-1] if v[i]>0][:1000]
def reconstruct(text,dataset,baseline_override=None):
 genes,ctrl,base,dec=data[dataset]
 if baseline_override is not None: base=baseline_override
 idx={g:i for i,g in enumerate(genes)}; toks=text.split()
 up=[t[1:].upper() for t in toks if t.startswith('+') and t[1:].upper() in idx]
 down=[t[1:].upper() for t in toks if t.startswith('-') and t[1:].upper() in idx]
 residual=np.zeros_like(base); rows=[]; inds=[]
 for direction,ls in [(1.,up),(0.,down)]:
  for rank,g in enumerate(ls):
   i=idx[g]; rows.append([direction,float(rank),float(len(up)),float(len(down))]+[0.]*7+[1.]); inds.append(i)
 if rows:
  with torch.no_grad(): delta=dec(torch.tensor(rows),torch.tensor(base[inds])).numpy().ravel()
  residual[inds]=delta
 expr=base+residual; lfc=expr-ctrl
 return dict(genes=genes,predicted_expression=expr.tolist(),predicted_lfc=lfc.tolist(),residual=residual.tolist(),up=up,down=down,invalid_tokens=[t for t in toks if not(t[:1] in '+-' and t[1:].upper() in idx)],duplicate_count=len(up)+len(down)-len(set(up+down)),mean_abs_lfc=float(np.abs(lfc).mean()),mean_abs_residual=float(np.abs(residual).mean()),residual_l2=float(np.linalg.norm(residual)),min_expression=float(expr.min()))
def drugtext(d,dose=.5,name=None,smiles=None):
 return f"Drug name: {d['name'] if name is None else name}\nDrug SMILES: {d['smiles'] if smiles is None else smiles}\nConcentration: {dose} uM"
def make_cases():
 drugs=read(ROOT/'drugs.json'); cases=[]
 def add(label,pert,dataset='tahoe',mean_mode='normal',sample=False,seed=1729):
  cases.append(dict(label=label,perturbation=pert,dataset=dataset,mean_mode=mean_mode,sample=sample,seed=seed))
 for d in drugs: add('screen_'+d['name'],drugtext(d))
 for dose in [.01,.1,5.]: add('dose_'+str(dose),drugtext(drugs[0],dose))
 add('official_k562_MYC','Gene knockdown: '+read(MODEL/'kg_sentences.json')['MYC'].strip(),'k562')
 a,b=drugs[0],drugs[3]
 for d in [a,b]:
  add('noname_'+d['name'],drugtext(d,name=''))
  add('nostructure_'+d['name'],drugtext(d,smiles=''))
 add('name_Pano_structure_Bort',drugtext(a,smiles=b['smiles']))
 add('name_Bort_structure_Pano',drugtext(b,smiles=a['smiles']))
 for mode in ['shuffled','reverse','source','other_cell','empty']:
  add('mean_'+mode,drugtext(a),mean_mode=mode)
 # Identical deterministic rerun tests reproducibility; sampling controls estimate stochastic variability.
 add('repeat_greedy',drugtext(a))
 for draw in [1,2,3]: add('sample_Pano_draw'+str(draw),drugtext(a),sample=True,seed=1729)
 add('sample_k562_draw4','Gene knockdown: '+read(MODEL/'kg_sentences.json')['MYC'].strip(),'k562',sample=True)
 random.Random(20261204).shuffle(cases)
 for n,c in enumerate(cases): c['id']=f'C{n+1:02d}'
 return cases

def prompt_for(c):
 genes,ctrl,base,_=data[c['dataset']]; source=top(ctrl,genes); mean=top(base,genes)
 mode=c['mean_mode']
 if mode=='shuffled': random.Random(41).shuffle(mean)
 elif mode=='reverse': mean=mean[::-1]
 elif mode=='source': mean=source
 elif mode=='empty': mean=[]
 elif mode=='other_cell':
  ctrl2=np.array(controls[c['dataset']]['cells'][1]['expression'],dtype=np.float32)
  raw=read(MODEL/f"decoders/{c['dataset']}/mean_delta_global.json")
  mean=top(np.maximum(0,ctrl2+np.array([raw[g] for g in genes],dtype=np.float32)),genes)
 return f"{PREAMBLE}\n\n{c['perturbation']}\n\nSource: {' '.join(source)}\n\nMean Global prediction: {' '.join(mean)}\nTarget: "

def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--batch-size',type=int,default=4); ap.add_argument('--only',default=''); args=ap.parse_args()
 torch.set_num_threads(8)
 cases=make_cases(); save(ROOT/'manifest.json',cases)
 for c in cases:
  c['prompt']=prompt_for(c); (OUT/f"{c['id']}_prompt.txt").write_text(c['prompt'])
 pending=[c for c in cases if not (OUT/f"{c['id']}.json").exists() and (not args.only or args.only in c['label'])]
 if not pending: return
 from model_guard import hold_model_lease
 hold_model_lease()
 def monitor():
  proc=psutil.Process()
  with open(ARTIFACT_ROOT/'memory_samples.jsonl','a',buffering=1) as f:
   while True:
    vm=psutil.virtual_memory()
    f.write(json.dumps(dict(time=time.time(),rss_gib=proc.memory_info().rss/2**30,system_available_gib=vm.available/2**30,system_used_gib=vm.used/2**30))+"\n")
    time.sleep(0.25)
 threading.Thread(target=monitor,daemon=True).start()
 print('Loading',MODEL,flush=True); t=time.perf_counter()
 tok=AutoTokenizer.from_pretrained(MODEL,padding_side='left')
 model=AutoModelForCausalLM.from_pretrained(MODEL,dtype=torch.bfloat16,device_map='cuda',attn_implementation='sdpa',use_kernels=False).eval()
 torch.cuda.synchronize()
 save(ROOT/'environment.json',dict(torch=torch.__version__,transformers=transformers.__version__,python=platform.python_version(),gpu=torch.cuda.get_device_name(),model_snapshot=MODEL.name,load_seconds=time.perf_counter()-t,model_allocated_gib=torch.cuda.memory_allocated()/2**30,total_memory_gib=torch.cuda.get_device_properties(0).total_memory/2**30,decoding='Greedy main experiment; official temperature 0.7 sampled controls. max_new_tokens=8192.',hardware_note='GB10 unified memory; torch allocation is device allocation, not independent physical VRAM.'))
 eot=tok.convert_tokens_to_ids('<turn|>'); eos=[tok.eos_token_id,eot]
 batches=[]; greedy=[c for c in pending if not c['sample']]
 for i in range(0,len(greedy),args.batch_size): batches.append(greedy[i:i+args.batch_size])
 sampled=[c for c in pending if c['sample']]
 for i in range(0,len(sampled),4): batches.append(sampled[i:i+4])
 for batch in batches:
  print('START',[(c['id'],c['label']) for c in batch],flush=True)
  texts=[f"<bos><|turn>user\n{c['prompt']}<turn|>\n<|turn>model\n" for c in batch]
  inp=tok(texts,return_tensors='pt',padding=True,add_special_tokens=False).to('cuda')
  torch.manual_seed(batch[0]['seed']); torch.cuda.manual_seed_all(batch[0]['seed'])
  torch.cuda.reset_peak_memory_stats(); start=time.perf_counter(); tick=[start]
  class Heartbeat(transformers.StoppingCriteria):
   def __call__(self,input_ids,scores,**kwargs):
    now=time.perf_counter()
    if now-tick[0]>30:
     print('PROGRESS',batch[0]['id'],'generated',input_ids.shape[1]-inp['input_ids'].shape[1],'seconds',round(now-start),flush=True); tick[0]=now
    return False
  kw=dict(max_new_tokens=8192,do_sample=batch[0]['sample'],pad_token_id=tok.pad_token_id,eos_token_id=eos,stopping_criteria=transformers.StoppingCriteriaList([Heartbeat()]))
  if batch[0]['sample']: kw['temperature']=.7
  with torch.inference_mode(): generated=model.generate(**inp,**kw)
  torch.cuda.synchronize(); elapsed=time.perf_counter()-start
  peak=torch.cuda.max_memory_allocated()/2**30; reserved=torch.cuda.max_memory_reserved()/2**30
  for c,seq in zip(batch,generated):
   ids=seq[inp['input_ids'].shape[1]:].tolist(); stop=next((i for i,x in enumerate(ids) if x in eos),None)
   actual=ids[:stop+1] if stop is not None else ids
   text=tok.decode(actual,skip_special_tokens=True).strip()
   result=dict(condition=c,output_text=text,output_token_ids=actual,output_tokens=len(actual),terminated_eos=stop is not None,truncated=stop is None and len(actual)>=8192,input_tokens=int(inp['attention_mask'][batch.index(c)].sum()),batch_seconds=elapsed,batch_size=len(batch),batch_position=batch.index(c),sampling_rng_seed=batch[0]['seed'] if batch[0]['sample'] else None,gpu_peak_allocated_gib=peak,gpu_peak_reserved_gib=reserved,prompt_sha256=hashlib.sha256(c['prompt'].encode()).hexdigest(),**reconstruct(text,c['dataset']))
   save(OUT/f"{c['id']}.json",result)
   print('DONE',c['id'],c['label'],'tokens',len(actual),'EOS',stop is not None,'seconds',round(elapsed,2),'GiB',round(peak,2),flush=True)
  del generated,inp
 print('ALL COMPLETE',flush=True)
if __name__=='__main__': main()
