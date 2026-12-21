#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include <stdio.h>
#include "driver/ledc.h"
#include "esp_rom_crc.h"
#include "mgba/core/log.h"
static void quiet(struct mLogger*l,int cat,enum mLogLevel lev,const char*fmt,va_list ap){}
static struct mLogger logger={.log=quiet};
#include "esp_timer.h"
#include "esp_partition.h"
#include "esp_heap_caps.h"
#include "driver/i2c_master.h"
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_io_spi.h"
#include "mgba/core/core.h"
#include "mgba/gba/core.h"
#include "mgba/internal/gba/gba.h"
#include "mgba-util/vfs.h"
static esp_lcd_panel_handle_t panel;
static uint16_t *line;
static SemaphoreHandle_t done;
static bool sent(esp_lcd_panel_io_handle_t io,esp_lcd_panel_io_event_data_t*ev,void*x){
 BaseType_t wake=pdFALSE;
 xSemaphoreGiveFromISR(done,&wake);
 return wake;
}
static i2c_master_bus_handle_t bus0;
static i2c_master_dev_handle_t ioex;
static void lcd(void){

 i2c_master_bus_config_t ic={.i2c_port=0,.sda_io_num=1,.scl_io_num=2,.clk_source=I2C_CLK_SRC_DEFAULT,.glitch_ignore_cnt=7,.flags.enable_internal_pullup=true};
 ESP_ERROR_CHECK(i2c_new_master_bus(&ic,&bus0));
 i2c_device_config_t dc={.device_address=0x19,.scl_speed_hz=100000};
 ESP_ERROR_CHECK(i2c_master_bus_add_device(bus0,&dc,&ioex));
 uint8_t a[]={1,5},b[]={3,0xf8};
 ESP_ERROR_CHECK(i2c_master_transmit(ioex,a,2,100));
 ESP_ERROR_CHECK(i2c_master_transmit(ioex,b,2,100));

 done=xSemaphoreCreateBinary();
 line=heap_caps_malloc(3840,MALLOC_CAP_DMA|MALLOC_CAP_INTERNAL);
 if(!line)abort();
 spi_bus_config_t bus={.mosi_io_num=40,.sclk_io_num=41,.miso_io_num=-1,.quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=3840};
 ESP_ERROR_CHECK(spi_bus_initialize(SPI3_HOST,&bus,SPI_DMA_CH_AUTO));
 esp_lcd_panel_io_handle_t io;
 esp_lcd_panel_io_spi_config_t cfg={.cs_gpio_num=-1,.dc_gpio_num=39,.spi_mode=2,.pclk_hz=80000000,.trans_queue_depth=10,.on_color_trans_done=sent,.lcd_cmd_bits=8,.lcd_param_bits=8};
 ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(SPI3_HOST,&cfg,&io));
 esp_lcd_panel_dev_config_t dev={.reset_gpio_num=-1,.rgb_ele_order=LCD_RGB_ELEMENT_ORDER_RGB,.bits_per_pixel=16};
 ESP_ERROR_CHECK(esp_lcd_new_panel_st7789(io,&dev,&panel));
 esp_lcd_panel_reset(panel);
 a[1]=4;
 ESP_ERROR_CHECK(i2c_master_transmit(ioex,a,2,100));
 esp_lcd_panel_init(panel);
 esp_lcd_panel_invert_color(panel,true);
 esp_lcd_panel_swap_xy(panel,true);
 esp_lcd_panel_mirror(panel,true,false);
 esp_lcd_panel_disp_on_off(panel,true);
 ledc_timer_config_t timer={.speed_mode=LEDC_LOW_SPEED_MODE,.timer_num=LEDC_TIMER_0,.duty_resolution=LEDC_TIMER_10_BIT,.freq_hz=5000,.clk_cfg=LEDC_AUTO_CLK};
 ledc_channel_config_t ch={.gpio_num=42,.speed_mode=LEDC_LOW_SPEED_MODE,.channel=LEDC_CHANNEL_0,.timer_sel=LEDC_TIMER_0,.duty=512,.flags.output_invert=1};
 ESP_ERROR_CHECK(ledc_timer_config(&timer));
 ESP_ERROR_CHECK(ledc_channel_config(&ch));
 uint8_t reg=0,pin=0;
 ESP_ERROR_CHECK(i2c_master_transmit_receive(ioex,&reg,1,&pin,1,100));
 printf("R5 CS=%d LEDC=%d\n",pin&1,(int)ledc_get_duty(LEDC_LOW_SPEED_MODE,LEDC_CHANNEL_0));
 for(int phase=0;phase<2;phase++){
  static const uint16_t col[]={0xf800,0x07e0,0x001f,0xffff,0xffe0,0x07ff,0xf81f,0};
  for(int i=0;i<320*6;i++)line[i]=phase?0:__builtin_bswap16(col[i%320/40]);
  for(int y=0;y<240;y+=6){
   ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(panel,0,y,320,y+6,line));
   if(!xSemaphoreTake(done,200))abort();
  }
  if(!phase)vTaskDelay(700);
 }
}
static bool pending;
static void sync_dma(void){
 if(pending&&!xSemaphoreTake(done,100))abort();
 pending=false;
}
static void show(uint16_t *p){
 for(int y=0;y<160;y+=8){
  sync_dma();
  for(int i=0;i<1920;i++)line[i]=__builtin_bswap16(p[y*240+i]);
  ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(panel,40,40+y,280,48+y,line));
  pending=true;
 }
}
#include "mgba/core/blip_buf.h"
static SemaphoreHandle_t ready,idle;

