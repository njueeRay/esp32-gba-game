import os,serial,struct,sys,time,zlib,datetime
from pathlib import Path
s=serial.Serial(port=None,baudrate=115200,timeout=.5)
s.dtr=s.rts=False;s.port=os.environ['SZP_PORT'];s.open()
for arg in sys.argv[1:]:
 num,name,seconds=arg.split(',')
 i=int(num);t=int(seconds)
 with open(name+'.log','xb',buffering=0) as f:
  s.write(bytes([48+i]))
  end=time.monotonic()+25;elapsed=prev=0
  while time.monotonic()<end:
   b=s.readline()
   if not b:continue
   f.write((datetime.datetime.now().isoformat()+' ').encode()+b)
   if b.startswith((b'Guru',b'abort',b'assert',b'panic')):raise RuntimeError(b)
   if b.startswith(b'CORE '):assert int(b.split()[1])==i//32
   if b.startswith(b'UPLOAD '):
    data=Path('battlebd0cdeba.state').read_bytes()
    assert len(data)==int(b.split()[1]) and zlib.crc32(data)==0xbd0cdeba
    time.sleep(.35);s.baudrate=921600;s.timeout=3
    k=0
    while k<len(data):
     part=data[k:k+16384];s.write(struct.pack('<II',k,zlib.crc32(part))+part)
     pos,=struct.unpack('<I',s.read(4));assert pos==k+len(part);k=pos
    s.baudrate=115200;s.timeout=.5
    end=time.monotonic()+26
   if b.startswith(b'AVD '):
    a=b.split()
    assert a[12]==a[13]==b'0' and int(a[2])==prev+120
    end=time.monotonic()+18;prev+=120
    elapsed+=int(a[3])
    if prev<=1440 or prev%3600==0:print(name,b,elapsed,flush=True)
    if elapsed>=t*1000000 and prev%720==0:break
  else:raise TimeoutError(name)
s.close()
