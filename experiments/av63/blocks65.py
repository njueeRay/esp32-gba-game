from pathlib import Path as P
import csv,sys,statistics as st
tag=sys.argv[1]
lines=P(tag+'.log').read_text(errors='replace').splitlines()
def get(t):
 return [l.split()[1:] for line in lines if (l:=line.split(' ',1)[-1] if line.startswith('20') else line).startswith(t+' ')]
a=get('AVD');p=get('PLC');view=get('VIEW');t=get('TIME');d=get('DSP')
expected=['b3f36e3d','bbd95dfe','02098e21','a3ae3dcb','5a580011','d96375de']
out=[]
for j,row in enumerate(a):
 frame=int(row[1])
 assert frame==(j+1)*120 and int(view[j][0])==int(t[j][0])==int(d[j][0])==int(p[j][0])==frame
 assert row[0]=='3'
 assert view[j][-1]==expected[j%6],(frame,view[j][-1])
 out.append([1+j//6,frame,*row[2:14],view[j][-1],t[j][-1],*p[j][1:],*d[j][-4:]])
with open(tag+'.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('loop frame us draws p95_us samples peak emitted missing blank_blocks audible errors gaps image view pcm_crc episodes repaired residual uncovered qlo qsum qhi longest'.split());w.writerows(out)
n=len(out);secs=sum(int(x[2]) for x in a)/1e6
speed=lambda u:100*120*len(u)/sum(int(x[2])*1e-6 for x in u)/59.7275
print(tag,n,frame,secs,speed(a),sum(int(x[3]) for x in a)/secs)
print('missing errors gaps silent',sum(int(x[8]) for x in a),a[-1][11:13],sum(int(x[6])==0 for x in a),'PLC',p[n-1])
if n>=12:
 print('warm',speed(a[6:]),'phase',[round(speed(a[6+i::6]),3) for i in range(6)])
 print('range',min(speed(a[i:i+6]) for i in range(6,n-5,6)),max(speed(a[i:i+6]) for i in range(6,n-5,6)))
 print('screens',len(set(x[-1] for x in a)),'unique PCM',len(set(x[-1] for x in t)))
 print('replays',len(get('REPLAY')),'missing times',[(i+1,x[8]) for i,x in enumerate(a) if int(x[8])][:12])
 print('phase counts',[[len(set(x[-1] for x in r[6+i::6])) for i in range(6)] for r in (a,t)])
