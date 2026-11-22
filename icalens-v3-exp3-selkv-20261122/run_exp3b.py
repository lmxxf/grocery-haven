from artifact_io import artifact_path
import os,sys,json,copy,time,gzip,math,traceback,gc,subprocess,hashlib
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRITON_CACHE_DIR']='/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/triton_cache'
import torch,numpy as np
import torch.nn.functional as F
from model_loader import load_model
from selkv_exp3b_core import compress
from transformers.models.qwen3_5 import modeling_qwen3_5 as mm
from safetensors.torch import load_file
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/exp3b');D.mkdir(exist_ok=True)
LS=[31,47,55,63];S={'phase':'prefill','q':{},'bias':{},'hidden':{}}
BRANCHES=[('Full-KV',None,0,None),('Pure-Eviction','eviction',0,None),('Naive-Merge','merge',0,None),('SelKV-a0.5','merge',.5,None),('SelKV-a1.0','merge',1,None),('SelKV-Clipped','merge',.5,8.)]
def save(p,x):
 p=artifact_path(p);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2));tmp.replace(p)
def note(s):
 print(s,flush=True)
 with (R/'DevHistory.md').open('a')as f:f.write('\n'+time.strftime('%Y-%m-%d %H:%M:%S')+' exp3b '+s+'\n')
original=mm.ALL_ATTENTION_FUNCTIONS['sdpa']
def attention(mod,q,k,v,mask,scaling,**kwargs):
 if S['phase']=='prefill':
  S['q'][mod.layer_idx]=q[:,:,-32:].clone();return original(mod,q,k,v,mask,scaling=scaling,**kwargs)
 Q=q.shape[-2];K=k.shape[-2];bias=S['bias'].get(mod.layer_idx)
 if bias is None:b=torch.zeros(1,1,Q,K,device=q.device,dtype=q.dtype)
 else:b=F.pad(bias,(0,K-bias.shape[-1])).repeat_interleave(mod.num_key_value_groups,1).expand(-1,-1,Q,-1).to(q.dtype).clone()
 forbidden=torch.arange(K,device=q.device)[None,:]>K-Q+torch.arange(Q,device=q.device)[:,None]
 b.masked_fill_(forbidden[None,None],-torch.inf)
 out=F.scaled_dot_product_attention(q,k.repeat_interleave(mod.num_key_value_groups,1),v.repeat_interleave(mod.num_key_value_groups,1),attn_mask=b,is_causal=False,scale=scaling)
 return out.transpose(1,2).contiguous(),None
mm.ALL_ATTENTION_FUNCTIONS.register('selkv_exp3b',attention)

