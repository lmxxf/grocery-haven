from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
"""Artifact consistency checks; no claim of biological accuracy."""
import json,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/'manifest.json').read_text()); notes=[]; source=None
for c in manifest:
 p=ARTIFACT_ROOT/'outputs'/f"{c['id']}.json"
 assert p.exists(),p
 r=json.loads(p.read_text()); inp=json.loads((ARTIFACT_ROOT/f"input_{c['dataset']}.json").read_text())
 assert r['condition']['label']==c['label']
 assert r['genes']==inp['genes']
 for key in ['predicted_expression','predicted_lfc','residual']:
  a=np.array(r[key]);assert len(a)==len(r['genes']);assert np.isfinite(a).all(),(c['id'],key)
 np.testing.assert_allclose(np.array(r['predicted_expression'])-inp['control_expression'],r['predicted_lfc'],atol=1e-6)
 np.testing.assert_allclose(np.array(inp['baseline_expression'])+r['residual'],r['predicted_expression'],atol=1e-6)
 assert min(r['predicted_expression'])>=-1e-5
 prompt=r['condition']['prompt'];assert hashlib.sha256(prompt.encode()).hexdigest()==r['prompt_sha256']
 assert (ARTIFACT_ROOT/'outputs'/f"{c['id']}_prompt.txt").read_text()==prompt
 if c['dataset']=='tahoe':
  s=prompt.split('Source: ')[1].split('\n\n')[0]
  if source is None:source=s
  assert source==s, 'Tahoe Source drift'
 assert r['output_tokens']==len(r['output_token_ids'])
 if r['truncated']:notes.append(f"{c['id']} {c['label']}: output cap, diagnostic only")
print(f'PASS: {len(manifest)} result files; aligned genes; finite values; exact reconstruction within float32 tolerance; fixed Tahoe Source; prompt hashes.')
print('\n'.join(notes))
(ROOT/'validation.txt').write_text(f'PASS {len(manifest)} result files; float32 reconstruction, finite/nonnegative expression, fixed Source, hashes checked.\n'+'\n'.join(notes)+'\n')
