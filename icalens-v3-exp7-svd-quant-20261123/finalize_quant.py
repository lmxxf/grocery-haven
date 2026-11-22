from artifact_io import artifact_path
import json,gzip,math
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
from scoring import facts,semantic_terms,match
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp7_svd_quant');P=R.parent/'icalens-v3-exp6-svd-feature-20261122';H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release')
r=json.loads((artifact_path(R/'results.json')).read_text());cases={c['id']:c for c in json.loads((R/'cases.json').read_text())};old=json.loads((artifact_path(P/'results.json')).read_text());vec=json.loads((R/'ica_vectors.json').read_text());tok=AutoTokenizer.from_pretrained('/home/lmxxf/work/models/Qwen3.8-27B-FP8',local_files_only=True)
def save(n,x):artifact_path(R/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False))
byte_checks=[];baseline_checks=[]
for x in r:
 previous=next(t for t in old if t['id']==x['id']);assert x['prefill_sha256']==previous['prefill_sha256'];check=json.load(open(D/x['id']/'baseline_check.json'));assert check['first_token_logprob_max_abs_gap']<1e-5;baseline_checks.append(check)
 for name,row in x['branches'].items():
  row['fact_hit_rate'],row['all_facts_correct']=facts(cases[x['id']],row);a=row['accounting'];a.setdefault('payload_bytes',a['original_document_KV_bytes']if name=='Full-KV'else 0);a.setdefault('scale_bytes',0)
  assert a['all_document_positions_preserved']and a['logical_document_rows']==x['document_tokens'];assert a['all_document_GDN_states_bitwise_Full'];assert all(math.isfinite(z)for z in row['kl_per_token']);assert(D/x['id']/(name+'.pt')).exists()
  for layer,pair in row['energy'].items():
   for kind,m in pair.items():
    # Reused Full has no energy entries. New codec matrices include actual payload+scale bytes.
    ratio=m['stored_bytes']/(2*x['document_tokens']*1024)
    if name.startswith('SVD'):assert ratio<=.125
    qs=[m['quant']]if 'quant'in m else[m['A'],m['B']]
    assert sum(q['payload_bytes']+q['scale_bytes']for q in qs)==m['stored_bytes']
    byte_checks.append(dict(id=x['id'],branch=name,layer=int(layer),kind=kind,rank=m['rank'],byte_ratio=ratio,payload_bytes=sum(q['payload_bytes']for q in qs),scale_bytes=sum(q['scale_bytes']for q in qs),raw_relative_frobenius_error=m['raw_relative_frobenius_error'],codecs=qs))
 for l in [31,47,55,63]:assert(D/x['id']/f'L{l}_z.npz').exists()
save('results.json',r);save('storage_checks.json',byte_checks)
summary={};keys=['mean_kl','first_kl','keyword_hit_rate','all_keywords','fact_hit_rate','all_facts_correct','exact_match','edit_similarity','first_probability_ratio_to_full','geometric_mean_probability_ratio_to_full']
for group in ['all','svg','qa','exact','semantic']:
 subset=[x for x in r if group=='all'or x['group']==group];summary[group]={}
 for name in r[0]['branches']:
  rows=[x['branches'][name]for x in subset];z={k:float(np.mean([x[k]for x in rows]))for k in keys}
  for k in ['document_factor_ratio','document_factor_bytes','payload_bytes','scale_bytes','prefix_exact_bytes','prequestion_dynamic_KV_ratio','max_single_layer_reconstructed_doc_bytes']:
   z[k]=float(np.mean([x['accounting'][k]for x in rows]))
  z['payload_ratio']=float(np.mean([x['accounting']['payload_bytes']/x['accounting']['original_document_KV_bytes']for x in rows]));z['scale_ratio']=float(np.mean([x['accounting']['scale_bytes']/x['accounting']['original_document_KV_bytes']for x in rows]));z['mean_prompt_ica_relative_l2']=float(np.mean([v['prompt_relative_l2']for v in vec if v['branch']==name and any(t['id']==v['id']for t in subset)]));summary[group][name]=z
