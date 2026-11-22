import json
from pathlib import Path
from transformers import AutoTokenizer
R=Path(__file__).resolve().parent;D=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token')
t=AutoTokenizer.from_pretrained('/home/lmxxf/work/models/Qwen3.8-27B-FP8',local_files_only=True)
pre=len(t.encode('<|im_start|>user\n请依据下面资料回答问题。\n',add_special_tokens=False));rows=[]
for c in json.loads((R/'cases.json').read_text()):
 spans=[]
 if c['group'] in ['exact','semantic']:
  i=c['document'].find(c['target']);spans=[(i,i+len(c['target']))]
 elif c['group']=='qa':
  i=c['document'].find('关键拆检结论');j=c['document'].find('红色指示灯');spans=[(i,j)]
 else:continue
 offsets=t(c['document'],add_special_tokens=False,return_offsets_mapping=True)['offset_mapping']
 evidence={pre+j for j,(a,b) in enumerate(offsets) if any(a<y and b>x for x,y in spans)}
 raw=json.loads((D/c['id']/'results.json').read_text());heads=[]
 for l,hs in raw['Pure-Eviction']['cache_audit'].items():
  for h in hs:
   kept=set(h['kept_indices']);heads.append(dict(layer=int(l),head=h['head'],kept_evidence=len(evidence&kept),total_evidence=len(evidence),fraction=len(evidence&kept)/max(1,len(evidence))))
 rows.append(dict(id=c['id'],evidence_tokens=len(evidence),mean_retained_fraction=sum(x['fraction'] for x in heads)/len(heads),heads=heads))
(R/'evidence_retention.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print([(x['id'],round(x['mean_retained_fraction'],3)) for x in rows])
