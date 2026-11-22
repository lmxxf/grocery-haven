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
from ica_merge import groups_for,context,merge,assemble
from safetensors.torch import load_file
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp5_ica_superposition/matched_site');D.mkdir(exist_ok=True);LS=[31,47,55,63]
VARIANTS=[('Full-KV','Full',None),('FA-ICA-MaxAbs-MatchedSite-KV-4to1','B','maxabs')]
BRANCHES=[x[0]for x in VARIANTS];S={'phase':'document','capture':False,'inputs':{},'H10':None,'early':None,'hidden':{}}
def save(p,x):
 p=artifact_path(p);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False));tmp.replace(p)
def note(s):
 print(s,flush=True)
 with(R/'DevHistory.md').open('a')as f:f.write('\n'+time.strftime('%Y-%m-%d %H:%M:%S')+' '+s+'\n')
orig_sdpa=mm.ALL_ATTENTION_FUNCTIONS['sdpa']
def attention(mod,q,k,v,mask,scaling,**kwargs):
 if S['phase']=='document':return orig_sdpa(mod,q,k,v,mask,scaling=scaling,**kwargs)
 Q=q.shape[-2];K=k.shape[-2];b=torch.zeros(1,1,Q,K,device=q.device,dtype=q.dtype);future=torch.arange(K,device=q.device)[None,:]>K-Q+torch.arange(Q,device=q.device)[:,None];b.masked_fill_(future[None,None],-torch.inf)
 out=F.scaled_dot_product_attention(q,k.repeat_interleave(mod.num_key_value_groups,1),v.repeat_interleave(mod.num_key_value_groups,1),attn_mask=b,is_causal=False,scale=scaling)
 return out.transpose(1,2).contiguous(),None
mm.ALL_ATTENTION_FUNCTIONS.register('ica_exp5',attention)
def layers(model,h,cache,positions,first=0,last=64):
 pe=model.model.rotary_emb(h,positions[None,None].expand(3,h.shape[0],-1))
 for l in range(first,last):
  if S['capture']and l%4==3:S['inputs'][l]=h[0].clone()
  h=model.model.layers[l](h,position_embeddings=pe,attention_mask=None,position_ids=positions[None],past_key_values=cache,use_cache=True)
  if S['capture']and l==10:S['H10']=h[0].clone();S['early']=copy.deepcopy(cache)
  if S['phase']=='measure'and l in LS:S['hidden'][l]=h[:,-1].float().cpu()
 return h

def forward(model,ids,cache,positions):return model.lm_head(model.model.norm(layers(model,model.model.embed_tokens(ids),cache,positions)[:,-1:]))[0,-1].float()

def kv_from_hidden(model,l,merged,positions,base,prefix):
 layer=model.model.layers[l];attn=layer.self_attn;h=layer.input_layernorm(merged[None]);shape=(1,len(merged),-1,attn.head_dim)
 k=attn.k_norm(attn.k_proj(h).view(shape)).transpose(1,2);v=attn.v_proj(h).view(shape).transpose(1,2)
 cos,sin=model.model.rotary_emb(h,positions[None,None].expand(3,1,-1));_,k=mm.apply_rotary_pos_emb(k,k,cos,sin)
 return torch.cat([base.layers[l].keys[:,:,:prefix],k],-2),torch.cat([base.layers[l].values[:,:,:prefix],v],-2)

def edit_sim(a,b):
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return 1-prev[-1]/max(len(a),len(b),1)

