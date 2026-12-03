from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""Post-hoc robustness audit: fixed first 50 up + 50 down per condition.
Not the official full-output decoder; isolates leading predictions from tail length.
"""
import json
import numpy as np
from run_experiments import ROOT,reconstruct
rows=[json.loads(p.read_text()) for p in sorted((ARTIFACT_ROOT/'outputs').glob('C*.json'))]
metrics={};pairs=[];vectors={}
def cosine(a,b):return float(a@b/(np.linalg.norm(a)*np.linalg.norm(b)))
for r in rows:
 label=r['condition']['label']; text=' '.join(['+'+g for g in r['up'][:50]]+['-'+g for g in r['down'][:50]])
 x=reconstruct(text,r['condition']['dataset']);vectors[label]=np.array(x['residual']);metrics[label]=dict(residual_l2=x['residual_l2'],mean_abs_lfc=x['mean_abs_lfc'],up_used=len(x['up']),down_used=len(x['down']))
for i,a in enumerate(rows):
 for b in rows[i+1:]:
  if a['condition']['dataset']!=b['condition']['dataset']:continue
  la=a['condition']['label'];lb=b['condition']['label'];va=vectors[la];vb=vectors[lb]
  pairs.append(dict(a=la,b=lb,residual_cosine=cosine(va,vb),residual_rmse=float(np.sqrt(np.mean((va-vb)**2)))))
(ROOT/'prefix_audit.json').write_text(json.dumps(dict(method='Post-hoc first 50 up + first 50 down, no deduplication, fixed decoder length features. Not full official prediction.',metrics=metrics,pairs=pairs),ensure_ascii=False,indent=2))
print('Prefix audit',len(rows))