save('summary.json',summary)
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
   e=dict(id=x['id'],layer=l,component=c,label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],matching_road_signs=matches,road_signs=roads,positions=[])
   for pos in sorted(positions):
    vals={};f=float(full[pos,c])
    for name,z in zs.items():
     delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
    e['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([tt['input_ids'][pos-1]]),branches=vals))
   axes.append(e)
save('ica_semantic.json',axes)
blind=[]
for i in range(2):
 a=next(x for x in r if x['id']==f'dense_memory{i}_exact');b=next(x for x in r if x['id']==f'dense_memory{i}_semantic');same=a['prefill_sha256']==b['prefill_sha256']and all(a['branches'][n]['factor_fingerprint']==b['branches'][n]['factor_fingerprint']for n in a['branches']);assert same;blind.append(dict(document=i,same_input_and_compressed_payload_across_questions=same))
validation=dict(documents=8,questions=10,new_measurements=60,reused_Full_reference_records=10,source_cases_byte_identical=(R/'cases.json').read_bytes()==(P/'cases.json').read_bytes(),fresh_Full_first_token_logprob_max_gap=max(c['first_token_logprob_max_abs_gap']for c in baseline_checks),all_tokens_preserved=True,GDN_states_preserved=True,all_kl_finite=True,per_matrix_storage_checks=len(byte_checks),strict_per_matrix_checks=sum(x['branch'].startswith('SVD')for x in byte_checks),strict_max_byte_ratio=max(x['byte_ratio']for x in byte_checks if x['branch'].startswith('SVD')),question_blind_checks=blind,truncated_outputs=[dict(id=x['id'],branch=n)for x in r for n,y in x['branches'].items()if y['stop_reason']=='length_limit'])
save('validation.json',validation)
table=['# exp7 实际greedy输出','', '字节比包括payload、FP16 scales与padding；对应文档持久缓存，不含权重/GDN/前缀/tail/瞬时反量化工作区。统一100-token预算，触顶原串保留并按未完成回答计分。Full完整分布引用exp6，首词已逐题重测对账。','', '|题目|分支|总字节比|KL|字面|规则事实|Edit Sim|结束|输出|','|---|---|---:|---:|---:|---:|---:|---|---|']
for x in r:
 for n,y in x['branches'].items():table.append(f"|{x['id']}|{n}|{y['accounting']['document_factor_ratio']:.4%}|{y['mean_kl']:.6f}|{y['keyword_hit_rate']:.3f}|{y['fact_hit_rate']:.3f}|{y['edit_similarity']:.3f}|{y['stop_reason']}|{y['output'].replace(chr(10),'<br>').replace('|','/')}|")
(R/'outputs.md').write_text('\n'.join(table))
compare=json.loads((P/'comparison_all.json').read_text())
for name,z in summary['all'].items():
 if name=='Full-KV':continue
 e=summary['exact'][name];compare.append(dict(family='SVD+quant / quant-only',branch=name,mean_kl=z['mean_kl'],keyword_hit_rate=z['keyword_hit_rate'],fact_hit_rate=z['fact_hit_rate'],all_facts_correct=z['all_facts_correct'],exact_group_edit_similarity=e['edit_similarity'],exact_group_exact_match=e['exact_match'],mean_prompt_ica_relative_l2=z['mean_prompt_ica_relative_l2'],doc_phase_total_FA_KV_retention=z['prequestion_dynamic_KV_ratio'],document_factor_ratio=z['document_factor_ratio'],payload_ratio=z['payload_ratio'],scale_ratio=z['scale_ratio']))
save('comparison_all.json',compare);ct=['# 历轮同考卷总表（含exp7）','', '|系列|分支|动态FA缓存比（含前缀）|文档数据与scale比|KL|字面命中|规则事实|全对率|逐字Edit Sim|逐字全匹配|ICA L2|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in compare:
 ratio=x.get('document_factor_ratio');ct.append(f"|{x['family']}|{x['branch']}|{x['doc_phase_total_FA_KV_retention']:.2%}|{('-'if ratio is None else format(ratio,'.2%'))}|{x['mean_kl']:.6f}|{x['keyword_hit_rate']:.2%}|{x['fact_hit_rate']:.2%}|{x['all_facts_correct']:.2%}|{x['exact_group_edit_similarity']:.4f}|{x['exact_group_exact_match']:.2%}|{x['mean_prompt_ica_relative_l2']:.2%}|")
ct+=['','离线SVD的共享固定B、较早ICA的C/inv、临时解码工作区等不在动态FA缓存比里；额外开销沿用各实验账本。当前SVD+量化的文档比已包括全部在线B与scale。']
(R/'comparison_all.md').write_text('\n'.join(ct));print(json.dumps(summary['all'],ensure_ascii=False,indent=2));print(json.dumps(validation,ensure_ascii=False))
