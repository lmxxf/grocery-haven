from artifact_io import artifact_path
import os,sys,json,copy,time,math,traceback,gc,subprocess,hashlib,gzip
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRITON_CACHE_DIR']='/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/triton_cache'
import torch,numpy as np
import torch.nn.functional as F
from transformers import DynamicCache
from transformers.models.qwen3_5 import modeling_qwen3_5 as mm
from model_loader import load_model
from astc_core import protection,digest_signals,plan
from safetensors.torch import load_file
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp4_astc_soft_token');LS=[31,47,55,63]
BRANCHES=['Full-KV','ASTC-Native','ASTC-GDN-25%','L10-Forced-4to1-Merge','L10-Eviction-25%']
S={'phase':'document','capture':False,'signals':None,'hidden':{}}
def save(p,x):
 p=artifact_path(p);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False));tmp.replace(p)
def note(s):
 print(s,flush=True)
 with(R/'DevHistory.md').open('a')as f:f.write('\n'+time.strftime('%Y-%m-%d %H:%M:%S')+' '+s+'\n')
original_sdpa=mm.ALL_ATTENTION_FUNCTIONS['sdpa']
def attention(mod,q,k,v,mask,scaling,**kwargs):
 if S['phase']=='document':return original_sdpa(mod,q,k,v,mask,scaling=scaling,**kwargs)
 Q=q.shape[-2];K=k.shape[-2];b=torch.zeros(1,1,Q,K,device=q.device,dtype=q.dtype)
 future=torch.arange(K,device=q.device)[None,:]>K-Q+torch.arange(Q,device=q.device)[:,None];b.masked_fill_(future[None,None],-torch.inf)
 out=F.scaled_dot_product_attention(q,k.repeat_interleave(mod.num_key_value_groups,1),v.repeat_interleave(mod.num_key_value_groups,1),attn_mask=b,is_causal=False,scale=scaling)
 return out.transpose(1,2).contiguous(),None
mm.ALL_ATTENTION_FUNCTIONS.register('astc_exp4',attention)
original_chunk=mm.torch_chunk_gated_delta_rule
def chunk_capture(*args,**kwargs):
 result=original_chunk(*args,**kwargs)
 if S['capture']:
  S['signals']=(args[1].clone(),args[2].clone(),kwargs['g'].clone(),kwargs['beta'].clone(),result[1].clone())
 return result
mm.torch_chunk_gated_delta_rule=chunk_capture

def layers(model,h,cache,positions,first=0,last=64):
 pos=positions[None];pe=model.model.rotary_emb(h,positions[None,None].expand(3,h.shape[0],-1))
 for l in range(first,last):
  S['capture']=S['phase']=='document' and l==10
  h=model.model.layers[l](h,position_embeddings=pe,attention_mask=None,position_ids=pos,past_key_values=cache,use_cache=True)
  S['capture']=False
  if S['phase']=='measure'and l in LS:S['hidden'][l]=h[:,-1].float().cpu()
 return h

def forward(model,ids,cache,positions):
 h=layers(model,model.model.embed_tokens(ids),cache,positions)
 return model.lm_head(model.model.norm(h[:,-1:]))[0,-1].float()

def calibration(model):
 if (artifact_path(R/'spectral_basis.pt')).exists():
  note('复用归档冻结谱基，不重新选取校准数据。');return torch.load(artifact_path(R/'spectral_basis.pt'),map_location='cuda',weights_only=True)
 chosen=[];counts={'en':0,'zh':0}
 for line in open('/home/lmxxf/work/ica-lens-qwen38-27b-v3/train.jsonl'):
  row=json.loads(line);lang=row['lang']
  if lang in counts and counts[lang]<2:
   chosen.append(dict(lang=lang,document_id=row['document_id'],input_ids=row['input_ids'][:768]));counts[lang]+=1
  if sum(counts.values())==4:break
 save(R/'calibration_inputs.json',chosen);cov=None
 for row in chosen:
  ids=torch.tensor([row['input_ids']],device='cuda');cache=DynamicCache(config=model.config);S['phase']='document';h=layers(model,model.model.embed_tokens(ids),cache,torch.arange(ids.shape[1],device='cuda'),last=11)
  state=S['signals'][-1][0].float();c=state@state.transpose(-1,-2);c=c/c.diagonal(dim1=-2,dim2=-1).sum(-1)[:,None,None].clamp_min(1e-12);cov=c if cov is None else cov+c
  del cache,h,ids,state,c;S['signals']=None;gc.collect();torch.cuda.empty_cache()
 eigen,Q=torch.linalg.eigh(cov);basis=Q[:,:,-16:].contiguous();torch.save(basis.cpu(),artifact_path(D/'spectral_basis.pt'));save(R/'calibration.json',dict(method='leading eigenvectors of mean trace-normalized L10 endpoint S S^T',documents=4,tokens_per_document=768,evaluation_used=False,gradient_updates=0,heads=basis.shape[0],key_dim=basis.shape[1],slots=16,input_digest=hashlib.sha256(json.dumps(chosen,sort_keys=True).encode()).hexdigest(),upstream='cbb6eef1e3f9feb86136ebbef4e869b3bc50be46',transfer='Independent v3 train articles replace unavailable model-specific AppWorld Train/Dev calibration; model weights frozen'))
 note('独立语料谱基校准完成：4×768 tokens，48×128×16，无测试问题、无梯度更新。');return basis

