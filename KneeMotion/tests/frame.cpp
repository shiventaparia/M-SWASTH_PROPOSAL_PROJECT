#include "../firmware/KneeMotion/Frame.h"
#include <cstdio>
#include <cmath>
int main(){
  Frame f{};
  for(int i=0;i<800;i++){
    f.seq=i; f.us=0xfff00000U+10000U*i;
    double u=i*.01-2,angle=u>0?0.5*(1-cos(u*3)):0;
    f.motion[0]=i%2;f.motion[2]=8192;
    f.motion[6]=-8192*sin(angle); f.motion[8]=8192*cos(angle);
    f.motion[10]=u>0?65.5*1.5*sin(u*3)*180/3.14159265:0;
    for(int j=0;j<160;j++)f.pcm[j]=1200*sin(2*3.14159265*j/16);
    f.crc=crc16((const uint8_t*)&f,358);fwrite(&f,1,360,stdout);
  }
}
