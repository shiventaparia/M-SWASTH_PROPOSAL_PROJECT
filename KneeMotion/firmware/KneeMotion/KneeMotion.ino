// ESP32-WROOM DevKit, Arduino-ESP32 3.1.3. Engineering bench use.
#include <Arduino.h>
#include <Wire.h>
#include "driver/i2s_std.h"
#include "Frame.h"

static i2s_chan_handle_t rx;
static int32_t slots[320];
static Frame frame;
static volatile uint32_t overflowCount = 0;
static uint32_t seen = 0;
static bool running = false, audio = false, feetMode = false;
static uint32_t lastCommand = 0;

static bool IRAM_ATTR overflow(i2s_chan_handle_t, i2s_event_data_t*, void*) {
  overflowCount = overflowCount + 1;
  return false;
}
static bool regWrite(uint8_t a, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(a);
  Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}
static bool initIMU(uint8_t a) {
  if (!regWrite(a,0x6B,0x01)) return false;
  delay(100);
  // DLPF, 1 kHz internal update, 500 dps, 4 g.
  return regWrite(a,0x1A,3) && regWrite(a,0x19,0) &&
         regWrite(a,0x1B,8) && regWrite(a,0x1C,8);
}
static bool readIMU(uint8_t a, unsigned start) {
  Wire.beginTransmission(a); Wire.write(0x3B);
  if (Wire.endTransmission(false) || Wire.requestFrom(a,(uint8_t)14)!=14) return false;
  for(int i=0;i<7;i++){
    uint16_t hi=Wire.read();
    int16_t v=(int16_t)((hi<<8)|Wire.read());
    if(i!=3) frame.motion[start++]=v;
  }
  return true;
}
static void stopCapture(){
  running=false;
  if(audio) i2s_channel_disable(rx);
  audio=false;
}
void setup(){
  Serial.begin(921600);
  Wire.begin(21,22,400000);
  Wire.setTimeOut(8);
  if(!initIMU(0x68)||!initIMU(0x69)){
    Serial.println("IMU_ERROR"); return;
  }
  i2s_chan_config_t ch=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
  ch.dma_frame_num=160;
  ch.dma_desc_num=6;
  ESP_ERROR_CHECK(i2s_new_channel(&ch,nullptr,&rx));
  i2s_std_config_t cfg={};
  cfg.clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(16000);
  cfg.slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,I2S_SLOT_MODE_STEREO);
  cfg.gpio_cfg.mclk=I2S_GPIO_UNUSED;
  cfg.gpio_cfg.bclk=GPIO_NUM_26;
  cfg.gpio_cfg.ws=GPIO_NUM_25;
  cfg.gpio_cfg.dout=I2S_GPIO_UNUSED;
  cfg.gpio_cfg.din=GPIO_NUM_33;
  ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx,&cfg));
  i2s_event_callbacks_t cb={};
  cb.on_recv_q_ovf=overflow;
  ESP_ERROR_CHECK(i2s_channel_register_event_callback(rx,&cb,nullptr));
  Serial.println("KM_READY");
}
void loop(){
  if(!rx){delay(100);return;}
  while(Serial.available()){
    int c=Serial.read();
    if(c=='X') stopCapture();
    if(c=='K') lastCommand=millis();
    if((c=='A'||c=='M'||c=='F')&&!running){
      frame.seq=0; lastCommand=millis();
      feetMode=c=='F';
      const uint8_t range=feetMode?24:8;
      if(!regWrite(0x68,0x1C,range)||!regWrite(0x69,0x1C,range))return;
      delay(40);
      audio=c=='A';
      if(audio) ESP_ERROR_CHECK(i2s_channel_enable(rx));
      running=true; seen=overflowCount;
    }
  }
  if(!running){delay(1);return;}
  if(millis()-lastCommand>3000){stopCapture();return;}
  frame.flags=feetMode?32:0;
  if(audio){
    size_t n=0;
    if(i2s_channel_read(rx,slots,sizeof(slots),&n,100)!=ESP_OK || n!=sizeof(slots)){
      stopCapture();return;
    }
    for(int i=0;i<160;i++) frame.pcm[i]=(int16_t)(slots[i*2]>>16);
    if(overflowCount!=seen){frame.flags|=4;seen=overflowCount;}
  }else{
    // Motion only. No microphone clock while idle or in this mode.
    static uint32_t due;
    if(!frame.seq) due=micros();
    while((int32_t)(micros()-due)<0) delayMicroseconds(80);
    due+=10000; frame.flags|=8;
    memset(frame.pcm,0,sizeof(frame.pcm));
  }
  frame.us=micros();
  if(!readIMU(0x68,0)) frame.flags|=1;
  if(!readIMU(0x69,6)) frame.flags|=2;
  frame.crc=crc16((const uint8_t*)&frame,sizeof(Frame)-2);
  Serial.write((const uint8_t*)&frame,sizeof(frame));
  frame.seq++;
}
