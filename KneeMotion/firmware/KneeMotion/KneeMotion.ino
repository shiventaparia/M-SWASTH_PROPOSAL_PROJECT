// ESP32-WROOM DevKit, Arduino-ESP32 3.1.3. Engineering bench use.
#include <Arduino.h>
#include <Wire.h>
#include "driver/i2s_std.h"
#include "Frame.h"

static constexpr char firmwareId[] = "kneemotion-km2-usb-v3";
static i2s_chan_handle_t rx;
static int32_t slots[320];
static Frame frame;
static volatile uint32_t overflowCount = 0;
static uint32_t seen = 0;
static bool running = false, audio = false, imuReady = false;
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
// AD0 selects the bus address. Both MPU6050s should report WHO_AM_I 0x68.
static bool probeIMU(uint8_t address, unsigned offset, bool report) {
  Wire.beginTransmission(address);
  uint8_t status = Wire.endTransmission();
  int identity = -1;
  bool readable = false;
  if (status == 0) {
    Wire.beginTransmission(address);
    Wire.write(0x75);
    if (Wire.endTransmission(false) == 0 && Wire.requestFrom(address, (uint8_t)1) == 1) {
      identity = Wire.read();
      if (identity == 0x68 && initIMU(address)) {
        delay(10);
        readable = readIMU(address, offset);
      }
    }
  }
  if (report) {
    Serial.printf("KM_IMU %02X %u %d %u\r\n", address, status, identity, readable ? 1 : 0);
  }
  return readable;
}
static void stopCapture(){
  running=false;
  if(audio) i2s_channel_disable(rx);
  audio=false;
}
static bool checkIMUs(bool report) {
  bool thigh = false, shin = false;
  for (int attempt=0; attempt<3; ++attempt) {
    thigh = probeIMU(0x68, 0, false);
    shin = probeIMU(0x69, 6, false);
    if (thigh && shin) break;
    delay(100);
  }
  if (report) { // Last report reflects a fresh read, not an earlier success.
    thigh = probeIMU(0x68, 0, true);
    shin = probeIMU(0x69, 6, true);
    Serial.println("KM_DIAG_END");
  }
  return thigh && shin;
}
static void initAudio() {
  if (rx) return;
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
}
void setup(){
  Serial.begin(921600);
  Wire.begin(21,22,400000);
  Wire.setTimeOut(8);
  imuReady = checkIMUs(false);
  Serial.println(imuReady ? "KM_READY" : "IMU_ERROR");
}
void loop(){
  while(Serial.available()){
    int c=Serial.read();
    if(c=='X') stopCapture();
    if(c=='V'&&!running){
      Serial.print("KM_FW ");
      Serial.println(firmwareId);
    }
    if (c == 'D' && !running) {
      imuReady = checkIMUs(true);
    }
    // Partial rigs answer V and D. Recheck only on explicit capture request, not during streaming.
    if(c=='K') lastCommand=millis();
    if((c=='A'||c=='M')&&!running){
      if (!imuReady) { imuReady=checkIMUs(false); if (!imuReady) continue; }
      frame.seq=0; lastCommand=millis();
      audio=c=='A';
      if(audio) { initAudio(); ESP_ERROR_CHECK(i2s_channel_enable(rx)); }
      running=true; seen=overflowCount;
    }
  }
  if(!running){delay(1);return;}
  if(millis()-lastCommand>3000){stopCapture();return;}
  frame.flags=0;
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
  if(frame.flags&3) imuReady=false;
  frame.crc=crc16((const uint8_t*)&frame,sizeof(Frame)-2);
  Serial.write((const uint8_t*)&frame,sizeof(frame));
  frame.seq++;
}