def edit_sim(a,b):
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return 1-prev[-1]/max(len(a),len(b),1)

def main():
 torch.set_num_threads(8);torch.manual_seed(0);subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid()),str(R/'memory_watch.json')])
 tok,model=load_model();model.config._attn_implementation='astc_exp4'
 for layer in model.model.layers:
  if hasattr(layer,'self_attn'):layer.self_attn.config._attn_implementation='astc_exp4'
 cases=json.loads((R/'cases.json').read_text());basis=calibration(model);records=json.loads((artifact_path(R/'results.json')).read_text())if(artifact_path(R/'results.json')).exists()else[];done={r['id']for r in records}
 with torch.inference_mode():
  for case in cases:
   if case['id']in done:continue
   cp=D/case['id'];cp.mkdir(exist_ok=True)
   pre=tok.encode('<|im_start|>user\n请阅读以下资料。\n',add_special_tokens=False);protected,doc=protection(tok,case,len(pre));ids=torch.tensor([pre+doc['input_ids']],device='cuda');N=ids.shape[1]
   a,b=case['clue_char_span'];indices=[len(pre)+i for i,(x,y)in enumerate(doc['offset_mapping'])if x<b and y>a];clue=(min(indices),max(indices)+1)
   question_ids=tok.encode('\n问题：'+case['question']+'\n只输出答案，不要分析。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',add_special_tokens=False);question=torch.tensor([question_ids],device='cuda');target=tok.encode(case['target'],add_special_tokens=False)
   S.update(phase='document',signals=None);early=DynamicCache(config=model.config)
   h=layers(model,model.model.embed_tokens(ids),early,torch.arange(N,device='cuda'),last=11)[0]
   chi,psi,replay_error=digest_signals(S['signals'],basis);S['signals']=None
   save(cp/'selector_statistics.json',dict(replay_final_state_relative_error=replay_error,chi_quantiles=torch.quantile(chi,torch.tensor([0.,.1,.5,.9,1.],device='cuda')).tolist(),psi_quantiles=torch.quantile(psi,torch.tensor([0.,.1,.5,.9,1.],device='cuda')).tolist(),chi_pass=int((chi<.55).sum()),psi_pass=int((psi<.75).sum()),both_pass=int(((chi<.55)&(psi<.75)).sum()),protected=int(protected.sum())))
   np.savez(cp/'selector_signals.npz',chi=chi.cpu().numpy(),psi=psi.cpu().numpy(),protected=protected.cpu().numpy());torch.save(h.cpu(),cp/'L10_hidden.pt');branches={};full_lp=None
   for name in BRANCHES:
    mixed,positions,audit=plan(h,chi,psi,protected,len(pre),N,clue,name);cache=copy.deepcopy(early);S['phase']='document'
    upper=layers(model,mixed[None],cache,positions,first=11);del upper
    expected_lower=N;expected_upper=len(mixed)
    physical={l:int(cache.layers[l].keys.shape[-2])for l in range(3,64,4)}
    assert all(physical[l]==(expected_lower if l<11 else expected_upper)for l in physical)
    save(cp/(name+'_plan.json'),audit)
    compact={k:v for k,v in audit.items()if k not in ['positions','group_members']};compact.update(actual_full_attention_lengths=physical,total_full_attention_cache_ratio=sum(physical.values())/(16*N),gdn_replay_final_state_relative_error=replay_error,position_digest=hashlib.sha256(positions.cpu().numpy().tobytes()).hexdigest())
    S.update(phase='measure',hidden={});first=forward(model,question,cache,torch.arange(N,N+len(question_ids),device='cuda'));initial=copy.deepcopy(cache);logs=[first.log_softmax(-1).cpu()];hidden={l:[S['hidden'][l].numpy()[0]]for l in LS}
    for t in range(1,len(target)):
     logits=forward(model,torch.tensor([[target[t-1]]],device='cuda'),cache,torch.tensor([N+len(question_ids)+t-1],device='cuda'));logs.append(logits.log_softmax(-1).cpu())
     for l in LS:hidden[l].append(S['hidden'][l].numpy()[0])
    lp=torch.stack(logs);chosen=lp[torch.arange(len(target)),torch.tensor(target)]
    if full_lp is None:full_lp=lp
    kl=(full_lp.exp()*(full_lp-lp)).sum(-1);torch.save(dict(log_probs=lp,target_ids=target),cp/(name+'.pt'));np.savez(cp/(name+'_hidden.npz'),**{f'L{l}':np.stack(hidden[l])for l in LS});del cache,logs,lp;gc.collect();torch.cuda.empty_cache()
    S['phase']='decode';cache=initial;generated=[];nextid=int(first.argmax());eos=model.generation_config.eos_token_id;eos=[eos]if isinstance(eos,int)else eos
    for t in range(100):
     generated.append(nextid)
     if nextid in eos:break
     logits=forward(model,torch.tensor([[nextid]],device='cuda'),cache,torch.tensor([N+len(question_ids)+t],device='cuda'));nextid=int(logits.argmax())
    text=tok.decode(generated,skip_special_tokens=True);hits=[w in text for w in case['keywords']]
    row=dict(output=text,mean_kl=float(kl.mean()),first_kl=float(kl[0]),kl_per_token=kl.tolist(),target_logprobs=chosen.tolist(),mean_target_logprob=float(chosen.mean()),first_target_logprob=float(chosen[0]),target_sequence_logprob=float(chosen.sum()),keyword_hit_rate=sum(hits)/len(hits),all_keywords=all(hits),exact_match=text==case['target'],edit_similarity=edit_sim(case['target'],text),generated_tokens=len(generated),stop_reason='length_limit'if len(generated)>=100 else'eos',compression=compact)
    branches[name]=row;save(artifact_path(cp/'results.json'),branches);note(f"{case['id']} {name} rho={compact['document_retention']:.4f} protected_override={compact['protected_members_merged_or_dropped']} KL={row['mean_kl']:.6f} hit={row['keyword_hit_rate']:.2f} edit={row['edit_similarity']:.2f} output={text}")
    del cache,initial,mixed,positions,first;gc.collect();torch.cuda.empty_cache()
   baseline=branches['Full-KV']
   for row in branches.values():
    for label,key in [('first_probability_ratio_to_full','first_target_logprob'),('geometric_mean_probability_ratio_to_full','mean_target_logprob'),('sequence_probability_ratio_to_full','target_sequence_logprob')]:row[label]=math.exp(max(-700,min(700,row[key]-baseline[key])))
   records.append(dict(id=case['id'],group=case['group'],target=case['target'],document_tokens=len(doc['input_ids']),prefill_sha256=hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest(),branches=branches));save(artifact_path(R/'results.json'),records)
   del early,h,chi,psi,full_lp,branches;gc.collect();torch.cuda.empty_cache()
 del model;gc.collect();torch.cuda.empty_cache();note('全部50组模型测量完成，开始ICA投影。');analyze(records,tok,cases)

