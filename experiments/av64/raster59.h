/* SPSC queue for the software renderer only. Producer owns all register
 * and video memory writes. Drain before these writes and before presentation.
 * Individual line indices are immutable until the consumer reports completion. */
static struct GBAVideoRenderer *raster_target;
static TaskHandle_t raster_task;
static bool relax_wait;
static unsigned issued,finished,flushed,drains,rows_done,wait_cycles,max_pending;
static uint32_t raster_queue[256];
static inline unsigned clock_rd(void){unsigned x;__asm__ volatile("rsr.ccount %0":"=a"(x)::"memory");return x;}
// The software backend returns the masked IO value synchronously.
static uint16_t rasterMask(unsigned a,uint16_t v){
 if(a==0)return v&0xfff7;
 if(a==8||a==10)return v&0xdfff;
 if(a>=0x10 && a<0x20)return v&0x1ff;
 if(a==0x48||a==0x4a)return v&0x3f3f;
 if(a==0x50)return v&0x3fff;
 if(a==0x52)return v&0x1f1f;
 if(a==0x54)return (v&31)>16?16:v&31;
 return v;
}
static void raster_worker(void *ctx){
 unsigned head=0;
 for(;;){
  ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
  while(head!=__atomic_load_n(&issued,__ATOMIC_ACQUIRE)){
   uint32_t token=raster_queue[head&255];
   if(token&0x80000000u){
    unsigned reg=(token>>16)&255;
    uint16_t value=token;
    if(raster_target->writeVideoRegister(raster_target,reg,value)!=rasterMask(reg,value))abort();
   }else raster_target->drawScanline(raster_target,token);
   head++;
   __atomic_store_n(&finished,head,__ATOMIC_RELEASE);
  }
 }
}
void __attribute__((section(".iram1.rasterSync"))) rasterSync(void){
 unsigned goal=__atomic_load_n(&issued,__ATOMIC_RELAXED);
 if(goal==flushed)return;
 unsigned tail=__atomic_load_n(&finished,__ATOMIC_ACQUIRE);
 if(goal!=tail){
  unsigned start=clock_rd();
  if(goal-tail>max_pending)max_pending=goal-tail;
  xTaskNotifyGive(raster_task);
  while(goal!=__atomic_load_n(&finished,__ATOMIC_ACQUIRE)){
   // Poll in short intervals without continuously issuing barriers to shared RAM.
   if(relax_wait) __asm__ volatile(".rept 36\n nop\n .endr" ::: "memory");
   if(clock_rd()-start>24000000U)abort();
  }
  drains++;wait_cycles+=clock_rd()-start;
 }
 flushed=goal;
}
// Producer only. 'flushed' is a lower bound, not a live consumer index.
// A release by the worker follows all reads of this token and its renderer calls.
static bool track_progress;
static unsigned checks58, reused58, full58;
static inline void rasterMakeRoom(unsigned tail){
 if(tail-flushed<255)return;
 checks58++;
 if(!track_progress){rasterSync();return;}
 flushed=__atomic_load_n(&finished,__ATOMIC_ACQUIRE);
 if(tail-flushed<255){reused58++;return;}
 // Wait for a free slot only. The normal full barriers remain at video
 // memory mutations, at frame completion, and on unknown register writes.
 full58++;
 unsigned start=clock_rd();
 xTaskNotifyGive(raster_task);
 do{
  flushed=__atomic_load_n(&finished,__ATOMIC_ACQUIRE);
  if(clock_rd()-start>24000000U)abort();
 }while(tail-flushed>=255);
 drains++;wait_cycles+=clock_rd()-start;
}
void __attribute__((section(".iram1.rasterLine"))) rasterLine(struct GBAVideoRenderer *r,int y){
 if(r!=raster_target || !raster_task){r->drawScanline(r,y);return;}
 unsigned tail=__atomic_load_n(&issued,__ATOMIC_RELAXED);
 rasterMakeRoom(tail);
 raster_queue[tail&255]=y;
 __atomic_store_n(&issued,tail+1,__ATOMIC_RELEASE);
 if((tail&7)==0)xTaskNotifyGive(raster_task);
 rows_done++;
}
uint16_t rasterWrite(struct GBAVideoRenderer*r,uint32_t a,uint16_t v){
 unsigned tail=__atomic_load_n(&issued,__ATOMIC_RELAXED);
 if(!raster_task || r!=raster_target || tail==flushed || a>0x54 || (a&1)){
  rasterSync();
  return r->writeVideoRegister(r,a,v);
 }
 rasterMakeRoom(tail);
 raster_queue[tail&255]=0x80000000u|(a<<16)|v;
 __atomic_store_n(&issued,tail+1,__ATOMIC_RELEASE);
 if((tail&7)==0)xTaskNotifyGive(raster_task);
 return rasterMask(a,v);
}
static void rasterStart(struct GBAVideoRenderer *r){
 if(!(core_path&1) || !szpCanFill(r))return;
 raster_target=r;
 if(xTaskCreatePinnedToCore(raster_worker,"raster",8192,NULL,6,&raster_task,1)!=pdPASS)abort();
}
