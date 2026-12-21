import serial,sys,time,zlib,os
from pathlib import Path
s=serial.Serial(port=None,baudrate=115200,timeout=6)
s.dtr=s.rts=False;s.port=os.environ['SZP_PORT'];s.open()
try:
 s.write(bytes([250]))
 end=time.monotonic()+15
 while time.monotonic()<end:
  line=s.readline()
  if line.startswith(b'LEDGER '):
   _,total,digest=line.split()
   break
 else:raise TimeoutError('ledger')
 data=bytearray()
 while len(data)<int(total):
  line=s.readline()
  if not line:raise TimeoutError(len(data))
  data.extend(line.replace(b'\r\n',b'\n'))
 assert len(data)==int(total) and zlib.crc32(data)==int(digest,16)
 with open(sys.argv[1]+'.log','xb') as out:out.write(data)
 print(total,digest,len([l for l in data.splitlines() if l.startswith(b'AVD ')]))
finally:s.close()
