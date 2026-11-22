"""User-authorized local-data relocation; only tonight's five experiment archives."""
from pathlib import Path
import json,hashlib,re,shutil,subprocess,ast,datetime
REPO=Path('/home/lmxxf/work/memory-of-my-gemini');ROOT=REPO/'doc/grocery-haven';HEAVY=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments');LIMIT=500000
MAPPING={'icalens-v3-exp3-selkv-20261122':'exp3_selkv_soft_token','icalens-v3-exp4-astc-20261122':'exp4_astc_soft_token','icalens-v3-exp5-ica-superposition-20261122':'exp5_ica_superposition','icalens-v3-exp6-svd-feature-20261122':'exp6_svd_feature','icalens-v3-exp7-svd-quant-20261123':'exp7_svd_quant'}
AUDIT=HEAVY/'exp7_svd_quant/archive_audit'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f');AUDIT.mkdir(parents=True,exist_ok=True)
IO='''from pathlib import Path
import json

def artifact_path(value):
    """Resolve large local artifacts through the nearest tracked lightweight index."""
    path=Path(value).absolute()
    for parent in path.parents:
        index=parent/'large_artifacts.json'
        if index.is_file():
            data=json.loads(index.read_text());entry=data.get('files',{}).get(path.relative_to(parent).as_posix())
            if entry:
                target=Path(entry['path']);target.parent.mkdir(parents=True,exist_ok=True);return target
            return path
    return path
'''
GUARD='''import os,fcntl
from pathlib import Path
_LEASE=None

def hold_model_lease():
    """One full model-loading process for these DGX experiments; OS releases on exit."""
    global _LEASE
    if _LEASE is not None:return
    path=Path('/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/.single_full_model.lock')
    path.parent.mkdir(parents=True,exist_ok=True);handle=path.open('a+')
    try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        handle.seek(0);owner=handle.read().strip();handle.close()
        raise RuntimeError('Another full model process holds the GPU lease: '+owner)
    handle.seek(0);handle.truncate();handle.write(str(os.getpid()));handle.flush();_LEASE=handle
'''
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def du_audit(label):
 files=sorted(p for name in MAPPING for p in(ROOT/name).rglob('*')if p.is_file());lines=[]
 for p in files:lines.append(subprocess.check_output(['du','-sh',str(p)],text=True).rstrip())
 (AUDIT/f'du_files_{label}.txt').write_text('\n'.join(lines)+'\n')
 totals=[subprocess.check_output(['du','-sh',str(ROOT/n)],text=True).rstrip()for n in MAPPING];(AUDIT/f'du_directories_{label}.txt').write_text('\n'.join(totals)+'\n');return files

