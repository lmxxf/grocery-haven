from pathlib import Path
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
