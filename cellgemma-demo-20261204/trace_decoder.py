from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""Audit every WDR43 occurrence in the original greedy K562 result."""
import json
import torch
from run_experiments import ROOT,data
x=json.loads((ARTIFACT_ROOT/'outputs/C08.json').read_text());genes,ctrl,base,dec=data['k562'];i=genes.index('WDR43');trace=[]
for sign,items in [(1.,x['up']),(0.,x['down'])]:
 for rank,g in enumerate(items):
  if g!='WDR43':continue
  feat=[sign,float(rank),float(len(x['up'])),float(len(x['down']))]+[0.]*7+[1.]
  with torch.no_grad():delta=float(dec(torch.tensor([feat]),torch.tensor([base[i]])).item())
  trace.append(dict(sign=sign,rank=rank,delta=delta))
(ROOT/'decoder_trace_WDR43.json').write_text(json.dumps(trace,indent=2));print(trace)
