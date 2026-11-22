from artifact_io import artifact_path
import json,gzip,re,hashlib,math
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp5_ica_superposition/matched_site');H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');P=Path('/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp3-selkv-20261122')
r=json.loads((artifact_path(R/'results_matched_site.json')).read_text());cases={c['id']:c for c in json.loads((R/'cases.json').read_text())};old=json.loads((artifact_path(P/'results_exp3b.json')).read_text());vectors=json.loads((R/'ica_vectors_matched_site.json').read_text());tok=AutoTokenizer.from_pretrained('/home/lmxxf/work/models/Qwen3.8-27B-FP8',local_files_only=True)
def save(name,x):artifact_path(R/name).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False))
def facts(case,row):
 text=row['output']
 if case['group']=='qa':
  part,cause,color=case['keywords'];rules={'反装堵塞冷却':[['反装'],['堵','阻']],'受潮触点粘连':[['受潮'],['粘连']],'裂缝吸入空气':[['裂'],['气']],'接线交叉保护':[['接线'],['交叉']],'偏置漂移误报':[['偏置'],['漂移'],['误报']],'绝缘破损漏电':[['绝缘'],['漏电']],'轴承卡滞停转':[['轴承'],['卡']],'粉尘堆积限流':[['粉尘'],['限流','流量']]}
  hits=[part in text,all(any(w in text for w in alts)for alts in rules[cause]),color in text]
 elif case['group']=='svg':
  shape,color,duration=case['keywords'];hits=[shape in text or '椭圆'in text,color.lower()in text.lower(),bool(re.search(r'(?<![0-9])'+re.escape(duration)+r'(?![0-9])',text))]
 else:
  person,item,place,team=case['keywords'];hits=[person in text,item in text,place in text,bool(re.search(r'第?\s*'+re.escape(team)+r'\s*队',text)),('晨钟'in text and'前'in text)]
 return (sum(hits)/len(hits),all(hits))if row['stop_reason']=='eos'else(0.,False)
checks=[];baseline_gaps=[]
for x in r:
 case=cases[x['id']];prev=next(y for y in old if y['setting']=='Blind-SelKV'and y['case_id']==x['id']);f=x['branches']['Full-KV'];pf=prev['branches']['Full-KV'];baseline_gaps.append(max(abs(a-b)for a,b in zip(f['target_logprobs'],pf['target_logprobs'])))
 assert x['prefill_sha256']==prev['prefill_sha256']
 for name,row in x['branches'].items():
  row['fact_hit_rate'],row['all_facts_correct']=facts(case,row)
  assert all(math.isfinite(z)for z in row['kl_per_token']);assert(D/x['id']/(name+'.pt')).exists()
  c=row['compression'];lengths=c['actual_full_attention_lengths'];assert lengths['3']==lengths['7'];assert len(set(v for l,v in lengths.items()if int(l)>=11))==1
  assert c['actual_roundtrip_max_relative_error']<1e-5
  if c['path']=='B':assert c['all_48_document_gdn_states_preserved']
 checks.append(dict(id=x['id'],same_prefill_as_selkv=True,full_output_identical_to_selkv=f['output']==pf['output'],full_max_target_logprob_gap=baseline_gaps[-1]))
save('results_matched_site.json',r)
summary={};names=list(r[0]['branches']);keys=['mean_kl','first_kl','keyword_hit_rate','all_keywords','fact_hit_rate','all_facts_correct','exact_match','edit_similarity','first_probability_ratio_to_full','geometric_mean_probability_ratio_to_full']
for group in ['all','svg','qa','exact','semantic']:
 subset=[x for x in r if group=='all'or x['group']==group];summary[group]={}
 for name in names:
  rows=[x['branches'][name]for x in subset];row={k:float(np.mean([x[k]for x in rows]))for k in keys}
  for key in ['document_retention','total_full_attention_cache_ratio','clue_hard_retention','clue_effective_retention','raw_unit_norm_mean','post_norm_abs_peak_ratio','post_norm_signed_peak_ratio','post_norm_peak_sign_agreement','actual_roundtrip_max_relative_error']:
   row[key]=float(np.mean([x['compression'][key]for x in rows]))
  row['mean_prompt_ica_relative_l2']=float(np.mean([v['prompt_relative_l2']for v in vectors if v['branch']==name and any(x['id']==v['id']for x in subset)]));summary[group][name]=row
