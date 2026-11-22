from artifact_io import artifact_path
import json
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parent;P=R.parent/'icalens-v3-exp3-selkv-20261122';A=R.parent/'icalens-v3-exp4-astc-20261122';I=R.parent/'icalens-v3-exp5-ica-superposition-20261122'
s=json.loads((R/'summary.json').read_text());r=json.loads((artifact_path(R/'results.json')).read_text());rows=json.loads((I/'comparison.json').read_text());ps=json.loads((P/'summary_exp3b.json').read_text());pr=json.loads((artifact_path(P/'results_exp3b.json')).read_text());asum=json.loads((A/'summary.json').read_text())
for x in rows:
 x.update(document_factor_ratio=None,document_latent_ratio=None,online_basis_ratio=None,fixed_global_basis_bytes=0,cache_ratio_with_fixed_basis=x['doc_phase_total_FA_KV_retention'],mean_fit_sigma_energy_K=None,mean_fit_sigma_energy_V=None)
def make(family,name,z,e,kv,**extra):
 x=dict(family=family,branch=name,mean_kl=z['mean_kl'],keyword_hit_rate=z['keyword_hit_rate'],fact_hit_rate=z['fact_hit_rate'],all_facts_correct=z['all_facts_correct'],exact_group_edit_similarity=e['edit_similarity'],exact_group_exact_match=e['exact_match'],mean_prompt_ica_relative_l2=z['mean_prompt_ica_relative_l2'],doc_phase_total_FA_KV_retention=kv,document_factor_ratio=None,document_latent_ratio=None,online_basis_ratio=None,fixed_global_basis_bytes=0,cache_ratio_with_fixed_basis=kv,mean_fit_sigma_energy_K=None,mean_fit_sigma_energy_V=None);x.update(extra);return x
for name,z in ps['Blind-SelKV']['all'].items():
 if name=='Full-KV':continue
 ratios=[]
 for case in r:
  prev=next(x for x in pr if x['setting']=='Blind-SelKV'and x['case_id']==case['id']);a=case['branches']['Full-KV']['accounting'];prefix=a['prefix_exact_bytes']/(16*2*1024*2);N=prefix+case['document_tokens'];h=[h for hs in prev['branches'][name]['cache_audit'].values()for h in hs];ratios.append(np.mean([(prefix+x['kept_background'])/N for x in h]))
 rows.append(make('SelKV Blind',name,z,ps['Blind-SelKV']['exact'][name],float(np.mean(ratios))))
for name in ['ASTC-Native','ASTC-GDN-25%']:rows.append(make('ASTC default/forced budget',name,asum['all'][name],asum['exact'][name],asum['all'][name]['total_full_attention_cache_ratio']))
for name,z in s['all'].items():
 if name=='Full-KV':continue
 rows.append(make('Feature-axis SVD',name,z,s['exact'][name],z['prequestion_dynamic_KV_ratio'],document_factor_ratio=z['document_factor_ratio'],document_latent_ratio=z['latent_only_ratio'],online_basis_ratio=z['document_basis_ratio'],fixed_global_basis_bytes=z['fixed_global_B_bytes'],cache_ratio_with_fixed_basis=z['prequestion_KV_with_global_basis_ratio'],mean_fit_sigma_energy_K=z['mean_fitting_space_sigma_energy_K'],mean_fit_sigma_energy_V=z['mean_fitting_space_sigma_energy_V']))
(R/'comparison_all.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));table=['# 同考卷总对照：时间轴与特征轴压缩','', '同8份密集文档、10问题、同目标答案与Full基线。KV比例为追加问题前，包括未压角色前缀。在线SVD列计入A+B；离线A占25%，共享固定B另列且单请求总比不隐去。逐字指标仅为两道exact题；ICA为4个深层全部5120轴的末词相对L2。','', '这里比较缓存数据，不宣称全模型显存或峰值按该比例下降：GDN状态仍存在，SVD会逐层临时重构，早先ICA压缩器还有C/inv等开销。Eigen式能量来自独立校准，其他SVD能量来自当前原空间或加权空间，详情见energy_by_layer.json。','', '|系列|分支|动态FA KV比|共享B MiB|含共享B单请求比|KL|字面命中|规则事实|全对率|逐字Edit Sim|逐字全匹配|ICA L2偏差|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in rows:table.append(f"|{x['family']}|{x['branch']}|{x['doc_phase_total_FA_KV_retention']:.2%}|{x['fixed_global_basis_bytes']/1024**2:.2f}|{x['cache_ratio_with_fixed_basis']:.2%}|{x['mean_kl']:.6f}|{x['keyword_hit_rate']:.2%}|{x['fact_hit_rate']:.2%}|{x['all_facts_correct']:.2%}|{x['exact_group_edit_similarity']:.4f}|{x['exact_group_exact_match']:.2%}|{x['mean_prompt_ica_relative_l2']:.2%}|")
(R/'comparison_all.md').write_text('\n'.join(table));print('comparison rows',len(rows))
