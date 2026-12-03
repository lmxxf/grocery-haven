from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""Fixed metrics: compute by blind IDs first, then attach condition labels."""
import json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
PANELS={
 '细胞周期/复制':['MKI67','PCNA','MCM2','MCM3','MCM4','MCM5','MCM6','MCM7','CCNB1','CDK1','TOP2A','RRM2'],
 '应激/蛋白质处理':['HSPA1A','HSPA1B','HSPA5','HSP90AA1','HSP90AB1','DDIT3','ATF4','XBP1','HSPB1'],
 '周期刹车/损伤响应':['CDKN1A','CDKN1B','GADD45A','GADD45B','MDM2','TP53','DDB2'],
 '生长信号反馈':['DUSP4','DUSP5','DUSP6','SPRY2','SPRY4','FOS','JUN','EGR1'],
 '细胞因子/干扰素':['STAT1','STAT2','IRF1','ISG15','IFIT1','IFIT3','SOCS1','SOCS3','CXCL10'],
 '核糖体/制造蛋白':['RPL3','RPL5','RPL11','RPLP0','RPS3','RPS6','RPS14','NCL','NPM1'],
}
def cos(a,b):
 den=np.linalg.norm(a)*np.linalg.norm(b)
 return float(np.dot(a,b)/den) if den>0 else None

def corr(a,b): return float(np.corrcoef(a,b)[0,1]) if np.std(a)>0 and np.std(b)>0 else None

def signedtop(r):
 valid=set(r['genes'])
 return set([t for t in r['output_text'].split() if t[:1] in ['+','-'] and t[1:] in valid][:50])

def main():
 rows=[json.loads(p.read_text()) for p in sorted((ARTIFACT_ROOT/'outputs').glob('C*.json'))]
 metrics={}; pairs=[]
 for r in rows:
  c=r['condition']; rid=c['id']; residual=np.array(r['residual']); lfc=np.array(r['predicted_lfc']); base=lfc-residual
  idx={g:i for i,g in enumerate(r['genes'])}
  panels={}
  for name,genes in PANELS.items():
   ids=[idx[g] for g in genes if g in idx]
   panels[name]={'n':len(ids),'mean_lfc':float(lfc[ids].mean()),'mean_residual':float(residual[ids].mean()),'members':{g:float(lfc[idx[g]]) for g in genes if g in idx}}
  metrics[rid]=dict(id=rid,cosine_lfc_to_mean=cos(lfc,base),pearson_lfc_to_mean=corr(lfc,base),residual_l2=float(np.linalg.norm(residual)),mean_l2=float(np.linalg.norm(base)),lfc_l2=float(np.linalg.norm(lfc)),mean_abs_lfc=float(np.abs(lfc).mean()),mean_abs_residual=float(np.abs(residual).mean()),changed_genes=int(np.count_nonzero(residual)),panels=panels,output_tokens=r['output_tokens'],terminated_eos=r['terminated_eos'],seconds=r['batch_seconds'],batch_size=r['batch_size'],peak_gib=r['gpu_peak_allocated_gib'],duplicate_count=r['duplicate_count'],invalid_count=len(r['invalid_tokens']),sign_conflict_genes=len(set(r['up']) & set(r['down'])),truncated=r['truncated'])
 for i,a in enumerate(rows):
  for b in rows[i+1:]:
   if a['condition']['dataset']!=b['condition']['dataset']: continue
   ra=np.array(a['residual']); rb=np.array(b['residual']); ta=signedtop(a); tb=signedtop(b)
   pairs.append(dict(a=a['condition']['id'],b=b['condition']['id'],residual_cosine=cos(ra,rb),residual_pearson=corr(ra,rb),residual_rmse=float(np.sqrt(np.mean((ra-rb)**2))),lfc_cosine=cos(np.array(a['predicted_lfc']),np.array(b['predicted_lfc'])),signed_top50_jaccard=len(ta&tb)/len(ta|tb) if ta|tb else 1.,identical_text=a['output_text']==b['output_text']))
 # Numerical baseline ablation holds Stage 1 output fixed. This is distinct from prompt-only ablation.
 numeric=[]
 from run_experiments import reconstruct,data,controls
 for r in rows:
  if r['condition']['label']!='screen_Panobinostat': continue
  genes,ctrl,base,dec=data['tahoe']
  swapped=base[np.random.default_rng(41).permutation(len(base))]
  for label,baseline in [('zero_mean_control_only',ctrl),('shuffled_numeric_baseline',swapped)]:
   rr=reconstruct(r['output_text'],'tahoe',baseline_override=baseline)
   p=ARTIFACT_ROOT/'outputs'/f'numeric_{label}.json'; p.write_text(json.dumps(rr,ensure_ascii=False))
   numeric.append(dict(label=label,lfc_cosine=cos(np.array(r['predicted_lfc']),np.array(rr['predicted_lfc'])),lfc_rmse=float(np.sqrt(np.mean((np.array(r['predicted_lfc'])-rr['predicted_lfc'])**2))),mean_abs_lfc=rr['mean_abs_lfc']))
 # Reveal labels only after symmetric numerical scoring.
 mapping={r['condition']['id']:r['condition']['label'] for r in rows}
 for rid,m in metrics.items(): m['label']=mapping[rid]
 for p in pairs: p['label_a']=mapping[p['a']]; p['label_b']=mapping[p['b']]
 summary=dict(metrics=metrics,pairs=pairs,numeric_baseline_ablations=numeric,panels=PANELS)
 (ROOT/'analysis.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
 print('Scored',len(rows),'conditions',len(pairs),'pairs')
if __name__=='__main__':main()
