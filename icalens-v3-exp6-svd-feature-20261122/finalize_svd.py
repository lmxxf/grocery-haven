from artifact_io import artifact_path
import json,gzip,hashlib,math
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
from scoring import facts,semantic_terms,match
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp6_svd_feature');H=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/hf_release');P=R.parent/'icalens-v3-exp3-selkv-20261122'
r=json.loads((artifact_path(R/'results.json')).read_text());cases={c['id']:c for c in json.loads((R/'cases.json').read_text())};old=json.loads((artifact_path(P/'results_exp3b.json')).read_text());vec=json.loads((R/'ica_vectors.json').read_text());tok=AutoTokenizer.from_pretrained('/home/lmxxf/work/models/Qwen3.8-27B-FP8',local_files_only=True)
def save(n,x):artifact_path(R/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False))
checks=[];energy_rows=[]
for x in r:
 previous=next(t for t in old if t['setting']=='Blind-SelKV'and t['case_id']==x['id']);f=x['branches']['Full-KV'];pf=previous['branches']['Full-KV'];gap=max(abs(a-b)for a,b in zip(f['target_logprobs'],pf['target_logprobs']));assert x['prefill_sha256']==previous['prefill_sha256'];checks.append(dict(id=x['id'],full_logprob_max_abs_gap=gap,full_output_identical=f['output']==pf['output']))
 for name,row in x['branches'].items():
  row['fact_hit_rate'],row['all_facts_correct']=facts(cases[x['id']],row);a=row['accounting'];assert a['logical_document_rows']==x['document_tokens']and a['all_document_positions_preserved']and a['all_document_GDN_states_bitwise_Full']
  if name.endswith('Strict25%'):assert a['document_factor_ratio']<=.25
  if name in ['EigenAttn-Offline-25%','SVD-JointHead-Latent25%']:assert a['latent_only_ratio']==.25
  if name!='Full-KV':assert a['actual_unique_live_factor_storage_bytes']==a['latent_A_bytes']+a['document_B_bytes']+a['fixed_global_B_bytes']
  assert all(math.isfinite(t)for t in row['kl_per_token']);assert(D/x['id']/(name+'.pt')).exists()
  for layer,pair in row['energy'].items():
   for kind,m in pair.items():
    energy_rows.append(dict(id=x['id'],branch=name,layer=int(layer),kind=kind,rank=m['rank'],layout=m['layout'],fit_energy_scope='independent calibration'if name=='EigenAttn-Offline-25%'else'weighted document'if name=='AttSVD-Weighted-Strict25%'else'raw document',singular_energy_capture=m['singular_energy_capture'],raw_frobenius_relative_error_after_BF16=m['raw_frobenius_relative_error_after_BF16'],raw_explained_energy_after_BF16=m['raw_explained_energy_after_BF16'],weighted_metric_relative_error_after_BF16=m.get('weighted_metric_relative_error_after_BF16'),A_bytes=m['A_bytes'],B_bytes=m['B_bytes'],global_basis=m['global_basis']))
 for l in [31,47,55,63]:assert(D/x['id']/f'L{l}_z.npz').exists()
save('results.json',r);save('energy_by_layer.json',energy_rows)
summary={};names=list(r[0]['branches']);keys=['mean_kl','first_kl','keyword_hit_rate','all_keywords','fact_hit_rate','all_facts_correct','exact_match','edit_similarity','first_probability_ratio_to_full','geometric_mean_probability_ratio_to_full']
for group in ['all','svg','qa','exact','semantic']:
 subset=[x for x in r if group=='all'or x['group']==group];summary[group]={}
 for name in names:
  rows=[x['branches'][name]for x in subset];z={k:float(np.mean([x[k]for x in rows]))for k in keys}
  for k in ['document_factor_ratio','latent_only_ratio','document_basis_ratio','fixed_global_B_bytes','global_basis_ratio_if_one_document','prequestion_dynamic_KV_ratio','prequestion_KV_with_global_basis_ratio','document_factor_bytes','latent_A_bytes','document_B_bytes','prefix_exact_bytes','max_single_layer_reconstructed_doc_bytes']:
   z[k]=float(np.mean([x['accounting'][k]for x in rows]))
  z['mean_prompt_ica_relative_l2']=float(np.mean([x['prompt_relative_l2']for x in vec if x['branch']==name and any(t['id']==x['id']for t in subset)]))
  for kind in ['K','V']:
   er=[x for x in energy_rows if x['branch']==name and x['kind']==kind and any(t['id']==x['id']for t in subset)]
   z['mean_fitting_space_sigma_energy_'+kind]=float(np.mean([v for e in er for v in np.asarray(e['singular_energy_capture']).ravel()]))if er else 1.
   z['mean_raw_frobenius_error_'+kind]=float(np.mean([e['raw_frobenius_relative_error_after_BF16']for e in er]))if er else 0.
  summary[group][name]=z
