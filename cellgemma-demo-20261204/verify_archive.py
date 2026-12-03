"""No GPU inference: size, integrity, link, and model_guard regression checks."""
import ast,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from artifact_io import ROOT,ARTIFACT_ROOT
files=[p for p in ROOT.rglob('*') if p.is_file()]
for p in files:
    assert not p.is_symlink(),p
    assert p.stat().st_size<=500000,(p,p.stat().st_size)
    assert '.venv' not in p.parts and '__pycache__' not in p.parts,p
    if p.suffix=='.py':ast.parse(p.read_text(),filename=str(p))
index=json.loads((ROOT/'large_artifacts.json').read_text())
for e in index['files']:
    p=ARTIFACT_ROOT/e['relative_path']
    assert p.stat().st_size==e['bytes'],p
    assert hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256'],p
original=json.loads((ARTIFACT_ROOT/'original_inventory.json').read_text())
unchanged=0
for e in original:
    p=ARTIFACT_ROOT/e['path']
    if p.is_file():
        assert hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256'],('original changed',p)
        unchanged+=1
for p in [ROOT/'REPORT.md',ROOT/'walkthrough_tahoe.md',ROOT/'walkthrough_k562.md']:
    for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' not in link:
            assert (p.parent/link).exists(),(p,link)
# Isolated fixture lease; GPU probing mocked, never loads a model.
with tempfile.TemporaryDirectory() as temp:
    setup=f"""import model_guard as g
from pathlib import Path
from types import SimpleNamespace
g.LOCK_PATH=Path({str(Path(temp)/'lease')!r})
g.subprocess.run=lambda *a,**k: SimpleNamespace(stdout='')
"""
    owner=subprocess.Popen([sys.executable,'-B','-u','-c',setup+"g.hold_model_lease(); print('LOCKED',flush=True); input()"],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        assert owner.stdout.readline().strip()=='LOCKED'
        denied=subprocess.run([sys.executable,'-B','-c',setup+'g.hold_model_lease()'],cwd=ROOT,capture_output=True,text=True)
        assert denied.returncode!=0 and 'holds model_guard lease' in denied.stderr
    finally:
        owner.communicate('\n',timeout=10)
    low=subprocess.run([sys.executable,'-B','-c',setup+'g.hold_model_lease(min_start_gib=1000000)'],cwd=ROOT,capture_output=True,text=True)
    assert low.returncode!=0 and 'startup reserve' in low.stderr
    trigger=setup+"values=iter([100*2**30,0]); g.psutil.virtual_memory=lambda: SimpleNamespace(available=next(values,0)); g.hold_model_lease(); g.time.sleep(2)"
    low=subprocess.run([sys.executable,'-B','-c',trigger],cwd=ROOT,capture_output=True,text=True)
    assert low.returncode==73 and 'exiting own process' in low.stderr
print(json.dumps(dict(archive_files=len(files),largest_bytes=max(p.stat().st_size for p in files),external_files=len(index['files']),original_external_files_unchanged=unchanged,links='PASS',guard_lock='PASS',guard_start_watermark='PASS',guard_watchdog_exit73='PASS'),indent=2))
