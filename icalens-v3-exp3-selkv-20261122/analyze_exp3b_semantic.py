from artifact_io import artifact_path
import json,gzip,hashlib,re
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/exp3b');H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release')
records=json.loads((artifact_path(R/'results_exp3b.json')).read_text());cases={c['id']:c for c in json.loads((R/'cases_exp3b.json').read_text())};m=json.loads((H/'icalens.json').read_text());tok=AutoTokenizer.from_pretrained('/home/lmxxf/work/models/Qwen3.8-27B-FP8',local_files_only=True)
def semantic_terms(r):
 target=r['target']
 if r['group']=='svg':return ['ellipse','ellipses','椭圆','color','colors','颜色','opacity','透明度','fill','bgcolor','xml','svg']
 if r['group']=='qa':
  terms=['failure','故障']
  if '传感器'in target:terms+=['sensor','sensors','传感器']
  if '继电器'in target:terms+=['relay','relays','继电器']
  if '隔离栅'in target:terms+=['insulation','isolator','绝缘','隔离']
  return terms
 terms=['chef','cook','cooks','厨师','厨房']
 if '木匣子'in target:terms+=['box','boxes','wooden','木匣','匣子','eaves','屋檐']
 if '蜡封信'in target:terms+=['letter','letters','envelope','envelopes','sealed','信封','蜡封','书信','salt','warehouse','盐仓','西岸']
 return terms
def road_match(text,terms):
 return any((bool(re.search(r'(?<![A-Za-z0-9_])'+re.escape(t)+r'(?![A-Za-z0-9_])',text,re.I)) if t.isascii() else t in text)for t in terms)
