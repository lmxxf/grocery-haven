from artifact_io import artifact_path
import json,gzip,hashlib,math,re
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
tokenizer=AutoTokenizer.from_pretrained("/home/lmxxf/work/models/Qwen3.8-27B-FP8",local_files_only=True)
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token');H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release')
def save(name,x):artifact_path(R/name).write_text(json.dumps(x,ensure_ascii=False,indent=2))
records=json.loads((artifact_path(R/'results.json')).read_text());cases={x['id']:x for x in json.loads((R/'cases.json').read_text())};manifest=json.loads((H/'icalens.json').read_text())
def edit_similarity(a,b):
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return 1-prev[-1]/max(len(a),len(b),1)
for r in records:
 for row in r['branches'].values():
  row['edit_similarity']=edit_similarity(r['target'],row['output'])
  row['exact_match']=row['output']==r['target']
  for heads in row['cache_audit'].values():
   for head in heads:head.pop('kept_indices',None)
 if r['group']=='semantic':
  for row in r['branches'].values():
   hits=[key in row['output'] for key in cases[r['id']]['keywords']]
   row['keyword_hit_rate']=sum(hits)/len(hits);row['all_keywords']=all(hits)
 base=r['branches']['Full-KV'];base_sum=sum(base['target_logprobs'])
 for row in r['branches'].values():
  row['target_sequence_logprob']=sum(row['target_logprobs'])
  row['target_sequence_logprob_gap_to_full']=row['target_sequence_logprob']-base_sum
  gap=row['target_sequence_logprob_gap_to_full']
  row['target_sequence_probability_ratio_to_full']=math.exp(gap) if -700<gap<700 else None
save('results.json',records)
groups={}
for group in sorted(set(r['group'] for r in records)):
 groups[group]={}
 for name in records[0]['branches']:
  rows=[r['branches'][name] for r in records if r['group']==group]
  groups[group][name]={k:float(np.mean([x[k] for x in rows])) for k in ['mean_kl','keyword_hit_rate','all_keywords','edit_similarity','exact_match','first_probability_ratio_to_full','geometric_mean_probability_ratio_to_full']}
save('summary_by_group.json',groups)
axes=[]
# Predeclare semantic anchors from question content rather than branch deltas.
anchors={'svg':['rotate','rotation','旋转','circle','圆','color','颜色','blue','青','yellow','黄'],'qa':['故障','failure','repair','维修','蓝','blue','阀','valve','sensor','传感','泵','pump','filter','滤'],'exact':['钥匙','key','铜','copper','罐','茶','tea','north','北','信使','messenger'],'semantic':['钥匙','key','铜','copper','罐','茶','tea','north','北','信使','messenger']}
for l in [31,47,55,63]:
 profiles=json.load(gzip.open(H/manifest['layers'][str(l)]['component_profile']))['components']
 for r in records:
  zs=dict(np.load(D/r['id']/f'L{l}_z.npz'));full=zs['Full-KV'];candidates=[]
  for p in profiles:
   if p['score_statistics']['excess_kurtosis']<=10:continue
   roads=p['additional_readouts']['J Lens']['positive']['top_tokens'];words=[w['text'].strip().lower() for w in roads]
   specific={'memory1':['信','letter','船','boat','岸','salt','盐'],'memory2':['账','book','ledger','map','地图','survey','页','page'],'memory3':['owl','雪','鸟','bird','塔','tower','window','窗','bell','铃']}
   terms=next((v for k,v in specific.items() if r['id'].startswith(k)),anchors[r['group']])
   match=[w for w in words if any(a.lower() in w for a in terms)]
   if not match:continue
   c=p['component'];strength=float(full[:,c].mean())
   if strength<=1:continue
   candidates.append((strength,c,p,match,roads))
  for strength,c,p,match,roads in sorted(candidates,key=lambda x:x[0],reverse=True)[:3]:
   positions=[]
   target_tokens=tokenizer(r['target'],add_special_tokens=False,return_offsets_mapping=True)
   keypositions=[]
   for word in cases[r['id']]['keywords']:
    char=r['target'].find(word)
    if char>=0:
     for idx,(start,end) in enumerate(target_tokens['offset_mapping']):
      if start<=char<end and idx+1<len(full):keypositions.append(idx+1);break
   for pos in sorted(set([0]+list(range(1,min(len(full),5)))+keypositions)):
    f=float(full[pos,c]);vals={}
    for name,z in zs.items():
     diff=z[pos].astype('float64')-full[pos].astype('float64')
     vals[name]=dict(z=float(z[pos,c]),delta=float(diff[c]),rank=1+int((np.abs(diff)>abs(diff[c])).sum()),rank_denominator=5120,ratio_percent=100*float(z[pos,c])/f if abs(f)>=1 else None,absolute_error=abs(float(diff[c])))
    positions.append(dict(position=pos,meaning='last prompt token' if pos==0 else f'target token input {pos-1}',token_text=None if pos==0 else tokenizer.decode([target_tokens['input_ids'][pos-1]]),values=vals))
   axes.append(dict(id=r['id'],layer=l,component=c,label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],matching_road_signs=match,road_signs=roads,selection='predeclared question-type semantic anchor matching; rank by Full-KV activation only, independent of compressed outcomes',positions=positions))
save('ica_semantic_axes.json',axes)
audit=dict(materials=16,requests=len(records),branches_per_request=5,total_branches=sum(len(r['branches']) for r in records),full_kl_max=max(r['branches']['Full-KV']['mean_kl'] for r in records),document_token_ranges={g:[min(r['document_tokens'] for r in records if r['group']==g),max(r['document_tokens'] for r in records if r['group']==g)] for g in groups},all_finite=all(math.isfinite(x['mean_kl']) for r in records for x in r['branches'].values()),semantic_axis_candidates=len(axes),key_policy='original retained RoPE key unchanged; V-only merge',selection='independent per KV head, mean six query-head score',compensation='per KV head; no cross-head R averaging',empty_bucket='drop',rho='floor(0.25 * document_tokens); all non-document positions protected',observation='last32 tokens of N-1 prefix; replay final prompt token with original absolute position',gdn='uncompressed N-1 state copied identically to every branch; GDN may preserve document information independent of Full Attention cache')
save('validation.json',audit)
files=[p for p in R.iterdir() if p.is_file() and p.suffix in ['.py','.json','.md']]
save('sha256.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
print(json.dumps(groups,ensure_ascii=False,indent=2));print(json.dumps(audit,ensure_ascii=False))
# Rewrite output table after scoring corrections; raw decoded strings remain unchanged.
table=['# 完整greedy输出对比','', '|题目|分支|KL|关键词命中|Edit Sim|完整输出|','|---|---|---:|---:|---:|---|']
for r in records:
 for name,x in r['branches'].items():table.append(f"|{r['id']}|{name}|{x['mean_kl']:.7f}|{x['keyword_hit_rate']:.3f}|{x['edit_similarity']:.3f}|{x['output'].replace(chr(10),'<br>').replace('|','/')}|")
(R/'outputs.md').write_text('\n'.join(table))
summary={name:{k:float(np.mean([r['branches'][name][k] for r in records])) for k in ['mean_kl','keyword_hit_rate','all_keywords','edit_similarity','geometric_mean_probability_ratio_to_full']} for name in records[0]['branches']}
save('summary.json',summary)
save('sha256.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in R.iterdir() if p.is_file() and p.name!='sha256.json' and p.suffix in ['.py','.json','.md']})
