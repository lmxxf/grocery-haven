from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
from huggingface_hub import snapshot_download
from pathlib import Path
p = snapshot_download('google/cellgemma-e4b', revision='6212145e0131d3744171739ea5232afc6aaa7c76', allow_patterns=['*.json','*.safetensors','*.md','*.model','decoders/tahoe/*','decoders/k562/*'], max_workers=4)
(ARTIFACT_ROOT/'model-path.txt').write_text(p)
print(p, flush=True)