static int setting;
static volatile unsigned vframe;
static uint32_t *meta;
static unsigned src_total,stream_total,consumed;
static uint16_t *source;
static void worker(void*arg){
 while(1){
  xSemaphoreTake(ready,portMAX_DELAY);
  show(source);
  if(meta){sync_dma();if(vframe<1000)meta[vframe]=esp_timer_get_time();}
  xSemaphoreGive(idle);
 }
}
int experiment;
static int16_t audio[1024];

#include "spi_flash_mmap.h"
#include "esp_rom_crc.h"
static uint16_t regs[4];
static int pages[256];
static int frames[120];
static int cmp(const void*x,const void*y){return *(const int*)x-*(const int*)y;}

#include "driver/i2s_std.h"
#include "esp_codec_dev_defaults.h"
#include "freertos/stream_buffer.h"
#include "esp_system.h"
#include "hal/uart_ll.h"
#include "soc/uart_struct.h"
enum {sample_rate=16000,block_frames=160,dma_depth=4};
static i2s_chan_handle_t tx;
static const audio_codec_ctrl_if_t *control;
static const audio_codec_if_t *codec;
static StreamBufferHandle_t queue;
static volatile unsigned blanks, outframes, blocks, errors, nonzero, gaps;
static RTC_NOINIT_ATTR unsigned modecode;
static int16_t stretched[2048];
#include "stretch15.h"
#include "capture.h"
#include <stdarg.h>
// Save short measurement windows in RAM, keeping console I/O out of playback.
static char summary[4096];
static unsigned used;
static void record_stats(bool armed,const char *fmt,...) {
 va_list ap;
 va_start(ap,fmt);
 if(armed){
  int sz=vsnprintf(summary+used,sizeof(summary)-used,fmt,ap);
  if(sz<0 || (unsigned)sz>=sizeof(summary)-used)abort();
  used+=sz;
 }else vprintf(fmt,ap);
 va_end(ap);
}

