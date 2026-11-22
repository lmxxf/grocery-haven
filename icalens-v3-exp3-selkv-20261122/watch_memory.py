import os,sys,time,signal,json
from pathlib import Path
pid=int(sys.argv[1]); start=Path(f'/proc/{pid}/stat').read_text().split()[21]
log=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).with_name('memory_watch.json')
minimum=10**20
while Path(f'/proc/{pid}/stat').exists():
 try:
  if Path(f'/proc/{pid}/stat').read_text().split()[21]!=start:break
  mem={a:int(b.split()[0]) for a,b in (x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())}
  available=mem['MemAvailable'];used=mem['MemTotal']-available;minimum=min(minimum,available)
  trip=available<20*1024**2 or used>100*1024**2
  log.write_text(json.dumps(dict(pid=pid,available_kib=available,used_kib=used,minimum_available_kib=minimum,tripped=trip,time=time.time())))
  if trip:
   os.kill(pid,signal.SIGTERM);time.sleep(2)
   if Path(f'/proc/{pid}').exists():os.kill(pid,signal.SIGKILL)
   break
 except ProcessLookupError:break
 time.sleep(.25)
