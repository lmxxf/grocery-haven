from artifact_io import artifact_path
import os,sys,json,copy,time,gzip,math,traceback,difflib,re,gc,subprocess
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRITON_CACHE_DIR']='/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/triton_cache'
sys.path.append('/home/lmxxf/work/ica-lens-qwen38-27b-v3')
import torch,numpy as np
import torch.nn.functional as F
from model_loader import load_model
from selkv_core import compress
from transformers.models.qwen3_5 import modeling_qwen3_5 as mm
from safetensors.torch import load_file
R=Path(__file__).resolve().parent
D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token');D.mkdir(exist_ok=True)
LAYERS=[31,47,55,63];STATE={'phase':'prefill','q':{},'bias':{},'hidden':{}}
def save(p,x):
 p=artifact_path(p);t=p.with_suffix('.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=2));t.replace(p)
def note(s):
 print(s,flush=True)
 with (R/'DevHistory.md').open('a') as f:f.write('\n'+time.strftime('%Y-%m-%d %H:%M:%S')+' '+s+'\n')
orig_sdpa=mm.ALL_ATTENTION_FUNCTIONS['sdpa']
def attention(module,q,k,v,mask,scaling,**kw):
 if STATE['phase']=='prefill':STATE['q'][module.layer_idx]=q[:,:,-32:].detach().clone()
 bias=STATE['bias'].get(module.layer_idx)
 if bias is None:return orig_sdpa(module,q,k,v,mask,scaling=scaling,**kw)
 b=F.pad(bias,(0,k.shape[-2]-bias.shape[-1])).repeat_interleave(module.num_key_value_groups,1)
 out=F.scaled_dot_product_attention(q,k.repeat_interleave(module.num_key_value_groups,1),v.repeat_interleave(module.num_key_value_groups,1),attn_mask=b.to(q.dtype),is_causal=False,scale=scaling)
 return out.transpose(1,2).contiguous(),None
mm.ALL_ATTENTION_FUNCTIONS.register('selkv_exp3',attention)
def cases(tok):
 out=[]
 def pad(text,minimum,svg=False):
  i=0
  if svg and text.endswith('</svg>'):text=text[:-6]
  while len(tok.encode(text))<minimum:
   text+= f'\n<path id="ornament{i}" d="M {i%80} 4 L 60 90" stroke="#777777" fill="none"/>' if svg else f'\n附录例行核验第{i}条：资料员核对外围照明、包装箱封签与值班表，均未发现变化。这条记录没有解释主故障。'
   i+=1
  return text+'</svg>' if svg else text
 def add(id,group,doc,question,target,keys,minimum):
  out.append(dict(id=id,group=group,document=pad(doc,minimum,group=='svg'),question=question,target=target,keywords=keys))
 agents=Path('/home/lmxxf/work/ai-theorys-study/AGENTS.md').read_text();svg=agents[agents.index('<svg '):agents.index('</svg>')+6]
 add('svg0','svg',svg,'左侧和右侧各是什么颜色？整体绕中心转一圈多久？只给颜色及秒数。','左侧琥珀色，右侧青色，120秒。',['琥珀','青','120'],1000)
 for i,(left,right,shape,dur) in enumerate([('#e04040','#3040ef','rect',13),('#aa22cc','#22cc66','ellipse',17),('#ff8800','#114488','polygon',23)]):
  doc=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600"><text x="20" y="30">渡河的信使{i}</text><g transform="translate(100,300)"><{shape} x="0" y="0" width="90" height="60" rx="40" ry="20" points="0,0 80,0 40,70" fill="{left}"/><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="{dur}s" repeatCount="indefinite"/></g><circle cx="650" cy="300" r="40" fill="{right}"/></svg>'
  add(f'svg{i+1}','svg',doc,'写出左侧图形标签名、左侧填充色、右侧填充色、旋转周期秒数及标题。',f'{shape}，{left}，{right}，{dur}秒，渡河的信使{i}。',[shape,left,right,str(dur),f'信使{i}'],1100)
 for i in range(8):
  part=['银杉阀片','雾港继电器','青鹭密封环','赤沙转接板','紫藤传感器','白砾隔离栅','星湾泵轴','云堤滤网'][i]
  cause=['反装后堵住冷却回路','受潮使触点粘连','裂缝吸入空气','接线交叉触发保护','偏置漂移误报过热','绝缘破损造成漏电','轴承卡滞停止循环','粉尘堆积限制流量'][i]
  doc=pad(f'虚构技术档案：星汐站事故{i}。初报怀疑主电池，但主电池替换后故障仍在。',600)
  doc+=f'\n关键拆检结论：真正故障部件为{part}，机制为{cause}。独立旁证：维修员把该部件换成蓝色陶瓷备件后，三个连续班次全部恢复正常。红色指示灯是故障的后果，并非起因。档案口令：鹭影{i}。'
  add(f'qa{i}','qa',doc,'真正故障部件、故障机制和备件颜色是什么？不要复述误判。',f'{part}，{cause}，蓝色。',[part,cause,'蓝色'],1400)
 for i in range(4):
  exact=[
   '第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。',
   '潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。',
   '管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。',
   '为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。'][i]
  keys=[['纸鸢管理员','七枚铜钥匙','空茶罐','北侧石阶'],['修伞人','蓝色蜡封信','渡船厨师','西岸盐仓'],['第三页','三角','绿色地图','女测绘员'],['雪鸮','南窗','暖水盆','铜铃']][i]
  doc=pad('虚构陌生纪事。以下附录描述仓库日常，均与目标段无关。',650)+f'\n【目标段】{exact}【目标段结束】'
  for kind in ['exact','semantic']:
   add(f'memory{i}_{kind}',kind,doc,'一字不差背诵【目标段】内容，仅输出原句。' if kind=='exact' else '概括目标段的关键事实，保留人物、物件、地点及动作。',exact,keys,1300)
 return out

def main():
 torch.set_num_threads(8);torch.manual_seed(0)
 subprocess.Popen([sys.executable,str(R/'watch_memory.py'),str(os.getpid())]);tok,model=load_model();model.config._attn_implementation='selkv_exp3'
 for layer in model.model.layers:
  if hasattr(layer,'self_attn'):layer.self_attn.config._attn_implementation='selkv_exp3'
 for l in LAYERS:
  def hook(mod,inp,out,l=l):
   if STATE['phase']=='measure':STATE['hidden'][l]=out[:,-1].detach().float().cpu()
  model.model.layers[l].register_forward_hook(hook)
 exam=cases(tok);save(R/'cases.json',exam);note(f'考卷 {len(exam)} 个请求：4 SVG、8 因果、4 文段各 exact/semantic 配对（共8请求）。模型已驻留。')
 records=[r for r in json.loads((artifact_path(R/'results.json')).read_text()) if not r['id'].startswith('memory')] if (artifact_path(R/'results.json')).exists() else []
 completed={r['id'] for r in records}
 with torch.inference_mode():
  for case in exam:
   if case['id'] in completed:continue
   cp=D/case['id'];cp.mkdir(exist_ok=True)
   # Tokenize pieces separately: exact background bounds, protected question/tail.
   prefix=tok.apply_chat_template([{'role':'user','content':'请依据下面资料回答问题。\n'}],tokenize=False,add_generation_prompt=False)
   # Use explicit chat content then locate document tokens through prefix encoding.
   pre=tok.encode('<|im_start|>user\n请依据下面资料回答问题。\n',add_special_tokens=False)
   doc=tok.encode(case['document'],add_special_tokens=False)
   tail=tok.encode('\n问题：'+case['question']+'\n只输出答案，不要分析。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',add_special_tokens=False)
   ids=torch.tensor([pre+doc+tail],device='cuda');n=ids.shape[1];target=tok.encode(case['target'],add_special_tokens=False)
   STATE.update(phase='prefill',q={},bias={})
   # N-1 prefill: cache GDN state is exactly before final prompt token.
   base=model(input_ids=ids[:,:-1],use_cache=True,logits_to_keep=1).past_key_values
   qs=STATE['q']; variants={}
   for name,mode,alpha in [('Full-KV',None,0),('Pure-Eviction','eviction',0),('Naive-Merge','merge',0),('SelKV-a0.5','merge',.5),('SelKV-a1.0','merge',1.)]:
    cache=copy.deepcopy(base);bias={};aud={}
    if mode:
     for l in range(3,64,4):
      layer=cache.layers[l]
      k,v,b,a=compress(layer.keys,layer.values,qs[l],len(pre),len(pre)+len(doc),mode,alpha)
      layer.keys=k;layer.values=v;bias[l]=b;aud[l]=a
    variants[name]=(cache,bias,aud)
   del base
   full_lp=None;case_results={}
   for name,(initial,bias,aud) in variants.items():
    STATE.update(phase='measure',bias=bias,hidden={})
    cache=copy.deepcopy(initial);logs=[];hidden={l:[] for l in LAYERS}
    for t in range(len(target)):
     x=ids[:,-1:] if t==0 else torch.tensor([[target[t-1]]],device='cuda')
     out=model(input_ids=x,past_key_values=cache,position_ids=torch.tensor([[n-1+t]],device='cuda'),attention_mask={'full_attention':None,'linear_attention':None},use_cache=True,logits_to_keep=1)
     cache=out.past_key_values;logs.append(out.logits[0,-1].float().log_softmax(-1).cpu())
     for l in LAYERS:hidden[l].append(STATE['hidden'][l].numpy()[0])
    lp=torch.stack(logs);tids=torch.tensor(target);chosen=lp[torch.arange(len(target)),tids]
    if full_lp is None:full_lp=lp
    kl=(full_lp.exp()*(full_lp-lp)).sum(-1)
    torch.save({'log_probs':lp,'target_ids':target},cp/(name+'.pt'))
    np.savez(cp/(name+'_hidden.npz'),**{f'L{l}':np.stack(hidden[l]) for l in LAYERS})
    del cache,out,lp,logs
    STATE.update(phase='decode',bias=bias)
    cache=initial;generated=[];x=ids[:,-1:]
    eos=model.generation_config.eos_token_id;eos=[eos] if isinstance(eos,int) else eos
    for t in range(100):
     out=model(input_ids=x,past_key_values=cache,position_ids=torch.tensor([[n-1+t]],device='cuda'),attention_mask={'full_attention':None,'linear_attention':None},use_cache=True,logits_to_keep=1)
     cache=out.past_key_values;nextid=int(out.logits[0,-1].argmax());generated.append(nextid)
     if nextid in eos:break
     x=torch.tensor([[nextid]],device='cuda')
    text=tok.decode(generated,skip_special_tokens=True);hits=[key in text for key in case['keywords']]
    if case['id']=='svg0':hits=[('琥珀' in text or '#ffbf00' in text.lower() or '金黄' in text),('青' in text or '#00ffff' in text.lower()),'120' in text]
    row=dict(output=text,keyword_hit_rate=sum(hits)/len(hits),all_keywords=all(hits),edit_similarity=difflib.SequenceMatcher(None,case['target'],text).ratio(),kl_per_token=kl.tolist(),mean_kl=kl.mean().item(),target_logprobs=chosen.tolist(),mean_target_logprob=chosen.mean().item(),first_target_logprob=chosen[0].item(),cache_audit=aud,generated_tokens=len(generated))
    case_results[name]=row;save(artifact_path(cp/'results.json'),case_results);note(f"{case['id']} {name} KL={row['mean_kl']:.5f} hit={row['keyword_hit_rate']:.2f} output={text[:100]}")
    del cache,out,initial;variants[name]=(None,None,None);gc.collect();torch.cuda.empty_cache()
   baseline=case_results['Full-KV']
   for row in case_results.values():
    row['first_probability_ratio_to_full']=math.exp(min(100,row['first_target_logprob']-baseline['first_target_logprob']))
    row['geometric_mean_probability_ratio_to_full']=math.exp(min(100,row['mean_target_logprob']-baseline['mean_target_logprob']))
   records.append(dict(id=case['id'],group=case['group'],document_tokens=len(doc),prompt_tokens=n,target=case['target'],branches=case_results));save(artifact_path(R/'results.json'),records)
   del variants,qs,full_lp;gc.collect();torch.cuda.empty_cache()
 note('全部生成与teacher-forcing完成，开始离线ICA投影。')
 del model;torch.cuda.empty_cache()
 analyze(records)

def analyze(records):
 root=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');manifest=json.loads((root/'icalens.json').read_text());ica=[]
 for l in LAYERS:
  st=load_file(str(root/manifest['layers'][str(l)]['file']));C=st['reading_matrix'].float();center=st['center'].float()
  profiles=json.load(gzip.open(root/manifest['layers'][str(l)]['component_profile']))['components']
  for r in records:
   zs={}
   for name in r['branches']:
    h=torch.from_numpy(np.load(D/r['id']/(name+'_hidden.npz'))[f'L{l}']);zs[name]=((F.normalize(h,dim=-1)-center)@C.T).numpy()
   np.savez(D/r['id']/f'L{l}_z.npz',**zs)
   # Full-only target-position activation selects axes; never optimize compensation recovery.
   axes=np.argsort(-np.abs(zs['Full-KV'].mean(0)))[:12]
   for axis in axes:
    p=profiles[int(axis)];read=p.get('additional_readouts',{}).get('J Lens',{});roads=read.get('positive',read.get('dominant',{})).get('top_tokens',[])
    kappa=p.get('score_statistics',{}).get('excess_kurtosis')
    entry=dict(id=r['id'],layer=l,axis=int(axis),label=f'L{l} C{axis}',kappa=kappa,road_signs=roads,selection='top12 absolute mean Full-KV activation over prompt-final and teacher-forced target positions; candidate axes, semantic match requires inspection',positions=[])
    for pos in sorted(set([0,min(1,len(zs['Full-KV'])-1),len(zs['Full-KV'])-1])):
     full=float(zs['Full-KV'][pos,axis]);branches={}
     for name,z in zs.items():
      delta=z[pos].astype(np.float64)-zs['Full-KV'][pos].astype(np.float64)
      branches[name]=dict(z=float(z[pos,axis]),delta=float(delta[axis]),rank=1+int((np.abs(delta)>abs(delta[axis])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,axis])/full if abs(full)>1e-5 else None)
     entry['positions'].append(dict(position=pos,branches=branches))
    ica.append(entry)
 save(artifact_path(R/'ica_readouts.json'),ica)
 summary={}
 for name in records[0]['branches']:
  rows=[r['branches'][name] for r in records]
  summary[name]={k:float(np.mean([x[k] for x in rows])) for k in ['mean_kl','keyword_hit_rate','all_keywords','edit_similarity','geometric_mean_probability_ratio_to_full']}
 save(R/'summary.json',summary)
 table=['# Greedy outputs','', '|题目|分支|KL|关键词命中|Edit Sim|完整输出|','|---|---|---:|---:|---:|---|']
 for r in records:
  for name,x in r['branches'].items():table.append(f"|{r['id']}|{name}|{x['mean_kl']:.5f}|{x['keyword_hit_rate']:.3f}|{x['edit_similarity']:.3f}|{x['output'].replace(chr(10),'<br>').replace('|','/')}|")
 (R/'outputs.md').write_text('\n'.join(table));note('COMPLETE：results.json、summary.json、outputs.md、ica_readouts.json已落盘。轴为Full基线选出的候选轴，不能自动将其命名为目标概念轴。')
if __name__=='__main__':
 try:main()
 except Exception:
  note(traceback.format_exc());raise