def make_cases(tok):
 cases=[]
 def add(id,group,lines,ix,question,target,keys,svg=False):
  header='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600">\n' if svg else '以下为虚构档案，各条记录独立且同等重要。\n'
  doc=header+'\n'.join(lines)+ ('\n</svg>'if svg else '')
  start=len(header)+sum(len(s)+1 for s in lines[:ix]);cases.append(dict(id=id,group=group,document=doc,clue_char_span=[start,start+len(lines[ix])],question=question,target=target,keywords=keys,entries=len(lines),document_tokens=len(tok.encode(doc,add_special_tokens=False))))
 for sample in range(2):
  lines=[];colors=['#19a6c2','#e47329','#8d31b7','#42b86e','#c75381','#5679d4'];ix=[5,11][sample]
  for j in range(24):
   shape=['circle','rect','ellipse'][j%3];attrs=f'cx="{20+j*23}" cy="{40+j*13}" r="{12+j}"' if shape=='circle' else f'x="{20+j*23}" y="{40+j*13}" width="{30+j}" height="{14+j}"' if shape=='rect' else f'cx="{20+j*23}" cy="{40+j*13}" rx="{30+j}" ry="{14+j}"'
   lines.append(f'<{shape} id="node{j:02d}" {attrs} fill="{colors[(j+sample)%6]}"><animate attributeName="opacity" to="0.9" dur="{11+j+sample}s"/></{shape}>')
  shape=['circle','rect','ellipse'][ix%3];col=colors[(ix+sample)%6];dur=11+ix+sample
  add(f'dense_svg{sample}','svg',lines,ix,f'node{ix:02d}的图形标签、填充颜色、透明度动画周期分别是什么？',f'{shape}，{col}，{dur}秒。',[shape,col,str(dur)],True)
 parts=['银杉阀片','雾港继电器','青鹭密封环','赤沙转接板','紫藤传感器','白砾隔离栅','星湾泵轴','云堤滤网']
 causes=['反装堵塞冷却','受潮触点粘连','裂缝吸入空气','接线交叉保护','偏置漂移误报','绝缘破损漏电','轴承卡滞停转','粉尘堆积限流'];colors=['蓝色','橙色','绿色','紫色','灰色','黄色']
 for sample in range(4):
  lines=[];ix=[4,8,11,14][sample]
  for j in range(28):
   p=parts[(j+sample)%8];cause=causes[(j+sample)%8];color=colors[(j+2*sample)%6]
   lines.append(f'记录{j:02d}：站点{chr(65+sample)}-{j:02d}的{p}因{cause}停机；更换{color}陶瓷备件后复测{j+3}次通过，责任班组为第{j+1}组。')
  p=parts[(ix+sample)%8];cause=causes[(ix+sample)%8];color=colors[(ix+2*sample)%6]
  add(f'dense_qa{sample}','qa',lines,ix,f'记录{ix:02d}停机的部件、机制及备件颜色是什么？',f'{p}，{cause}，{color}。',[p,cause,color])
 people=['修伞人','守塔人','测绘员','摆渡人','管理员','邮差','厨师'];items=['蜡封信','铜钥匙','旧账页','绿地图','玻璃杯','蓝围巾','木匣子'];places=['北侧石阶','西岸盐仓','楼梯下面','南窗旁边','空茶罐里','旧桥底下','东门屋檐']
 for sample in range(2):
  lines=[];ix=[6,12][sample]
  for j in range(28):
   lines.append(f'第{j+1}夜，{people[(j+sample)%7]}把{j+2}件{items[(j+2*sample)%7]}留在{places[(j+3*sample)%7]}，嘱咐第{j+4}队在晨钟响起之前取走，并在红册上签名，回执号为{j+21}。')
  keys=[people[(ix+sample)%7],items[(ix+2*sample)%7],places[(ix+3*sample)%7],str(ix+4)]
  for kind in ['exact','semantic']:
   question=f'请一字不差背诵第{ix+1}夜的完整原句，仅输出原句。' if kind=='exact' else f'概括第{ix+1}夜记录的关键事实，保留人物、物品、地点、取走的队号及期限。'
   add(f'dense_memory{sample}_{kind}',kind,lines,ix,question,lines[ix],keys)
 return cases

def edit_sim(a,b):
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return 1-prev[-1]/max(len(a),len(b),1)

