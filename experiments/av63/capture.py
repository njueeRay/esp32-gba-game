import os,serial,struct,time,zlib,sys
from pathlib import Path
for arg in sys.argv[1:]:
 num,name=arg.split(',')
 policy=3;core=int(name[3])
 s=serial.Serial(port=None,baudrate=115200,timeout=.5)
 s.dtr=s.rts=False;s.port=os.environ['SZP_PORT'];s.open()
 if num=='-':
  raw=Path(name+'.log').read_bytes().split(b'CARD ')[-1].split()
  crc=int(raw[3],16)
 else:
  with open(name+'.log','xb',buffering=0) as f:
   s.write(bytes([48+int(num)+core*32]));end=time.time()+20;confirmed=False
   while time.time()<end:
    l=s.readline()
    if l:f.write(l)
    if l.startswith(b'CORE '):assert int(l.split()[1])==core
    if l.startswith(b'POLICY '):
     assert int(l.split()[1])==policy;confirmed=True;end=time.time()+120
    if l.startswith(b'UPLOAD '):
     # Provide only the game files needed by this run.
     path=Path(os.environ[{14:'SZP_BATTLE',17:'SZP_2048',21:'SZP_APOTRIS',27:'SZP_UCITY',29:'SZP_GBATRIS'}[int(num)]])
     data=path.read_bytes()
     assert len(data)==int(l.split()[1])
     time.sleep(.35);s.baudrate=921600;s.timeout=3
     k=0
     while k<len(data):
      part=data[k:k+16384]
      s.write(struct.pack('<II',k,zlib.crc32(part))+part)
      pos,=struct.unpack('<I',s.read(4))
      assert pos in (k,k+len(part))
      k=pos
     s.baudrate=115200;s.timeout=.5
     print(name,k,flush=True)
    if l.startswith((b'Guru',b'abort',b'assert')):raise RuntimeError(l)
    if l.startswith((b'SAVED',b'CARD',b'AVD')):print(name,l,flush=True)
    if l.startswith(b'CARD '):
     assert confirmed
     a=l.split();assert int(a[1])==int(a[2])==192000 and int(a[3])==0
     crc=int(a[4],16);break
   else:raise TimeoutError(name)
 time.sleep(.6);s.baudrate=921600
 for i in range(12):
  s.reset_input_buffer();s.write(b'\xfe')
  if s.read(4)==b'OKAY':break
 else:raise RuntimeError('no card response')
 data=bytearray()
 retries=0
 for i in range(52):
  for j in range(10):
   s.reset_input_buffer();s.write(bytes([i]))
   b=s.read(16012)
   if len(b)==16012 and struct.unpack('<III',b[:12])==(0x51464154,i,zlib.crc32(b[12:])):
    data.extend(b[12:]);break
   retries+=1
   print('retry',i,j,len(b),flush=True)
  else:raise RuntimeError(i)
  if i%20==0:print('block',i,flush=True)
 print(len(data),hex(zlib.crc32(data)),retries)
 assert len(data)==832000 and zlib.crc32(data)==crc
 Path(name+".bin").write_bytes(data)
 s.write(bytes([250]));s.flush();s.close()
 time.sleep(6)
