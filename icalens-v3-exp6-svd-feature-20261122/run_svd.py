from artifact_io import artifact_path
import os,sys,json,copy,time,math,traceback,gc,subprocess,hashlib,gzip
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRITON_CACHE_DIR']='/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/triton_cache'
import torch,numpy as np
import torch.nn.functional as F
from transformers import DynamicCache
from transformers.models.qwen3_5 import modeling_qwen3_5 as mm
from safetensors.torch import load_file
from model_loader import load_model
from svd_core import *
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp6_svd_feature');LS=[31,47,55,63]
BRANCHES=['Full-KV','EigenAttn-Offline-25%','SVD-PerHead-Strict25%','SVD-JointHead-Strict25%','AttSVD-Weighted-Strict25%','SVD-JointHead-Latent25%']
S={'phase':'prefill','q':{},'factors':{},'prefix':0,'expected_length':0,'hidden':{},'scratch_bytes':0}
def save(p,x):
 p=artifact_path(p);t=p.with_suffix('.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False));t.replace(p)
def note(s):
 print(s,flush=True)
 with(R/'DevHistory.md').open('a')as f:f.write('\n'+time.strftime('%Y-%m-%d %H:%M:%S')+' '+s+'\n')
original=mm.ALL_ATTENTION_FUNCTIONS['sdpa']
def attention(mod,q,k,v,mask,scaling,**kwargs):
 if S['phase']=='prefill':S['q'][mod.layer_idx]=q[:,:,-32:].clone();return original(mod,q,k,v,mask,scaling=scaling,**kwargs)
 factor=S['factors'].get(mod.layer_idx)
 if factor:
  kd=reconstruct(factor['K']);vd=reconstruct(factor['V']);p=S['prefix'];S['scratch_bytes']=max(S['scratch_bytes'],tensor_bytes(kd)+tensor_bytes(vd))
  k=torch.cat([k[:,:,:p],kd,k[:,:,p:]],-2);v=torch.cat([v[:,:,:p],vd,v[:,:,p:]],-2)
 assert k.shape[-2]==S['expected_length'],(mod.layer_idx,k.shape,S['expected_length'])
 Q=q.shape[-2];K=k.shape[-2];b=torch.zeros(1,1,Q,K,device=q.device,dtype=q.dtype);future=torch.arange(K,device=q.device)[None,:]>K-Q+torch.arange(Q,device=q.device)[:,None];b.masked_fill_(future[None,None],-torch.inf)
 out=F.scaled_dot_product_attention(q,k.repeat_interleave(mod.num_key_value_groups,1),v.repeat_interleave(mod.num_key_value_groups,1),attn_mask=b,is_causal=False,scale=scaling)
 return out.transpose(1,2).contiguous(),None
mm.ALL_ATTENTION_FUNCTIONS.register('svd_exp6',attention)
def layers(model,h,cache,positions):
 pe=model.model.rotary_emb(h,positions[None,None].expand(3,h.shape[0],-1))
 for l in range(64):
  h=model.model.layers[l](h,position_embeddings=pe,attention_mask=None,position_ids=positions[None],past_key_values=cache,use_cache=True)
  if S['phase']=='measure'and l in LS:S['hidden'][l]=h[:,-1].float().cpu()
 return h

def forward(model,ids,cache,positions):
 S['expected_length']=int(positions[-1])+1;h=layers(model,model.model.embed_tokens(ids),cache,positions);return model.lm_head(model.model.norm(h[:,-1:]))[0,-1].float()

def calibrate(model):
 directory=D/'offline_basis';directory.mkdir(exist_ok=True);inputs=json.loads((R/'calibration_inputs.json').read_text());digest=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest();meta_path=R/'calibration.json'
 if meta_path.exists()and json.loads(meta_path.read_text())['input_digest']==digest and(directory/'L63_V.pt').exists():note('复用冻结独立校准PCA基底。');return
 collected={l:{'K':[],'V':[]}for l in range(3,64,4)}
 for row in inputs:
  ids=torch.tensor([row['input_ids']],device='cuda');cache=DynamicCache(config=model.config);S.update(phase='prefill',factors={},q={});h=layers(model,model.model.embed_tokens(ids),cache,torch.arange(ids.shape[1],device='cuda'))
  for l in collected:
   collected[l]['K'].append(flatten(cache.layers[l].keys,0).cpu());collected[l]['V'].append(flatten(cache.layers[l].values,0).cpu())
  del ids,cache,h;S['q']={};gc.collect();torch.cuda.empty_cache()
 details=[]
 for l,pair in collected.items():
  for kind,parts in pair.items():
   x=torch.cat(parts).to(device='cuda',dtype=torch.float64);u,s,b=torch.linalg.svd(x,full_matrices=False,driver='gesvd');B=b[:256].contiguous();bf=B.to(torch.bfloat16)
   row=dict(layer=l,kind=kind,calibration_rows=len(x),rank=256,energy_capture=float(s[:256].square().sum()/s.square().sum()),orthogonality_error_FP64=float((B@B.T-torch.eye(256,device='cuda')).norm()),orthogonality_error_BF16=float((bf.float()@bf.float().T-torch.eye(256,device='cuda')).norm()))
   torch.save(dict(B=B.cpu(),sigma=s.cpu(),input_digest=digest),directory/f'L{l:02d}_{kind}.pt');details.append(row);note(f'OFFLINE_BASIS L{l} {kind} energy={row["energy_capture"]:.6f}')
   del x,u,s,b,B,bf;gc.collect();torch.cuda.empty_cache()
 save(meta_path,dict(input_digest=digest,documents=4,tokens=3072,gradient_updates=0,evaluation_used=False,centered=False,fit='exact FP64 SVD, post-RoPE K and native V, joint four KV heads; no Q concatenation',persistent_global_basis_dtype='BF16',global_basis_bytes=16*2*1024*256*2,details=details))
 note('离线固定PCA基底完成，测试文档/问题未参与。')

def gdn_snapshot(cache):return{l:(cache.get_conv_state(l).clone(),cache.get_recurrent_state(l).clone())for l in range(64)if l%4!=3}
def check_gdn(cache,snap):
 for l,(a,b)in snap.items():assert torch.equal(cache.get_conv_state(l),a)and torch.equal(cache.get_recurrent_state(l),b)
def one_layer(cache,l,start,mode,docdir):
 k=flatten(cache.layers[l].keys,start);v=flatten(cache.layers[l].values,start);n=len(k);rh=rank_for(n,256);rj=rank_for(n,1024);directory=docdir/f'L{l:02d}';directory.mkdir(exist_ok=True,parents=True)
 if mode=='EigenAttn-Offline-25%':
  kb=torch.load(D/'offline_basis'/f'L{l:02d}_K.pt',map_location='cuda',weights_only=True);vb=torch.load(D/'offline_basis'/f'L{l:02d}_V.pt',map_location='cuda',weights_only=True);pk,mk=factor_offline(k,kb);pv,mv=factor_offline(v,vb)
 elif mode=='SVD-PerHead-Strict25%':pk,mk=factor_raw(heads(k),'perhead',rh,directory/'raw_perhead_K.pt');pv,mv=factor_raw(heads(v),'perhead',rh,directory/'raw_perhead_V.pt')
 elif mode in ['SVD-JointHead-Strict25%','SVD-JointHead-Latent25%']:
  rank=rj if mode=='SVD-JointHead-Strict25%'else 256;pk,mk=factor_raw(k,'joint',rank,directory/'raw_joint_K.pt');pv,mv=factor_raw(v,'joint',rank,directory/'raw_joint_V.pt')
 elif mode=='AttSVD-Weighted-Strict25%':pk,pv,mk,mv=factor_weighted(k,v,S['q'][l],cache.layers[l].keys,start,rh,directory)
 else:raise ValueError(mode)
 assert pk['S']==pv['S']==n
 if mode.endswith('Strict25%'):
  assert sum(tensor_bytes(p[x])for p in [pk,pv]for x in ['A','B'])<=.25*2*k.numel()*2
 cache.layers[l].keys=cache.layers[l].keys[:,:,:start].clone();cache.layers[l].values=cache.layers[l].values[:,:,:start].clone()
 assert cache.layers[l].keys.untyped_storage().nbytes()==tensor_bytes(cache.layers[l].keys)
 assert cache.layers[l].values.untyped_storage().nbytes()==tensor_bytes(cache.layers[l].values)
 return dict(K=pk,V=pv),dict(K=mk,V=mv)

def identity_backend_test(model,cache,question,N,prefix,cp):
 S.update(phase='measure',factors={},prefix=prefix);c=copy.deepcopy(cache);full=forward(model,question,c,torch.arange(N,N+question.shape[1],device='cuda')).log_softmax(-1).cpu();del c
 c=copy.deepcopy(cache);I=torch.eye(1024,device='cuda',dtype=torch.bfloat16);factors={}
 for l in range(3,64,4):
  factors[l]=dict(K=pack(flatten(c.layers[l].keys,prefix),I,N-prefix,'joint'),V=pack(flatten(c.layers[l].values,prefix),I,N-prefix,'joint'))
  c.layers[l].keys=c.layers[l].keys[:,:,:prefix].clone();c.layers[l].values=c.layers[l].values[:,:,:prefix].clone()
 S['factors']=factors;actual=forward(model,question,c,torch.arange(N,N+question.shape[1],device='cuda')).log_softmax(-1).cpu();gap=float((full-actual).abs().max());assert gap<1e-5,gap;save(cp/'identity_backend_check.json',dict(full_rank_all_positions_exact=True,first_token_logprob_max_abs_gap=gap));S['factors']={};del c,I,factors,actual,full;gc.collect();torch.cuda.empty_cache();note(f'IDENTITY_BACKEND full rank first-token logprob gap={gap}')

def edit_sim(a,b):
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return 1-prev[-1]/max(len(a),len(b),1)

def main():
 subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid()),str(R/'memory_watch.json')]);torch.set_num_threads(8);torch.manual_seed(0);torch.set_float32_matmul_precision('highest');tok,model=load_model();model.config._attn_implementation='svd_exp6'
 for layer in model.model.layers:
  if hasattr(layer,'self_attn'):layer.self_attn.config._attn_implementation='svd_exp6'
 calibrate(model);cases=json.loads((R/'cases.json').read_text());records=json.loads((artifact_path(R/'results.json')).read_text())if(artifact_path(R/'results.json')).exists()else[];done={x['id']for x in records}
 for case in cases:
  if case['id']in done:continue
  cp=D/case['id'];cp.mkdir(exist_ok=True);pre=tok.encode('<|im_start|>user\n请阅读以下资料。\n',add_special_tokens=False);prefix=len(pre);doc=tok.encode(case['document'],add_special_tokens=False);ids=torch.tensor([pre+doc],device='cuda');N=ids.shape[1];n=len(doc);digest=hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest()
  question_ids=tok.encode('\n问题：'+case['question']+'\n只输出答案，不要分析。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',add_special_tokens=False);question=torch.tensor([question_ids],device='cuda');target=tok.encode(case['target'],add_special_tokens=False);branches={};full_lp=None
  for name in BRANCHES:
   S.update(phase='prefill',factors={},prefix=prefix,q={},hidden={},scratch_bytes=0);cache=DynamicCache(config=model.config);h=layers(model,model.model.embed_tokens(ids),cache,torch.arange(N,device='cuda'));del h
   if name=='Full-KV'and case['id']==cases[0]['id']:identity_backend_test(model,cache,question,N,prefix,cp)
   metadata={};docpacks={};t0=time.time()
   if name!='Full-KV':
    snap=gdn_snapshot(cache)
    for l in range(3,64,4):docpacks[l],metadata[l]=one_layer(cache,l,prefix,name,D/'svd_cache'/digest)
    check_gdn(cache,snap);del snap
    accounting=ledger(docpacks,prefix,n);assert all(cache.layers[l].keys.shape[-2]==prefix for l in range(3,64,4))
    if name.endswith('Strict25%'):assert accounting['document_factor_ratio']<=.25
    if name in ['EigenAttn-Offline-25%','SVD-JointHead-Latent25%']:assert accounting['latent_only_ratio']==.25
    S['factors']=docpacks
    torch.save({l:{kind:{k:(v.cpu()if torch.is_tensor(v)else v)for k,v in p.items()}for kind,p in pair.items()}for l,pair in docpacks.items()},cp/(name+'_factors.pt'))
   else:
    original_bytes=16*2*n*1024*2;pre_bytes=16*2*prefix*1024*2;accounting=dict(original_document_KV_bytes=original_bytes,latent_A_bytes=0,document_B_bytes=0,fixed_global_B_bytes=0,document_factor_bytes=original_bytes,document_factor_ratio=1.,latent_only_ratio=0.,document_basis_ratio=0.,global_basis_ratio_if_one_document=0.,prefix_exact_bytes=pre_bytes,prequestion_dynamic_KV_ratio=1.,prequestion_KV_with_global_basis_ratio=1.,actual_unique_live_factor_storage_bytes=0,logical_document_rows=n,all_document_positions_preserved=True,storage_dtype='BF16')
   accounting.update(setup_seconds=time.time()-t0,all_document_GDN_states_bitwise_Full=True,observations_W=32,exact_document_tail_window=0,post_RoPE_K=True,logical_all_layer_document_rows=n,physical_exact_prefix_rows=prefix)
   save(cp/(name+'_spectra.json'),metadata);compact={l:{kind:{k:v for k,v in m.items()if k!='singular_values'}for kind,m in pair.items()}for l,pair in metadata.items()};fingerprint=hashlib.sha256()
   for l,pair in docpacks.items():
    for kind,p in pair.items():
     for part in ['A','B']:fingerprint.update(p[part].view(torch.uint8).cpu().numpy().tobytes())
   S['q']={};gc.collect();torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats();S.update(phase='measure',hidden={},scratch_bytes=0);first=forward(model,question,cache,torch.arange(N,N+len(question_ids),device='cuda'));initial=copy.deepcopy(cache);logs=[first.log_softmax(-1).cpu()];hidden={l:[S['hidden'][l].numpy()[0]]for l in LS}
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
   text=tok.decode(generated,skip_special_tokens=True);hits=[w in text for w in case['keywords']];accounting.update(max_single_layer_reconstructed_doc_bytes=S['scratch_bytes'],cuda_peak_allocated_during_measure_and_decode=torch.cuda.max_memory_allocated(),cuda_peak_reserved_during_measure_and_decode=torch.cuda.max_memory_reserved(),exact_dense_cache_tensor_bytes_after_decode=sum(tensor_bytes(cache.layers[l].keys)+tensor_bytes(cache.layers[l].values)for l in range(3,64,4)))
   row=dict(output=text,mean_kl=float(kl.mean()),first_kl=float(kl[0]),kl_per_token=kl.tolist(),target_logprobs=chosen.tolist(),mean_target_logprob=float(chosen.mean()),first_target_logprob=float(chosen[0]),target_sequence_logprob=float(chosen.sum()),keyword_hit_rate=sum(hits)/len(hits),all_keywords=all(hits),exact_match=text==case['target'],edit_similarity=edit_sim(case['target'],text),generated_tokens=len(generated),stop_reason='eos'if generated[-1]in eos else'length_limit',accounting=accounting,energy=compact,factor_fingerprint=fingerprint.hexdigest())
   branches[name]=row;save(artifact_path(cp/'results.json'),branches);note(f"{case['id']} {name} factor={accounting['document_factor_ratio']:.4f} globalB={accounting['fixed_global_B_bytes']} KL={row['mean_kl']:.6f} hit={row['keyword_hit_rate']:.2f} edit={row['edit_similarity']:.2f} output={text}")
   del cache,initial,first,docpacks;S['factors']={};gc.collect();torch.cuda.empty_cache()
  baseline=branches['Full-KV']
  for row in branches.values():
   for label,key in [('first_probability_ratio_to_full','first_target_logprob'),('geometric_mean_probability_ratio_to_full','mean_target_logprob'),('sequence_probability_ratio_to_full','target_sequence_logprob')]:row[label]=math.exp(max(-700,min(700,row[key]-baseline[key])))
  records.append(dict(id=case['id'],group=case['group'],target=case['target'],document_tokens=n,prefill_sha256=digest,branches=branches));save(artifact_path(R/'results.json'),records);del full_lp,branches;gc.collect();torch.cuda.empty_cache()
 del model;S.update(factors={},q={});gc.collect();torch.cuda.empty_cache();note('全部60组模型测量完成，开始ICA投影。');analyze(records,tok,cases)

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

if __name__=="__main__":
 try:
  with torch.inference_mode():main()
 except Exception:note(traceback.format_exc());raise
