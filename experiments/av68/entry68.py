from pathlib import Path
import csv,numpy as np,zlib,wave
from scipy.signal import correlate
def fit(x,y):
 c=correlate(y-y.mean(),x-x.mean(),method='fft')/(np.linalg.norm(y-y.mean())*np.linalg.norm(x-x.mean())+1e-12)
 q=c[len(x)-1:len(x)+1999];j=np.argmax(abs(q));return int(j),round(float(q[j]),5)
def save(name,cols,data):
 with open(name+'.csv','w',newline='') as file:
  w=csv.writer(file);w.writerow(cols.split());w.writerows(data)
results=[];events=[];snap=[];refs={};match=[]
import sys
from collections import defaultdict
names=sorted(p.stem for p in Path('.').glob('q??[0123][braucgt][1-9].bin') if p.stem[1:3] in sys.argv[1:])
assert names
for name in names:
 if not Path(name+'.bin').exists():continue
 raw=Path(name+'.bin').read_bytes()
 lines=Path(name+'.log').read_text(errors='ignore').splitlines()
 lines=lines[max(i for i,l in enumerate(lines) if l.startswith('CORE ')):]
 card=[l for l in lines if l.startswith('CARD ')][-1].split()
 assert len(raw)==832000 and int(card[4],16)==zlib.crc32(raw)
 x,y=np.frombuffer(raw[:768000],'<i2').reshape(-1,2).astype(float).T
 m=np.frombuffer(raw[768000:],'<u4').astype('int64')
 v,src,st,n,rxt,g=m[:1000],m[1000:2000],m[2000:3200],m[4000:5200],m[6000:7200],m[8000:14000]
 assert np.all(st[1:]==st[:-1]+n[:-1]) and np.all(np.diff(rxt)>0)
 lag,corr=fit(x,y)
 epoch=np.median(rxt-np.arange(1,1201)*10000)
 res={};direct=False
 for f in range(250,1000):
  if not v[f]:continue
  gs=np.flatnonzero((g>0)&(src[f]-g>=-64)&(src[f]-g<64))
  out=[src[f]] if direct else gs*128+96+src[f]-g[gs]
  tt=[]
  for q in out:
   j=np.searchsorted(st+n,q,side='right')
   if j==1200 or q<st[j]:continue
   tx=j*160+q-st[j]
   if tx+lag>=len(x) or tx<0:continue
   if np.max(abs(x[max(0,tx-80):tx+80]))<64:continue
   tt.append((epoch+(tx+lag)*62.5-v[f])/1000)
  if not tt or corr<.5:continue
  val=np.median(tt);res[f]=val
  events.append([name,f,len(tt),round(min(tt),3),round(val,3),round(max(tt),3)])
 a=[l.split() for l in lines if l.startswith('AVD ') and int(l.split()[2]) in (360,480)]
 assert len(a)==2
 sec=sum(int(v[3]) for v in a)/1e6
 crc=[l.split()[-1] for l in lines if l.startswith(('TIME ','AVD ')) and int(l.split()[1 if l.startswith('TIME') else 2])<=480]
 mask=(np.arange(160)>=n[:,None]).flatten().astype(int)
 idx=np.where(np.diff(np.r_[0,mask,0])!=0)[0].reshape(-1,2)
 mx=max([b-a for a,b in idx] or [0])/16
 # energy-gated near-silence within active context, 2ms blocks
 rms=np.sqrt(np.mean(x.reshape(-1,32)**2,axis=1))
 low=rms<8
 dips=sum(1 for i,j in np.where(np.diff(np.r_[0,low.astype(int),0])!=0)[0].reshape(-1,2) if i>=1 and j<len(low) and j-i<=30 and max(rms[max(0,i-5):i])>128 and max(rms[j:j+5])>128)
 def stats(z):return [round(k,2) for k in np.percentile(list(z),[50,95])] if len(z) else ['NA','NA']
 row=[name,round(240/sec,3),round(sum(int(l[4]) for l in a)/sec,3),round(sec/240*1000,3),round(100*240/sec/59.7275,2),round(1e-3*sum(int(l.split()[3]) for l in lines if l.startswith('TIME ') and int(l.split()[1]) in (360,480))/240,3),sum(mask),round(sum(mask)/1920,3),len(idx),mx,dips,round(np.mean(~low)*100,2),corr,lag/16,len(res),*stats(res.values()),max(int(l[12]) for l in a),max(int(l[13]) for l in a)]
 results.append(row);print(*row)
 if not direct:refs[name[:-1]]=res,crc
 else:
  z,c=refs[name[:-1]];common=sorted(set(z)&set(res))
  match.append([name[:-1],len(common),*stats([res[f] for f in common]),*stats([z[f] for f in common]),sum(u==v for u,v in zip(c,crc)),len(c)])
 for desc,h in [('mic3',y),('tx',x)]:
  with wave.open(name+'-'+desc+'.wav','wb') as out:
   out.setparams((1,2,16000,len(h),'NONE','NONE'));out.writeframes(h.astype('<i2').tobytes())

prefix='entry'+sys.argv[1]
save(prefix+'metrics','log fps lcd_hz ms_per_frame speed_pct emu_ms raw_points raw_pct episodes max_ms brief_dips active_pct corr lag_ms frames median_ms p95_ms errors gaps',results)
save(prefix+'frames','log frame hits first_ms median_ms last_ms',events)
def log(k,t):
 lines=Path(k+'.log').read_text(errors='ignore').splitlines()
 first=max([i for i,l in enumerate(lines) if l.startswith('CORE ')] or [0])
 return [l.split() for l in lines[first:] if l.startswith(t+' ')]
e={k:{f:d for kk,f,_,_,d,_ in events if kk==k} for k in names}
out=[]
for game in 'bracugt':
 keys=[k for k in names if k[4]==game]
 if not keys:continue
 common=sorted(set.intersection(*(set(e[k]) for k in keys)))
 ref={'b':'q631b1','c':'c7p','a':'ap'}.get(game,'q503'+game+'1')
 for k in keys:
  row=next(r for r in results if r[0]==k)
  assert int(log(k,'CORE')[0][1])==int(k[3]) and int(log(k,'POLICY')[0][1])==3
  if int(k[1:3])>=57:assert int(log(k,'ENTRY')[0][1])==int(k[1:3]=='57' and k[3]=='3')
  assert row[-2:]==[0,0]
  matches=[]
  for t in ['AVD','TIME']:
   vals=[x[-1] for x in log(k,t)[:4]]
   assert len(vals)==4
   matches.append(sum(a==b[-1] for a,b in zip(vals,log(ref,t)[:4])))
  z=np.fromfile(k+'.bin','<u4',offset=768000).astype('int64')
  vv=z[248:481];gaps=np.diff(vv[vv>0])/1000
  assert min(gaps)>0
  pts=sum(int(l[9]) for l in log(k,'AVD')[:2])
  plc=log(k,'PLC')[-1]
  out.append([k,row[1],row[4],pts,row[6],row[9],plc[3],plc[4],row[11],row[12],len(common),*stats([e[k][f] for f in common]),round(np.percentile(gaps,95),2),ref,*matches])
save(prefix,'run fps pct boot_missing missing maxgap_ms plc_repaired plc_residual activity_pct correlation paired_frames p50 p95 lcd95 ref image4 pcm4',out)