// Gap concealment runs on the audio thread only. Never touch WSOLA history.
static int16_t ring[512];
static unsigned wp,lag,age,fade;
static volatile unsigned repaired,residual,uncoveredPeak,episodes;
static unsigned noData;
static int pick_loop(void){
 int mincost=0x7fffffff,best=160;
 for(int t=64;t<=320;t++){
  int cost=0;
  for(int k=1;k<=64;k+=2)cost+=abs((int)ring[(wp-k)&511]-ring[(wp-k-t)&511]);
  if(cost<mincost){mincost=cost;best=t;}
 }
 return best;
}
static int16_t continue_sound(void){
 if(age<32){
  int a=ring[(wp-1)&511], b=ring[(wp-lag+age)&511];
  return (a*(32-age)+b*age)/32;
 }
 int gain=age<480?1120:age<1600?1600-age:0;
 return ring[(wp-lag+age%lag)&511]*gain/1120;
}
static void repair(int16_t *buf,int good){
 if(good){
  if(age && !fade)fade=64;
  for(int i=0;i<good;i++){
   if(fade){
    buf[i]=(buf[i]*(64-(int)fade)+continue_sound()*(int)fade)/64;
    age++;fade--;
    if(!fade)age=0;
   }
  }
  for(int i=0;i<good;i++)ring[wp++&511]=buf[i];
  noData=0;
 }
 if(good<160){
  if(!age||fade){lag=pick_loop();age=fade=0;episodes++;}
  for(int i=good;i<160;i++){
   if(age<1600){buf[i]=continue_sound();repaired++;}
   else{buf[i]=0;residual++;noData++;if(noData>uncoveredPeak)uncoveredPeak=noData;}
   if(age<1600)age++;
  }
 }
}
static void writer(void *arg){
 int16_t buf[160];
 int64_t last=0;
 for(;;){
  int got=xStreamBufferReceive(queue,buf,sizeof(buf),0);
  if(got)runzero=0;
  runzero+=160-got/2;
  if(runzero>longest)longest=runzero;
  if(got<sizeof(buf)){memset((char*)buf+got,0,sizeof(buf)-got);blanks+=160-got/2;blocks++;}
  if(algo==3)repair(buf,got/2);
  for(int i=0;i<got/2;i++)nonzero+=buf[i]!=0;
  consumed+=got/2;
  size_t w=0;
  if(capture_on&&txpos<REC){
   for(int i=0;i<160;i++)samples[2*(txpos+i)]=buf[i];
   meta[2000+txpos/160]=consumed-got/2;
   meta[4000+txpos/160]=got/2;
   txpos+=160;
  }
  for(int i=0;i<160;i++)iobuf[2*i]=iobuf[2*i+1]=(int32_t)buf[i]*65536;
  if(i2s_channel_write(tx,iobuf,sizeof iobuf,&w,100)!=ESP_OK||w!=sizeof iobuf)errors++;
  int64_t t=esp_timer_get_time();
  if(last && t-last>25000)gaps++;
  last=t;
  outframes+=w/8;
 }
}
static bool SetUpCodec(void *bus)
{
    audio_codec_i2c_cfg_t i2c = {
        .port = 0, .addr = ES8311_CODEC_DEFAULT_ADDR, .bus_handle = bus,
        .clock_speed_hz = 100000,
    };
    control = audio_codec_new_i2c_ctrl(&i2c);
    if (!control) return false;
    uint8_t reset = 0x1f;
    if (control->write_reg(control, 0, 1, &reset, 1) != ESP_CODEC_DEV_OK) return false;
    vTaskDelay(pdMS_TO_TICKS(10));
    es8311_codec_cfg_t config = {
        .ctrl_if = control, .codec_mode = ESP_CODEC_DEV_WORK_MODE_DAC,
        .pa_pin = GPIO_NUM_NC, .use_mclk = true, .mclk_div = 256,
    };
    codec = es8311_codec_new(&config);
    if (!codec) return false;
    esp_codec_dev_sample_info_t format = {
        .bits_per_sample = 16, .channel = 2, .sample_rate = sample_rate, .mclk_multiple = 256,
    };
    return codec->set_fs(codec, &format) == ESP_CODEC_DEV_OK &&
           codec->enable(codec, true) == ESP_CODEC_DEV_OK &&
           codec->set_vol(codec, -18.0f) == ESP_CODEC_DEV_OK;
}