def main():
 subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid()),str(R/'memory_watch_matched_site.json')]);torch.set_num_threads(8);torch.manual_seed(0);torch.set_float32_matmul_precision('highest');transforms={}
 for l in sorted(set([10]+list(range(3,64,4)))):
  transforms[l]=torch.load(D.parent/'ica_cache'/f'L{l-1 if l%4==3 else l:02d}.pt',map_location='cuda',weights_only=True);note(f'ICA_READY L{l} {transforms[l]["dtype"]}')
 tok,model=load_model();model.config._attn_implementation='ica_exp5'
 for layer in model.model.layers:
  if hasattr(layer,'self_attn'):layer.self_attn.config._attn_implementation='ica_exp5'
 cases=json.loads((R/'cases.json').read_text());records=json.loads((artifact_path(R/'results_matched_site.json')).read_text())if(artifact_path(R/'results_matched_site.json')).exists()else[];done={r['id']for r in records}
 with torch.inference_mode():
  for case in cases:
   if case['id']in done:continue
   cp=D/case['id'];cp.mkdir(exist_ok=True);pre=tok.encode('<|im_start|>user\n请阅读以下资料。\n',add_special_tokens=False);start=len(pre);doc=tok(case['document'],add_special_tokens=False,return_offsets_mapping=True);ids=torch.tensor([pre+doc['input_ids']],device='cuda');N=ids.shape[1]
   a,b=case['clue_char_span'];ix=[start+i for i,(x,y)in enumerate(doc['offset_mapping'])if x<b and y>a];clue=(min(ix),max(ix)+1);groups=groups_for(start,N,clue);ends=torch.tensor([max(g)for g in groups],device='cuda')
   question_ids=tok.encode('\n问题：'+case['question']+'\n只输出答案，不要分析。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',add_special_tokens=False);question=torch.tensor([question_ids],device='cuda');target=tok.encode(case['target'],add_special_tokens=False)
   S.update(phase='document',capture=True,inputs={},H10=None,early=None);base=DynamicCache(config=model.config);h=layers(model,model.model.embed_tokens(ids),base,torch.arange(N,device='cuda'));S['capture']=False;del h
   A={};B={};diagnostics={};ctx=context(S['H10'],groups,transforms[10],k=256)
   for name,path,method in VARIANTS:
    if path!='A':continue
    merged,stats=merge(ctx,method);mixed,pos=assemble(S['H10'],groups,merged,start);A[name]=(mixed,pos);diagnostics[name]={'L10':stats}
   del ctx
   for name,path,method in VARIANTS:
    if path=='B':B[name]={};diagnostics[name]={}
   for l in range(3,64,4):
    ctx=context(S['inputs'][l],groups,transforms[l],k=256)
    for name,path,method in VARIANTS:
     if path!='B':continue
     merged,stats=merge(ctx,method);k,v=kv_from_hidden(model,l,merged,ends,base,start);B[name][l]=(k,v);diagnostics[name][f'L{l}']=stats
    del ctx,merged,k,v;gc.collect();torch.cuda.empty_cache()
   save(cp/'peak_diagnostics.json',diagnostics);save(cp/'groups.json',dict(groups=groups,positions=ends.tolist(),clue=list(clue),prefix_tokens=start,document_tokens=N-start))
   branches={};full_lp=None
   for name,path,method in VARIANTS:
    if path=='Full':
     import shutil
     old=next(x for x in json.loads((artifact_path(R/'results.json')).read_text())if x['id']==case['id'])
     branches[name]=copy.deepcopy(old['branches'][name]);full_lp=torch.load(D.parent/case['id']/(name+'.pt'),map_location='cpu',weights_only=True)['log_probs']
     S.update(phase='measure',hidden={});freshcache=copy.deepcopy(base);fresh=forward(model,question,freshcache,torch.arange(N,N+len(question_ids),device='cuda')).log_softmax(-1).cpu();gap=float((fresh-full_lp[0]).abs().max());assert gap<1e-5,gap;save(cp/'baseline_reuse_check.json',dict(first_token_full_logprob_max_abs_gap=gap,teacher_forced_baseline_source=str(D.parent/case['id']/(name+'.pt'))));del freshcache,fresh
     for suffix in ['.pt','_hidden.npz']:shutil.copyfile(D.parent/case['id']/(name+suffix),cp/(name+suffix))
     continue
    cache=copy.deepcopy(S['early']if path=='A'else base);S['phase']='document'
    if path=='A':mixed,pos=A[name];upper=layers(model,mixed[None],cache,pos,first=11);del upper
    elif path=='B':
     for l,(k,v)in B[name].items():cache.layers[l].keys=k.clone();cache.layers[l].values=v.clone()
     for l in range(64):
      if l%4!=3:
       assert torch.equal(cache.get_recurrent_state(l),base.get_recurrent_state(l));assert torch.equal(cache.get_conv_state(l),base.get_conv_state(l))
    physical={l:int(cache.layers[l].keys.shape[-2])for l in range(3,64,4)};short=start+len(groups)
    assert all(physical[l]==(N if path=='Full'or(path=='A'and l<11)else short)for l in physical)
    ds=diagnostics.get(name,{});stats=list(ds.values());core_slots=sum(any(clue[0]<=i<clue[1]for i in g)for g in groups)
    compression=dict(path=path,method=method,document_retention=1. if path=='Full'else len(groups)/(N-start),total_full_attention_cache_ratio=sum(physical.values())/(16*N),actual_full_attention_lengths=physical,clue_hard_retention=1. if path=='Full'else 0.,clue_effective_retention=1. if path=='Full'else core_slots/(clue[1]-clue[0]),all_48_document_gdn_states_preserved=path in ['Full','B'],raw_unit_norm_mean=float(np.mean([s['raw_unit_norm_mean']for s in stats]))if stats else 1.,post_norm_abs_peak_ratio=float(np.mean([s['post_norm_abs_peak_ratio']for s in stats]))if stats else 1.,post_norm_signed_peak_ratio=float(np.mean([s['post_norm_signed_peak_ratio']for s in stats]))if stats else 1.,post_norm_peak_sign_agreement=float(np.mean([s['post_norm_peak_sign_agreement']for s in stats]))if stats else 1.,actual_roundtrip_max_relative_error=max([s['actual_roundtrip_max_relative_error']for s in stats],default=0.),basis_activation_site_mismatch=False,basis_source_layer_mapping={l:l-1 for l in range(3,64,4)},topk=256 if method=='topk'else None,topk_background='arithmetic mean',position_digest=hashlib.sha256(ends.cpu().numpy().tobytes()).hexdigest())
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
    row=dict(output=text,mean_kl=float(kl.mean()),first_kl=float(kl[0]),kl_per_token=kl.tolist(),target_logprobs=chosen.tolist(),mean_target_logprob=float(chosen.mean()),first_target_logprob=float(chosen[0]),target_sequence_logprob=float(chosen.sum()),keyword_hit_rate=sum(hits)/len(hits),all_keywords=all(hits),exact_match=text==case['target'],edit_similarity=edit_sim(case['target'],text),generated_tokens=len(generated),stop_reason='eos'if generated[-1]in eos else'length_limit',compression=compression)
    branches[name]=row;save(artifact_path(cp/'results.json'),branches);note(f"{case['id']} {name} KL={row['mean_kl']:.6f} hit={row['keyword_hit_rate']:.2f} edit={row['edit_similarity']:.2f} output={text}")
    del cache,initial,first;gc.collect();torch.cuda.empty_cache()
   baseline=branches['Full-KV']
   for row in branches.values():
    for label,key in [('first_probability_ratio_to_full','first_target_logprob'),('geometric_mean_probability_ratio_to_full','mean_target_logprob'),('sequence_probability_ratio_to_full','target_sequence_logprob')]:row[label]=math.exp(max(-700,min(700,row[key]-baseline[key])))
   records.append(dict(id=case['id'],group=case['group'],target=case['target'],document_tokens=N-start,prefill_sha256=hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest(),branches=branches));save(artifact_path(R/'results_matched_site.json'),records)
   del A,B,diagnostics,base,full_lp,branches;S.update(inputs={},H10=None,early=None);gc.collect();torch.cuda.empty_cache()
 del model,transforms;gc.collect();torch.cuda.empty_cache();note('位置对齐MaxAbs控制10组测量完成（Full引用同题原数据），开始ICA投影。');analyze(records,tok,cases)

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
 save(artifact_path(R/'ica_readouts_matched_site.json'),readouts);save(R/'ica_vectors_matched_site.json',vectors);note('COMPLETE：模型测量与ICA已落盘。')

if __name__=="__main__":
 try:
  with torch.inference_mode():main()
 except Exception:note(traceback.format_exc());raise
