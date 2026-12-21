#include "match15.h"
#include <math.h>
#include <string.h>
// One finite stream. The input cursor follows game time even if matching drifts.
enum { HOP=128, OVER=64, SEARCH=64, LOOK=HOP+OVER+SEARCH, KEEP=LOOK+SEARCH };
static int16_t hist[KEEP+1024],tailpcm[OVER],grain[HOP];
static int phase=HOP;
static unsigned work_us,work_max,qsum,qlo=4096,qhi;
static volatile unsigned longest,runzero;
static bool running;
static int algo;
static void reset_grains(void){
 memset(hist,0,sizeof hist);memset(tailpcm,0,sizeof tailpcm);phase=HOP;
}
static void stretch_pcm(int n,int size){
 memcpy(hist+KEEP,audio,n*sizeof(int16_t));
 int j=0;
 while(j<size){
  if(phase==HOP){
   const int center=KEEP-LOOK+j*n/size;
   int best=match15(hist+center,tailpcm);
   if(meta && (stream_total+j)/128<6000)meta[8000+(stream_total+j)/128]=src_total+center+best-KEEP+96;
   const int16_t *x=hist+center+best;
   for(int k=0;k<OVER;k++)grain[k]=((OVER-k)*(int)tailpcm[k]+k*(int)x[k])>>6;
   memcpy(grain+OVER,x+OVER,(HOP-OVER)*2);
   memcpy(tailpcm,x+HOP,OVER*2);phase=0;
  }
  int len=HOP-phase;
  if(len>size-j)len=size-j;
  memcpy(stretched+j,grain+phase,len*2);phase+=len;j+=len;
 }
 memmove(hist,hist+n,KEEP*2);
}
static void linear_pcm(int n,int size){
 int step=(n-1)*256/size,rem=(n-1)*256%size,err=0,pos=0;
 for(int i=0;i<size;i++){
  int j=pos>>8,w=pos&255;
  pos+=step;err+=rem;if(err>=size){err-=size;pos++;}
  stretched[i]=((256-w)*audio[j]+w*audio[j+1])>>8;
 }
}
// Test exactly the same synthesis functions without driving the speaker.
static void check_pitch(void){
 const int hz[]={220,440,880};
 for(int a=0;a<2;a++)for(int k=0;k<3;k++)for(int speed=50;speed<=80;speed+=10){
  reset_grains();
  int tick=0,src=0,first=-1,last=0,edges=0,prev=0;
  for(int b=0;b<72;b++){
   int n=268;
   for(int j=0;j<n;j++)audio[j]=(int16_t)(11000*sinf(6.283185307f*((src++*hz[k])%16000)/16000.f));
   int m=((b+1)*n*100/speed)-(b*n*100/speed);
   if(a)stretch_pcm(n,m);else linear_pcm(n,m);
   for(int i=0;i<m;i++,tick++){
    int v=stretched[i];
    if(tick>1600&&prev<=0&&v>0){if(first<0)first=tick;last=tick;edges++;}
    prev=v;
   }
  }
  printf("TONE %d %d %d %d %d %d\n",a,hz[k],speed,edges,first,last);
  vTaskDelay(1);
 }
 reset_grains();
}
