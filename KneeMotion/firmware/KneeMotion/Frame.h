#pragma once
#include <stdint.h>
#include <stddef.h>
struct __attribute__((packed)) Frame {
  uint8_t magic[4]={'K','M','2','!'};
  uint32_t seq, us;
  uint16_t flags;
  int16_t motion[12], pcm[160];
  uint16_t crc;
};
static_assert(sizeof(Frame)==360,"Frame layout");
inline uint16_t crc16(const uint8_t *p,size_t n){
  uint16_t c=0xffff;
  while(n--){
    c^=(uint16_t)(*p++)<<8;
    for(int k=0;k<8;k++) c=(c&0x8000)?(c<<1)^0x1021:c<<1;
  }
  return c;
}
