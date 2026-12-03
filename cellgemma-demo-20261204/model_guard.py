"""Shared DGX model lease and 0.25-second unified-memory watchdog."""
import fcntl,os,subprocess,threading,time
from pathlib import Path
import psutil
_LEASE=None
LOCK_PATH=Path.home()/'work/ica-lens-qwen38-27b-v3/experiments/.single_full_model.lock'

def hold_model_lease(min_start_gib=40.0,min_available_gib=20.0):
    global _LEASE
    if _LEASE is not None:return
    LOCK_PATH.parent.mkdir(parents=True,exist_ok=True)
    handle=LOCK_PATH.open('a+')
    try:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        handle.seek(0);owner=handle.read().strip();handle.close()
        raise RuntimeError('Another model process holds model_guard lease: '+owner)
    try:
        available=psutil.virtual_memory().available/2**30
        if available<min_start_gib:
            raise RuntimeError(f'MemAvailable {available:.2f} GiB < startup reserve {min_start_gib:.2f} GiB')
        probe=subprocess.run(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
        others=[int(p.strip()) for p in probe.stdout.splitlines() if p.strip().isdigit() and int(p.strip())!=os.getpid()]
        if others:raise RuntimeError(f'Existing GPU compute processes: {others}')
    except BaseException:
        handle.close();raise
    handle.seek(0);handle.truncate();handle.write(str(os.getpid()));handle.flush();_LEASE=handle
    def watch():
        while True:
            available=psutil.virtual_memory().available/2**30
            if available<min_available_gib:
                os.write(2,f'model_guard: MemAvailable {available:.2f} GiB below {min_available_gib:.2f}; exiting own process\n'.encode())
                os._exit(73)
            time.sleep(0.25)
    threading.Thread(target=watch,daemon=True,name='model_guard').start()