def analyze(records,tok,cases):
 H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');manifest=json.loads((H/'icalens.json').read_text());vectors=[];readouts=[];case_map={c['id']:c for c in cases}
 for l in LS:
  st=load_file(str(H/manifest['layers'][str(l)]['file']));C=st['reading_matrix'].float();center=st['center'].float();profiles=json.load(gzip.open(H/manifest['layers'][str(l)]['component_profile']))['components']
  for r in records:
   zs={}
   for name in BRANCHES:
    hh=torch.from_numpy(np.load(D/r['id']/(name+'_hidden.npz'))[f'L{l}']);zs[name]=((F.normalize(hh,dim=-1)-center)@C.T).numpy()
   np.savez(D/r['id']/f'L{l}_z.npz',**zs);full=zs['Full-KV'];axes=np.argsort(-np.abs(full.mean(0)))[:8]
   tt=tok(r['target'],add_special_tokens=False,return_offsets_mapping=True);positions={0}
   for word in case_map[r['id']]['keywords']:
    char=r['target'].find(word)
    for i,(a,b)in enumerate(tt['offset_mapping']):
     if a<=char<b and i+1<len(full):positions.add(i+1);break
   for name,z in zs.items():vectors.append(dict(id=r['id'],layer=l,branch=name,prompt_relative_l2=float(np.linalg.norm(z[0]-full[0])/np.linalg.norm(full[0]))))
   for c in axes:
    p=profiles[int(c)];entry=dict(id=r['id'],layer=l,axis=int(c),label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],road_signs=p['additional_readouts']['J Lens']['positive']['top_tokens'],positions=[])
    for pos in sorted(positions):
     vals={};f=float(full[pos,c])
     for name,z in zs.items():
      delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
     entry['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([tt['input_ids'][pos-1]]),branches=vals))
    readouts.append(entry)
 save(artifact_path(R/'ica_readouts.json'),readouts);save(R/'ica_vectors.json',vectors);note('COMPLETE：模型测量与ICA已落盘。')
if __name__=='__main__':
 try:
  with torch.inference_mode():main()
 except Exception:note(traceback.format_exc());raise
