#include "driver/uart.h"
#include "driver/sdmmc_host.h"
#include "esp_vfs_fat.h"
#include "sdmmc_cmd.h"

#include "es7210_adc.h"
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
enum { REC=12*16000, BYTES=832000 };
static i2s_chan_handle_t rx;
static volatile unsigned rxpos,txpos,rxerr;
static volatile bool capture_on,rx_finished;
static int16_t *samples;
static const audio_codec_if_t *adc;
static int32_t iobuf[320],rxbuf[320];
static void acquire(void *arg){
 for(int round=0;round<REC/160+5&&rxpos<REC;round++){
  size_t bytes=0;
  if(i2s_channel_read(rx,rxbuf,sizeof rxbuf,&bytes,150)!=ESP_OK||bytes!=sizeof rxbuf){rxerr++;continue;}
  for(int i=0;i<160;i++){
   int16_t *p=samples+2*(rxpos+i);
   p[1]=rxbuf[2*i];
   
  }
  meta[6000+rxpos/160]=esp_timer_get_time();rxpos+=160;
 }
 i2s_channel_disable(rx);
 adc->enable(adc,false);
 rx_finished=true;
 vTaskDelete(NULL);
}
static void enable_capture(void){
 samples=heap_caps_calloc(1,BYTES,MALLOC_CAP_SPIRAM);
 if(!samples){abort();}
 meta=(uint32_t*)(samples+2*REC);
 audio_codec_i2c_cfg_t cfg={.port=0,.addr=0x82,.bus_handle=bus0,.clock_speed_hz=100000};
 const audio_codec_ctrl_if_t *ctrl=audio_codec_new_i2c_ctrl(&cfg);
 es7210_codec_cfg_t a={.ctrl_if=ctrl,.mic_selected=15,.mclk_div=256};
 adc=es7210_codec_new(&a);
 if(!adc)abort();
 esp_codec_dev_sample_info_t fs={.sample_rate=16000,.bits_per_sample=16,.channel=4,.channel_mask=15,.mclk_multiple=256};
 ESP_ERROR_CHECK(adc->set_fs(adc,&fs));
 ESP_ERROR_CHECK(adc->enable(adc,true));
 ESP_ERROR_CHECK(adc->set_mic_channel_gain(adc,1,0));
 ESP_ERROR_CHECK(adc->set_mic_channel_gain(adc,4,0));
}
static void start_capture(void){
 ESP_ERROR_CHECK(i2s_channel_enable(rx));
 capture_on=true;
 if(xTaskCreatePinnedToCore(acquire,"mic",4096,NULL,11,NULL,1)!=pdPASS)abort();
}
static void save_data(void){
 sdmmc_host_t h=SDMMC_HOST_DEFAULT();
 sdmmc_slot_config_t slot=SDMMC_SLOT_CONFIG_DEFAULT();
 slot.width=1;slot.clk=47;slot.cmd=48;slot.d0=21;slot.flags|=SDMMC_SLOT_FLAG_INTERNAL_PULLUP;
 esp_vfs_fat_sdmmc_mount_config_t m={.format_if_mount_failed=false,.max_files=2};
 sdmmc_card_t *card=NULL;
 esp_err_t e=esp_vfs_fat_sdmmc_mount("/sd",&h,&slot,&m,&card);
 printf("SDRESULT %s\n",esp_err_to_name(e));
 if(e!=ESP_OK)return;
 for(int i=0;i<100;i++){
  char path[24];snprintf(path,sizeof path,"/sd/SYNC%03d.BIN",i);
  int fd=open(path,O_WRONLY|O_CREAT|O_EXCL,0600);
  if(fd<0)continue;
  int wr=write(fd,samples,BYTES);close(fd);printf("SAVED %s %d\n",path,wr);break;
 }
 esp_vfs_fat_sdcard_unmount("/sd",card);
}
static void dump_data(void){
 capture_on=false;
 uint8_t pa[]={1,4};i2c_master_transmit(ioex,pa,2,100);
 save_data();
 unsigned crc=esp_rom_crc32_le(0,(void*)samples,BYTES);

 printf("CARD %u %u %u %08x %d\n",txpos,rxpos,rxerr,crc,setting);fflush(stdout);
 vTaskDelay(200);
 ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0,4096,0,0,NULL,0));
 ESP_ERROR_CHECK(uart_set_baudrate(0,921600));
 for(;;){
  uint8_t cmd;
  if(uart_read_bytes(0,&cmd,1,pdMS_TO_TICKS(200))!=1)continue;
  if(cmd==254){uart_write_bytes(0,"OKAY",4);continue;}
  if(cmd==250){modecode=0xcade001f;esp_restart();}
  if(cmd>=52)continue;
  uint8_t *p=((uint8_t*)samples)+cmd*16000;
  uint32_t head[3]={0x51464154,cmd,esp_rom_crc32_le(0,p,16000)};
  uart_write_bytes(0,head,sizeof(head));uart_write_bytes(0,p,16000);
  uart_wait_tx_done(0,1000);
 }
}