save('summary.json',summary)
# Exactly the same semantic-road candidate protocol as exp4/exp5.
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
   entry=dict(id=x['id'],layer=l,component=c,label=f'L{l} C{c}',kappa=p['score_statistics']['excess_kurtosis'],matching_road_signs=matches,road_signs=roads,selection='target-grounded roads plus positive Full-only activation; no branch benefit selection',positions=[])
   for pos in sorted(positions):
    vals={};f=float(full[pos,c])
    for name,z in zs.items():
     delta=z[pos].astype('float64')-full[pos].astype('float64');vals[name]=dict(z=float(z[pos,c]),delta=float(delta[c]),rank=1+int((np.abs(delta)>abs(delta[c])).sum()),rank_denominator=5120,ratio_to_full_percent=100*float(z[pos,c])/f if abs(f)>=1 else None)
    entry['positions'].append(dict(position=pos,token_text=None if pos==0 else tok.decode([tt['input_ids'][pos-1]]),branches=vals))
   axes.append(entry)
save('ica_semantic.json',axes)
blind=[]
for i in range(2):
 a=next(x for x in r if x['id']==f'dense_memory{i}_exact');b=next(x for x in r if x['id']==f'dense_memory{i}_semantic');same=a['prefill_sha256']==b['prefill_sha256']and all(a['branches'][n]['factor_fingerprint']==b['branches'][n]['factor_fingerprint']for n in names);assert same;blind.append(dict(document=i,same_document_and_factors_across_questions=same))
identity=json.loads((D/'dense_svg0/identity_backend_check.json').read_text());assert identity['first_token_logprob_max_abs_gap']<1e-5
validation=dict(documents=8,questions=10,branches=60,source_cases_byte_identical=(R/'cases.json').read_bytes()==(P/'cases_exp3b.json').read_bytes(),Full_checks=checks,max_Full_logprob_gap=max(x['full_logprob_max_abs_gap']for x in checks),identity_factor_backend_check=identity,all_tokens_retained=True,all_GDN_document_states_bitwise_Full=True,strict_branch_actual_BF16_factor_storage_leq_quarter=True,no_dense_document_KV_persistent_after_compression=True,question_blind_pair_checks=blind,all_kl_finite=True,distribution_files=60,all_axis_files=40,truncated_outputs=[dict(id=x['id'],branch=n)for x in r for n,row in x['branches'].items()if row['stop_reason']=='length_limit'])
save('validation.json',validation)
table=['# SVD特征宽度压缩完整输出','', '保留全部文档位置。因子比含在线B；离线固定B另列，全进程峰值不是该因子比。规则事实评分与前轮相同，Edit Sim主要用于exact。统一100-token预算，触顶按未完成回答计分。','', '|题目|分支|动态文档因子比|共享B字节|KL|字面命中|规则事实|Edit Sim|结束|完整输出|','|---|---|---:|---:|---:|---:|---:|---:|---|---|']
for x in r:
 for n,row in x['branches'].items():table.append(f"|{x['id']}|{n}|{row['accounting']['document_factor_ratio']:.4%}|{row['accounting']['fixed_global_B_bytes']}|{row['mean_kl']:.6f}|{row['keyword_hit_rate']:.3f}|{row['fact_hit_rate']:.3f}|{row['edit_similarity']:.3f}|{row['stop_reason']}|{row['output'].replace(chr(10),'<br>').replace('|','/')}|")
(R/'outputs.md').write_text('\n'.join(table));print(json.dumps(summary['all'],ensure_ascii=False,indent=2));print(json.dumps(validation,ensure_ascii=False))