esp_err_t game_audio_start(void *bus, struct mCore *core)
{
    i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    channel.dma_desc_num = setting?3:dma_depth;
    channel.dma_frame_num = setting?80:block_frames;
    channel.auto_clear = true;
    esp_err_t result = i2s_new_channel(&channel, &tx, &rx);
    if (result != ESP_OK) return result;

    const i2s_std_config_t config = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(sample_rate),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = 38, .bclk = 14, .ws = 13,
            .dout = 45, .din = 12,
        },
    };
    result = i2s_channel_init_std_mode(tx, &config);
    if (result != ESP_OK) return result;
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx,&config));
    if (!SetUpCodec(bus)) {
        result = ESP_FAIL;
        return result;
    }


    uint8_t dac=0;
    ESP_ERROR_CHECK(control->read_reg(control,9,1,&dac,1));
    printf("MONO DAC09=%02x slot=%d\n",dac,(int)config.slot_cfg.slot_mask);
    queue=xStreamBufferCreate(4096*2,1);
    if(!queue)abort();
    ESP_ERROR_CHECK(i2s_channel_enable(tx));
    uint8_t pa[]={1,6};
    ESP_ERROR_CHECK(i2c_master_transmit(ioex,pa,2,100));
    uint8_t reg=0,pin=0;
    ESP_ERROR_CHECK(i2c_master_transmit_receive(ioex,&reg,1,&pin,1,100));
    printf("AUDIO pa=%d fs=16000 ES8311 OK\n",(pin>>1)&1);
    return ESP_OK;
}

// Work clock: frame execution and display backpressure, excludes feed pacing.
static unsigned steady;
static unsigned scene; // 0 normal, 1 low latency, 2 pressure
static void observe(unsigned stamp){
 static unsigned last, ring[24], pos, used;
 if(!last){last=stamp;return;}
 unsigned dt=stamp-last;last=stamp;
 ring[pos]=dt;pos=(pos+1)%24;if(used<24)used++;
 if(used<8)return;
 unsigned shortsum=0,sum=0,peak=0;
 for(unsigned i=0;i<used;i++){
  unsigned t=ring[(pos+23-i)%24];
  sum+=t;if(i<8)shortsum+=t;
  if(t>peak)peak=t;
 }
 if(shortsum>=446480)scene=2;
 else if(used==24 && sum<=840000 && peak<50000)scene=1;
 else if((scene==1&&(shortsum>304000||dt>=50000))||(scene==2&&shortsum<408000))scene=0;
}

static bool realtime;
static unsigned reserve_frames,boosted;
static int hold_us;
unsigned core_path,dma_extra,profile_cycles[6];
static unsigned policy;
static int compute_us,mean_us=24000;
static int peak_hold,peak_frame;

static unsigned nearframes,transitions;
static void feed(int n,bool adapt,int elapsed){
 static int avg=0;
 static bool started=false;
 int count=xStreamBufferBytesAvailable(queue)/2;

 int size=n;
 if(adapt){
  int target=elapsed*16/1000;
  if(target>1600)target=1600;
  avg=avg?(avg*7+target)/8:target;
  if(count<540 && target>avg)avg=target;
  size=avg+(1300-count)/4;
  if(count<540)size+=(540-count)/2;
  if(size<n)size=n;
  if(size>1900)size=1900;
  if(algo>=2 && running){
   // Guard a slow upcoming frame, capped by output capacity.
   int floor=target+((1100-count)*3)/4;
   if(count<1100 && size<floor)size=floor;
   if(size>1900)size=1900;
  }
  if(setting){
   const int goal=setting==1?(steady==64?480:800):650;
   const int reserve=goal-140;
   if(running){
    // Do not feed scheduling stalls back into synthesis.
    if(avg>900)avg=900;
    size=avg+(goal-count)/3;
    if(count<reserve && size<target+reserve-count)size=target+reserve-count;
    if(size<n)size=n;
    // Protect the immediate successor of a stall only, without enlarging the normal target.
    int limit=count==0 && target>=1200?1480:1200;
    if(size>limit)size=limit;
   }else size=n;
  }
  if(realtime){
   // Anticipate depletion before the next DMA period.
   // Refill gradually at low water and allow one extra block for 30 frames.
   size=n;
   if(reserve_frames && count<200)size+=200-count;
  }
  int64_t began=esp_timer_get_time();
  if(algo)stretch_pcm(n,size);else linear_pcm(n,size);
  unsigned cost=esp_timer_get_time()-began;
  work_us+=cost;if(cost>work_max)work_max=cost;
 }
 stream_total+=size;src_total+=n;
 hold_us=0;
 if(realtime || ((policy==2 || (policy==3 && compute_us<18000 && mean_us<21000)) && running && count>1120)){
  int64_t before=esp_timer_get_time();
  int bound=280000;
  int high=realtime?(reserve_frames?736:576):1300;
  if(policy){
   bound=7300;
   // In very light scenes retain normal speed pacing and avoid overflow.
   if(realtime && compute_us<9400)bound=16700-compute_us;
   if(!realtime)bound=4800;
  }
  while(xStreamBufferBytesAvailable(queue)/2+size>high && esp_timer_get_time()-before<bound)vTaskDelay(1);
  hold_us=esp_timer_get_time()-before;
  if(realtime)nearframes++;
 }
 if(count<qlo)qlo=count;
 if(count>qhi)qhi=count;
 qsum+=count;
 if(xStreamBufferSend(queue,adapt?stretched:audio,size*2,200)!=size*2)errors++;
 if(!started && xStreamBufferBytesAvailable(queue)>=(setting?1280:2240)*2){
  started=true;running=true;
  if(xTaskCreatePinnedToCore(writer,"audio",4096,NULL,10,NULL,1)!=pdPASS)abort();
 }
}
void select_mode(unsigned ch){
 if(ch>='0'&&ch<=175){
  modecode=0xcade0000+(ch-'0');
  uint8_t pa[]={1,4};i2c_master_transmit(ioex,pa,2,100);
  printf("SWITCH %u\n",ch-'0');vTaskDelay(50);esp_restart();
 }
}