def main():
 torch.set_num_threads(8);torch.manual_seed(0)
 subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid()),str(R/'memory_watch_exp3b.json')])
 tok,model=load_model();model.config._attn_implementation='selkv_exp3b'
 for layer in model.model.layers:
  if hasattr(layer,'self_attn'):layer.self_attn.config._attn_implementation='selkv_exp3b'
 for l in LS:
  def hook(mod,inp,out,l=l):
   if S['phase']=='measure':S['hidden'][l]=out[:,-1].float().cpu()
  model.model.layers[l].register_forward_hook(hook)
 cases=make_cases(tok);save(R/'cases_exp3b.json',cases)
 note('全密度考卷：'+str([(c['id'],c['document_tokens'],c['entries'])for c in cases]))
 records=json.loads((artifact_path(R/'results_exp3b.json')).read_text())if(artifact_path(R/'results_exp3b.json')).exists()else[];done={r['id']for r in records}
 with torch.inference_mode():
  for case in cases:
   pre=tok.encode('<|im_start|>user\n请阅读以下资料。\n',add_special_tokens=False);doc=tok(case['document'],add_special_tokens=False,return_offsets_mapping=True)
   ids=torch.tensor([pre+doc['input_ids']],device='cuda');N=ids.shape[1]
   charstart,charend=case['clue_char_span'];evidence=[len(pre)+j for j,(a,b)in enumerate(doc['offset_mapping'])if a<charend and b>charstart];clue=(min(evidence),max(evidence)+1)
   tail=tok.encode('\n问题：'+case['question']+'\n只输出答案，不要分析。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',add_special_tokens=False);question=torch.tensor([tail],device='cuda');target=tok.encode(case['target'],add_special_tokens=False)
   S.update(phase='prefill',q={},bias={});base=model(input_ids=ids,use_cache=True,logits_to_keep=1).past_key_values;qs=S['q']
   for setting in ['Blind-SelKV','Forced-4to1']:
    rid=setting+'__'+case['id']
    if rid in done:continue
    cp=D/rid;cp.mkdir(exist_ok=True);full_lp=None;branches={}
    for name,mode,alpha,clip in BRANCHES:
     cache=copy.deepcopy(base);bias={};aud={}
     if mode:
      for l in range(3,64,4):
       obj=cache.layers[l];k,v,b,a=compress(obj.keys,obj.values,qs[l],len(pre),N,mode,alpha,setting=='Forced-4to1',clue,clip);obj.keys=k;obj.values=v;bias[l]=b;aud[l]=a
     S.update(phase='measure',bias=bias,hidden={})
     out=model(input_ids=question,past_key_values=cache,position_ids=torch.arange(N,N+len(tail),device='cuda')[None],attention_mask={'full_attention':None,'linear_attention':None},use_cache=True,logits_to_keep=1)
     cache=out.past_key_values;first_logits=out.logits[0,-1].float();initial=copy.deepcopy(cache)
     logs=[first_logits.log_softmax(-1).cpu()];hidden={l:[S['hidden'][l].numpy()[0]]for l in LS}
     for t in range(1,len(target)):
      out=model(input_ids=torch.tensor([[target[t-1]]],device='cuda'),past_key_values=cache,position_ids=torch.tensor([[N+len(tail)+t-1]],device='cuda'),attention_mask={'full_attention':None,'linear_attention':None},use_cache=True,logits_to_keep=1)
      cache=out.past_key_values;logs.append(out.logits[0,-1].float().log_softmax(-1).cpu())
      for l in LS:hidden[l].append(S['hidden'][l].numpy()[0])
     lp=torch.stack(logs);chosen=lp[torch.arange(len(target)),torch.tensor(target)]
     if full_lp is None:full_lp=lp
     kl=(full_lp.exp()*(full_lp-lp)).sum(-1)
     torch.save(dict(log_probs=lp,target_ids=target),cp/(name+'.pt'));np.savez(cp/(name+'_hidden.npz'),**{f'L{l}':np.stack(hidden[l])for l in LS})
     del cache,out,logs,lp;gc.collect();torch.cuda.empty_cache()
     S['phase']='decode';cache=initial;generated=[];nextid=int(first_logits.argmax());eos=model.generation_config.eos_token_id;eos=[eos]if isinstance(eos,int)else eos
     for t in range(100):
      generated.append(nextid)
      if nextid in eos:break
      out=model(input_ids=torch.tensor([[nextid]],device='cuda'),past_key_values=cache,position_ids=torch.tensor([[N+len(tail)+t]],device='cuda'),attention_mask={'full_attention':None,'linear_attention':None},use_cache=True,logits_to_keep=1)
      cache=out.past_key_values;nextid=int(out.logits[0,-1].argmax())
     text=tok.decode(generated,skip_special_tokens=True);hits=[w in text for w in case['keywords']]
     save(cp/(name+'_cache_audit.json'),aud)
     compact={l:[{k:v for k,v in h.items()if k!='kept_indices'}for h in hs]for l,hs in aud.items()}
     fingerprints={l:hashlib.sha256(json.dumps([h['kept_indices']for h in hs]).encode()).hexdigest()for l,hs in aud.items()}
     row=dict(output=text,keyword_hit_rate=sum(hits)/len(hits),all_keywords=all(hits),exact_match=text==case['target'],edit_similarity=edit_sim(case['target'],text),mean_kl=float(kl.mean()),first_kl=float(kl[0]),kl_per_token=kl.tolist(),target_logprobs=chosen.tolist(),mean_target_logprob=float(chosen.mean()),first_target_logprob=float(chosen[0]),target_sequence_logprob=float(chosen.sum()),cache_audit=compact,selection_fingerprints=fingerprints,generated_tokens=len(generated))
     branches[name]=row;save(artifact_path(cp/'results.json'),branches);note(f"{rid} {name} KL={row['mean_kl']:.6f} hit={row['keyword_hit_rate']:.2f} edit={row['edit_similarity']:.2f} output={text}")
     del cache,initial,first_logits;gc.collect();torch.cuda.empty_cache()
    full=branches['Full-KV']
    for row in branches.values():
     for label,key in [('first_probability_ratio_to_full','first_target_logprob'),('geometric_mean_probability_ratio_to_full','mean_target_logprob'),('sequence_probability_ratio_to_full','target_sequence_logprob')]:row[label]=math.exp(max(-700,min(700,row[key]-full[key])))
    records.append(dict(id=rid,case_id=case['id'],setting=setting,group=case['group'],document_tokens=len(doc['input_ids']),entries=case['entries'],clue_token_span=list(clue),clue_tokens=len(evidence),target=case['target'],question=case['question'],prefill_sha256=hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest(),branches=branches));save(artifact_path(R/'results_exp3b.json'),records)
    del full_lp,branches;gc.collect();torch.cuda.empty_cache()
   del base,qs;S['q']={};gc.collect();torch.cuda.empty_cache()
 del model;gc.collect();torch.cuda.empty_cache();note('全部exp3b模型测量完成，开始ICA分析。');analyze(records,cases,tok)

