from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
import json, urllib.request, urllib.parse, concurrent.futures
from pathlib import Path
ROOT=Path(__file__).resolve().parent
items=[('Panobinostat','HDAC：改变染色质开放状态'),('Palbociclib','CDK4/6：阻滞细胞周期推进'),('Trametinib','MEK1/2：压制生长信号传递'),('Bortezomib','蛋白酶体：阻断蛋白垃圾回收'),('Olaparib','PARP：干预DNA损伤修复'),('Ruxolitinib','JAK1/2：抑制细胞因子信号')]
def fetch(item):
 name,role=item
 url='https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/'+urllib.parse.quote(name)+'/property/CanonicalSMILES/JSON'
 with urllib.request.urlopen(url,timeout=60) as r: raw=json.load(r)
 p=raw['PropertyTable']['Properties'][0]
 return dict(name=name,role=role,smiles=p.get('ConnectivitySMILES',p.get('CanonicalSMILES')),source=url,raw=raw)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
 rows=list(ex.map(fetch,items))
# Official demonstration uses this exact spelling of the equivalent molecular structure.
rows[0]['pubchem_smiles']=rows[0]['smiles']
rows[0]['smiles']='Cc1[nH]c2ccccc2c1CCNCc1ccc(/C=C/C(=O)NO)cc1'
(ROOT/'drugs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
print([(x['name'],x['raw']['PropertyTable']['Properties'][0]['CID']) for x in rows])
