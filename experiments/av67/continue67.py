from pathlib import Path as P
import serial,datetime,time,os
s=serial.Serial(port=None,baudrate=115200,timeout=6)
s.dtr=s.rts=False;s.port=os.environ['SZP_PORT'];s.open()
rows=[l.split(' AVD ')[1].split() for l in P('test67battle.log').read_text(errors='replace').splitlines() if ' AVD ' in l]
prev=int(rows[-1][1]);wall=sum(int(r[2]) for r in rows)
assert wall>119000000
end=time.monotonic()+1950
with open('more67.log','xb',buffering=0) as f:
 while time.monotonic()<end:
  l=s.readline()
  if not l:raise TimeoutError('board')
  f.write((datetime.datetime.now().isoformat()+' ').encode()+l)
  if l.startswith((b'Guru',b'assert',b'abort')):raise RuntimeError(l)
  if not l.startswith(b'AVD '):continue
  a=l.split()
  assert int(a[2])>prev and a[12]==a[13]==b'0'
  prev=int(a[2]);wall+=int(a[3])
  if prev%7200==0:print(prev,wall,flush=True)
  if wall>1830000000 and prev%720==0:
   print(prev,wall,flush=True);break
 else:raise TimeoutError('duration')
s.close()