out=[]
for l in [31,47,55,63]:
 profiles=json.load(gzip.open(H/m['layers'][str(l)]['component_profile']))['components']
 for r in records:
  zs=dict(np.load(D/r['id']/f'L{l}_z.npz'));full=zs['Full-KV'];candidates=[]
  for p in profiles:
   if p['score_statistics']['excess_kurtosis']<=10:continue
   roads=p['additional_readouts']['J Lens']['positive']['top_tokens'];matches=[x['text']for x in roads if road_match(x['text'],semantic_terms(r))]
   c=p['component'];strength=float(full[:,c].mean())
   if matches and strength>1:candidates.append((strength,c,p,matches,roads))
  tokens=tok(r['target'],add_special_tokens=False,return_offsets_mapping=True);positions={0}
  for word in cases[r['case_id']]['keywords']:
   char=r['target'].find(word)
   for i,(a,b)in enumerate(tokens['offset_mapping']):
    if a<=char<b and i+1<len(full):positions.add(i+1);break
  for strength,c,p,matches,roads in sorted(candidates,key=lambda x:x[0],reverse=True)[:3]:
   entry=dict(id=r['id'],layer=l,component=c,label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],matching_road_signs=matches,road_signs=roads,selection='question-type semantic anchor matching plus positive Full-only activation; never ranked by compensation benefit',positions=[])
   for pos in sorted(positions):
    vals={};f=float(full[pos,c])
    for name,z in zs.items():
     delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
    entry['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([tokens['input_ids'][pos-1]]),branches=vals))
   out.append(entry)
(artifact_path(R/'ica_semantic_exp3b.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2))
# Preserve strict literal hits; separately score predefined factual paraphrases.
for r in records:
 case=cases[r['case_id']]
 for row in r['branches'].values():
  text=row['output']
  if r['group']=='qa':
   part,cause,color=case['keywords']
   rules={'反装堵塞冷却':[['反装'],['堵','阻']],'受潮触点粘连':[['受潮'],['粘连']],'裂缝吸入空气':[['裂'],['气']],'接线交叉保护':[['接线'],['交叉']],'偏置漂移误报':[['偏置'],['漂移'],['误报']],'绝缘破损漏电':[['绝缘'],['漏电']],'轴承卡滞停转':[['轴承'],['卡']],'粉尘堆积限流':[['粉尘'],['限流','流量']]}
   hits=[part in text,all(any(w in text for w in alts)for alts in rules[cause]),color in text]
  elif r['group']=='svg':
   shape,color,duration=case['keywords'];shape_cn={'circle':'圆','ellipse':'椭圆','rect':'矩形'}[shape]
   hits=[shape in text or shape_cn in text,color.lower() in text.lower(),bool(re.search(r'(?<![0-9])'+re.escape(duration)+r'(?![0-9])',text))]
  else:
   person,item,place,team=case['keywords']
   hits=[person in text,item in text,place in text,bool(re.search(r'第?\s*'+re.escape(team)+r'\s*队',text)),('晨钟'in text and '前'in text)]
  row['stop_reason']='length_limit' if row['generated_tokens']>=100 else 'eos'
  row['fact_hit_rate']=sum(hits)/len(hits) if row['stop_reason']=='eos' else 0.0;row['all_facts_correct']=all(hits) and row['stop_reason']=='eos'
(artifact_path(R/'results_exp3b.json')).write_text(json.dumps(records,ensure_ascii=False,indent=2))
summary=json.loads((R/'summary_exp3b.json').read_text())
for setting,groups in summary.items():
 for group,branches in groups.items():
  subset=[r for r in records if r['setting']==setting and(group=='all'or r['group']==group)]
  for name,x in branches.items():
   x['fact_hit_rate']=float(np.mean([r['branches'][name]['fact_hit_rate']for r in subset]));x['all_facts_correct']=float(np.mean([r['branches'][name]['all_facts_correct']for r in subset]))
(R/'summary_exp3b.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
# Verify same document, different later question produces exactly the same cache selection.
blind_checks=[]
for setting in ['Blind-SelKV','Forced-4to1']:
 for i in range(2):
  a=next(r for r in records if r['id']==f'{setting}__dense_memory{i}_exact');b=next(r for r in records if r['id']==f'{setting}__dense_memory{i}_semantic')
  assert a['prefill_sha256']==b['prefill_sha256']
  identical=all(a['branches'][n]['selection_fingerprints']==b['branches'][n]['selection_fingerprints']for n in a['branches']);assert identical
  blind_checks.append(dict(setting=setting,document=i,same_prefill=True,same_cache_selection=True))
for r in records:
 for name,row in r['branches'].items():
  for heads in row['cache_audit'].values():
   for h in heads:
    if r['setting']=='Forced-4to1':assert h['kept_clue']==h['clue_tokens']//4
    if name=='SelKV-Clipped':assert h['max_effective_R']<=8
assert len(records)==20 and sum(len(r['branches'])for r in records)==120
checks=dict(requests=20,branches=120,question_blind_checks=blind_checks,forced_clue_floor_quarter=True,clipped_R_max_8=True,semantic_axis_candidates=len(out),truncated_outputs=[dict(id=r['id'],branch=n)for r in records for n,x in r['branches'].items()if x['generated_tokens']>=100],all_full_baselines_identical_between_settings=all(next(r for r in records if r['id']=='Blind-SelKV__'+case)['branches']['Full-KV']['output']==next(r for r in records if r['id']=='Forced-4to1__'+case)['branches']['Full-KV']['output']for case in cases))
(R/'validation_exp3b.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print(json.dumps(checks,ensure_ascii=False))
table=['# exp3b 完整greedy输出','', '字面命中保持原始关键词子串口径；事实匹配采用脚本中列明的同义规则，触及统一100-token预算的未完成回答按0计。Edit Sim为归一化Levenshtein，主要用于exact组。','', '|设定/题目|分支|KL|字面命中|事实匹配|Edit Sim|结束原因|完整输出|','|---|---|---:|---:|---:|---:|---|---|']
for r in records:
 for name,x in r['branches'].items():table.append(f"|{r['id']}|{name}|{x['mean_kl']:.6f}|{x['keyword_hit_rate']:.3f}|{x['fact_hit_rate']:.3f}|{x['edit_similarity']:.3f}|{x['stop_reason']}|{x['output'].replace(chr(10),'<br>').replace('|','/')}|")
(R/'outputs_exp3b.md').write_text('\n'.join(table))
