from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""Fetch primary NCBI Gene summaries for actual leading output/input symbols."""
import json,time,urllib.parse,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
def get(endpoint,params):
 url=base+endpoint+'?'+urllib.parse.urlencode(params)
 for attempt in range(4):
  try:
   with urllib.request.urlopen(url,timeout=60) as r: x=json.load(r)
   time.sleep(.4); return x,url
  except Exception:
   if attempt==3:raise
   time.sleep(2+attempt)
symbols={'MYC','NPM1','NCL','PCNA','CDK1','CDKN1A'}
for ds in ['tahoe','k562']:
 d=json.load(open(ARTIFACT_ROOT/f'input_{ds}.json'));ix=sorted(range(len(d['genes'])),key=lambda i:d['control_expression'][i],reverse=True)[:8]
 symbols.update(d['genes'][i] for i in ix)
for path in (ARTIFACT_ROOT/'outputs').glob('C*.json'):
 r=json.load(open(path))
 if r['condition']['label'] not in ['screen_Panobinostat','official_k562_MYC','sample_Pano_draw1','sample_k562_draw4']:continue
 symbols.update(t[1:] for t in r['output_text'].split()[:24] if t[:1] in ['+','-'])
existing=json.load(open(ROOT/'gene_annotations.json')) if (ROOT/'gene_annotations.json').exists() else {}
needed=sorted(symbols-set(existing))
for off in range(0,len(needed),15):
 group=needed[off:off+15]; term='('+' OR '.join(g+'[Gene Name]' for g in group)+') AND 9606[Taxonomy ID]'
 search,url=get('esearch.fcgi',dict(db='gene',term=term,retmode='json',retmax=200))
 ids=search['esearchresult']['idlist']
 if not ids:continue
 summary,surl=get('esummary.fcgi',dict(db='gene',id=','.join(ids),retmode='json'))
 for uid in summary['result']['uids']:
  d=summary['result'][uid];symbol=d['name']
  if d.get('status') not in [None,0,'0','']:continue
  if symbol not in group:continue
  existing[symbol]=dict(name=d.get('description'),summary=d.get('summary'),ncbi_gene_id=uid,source='https://www.ncbi.nlm.nih.gov/gene/'+uid,api_source=surl)
# Stable IDs disambiguate historical symbols and same-name phenotype records.
canonical={'MYC':'4609','HBD':'3045','NCL':'4691','MT-ATP6':'4508','MT-CO1':'4512','MT-CO2':'4513','MT-CO3':'4514','MT-ND4':'4538'}
selected={g:i for g,i in canonical.items() if g in symbols or g in existing}
if selected:
 summary,surl=get('esummary.fcgi',dict(db='gene',id=','.join(selected.values()),retmode='json'))
 for g,uid in selected.items():
  d=summary['result'][uid];old=existing.get(g,{})
  existing[g]=dict(name=d['description'],summary=d.get('summary',''),ncbi_gene_id=uid,ncbi_symbol=d['name'],source='https://www.ncbi.nlm.nih.gov/gene/'+uid,api_source=surl)
  if 'role' in old:existing[g]['role']=old['role']
(ROOT/'gene_annotations.json').write_text(json.dumps(existing,ensure_ascii=False,indent=2))
print('Fetched',len(existing),'missing',sorted(symbols-set(existing)))
