import os,serial,sys,zlib,struct,time
from pathlib import Path as P
from PIL import Image
s=serial.Serial(port=None,baudrate=115200,timeout=1)
s.dtr=s.rts=False;s.port=os.environ['SZP_PORT'];s.open()
with open('route62.log','ab',buffering=0) as f:
 for arg in sys.argv[1:]:
  f.write((arg+'\n').encode())
  if arg=='start':
   s.write(bytes([48+107]));time.sleep(4);continue
  if arg=='end':
   s.write(b'\xff'*4);break
  cmds=arg.split(',')
  for cmd in cmds:
   k,n=cmd.split(':')
   k={'a':1,'b':2,'r':16,'l':32,'u':64,'d':128,'x':1024,'s':65534,'v':65533,'dump':65532,'st':8}.get(k,0)
   s.write(struct.pack('<HH',k,int(n)))
   end=time.time()+25+int(n)*.08
   while time.time()<end:
    line=s.readline()
    if not line:continue
    f.write(line)
    if line.startswith((b'SHOT ',b'SNAP ')):break
    if b'Guru' in line or b'abort' in line:raise RuntimeError(line)
   else:raise TimeoutError()
   print(line)
   dump=line.startswith(b'SNAP')
   size=int(line.split()[1]) if dump else 38400
   data=b''
   while len(data)<size:
    b=s.read(min(2048,size-len(data)))
    if not b:raise RuntimeError(len(data))
    data+=b
   assert zlib.crc32(data)==int(line.split()[-1],16)
   if dump:
    open('battle'+line.split()[-1].decode()+'.state','xb').write(data);continue
   im=Image.frombytes('P',(240,160),data)
   im.putpalette([c for p in range(256) for c in ((p>>5)*36,((p>>2)&7)*36,(p&3)*85)])
   im.save('nav'+line.split()[-1].decode()+'.png')
   im.save('current62.png')
s.close()
