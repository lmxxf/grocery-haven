import os,fcntl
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
