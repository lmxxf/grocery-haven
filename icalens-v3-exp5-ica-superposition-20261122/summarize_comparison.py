from artifact_io import artifact_path
import json,math
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp5_ica_superposition');P=R.parent/'icalens-v3-exp3-selkv-20261122';A=R.parent/'icalens-v3-exp4-astc-20261122'
s=json.loads((R/'summary.json').read_text());r=json.loads((artifact_path(R/'results.json')).read_text());p=json.loads((P/'summary_exp3b.json').read_text());a=json.loads((A/'summary.json').read_text());old=json.loads((artifact_path(P/'results_exp3b.json')).read_text());rows=[]
def record(family,name,allrow,exact,kv):
 rows.append(dict(family=family,branch=name,mean_kl=allrow['mean_kl'],keyword_hit_rate=allrow['keyword_hit_rate'],fact_hit_rate=allrow['fact_hit_rate'],all_facts_correct=allrow['all_facts_correct'],exact_group_edit_similarity=exact['edit_similarity'],exact_group_exact_match=exact['exact_match'],mean_prompt_ica_relative_l2=allrow['mean_prompt_ica_relative_l2'],doc_phase_total_FA_KV_retention=kv))
record('Full reference','Full-KV',s['all']['Full-KV'],s['exact']['Full-KV'],1.)
for name,row in p['Forced-4to1']['all'].items():
 if name=='Full-KV':continue
 ratios=[]
 for case in r:
  prev=next(t for t in old if t['setting']=='Forced-4to1'and t['case_id']==case['id']);aud=[h for hs in prev['branches'][name]['cache_audit'].values()for h in hs];N=case['branches']['Full-KV']['compression']['actual_full_attention_lengths']['3'];pre=N-case['document_tokens'];ratios.append(np.mean([(pre+h['kept_background'])/N for h in aud]))
 record('SelKV Forced4',name,row,p['Forced-4to1']['exact'][name],float(np.mean(ratios)))
for name in ['L10-Forced-4to1-Merge','L10-Eviction-25%']:record('ASTC L10 controls',name,a['all'][name],a['exact'][name],a['all'][name]['total_full_attention_cache_ratio'])
for name,row in s['all'].items():
 if name!='Full-KV':record('ICA primary / radius control',name,row,s['exact'][name],row['total_full_attention_cache_ratio'])
if(R/'summary_matched_site.json').exists():
 ms=json.loads((R/'summary_matched_site.json').read_text())
 for name,row in ms['all'].items():
  if name!='Full-KV':record('ICA matched-site control',name,row,ms['exact'][name],row['total_full_attention_cache_ratio'])
(R/'comparison.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));table=['# 同考卷比较','', '相同8份文档、10问题、目标序列、Full基线。全FA KV比为追加问题前的真实槽位数；不包括ICA矩阵/逆矩阵等额外内存。A路径还改变后段GDN所读序列，不能将路径差异仅归为K/V配对。','', '|系列|分支|FA KV比|KL|字面命中|规则事实|全对率|逐字Edit Sim|逐字全匹配|ICA末词L2偏差|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in rows:table.append(f"|{x['family']}|{x['branch']}|{x['doc_phase_total_FA_KV_retention']:.2%}|{x['mean_kl']:.6f}|{x['keyword_hit_rate']:.2%}|{x['fact_hit_rate']:.2%}|{x['all_facts_correct']:.2%}|{x['exact_group_edit_similarity']:.4f}|{x['exact_group_exact_match']:.2%}|{x['mean_prompt_ica_relative_l2']:.2%}|")
(R/'comparison.md').write_text('\n'.join(table))
geometry=[]
for directory in [D,D/'matched_site']:
 for case in r:
  f=directory/case['id']/'peak_diagnostics.json'
  if not f.exists():continue
  for name,layers in json.loads(f.read_text()).items():
   stats=list(layers.values());item=dict(id=case['id'],branch=name,layer_count=len(stats),post_peak_scope='first up to8 causal groups per layer; not a whole-document or target-only estimate')
   for key in ['raw_unit_norm_mean','raw_unit_norm_max','mean_output_radius_ratio','topk_union_mean','post_norm_signed_peak_ratio','post_norm_abs_peak_ratio','post_norm_peak_sign_agreement']:item[key]=float(np.mean([t[key]for t in stats]))
   item['max_actual_roundtrip_relative_error']=max(t['actual_roundtrip_max_relative_error']for t in stats);geometry.append(item)
(R/'peak_geometry_per_case.json').write_text(json.dumps(geometry,ensure_ascii=False,indent=2));aggregate={}
for name in sorted(set(x['branch']for x in geometry)):
 subset=[x for x in geometry if x['branch']==name];aggregate[name]={k:float(np.mean([x[k]for x in subset]))for k in ['raw_unit_norm_mean','mean_output_radius_ratio','topk_union_mean','post_norm_signed_peak_ratio','post_norm_abs_peak_ratio','post_norm_peak_sign_agreement']};aggregate[name]['max_actual_roundtrip_relative_error']=max(x['max_actual_roundtrip_relative_error']for x in subset)
(R/'peak_geometry_summary.json').write_text(json.dumps(aggregate,ensure_ascii=False,indent=2));print(json.dumps(rows,ensure_ascii=False,indent=2));print('GEOMETRY',json.dumps(aggregate,ensure_ascii=False))