def main():
 du_audit('before');moves=[]
 for name,directory in MAPPING.items():
  root=ROOT/name;dest=HEAVY/directory;index=root/'large_artifacts.json';data=json.loads(index.read_text())if index.exists()else dict(version=1,max_git_file_bytes=LIMIT,heavy_root=str(dest),files={})
  for p in sorted(root.rglob('*')):
   if not p.is_file()or'__pycache__'in p.parts or p.name in ['large_artifacts.json','sha256.json']:continue
   is_weight=p.suffix in ['.pt','.npy','.npz','.safetensors','.bin'];large=p.stat().st_size>LIMIT
   raw_json=p.suffix=='.json' and(p.name.startswith(('results','ica_readouts','ica_semantic'))or p.name=='energy_by_layer.json')
   if not(is_weight or large or raw_json):continue
   if large and p.suffix not in ['.json','.jsonl','.pt','.npy','.npz','.safetensors','.bin','.log']:raise RuntimeError('Unexpected large non-data file: '+str(p))
   rel=p.relative_to(root).as_posix();target=(dest/'spectral_basis.pt')if p.name=='spectral_basis.pt'and(dest/'spectral_basis.pt').exists()else(dest/'archive_exports'/rel);target.parent.mkdir(parents=True,exist_ok=True);size=p.stat().st_size;digest=sha(p)
   if target.exists():
    assert sha(target)==digest,(p,target);p.unlink()
   else:shutil.move(str(p),str(target))
   data['files'][rel]=dict(path=str(target),bytes=size,sha256=digest);moves.append(dict(source=str(p),target=str(target),bytes=size,sha256=digest))
  for entry in data['files'].values():
   current=Path(entry['path']);assert current.is_file(),str(current);entry['bytes']=current.stat().st_size;entry['sha256']=sha(current)
  index.write_text(json.dumps(data,ensure_ascii=False,indent=2));(root/'artifact_io.py').write_text(IO);(root/'model_guard.py').write_text(GUARD)
 names={Path(rel).name for n in MAPPING for rel in json.loads((ROOT/n/'large_artifacts.json').read_text())['files']}
 pattern=re.compile(r"\b[A-Za-z_]\w*(?:\.parent)*\s*/\s*(['\"])("+'|'.join(re.escape(n)for n in sorted(names,key=len,reverse=True))+r")\1")
 for name in MAPPING:
  root=ROOT/name
  for p in root.glob('*.py'):
   if p.name in ['artifact_io.py','model_guard.py','archive_lightweight.py']:continue
   src=p.read_text();new=pattern.sub(lambda m:m.group(0) if m.string[:m.start()].rstrip().endswith('artifact_path(') else 'artifact_path('+m.group(0)+')',src)
   new=re.sub(r'\bp\s*=\s*Path\((p|path)\)',r'p=artifact_path(\1)',new)
   new=re.sub(r'\((R\s*/\s*(?:name|n|file|filename))\)\.write_text',lambda m:m.group(0) if m.string[:m.start()].rstrip().endswith('artifact_path') else 'artifact_path('+m.group(1)+').write_text',new)
   if p.name=='model_loader.py'and'hold_model_lease()'not in new:
    new=new.replace("def load_model(name='Qwen3.8-27B-FP8', blocks=64):", "def load_model(name='Qwen3.8-27B-FP8', blocks=64):\n from model_guard import hold_model_lease\n hold_model_lease()")
   if new!=src and'from artifact_io import artifact_path'not in new:
    tree=ast.parse(new);line=0
    if tree.body and isinstance(tree.body[0],ast.Expr)and isinstance(tree.body[0].value,ast.Constant)and isinstance(tree.body[0].value.value,str):line=tree.body[0].end_lineno
    for node in tree.body:
     if isinstance(node,ast.ImportFrom)and node.module=='__future__':line=node.end_lineno
    parts=new.splitlines();parts.insert(line,'from artifact_io import artifact_path');new='\n'.join(parts)+'\n'
   compile(new,str(p),'exec');p.write_text(new)
  readme=root/'README.md'
  note='\n## 轻量归档索引\n\n提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。\n'
  if '## 轻量归档索引'not in(readme.read_text()if readme.exists()else''):
   with readme.open('a')as f:f.write(note)
  for cache in root.rglob('__pycache__'):shutil.rmtree(cache)
 all_refs=[dict(source=str(ROOT/n/rel),target=item['path'])for n in MAPPING for rel,item in json.loads((ROOT/n/'large_artifacts.json').read_text())['files'].items()]
 # Mechanical path repairs only, no editing of user-authored scientific conclusions.
 for p in list((REPO/'doc/short/20261122').glob('*.md')):
  text=p.read_text();new=text
  for m in all_refs:new=new.replace(m['source'],m['target'])
  if new!=text:p.write_text(new)
 (ROOT/'AGENTS.md').write_text('''# 实验轻量归档交付规范

- 新实验交付前先用du -sh逐文件审查；Git归档单文件不超过500000字节。
- 大JSON、权重、激活、缓存、分布一律放~/work/ica-lens-qwen38-27b-v3/experiments/对应目录；用large_artifacts.json索引，修复读写路径。不要用大文件视图或绝对软链接绕过体积检查。
- 此处只留轻量代码、摘要JSON、输出表、DevHistory和索引；不提交__pycache__。
- 统一内存机器运行大模型须启用0.25秒水位看护和model_guard单进程锁；检查已有任务，避免重复加载和截断活跃日志。
- 完成当前用户授权的实验后，检查scope与体积，定向git add/commit/push；不夹带其他修改、不强推、不加Co-Authored-By。
- 本目录是grocery-haven独立子模块：先推本仓内容，再提交并推父仓库gitlink及用户指定的short文档。
''')
 for name in MAPPING:
  root=ROOT/name
  for p in root.glob('*.py'):compile(p.read_text(),str(p),'exec')
  (root/'sha256.json').write_text(json.dumps({p.name:sha(p)for p in root.iterdir()if p.is_file()and p.name!='sha256.json'},ensure_ascii=False,indent=2))
 files=du_audit('after');bad=[str(p)for p in files if p.stat().st_size>LIMIT];assert not bad,bad
 report=dict(timestamp=datetime.datetime.now().isoformat(),limit_bytes=LIMIT,moved=moves,largest_git_archive_file=max((dict(path=str(p),bytes=p.stat().st_size)for p in files),key=lambda x:x['bytes']),archive_files=len(files),oversized_remaining=bad)
 (AUDIT/'relocation_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(dict(moved=len(moves),files=len(files),largest=report['largest_git_archive_file'],oversized_remaining=bad),ensure_ascii=False))
if __name__=='__main__':main()
