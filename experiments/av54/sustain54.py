import os,serial,time,sys,datetime
s=serial.Serial(port=None,baudrate=115200,timeout=.4)
s.dtr=s.rts=False
s.port=os.environ['SZP_PORT']
s.open()
for arg in sys.argv[1:]:
 num,last,name=arg.split(',')
 i=int(num)
 with open(name+'.log','xb',buffering=0) as f:
  if i: s.write(bytes([48+i]))
  end=time.monotonic()+25
  elapsed=0;prev=0;active=0;ok=False;policy=None;core=None
  while time.monotonic()<end:
   b=s.readline()
   if not b:continue
   f.write((datetime.datetime.now().isoformat()+' ').encode()+b)
   if b.startswith((b'Guru',b'abort',b'assert',b'panic')):raise RuntimeError(b)
   if b.startswith(b'CORE '):core=int(b.split()[1])
   if b.startswith(b'POLICY '):policy=int(b.split()[1])
   if b.startswith(b'ALGO '):assert int(b.split()[1])==3
   if b.startswith(b'PROFILE '):
    print(name,b,flush=True)
    assert int(b.split()[1])==4 and policy==3 and core==i//32
    ok=True
   if ok and b.startswith(b'AVD '):
    a=b.split()
    assert int(a[1])==3 and a[12]==a[13]==b'0'
    end=time.monotonic()+15
    frame=int(a[2])
    assert frame==prev+120
    prev=frame
    if frame>1920:
     elapsed+=int(a[3])
     if int(a[7])>0:active+=1
    if frame%2400==0:print(frame,elapsed,active,flush=True)
    if elapsed>=1800000000:
     print(name,b,flush=True)
     break
  else:raise TimeoutError(name)
s.close()
