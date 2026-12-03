"""Separate tracked source/summaries from external experimental data."""
import os,re,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ARTIFACT_ROOT=Path(os.environ.get('CELLGEMMA_ARTIFACT_ROOT',str(Path.home()/'work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts'))).expanduser().resolve()
ARTIFACT_ROOT.mkdir(parents=True,exist_ok=True)
def model_path():
 override=os.environ.get('CELLGEMMA_MODEL_DIR')
 if override:return Path(override).expanduser()
 pointer=ARTIFACT_ROOT/'model-path.txt'
 if pointer.exists():return Path(pointer.read_text().strip())
 return Path.home()/'.cache/huggingface/hub/models--google--cellgemma-e4b/snapshots/6212145e0131d3744171739ea5232afc6aaa7c76'
def externalize_links(text):
 def fix(m):
  target=m.group(1)
  if target.startswith(('input_','outputs/')) or (target.startswith('walkthrough_') and target.endswith('.csv')):
   return ']('+str(ARTIFACT_ROOT/target)+')'
  return m.group(0)
 return re.sub(r'\]\(([^)]+)\)',fix,text)
def update_index():
 entries=[]
 for p in sorted(ARTIFACT_ROOT.rglob('*')):
  if not p.is_file() or 'runtime' in p.relative_to(ARTIFACT_ROOT).parts:continue
  entries.append(dict(relative_path=str(p.relative_to(ARTIFACT_ROOT)),path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 (ROOT/'large_artifacts.json').write_text(json.dumps(dict(artifact_root=str(ARTIFACT_ROOT),override='CELLGEMMA_ARTIFACT_ROOT',runtime_environment=str(ARTIFACT_ROOT/'runtime/.venv'),note='External local data; not uploaded to Git. Restore to artifact_root or set override, then rebuild report links.',files=entries),ensure_ascii=False,indent=2))
if __name__=='__main__':update_index()