static void* ramrom(int n,unsigned expect){
 uint8_t*buf=heap_caps_malloc(4194304,MALLOC_CAP_SPIRAM);
 if(!buf)abort();
 memset(buf,0xff,4194304);
 printf("UPLOAD %d\n",n);fflush(stdout);vTaskDelay(pdMS_TO_TICKS(100));
 ESP_ERROR_CHECK(uart_driver_install(0,24576,0,0,NULL,0));
 ESP_ERROR_CHECK(uart_set_baudrate(0,921600));
 for(int k=0;k<n;){
  int sz=n-k>16384?16384:n-k;
  uint32_t head[2]={0};
  if(uart_read_bytes(0,head,8,pdMS_TO_TICKS(8000))!=8)abort();
  int got=uart_read_bytes(0,buf+k,sz,pdMS_TO_TICKS(1500));
  if(got==sz&&head[0]==k&&head[1]==esp_rom_crc32_le(0,buf+k,sz)) k+=sz;
  else uart_flush_input(0);
  uart_write_bytes(0,&k,4);
 }
 uart_wait_tx_done(0,1000);vTaskDelay(pdMS_TO_TICKS(200));
 ESP_ERROR_CHECK(uart_set_baudrate(0,115200));ESP_ERROR_CHECK(uart_driver_delete(0));
 if(esp_rom_crc32_le(0,buf,n)!=expect)abort();
 printf("INPUT %08x %d\n",expect,n);
 return buf;
}
extern bool szpCanFill(struct GBAVideoRenderer*);
#include "raster46.h"
static time_t fixture_time(struct mRTCSource *rtc){return 1704067200;}
static void fixture_sample(struct mRTCSource *rtc){}
static struct mRTCSource fixture={.sample=fixture_sample,.unixTime=fixture_time};
void app_main(void){
 mLogSetDefaultLogger(&logger);
 policy=(esp_reset_reason()==ESP_RST_SW && (modecode>>16)==0xcade)?(modecode>>5)&3:3;
 core_path=policy;policy=3;printf("CORE %u\n",core_path);
 printf("POLICY %u\n",policy);
 int mode=(esp_reset_reason()==ESP_RST_SW && (modecode>>16)==0xcade)?modecode&31:31;
 bool verify=(mode==30);if(verify)mode=31;
 bool economy=core_path==2; if(economy)core_path=3;
 bool armed=mode>=16&&mode<=29;
 int game=armed?(mode>=24?(mode-24)/2:3+(mode-16)/2):-1;
 if(game==4)game=-1;
 if(armed)modecode=0;
 setting=1;
 algo=mode&1?3:0;
 experiment=4;mode%=4;
 printf("ALGO %d\n",algo);
 check_pitch();
 bool ruby=mode>=2, adapt=mode&1;
 printf("AV mode=%d\n",mode);
 lcd();
 ready=xSemaphoreCreateBinary();idle=xSemaphoreCreateBinary();xSemaphoreGive(idle);
 if(xTaskCreatePinnedToCore(worker,"lcd",4096,NULL,5,NULL,1)!=pdPASS)abort();
 for(int i=0;i<256;i++)pages[i]=16+((i<128||(i>=160&&i<240))?i:(i<160?i-17:i-104));
 const void *rom=NULL;
 spi_flash_mmap_handle_t map;
 if(game==0)for(int i=0;i<4;i++)pages[i]=16+152+i;
 int len=game<0?0x1000000:game==0?0x40000:0x400000;
 if(game==1)len=2097152;
 if(game>0){
  if(game>=3){
   len=game==3?262144:1024;
   rom=ramrom(len,game==3?0x1c4b5dcf:game==5?0xe3ef8bf8:0x97b11744);
  }else rom=game==1?ramrom(2097152,0x340e5818):ramrom(2343292,0x95ec96d8);
 }else{
  esp_err_t e=spi_flash_mmap_pages(pages,len/65536,SPI_FLASH_MMAP_DATA,&rom,&map);
  if(e||!rom)return;
 }
 unsigned crc=esp_rom_crc32_le(0,rom,len);
 printf("ROM %08x\n",crc);
 if(game<=0&&crc!=(game<0?0x61641576:0xc4fe9145))return;
 struct mCore *c=GBACoreCreate();
 if(!c||!c->init(c))abort();
 struct GBA*g=c->board;
 mCoreInitConfig(c,NULL);
 c->opts.skipBios=true;
 struct VFile *v=VFileFromConstMemory(rom,len);
 if(!v||!c->loadROM(c,v))abort();
 g->memory.hw.gpioBase=regs;
 uint16_t *buf=heap_caps_calloc(38400,2,experiment==5?(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT):MALLOC_CAP_SPIRAM);
 if(!buf){printf("NO_FB\n");return;}
 printf("FRAMEBUFFER %p\n",buf);
 c->setVideoBuffer(c,buf,240);
 uint32_t *hot=heap_caps_calloc(1,32768,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
 if(hot)g->memory.iwram=hot;
 if(verify)g->rtcSource=&fixture;
 c->reset(c);g->memory.hw.gpioBase=regs;
 printf("READY iwram=%p vram=%p save=%d hw=%x\n",g->memory.iwram,g->video.vram,(int)g->memory.savedata.type,(unsigned)g->memory.hw.devices);
 if(!ruby||experiment>=3)g->idleOptimization=IDLE_LOOP_DETECT;
 c->runFrame(c);
 struct blip_t *l=c->getAudioChannel(c,0),*r=c->getAudioChannel(c,1);
 blip_clear(l);blip_set_rates(l,c->frequency(c),16000);
 int16_t *other=NULL;
 if(!experiment){
  other=heap_caps_malloc(2048,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
  if(!other||!r)abort();
  blip_clear(r);blip_set_rates(r,c->frequency(c),16000);
 }
 unsigned hash=0,waitus=0,emu=0,sound=0;

 ESP_ERROR_CHECK(game_audio_start(bus0,c));
 rasterStart(g->video.renderer);
 if(armed)enable_capture();
 printf("PROFILE %d free=%u ext=%u left=%p right=%p\n",experiment,(unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT),(unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),l,r);
 int64_t start=0,prev=esp_timer_get_time();
 unsigned lost=0,total=0,nz=0,bad=0;
 int pcm=0,peak=0,draws=0;
 for(int f=1;;f++){
  if(armed&&f==241)start_capture();
  if(armed&&f>480&&rx_finished&&txpos==REC){fputs(summary,stdout);dump_data();}
  if(!armed&&uart_ll_get_rxfifo_len(&UART0)){
   uint8_t ch=0;uart_ll_read_rxfifo(&UART0,&ch,1);select_mode(ch);
  }
  if(f%120==1){start=esp_timer_get_time();peak=pcm=draws=0;lost=blanks;total=outframes;nz=nonzero;bad=blocks;}
  int64_t tick=esp_timer_get_time();
  if(setting==2&&running){
   int64_t waitstart=esp_timer_get_time();
   while(xStreamBufferBytesAvailable(queue)/2>1210)vTaskDelay(1);
   prev+=esp_timer_get_time()-waitstart;
  }
  unsigned key=0;
  if(f>=150&&f<540&&f%90<4)key=8;
  if(f>=540&&f%40<4)key=1;
  if(f>1800&&f%240>=100&&f%240<165)key=16;
  if(game==0){
   key=0;
   if(f==150||f==240||f==438||f==560)key=1;
   if(f==418||f==540)key=16;
   if(f>840){if(f%90==10)key=(f/360)%2?16:32; if(f%90==30)key=1;}
  }
  if(game==1)key=f==360?8:(f==440||f==520)?1:0;
  if(game==2)key=f==60||f==180?8:f%60==30?1:f%60==45?64:f%60==0?16:0;
  if(game==3)key=f==120?1:f<150||(f-150)%30?0:(16u<<(((f-150)/30)%4));
  if(game==5)key=f%180==80?32:f%180==140?16:0;
  if(game==6){static unsigned k[]={64,16,128,32};key=f%30==0?k[(f/30-1)%4]:0;}
  c->setKeys(c,key);
  // Optional throughput trial. Keep regular 3-frame spacing under sustained load.
  static int cadence=2;
  if(economy && (f-1)%12==0){
   if(mean_us>=29600)cadence=3;
   if(mean_us<25100)cadence=2;
  }
  int paint=f%cadence==0;
  if(paint)xSemaphoreTake(idle,portMAX_DELAY);
  g->video.frameskipCounter=paint?0:1;
  int64_t t1=esp_timer_get_time(); waitus+=t1-tick;
  c->runFrame(c);
  rasterSync();
  int64_t t2=esp_timer_get_time(); emu+=t2-t1;
  mean_us=(15*mean_us+(int)(t2-t1))/16;
  if(verify){
   static unsigned proof, group[8];
   unsigned state[]={g->timing.masterCycles,g->cpu->cycles,g->cpu->nextEvent,g->bus,g->memory.dmaTransferRegister,g->cpu->cpsr.packed,g->cpu->prefetch[0],g->cpu->prefetch[1],g->lastJump,g->memory.lastPrefetchedPc,g->cpu->shifterOperand,g->cpu->shifterCarryOut};
   group[0]=esp_rom_crc32_le(group[0],(void*)state,10*sizeof(unsigned));
   group[1]=esp_rom_crc32_le(group[1],(void*)(state+10),2*sizeof(unsigned));
   group[2]=esp_rom_crc32_le(group[2],(void*)g->cpu->gprs,sizeof g->cpu->gprs);
   group[3]=esp_rom_crc32_le(group[3],(void*)g->memory.iwram,32768);
   group[4]=esp_rom_crc32_le(group[4],(void*)g->video.palette,1024);
   group[4]=esp_rom_crc32_le(group[4],(void*)g->video.oam.raw,1024);
   group[5]=esp_rom_crc32_le(group[5],(void*)g->video.vram,98304);
   group[6]=esp_rom_crc32_le(group[6],(void*)g->memory.dma,sizeof g->memory.dma);
   group[7]=esp_rom_crc32_le(group[7],(void*)buf,76800);
   proof=esp_rom_crc32_le(proof,(void*)group,sizeof group);
   if(f%30==0 || f<4)printf("PROOF %d %08x %08x %08x %08x %08x %08x %08x %08x %08x\n",f,proof,group[0],group[1],group[2],group[3],group[4],group[5],group[6],group[7]);
  }
  int n=blip_samples_avail(l);
  if(n>1024||n<2)abort();
  blip_read_samples(l,audio,n,0);pcm+=n;
  static unsigned different=0,onlyR=0;
  if(!experiment){
   if(n!=blip_samples_avail(r))abort();
   blip_read_samples(r,other,n,0);
   for(int j=0;j<n;j++){different+=audio[j]!=other[j];onlyR+=!audio[j]&&other[j];}
  }
  for(int j=0;j<n;j++)if(abs(audio[j])>peak)peak=abs(audio[j]);
  hash=esp_rom_crc32_le(hash,(void*)audio,2*n);
  int64_t now=esp_timer_get_time();
  if(meta&&f<1000)meta[1000+f]=src_total+n/2;
  static unsigned work_clock;
  work_clock+=(unsigned)(t2-tick);
  if(!(f&1))observe(work_clock);
  if(meta&&f<1000)meta[14000+f]=t2-t1;
  if(adapt&&running){
   bool old=realtime;
   int queued=xStreamBufferBytesAvailable(queue)/2;
   if(scene==0 && mean_us>18000 && t2-t1<34000 && queued>128){
    if(steady<64)steady++;
   }else steady=0;
   // Use measured runway and emulation load, no ROM-specific decisions.
   static unsigned thin;
   static bool recovering;
   if(realtime && queued<192 && mean_us>15500) thin++; else thin=0;
   // Below 15 ms of runway after a frame costing at least 28 ms,
   // react immediately instead of waiting for the long-term mean to rise.
   bool shock=realtime && queued<=240 && t2-t1>=28000;
   if(shock || thin>=3 || (policy==3 && realtime && queued<128 && mean_us>15500)){realtime=false;recovering=true;}
   if(recovering && mean_us<14500)recovering=false;
   if(!recovering && !realtime && scene==1 && mean_us<16600 && queued>900)realtime=true;
   if(reserve_frames)reserve_frames--;
   if(realtime && queued<128)reserve_frames=30;
   if(realtime && (scene!=1 || mean_us>18200 || queued==0))realtime=false;
   if(!realtime)reserve_frames=0;
   else if(reserve_frames)boosted++;
   if(meta&&f<1000)meta[15000+f]=(queued<<4)|(steady==64?8:0)|(realtime?4:0)|scene;
   transitions+=old!=realtime;
  }
  compute_us=t2-t1;feed(n,adapt,now-prev);prev=now+hold_us;sound+=esp_timer_get_time()-t2;
  if(meta&&f<1000)meta[f<800?3200+f:4400+f]=hold_us;
  if(hold_us>peak_hold){peak_hold=hold_us;peak_frame=f;}
  if(paint){vframe=f;source=buf;xSemaphoreGive(ready);draws++;}
  if(f%120==0){xSemaphoreTake(idle,portMAX_DELAY);sync_dma();xSemaphoreGive(idle);}
  frames[(f-1)%120]=esp_timer_get_time()-tick;
  if(f%120==0){
   int64_t us=esp_timer_get_time()-start;
   if(!armed)printf("RASTER %d %u %u %u %u %u\n",f,rows_done,drains,wait_cycles,max_pending,dma_extra);
   rows_done=drains=wait_cycles=max_pending=dma_extra=0;
   record_stats(armed,"HOLD %d %d %d\n",f,peak_hold,peak_frame);peak_hold=peak_frame=0;
   record_stats(armed,"RESERVE %d %u %u\n",f,boosted,reserve_frames);
   record_stats(armed,"PACE %d %u %u %d\n",f,nearframes,transitions,mean_us);
   record_stats(armed,"TIME %d %u %u %u %08x\n",f,waitus,emu,sound,hash);waitus=emu=sound=hash=0;
   record_stats(armed,"PLC %d %u %u %u %u\n",f,episodes,repaired,residual,uncoveredPeak);
   record_stats(armed,"DSP %d %u %u %u %u %u %u\n",f,work_us,work_max,qlo,qsum,qhi,longest);
   qlo=4096;qhi=qsum=work_us=work_max=0;
   qsort(frames,120,sizeof(int),cmp);
   record_stats(armed,"AVD %d %d %lld %d %d %d %d %u %u %u %u %u %u %08x\n",mode,f,us,draws,frames[113],pcm,peak,outframes-total,blanks-lost,blocks-bad,nonzero-nz,errors,gaps,(unsigned)esp_rom_crc32_le(0,(void*)buf,76800));
  }
 }
}