save('summary_matched_site.json',summary)
# Target-grounded word-road candidates, independent of compression benefit.
def semantic_terms(x):
 target=x['target']
 if x['group']=='svg':return ['ellipse','ellipses','椭圆','color','colors','颜色','opacity','透明度','fill','bgcolor','xml','svg']
 if x['group']=='qa':
  terms=['failure','故障']
  if'传感器'in target:terms+=['sensor','sensors','传感器']
  if'继电器'in target:terms+=['relay','relays','继电器']
  if'隔离栅'in target:terms+=['insulation','isolator','绝缘','隔离']
  return terms
 terms=['chef','cook','cooks','厨师','厨房']
 if'木匣子'in target:terms+=['box','boxes','wooden','木匣','匣子','eaves','屋檐']
 if'蜡封信'in target:terms+=['letter','letters','envelope','envelopes','sealed','信封','蜡封','书信','salt','warehouse','盐仓','西岸']
 return terms
def match(text,terms):return any((bool(re.search(r'(?<![A-Za-z0-9_])'+re.escape(t)+r'(?![A-Za-z0-9_])',text,re.I))if t.isascii()else t in text)for t in terms)
manifest=json.loads((H/'icalens.json').read_text());axes=[]
for l in [31,47,55,63]:
 profiles=json.load(gzip.open(H/manifest['layers'][str(l)]['component_profile']))['components']
 for x in r:
  zs=dict(np.load(D/x['id']/f'L{l}_z.npz'));full=zs['Full-KV'];candidates=[]
  for p in profiles:
   if p['score_statistics']['excess_kurtosis']<=10:continue
   roads=p['additional_readouts']['J Lens']['positive']['top_tokens'];matches=[w['text']for w in roads if match(w['text'],semantic_terms(x))];c=p['component'];strength=float(full[:,c].mean())
   if matches and strength>1:candidates.append((strength,c,p,matches,roads))
  tt=tok(x['target'],add_special_tokens=False,return_offsets_mapping=True);positions={0}
  for word in cases[x['id']]['keywords']:
   char=x['target'].find(word)
   for i,(a,b)in enumerate(tt['offset_mapping']):
    if a<=char<b and i+1<len(full):positions.add(i+1);break
  for strength,c,p,matches,roads in sorted(candidates,key=lambda z:z[0],reverse=True)[:3]:
   e=dict(id=x['id'],layer=l,component=c,label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],matching_road_signs=matches,road_signs=roads,selection='target-grounded road matching, rank by Full-only positive activation; no branch benefit selection',positions=[])
   for pos in sorted(positions):
    vals={};f=float(full[pos,c])
    for name,z in zs.items():
     delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
    e['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([tt['input_ids'][pos-1]]),branches=vals))
   axes.append(e)
save('ica_semantic_matched_site.json',axes)
table=['# ICA叠加 完整greedy输出','', '所有分支统一100-token预算，触顶保留原串并标记。规则事实匹配与exp3b采用相同口径；逐字Edit Sim仅在exact组作主指标。','', '|题目|分支|文档保留率|KL|字面命中|规则事实|Edit Sim|结束|完整输出|','|---|---|---:|---:|---:|---:|---:|---|---|']
for x in r:
 for name,row in x['branches'].items():table.append(f"|{x['id']}|{name}|{row['compression']['document_retention']:.4f}|{row['mean_kl']:.6f}|{row['keyword_hit_rate']:.3f}|{row['fact_hit_rate']:.3f}|{row['edit_similarity']:.3f}|{row['stop_reason']}|{row['output'].replace(chr(10),'<br>').replace('|','/')}|")
(R/'outputs_matched_site.md').write_text('\n'.join(table))
validate=dict(materials=8,questions=10,branches=20,new_evaluations=10,reused_full_baselines=10,checks=checks,max_full_target_logprob_gap_to_exp3b=max(baseline_gaps),all_full_outputs_match_exp3b=all(x['full_output_identical_to_selkv']for x in checks),actual_inverse_roundtrips_pass=True,all_path_B_document_gdn_states_identical=True,all_kl_finite=True,truncated_outputs=[dict(id=x['id'],branch=n)for x in r for n,row in x['branches'].items()if row['stop_reason']=='length_limit'],source_cases_byte_identical=(R/'cases.json').read_bytes()==(P/'cases_exp3b.json').read_bytes())
save('validation_matched_site.json',validate);print(json.dumps(summary['all'],ensure_ascii=False,indent=2));print(json.dumps(validate,ensure_ascii=False))