def analyze(records,cases,tok):
 H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');manifest=json.loads((H/'icalens.json').read_text());readouts=[];vectors=[];case_map={c['id']:c for c in cases}
 for l in LS:
  st=load_file(str(H/manifest['layers'][str(l)]['file']));C=st['reading_matrix'].float();center=st['center'].float();profiles=json.load(gzip.open(H/manifest['layers'][str(l)]['component_profile']))['components']
  for r in records:
   zs={}
   for name in r['branches']:
    h=torch.from_numpy(np.load(D/r['id']/(name+'_hidden.npz'))[f'L{l}']);zs[name]=((F.normalize(h,dim=-1)-center)@C.T).numpy()
   np.savez(D/r['id']/f'L{l}_z.npz',**zs);full=zs['Full-KV'];axes=np.argsort(-np.abs(full.mean(0)))[:8]
   target_tokens=tok(r['target'],add_special_tokens=False,return_offsets_mapping=True);positions={0}
   for word in case_map[r['case_id']]['keywords']:
    char=r['target'].find(word)
    for i,(a,b)in enumerate(target_tokens['offset_mapping']):
     if a<=char<b and i+1<len(full):positions.add(i+1);break
   for name,z in zs.items():vectors.append(dict(id=r['id'],layer=l,branch=name,prompt_relative_l2=float(np.linalg.norm(z[0]-full[0])/np.linalg.norm(full[0]))))
   for c in axes:
    p=profiles[int(c)];entry=dict(id=r['id'],layer=l,axis=int(c),label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],road_signs=p['additional_readouts']['J Lens']['positive']['top_tokens'],selection='Full-only top8 mean absolute activation; candidates, not guaranteed concept attribution',positions=[])
    for pos in sorted(positions):
     vals={};f=float(full[pos,c])
     for name,z in zs.items():
      delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
     entry['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([target_tokens['input_ids'][pos-1]]),branches=vals))
    readouts.append(entry)
 save(artifact_path(R/'ica_readouts_exp3b.json'),readouts);save(R/'ica_vectors_exp3b.json',vectors)
 summary={};keys=['mean_kl','first_kl','keyword_hit_rate','all_keywords','exact_match','edit_similarity','first_probability_ratio_to_full','geometric_mean_probability_ratio_to_full']
 for setting in ['Blind-SelKV','Forced-4to1']:
  summary[setting]={}
  for group in ['all','svg','qa','exact','semantic']:
   subset=[r for r in records if r['setting']==setting and(group=='all'or r['group']==group)];summary[setting][group]={}
   for name,_,_,_ in BRANCHES:
    rows=[r['branches'][name]for r in subset];s={k:float(np.mean([x[k]for x in rows]))for k in keys}
    audits=[h for row in rows for hs in row['cache_audit'].values()for h in hs]
    if audits:s.update(mean_clue_retention=float(np.mean([x['clue_fraction']for x in audits])),mean_background_retention=float(np.mean([x['kept_background']/x['background_tokens']for x in audits])),max_R=max(x['max_R']for x in audits),max_effective_R=max(x['max_effective_R']for x in audits))
    vs=[x['prompt_relative_l2']for x in vectors if x['branch']==name and any(r['id']==x['id']for r in subset)];s['mean_prompt_ica_relative_l2']=float(np.mean(vs));summary[setting][group][name]=s
 save(R/'summary_exp3b.json',summary)
 table=['# exp3b 完整输出','', '|设定/题目|分支|KL|关键词命中|Edit Sim|输出|','|---|---|---:|---:|---:|---|']
 for r in records:
  for name,x in r['branches'].items():table.append(f"|{r['id']}|{name}|{x['mean_kl']:.6f}|{x['keyword_hit_rate']:.3f}|{x['edit_similarity']:.3f}|{x['output'].replace(chr(10),'<br>').replace('|','/')}|")
 (R/'outputs_exp3b.md').write_text('\n'.join(table));note('COMPLETE exp3b：results/summary/outputs/ICA 均已落盘。')
if __name__=='__main__':
 try:main()
 except Exception:note(traceback.format_exc());raise
