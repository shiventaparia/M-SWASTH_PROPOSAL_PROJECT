"use strict";
const header=['sample','timestamp_ms',...['thigh','shin'].flatMap(s=>['ax','ay','az','gx','gy','gz'].map(k=>s+'_'+k))];
const mean=a=>a.reduce((v,x)=>v+x,0)/a.length;
const rms=a=>Math.sqrt(mean(a.map(x=>x*x)));
const rad=Math.PI/180;
function parseCSV(text){
  const lines=text.trim().split(/\r?\n/).map(l=>l.trim()).filter(Boolean);
  const start=lines.findIndex(l=>l===header.join(','));
  if(start<0)throw Error("Expected the dual MPU6050 CSV header.");
  return lines.slice(start+1).map((l,i)=>{
    const x=l.split(',');
    if(x.length!==14||x.some(t=>!t.trim()||!Number.isFinite(+t))||!Number.isSafeInteger(+x[0]))throw Error("Invalid CSV row "+(i+1));
    return x.map(Number);
  });
}
function crc16(b){
  let c=65535;
  for(const x of b){
    c^=x<<8;
    for(let i=0;i<8;i++)c=((c<<1)^((c&32768)?4129:0))&65535;
  }
  return c;
}
class Decoder{
  constructor(){this.buf=new Uint8Array();this.bad=0;this.prev=null;this.t=0}
  push(data,emit){
    let b=new Uint8Array(this.buf.length+data.length);b.set(this.buf);b.set(data,this.buf.length);
    let k=0;
    while(k+360<=b.length){
      if(b[k]!==75||b[k+1]!==77||b[k+2]!==50||b[k+3]!==33){k++;continue}
      const dv=new DataView(b.buffer,k,360), u=i=>dv.getUint32(i,true), s=i=>dv.getInt16(i,true);
      if(crc16(b.subarray(k,k+358))!==dv.getUint16(358,true)){this.bad++;k++;continue}
      const us=u(8);
      if(this.prev!==null)this.t+=((us-this.prev)>>>0)/1000;
      this.prev=us;
      emit([u(4),this.t,...Array.from({length:12},(_,i)=>s(14+i*2)*(i%6<3?9.80665/((s(12)&32)?2048:8192):1/65.5))],
        Array.from({length:160},(_,i)=>s(38+2*i)),s(12));
      k+=360;
    }
    this.buf=b.slice(k);
  }
}
// Planar motion. +Y parallel to hinge. Pitch is atan2(-ax,az).
function orientation(rows,j){
  const start=rows.slice(0,150);
  const bias=mean(start.map(r=>r[j+4]));
  let a=Math.atan2(-mean(start.map(r=>r[j])),mean(start.map(r=>r[j+2])))/rad;
  return rows.map((r,i)=>{
    const dt=i?(r[1]-rows[i-1][1])/1000:0;
    a+=(r[j+4]-bias)*dt;
    const acc=Math.atan2(-r[j],r[j+2])/rad;
    const err=(acc-a)*rad;
    if(Math.abs(Math.hypot(...r.slice(j,j+3))-9.80665)<1.2)
      a+=(1-Math.exp(-dt/0.48))*Math.atan2(Math.sin(err),Math.cos(err))/rad;
    return a;
  });
}
function analyze(rows,flags=0){
  const n=rows.length;
  if(n<300||n>12000)throw Error("Use 3–120 seconds at 100 Hz.");
  const t=rows.map(r=>(r[1]-rows[0][1])/1000);
  const issues=[];
  if(flags&3)issues.push("IMU read failure");
  if(flags&16)issues.push("Damaged serial frame");
  const rate=(n-1)/t[n-1];
  if(!Number.isFinite(rate)||rate<95||rate>105)issues.push("Sampling rate outside 95–105 Hz");
  if(rows.some((r,i)=>i&&(r[0]!==rows[i-1][0]+1||r[1]<=rows[i-1][1]||r[1]-rows[i-1][1]>20)))issues.push("Missing samples or timing error");
  for(const j of [2,8]){
    let label=j===2?'Thigh':'Shin',base=rows.slice(0,150);
    if(base.some(r=>Math.abs(Math.hypot(...r.slice(j,j+3))-9.80665)>1.3||Math.hypot(...r.slice(j+3,j+6))>6||Math.abs(r[j+1])>3))
      issues.push(label+" baseline unstable or off axis");
    if(rows.some(r=>r.slice(j,j+3).some(x=>Math.abs(x)>39)||r.slice(j+3,j+6).some(x=>Math.abs(x)>498)))issues.push(label+" saturation");
    if(rows.every(r=>r.slice(j,j+6).every((v,k)=>v===rows[0][j+k])))issues.push(label+" channel frozen");
  }
  // Estimate motion away from the intended hinge axis after removing stationary bias.
  const energy=[5,6,7].map(k=>{
    const diff=rows.map(r=>r[k+6]-r[k]);
    const offset=mean(diff.slice(0,150));
    return diff.slice(150).reduce((sum,v)=>sum+(v-offset)**2,0);
  });
  const total=energy[0]+energy[1]+energy[2];
  const axisShare=total?energy[1]/total:0;
  if(total>25*(n-150)&&axisShare<0.8)issues.push('Rotation off the hinge axis. Check both Y arrows and refit.');
  let a=orientation(rows,2),b=orientation(rows,8);
  const rel=b.map((v,i)=>v-a[i]),zero=mean(rel.slice(0,150));
  let angle=rel.map(x=>x-zero);
  const speed=rows.map(r=>r[12]-r[6]),bias=mean(speed.slice(0,150));
  const peak=Math.max(...speed.map(x=>Math.abs(x-bias)));
  if(peak<5||Math.max(...angle)-Math.min(...angle)<8)issues.push("Too little relative motion");
  if(Math.max(...angle.map(Math.abs))>175)issues.push("Check alignment or drift");
  if(issues.length)return {issues,t,rate,angle:[],features:null,cycles:[]};
  const dominant=Math.max(...angle)>=-Math.min(...angle)?1:-1;
  // Count only completed excursions: outward 20 degrees, return below 8.
  let cycles=[],out=null,begin=0,cyclePeak=0;const excursions=[];
  angle.forEach((v,i)=>{
    if(i<150)return;
    const x=v*dominant;
    if(out===null&&x<=8)begin=i;
    if(out===null&&x>=20){out=i;cyclePeak=x}
    if(out!==null)cyclePeak=Math.max(cyclePeak,x);
    if(out!==null&&x<=8){if(t[i]-t[begin]>=0.35){cycles.push([t[begin],t[i]]);excursions.push(cyclePeak)}out=null}
  });
  const durations=cycles.map(([start,end])=>end-start);
  const avg=durations.length?mean(durations):0;
  return {issues,t,rate,angle,cycles,features:{
    hinge_axis_percent:100*axisShare,
    cycle_duration_cv_pct:durations.length>1?100*rms(durations.map(v=>v-avg))/avg:null,
    cycle_peaks_deg:excursions,cycle_times_s:durations,
    excursion_deg:Math.max(...angle)-Math.min(...angle),
    peak_relative_dps:peak,cycles:cycles.length,five_cycles_s:cycles.length>=5?cycles[4][1]-cycles[0][0]:null}};
}
// In-place radix-2 FFT on a 512-point Hann window.
function spectrum(x){
  let n=512,re=x.map((v,i)=>v*(0.5-0.5*Math.cos(2*Math.PI*i/(n-1)))),im=Array(n).fill(0);
  for(let i=1,j=0;i<n;i++){
    let b=n>>1;while(j&b){j^=b;b>>=1}j^=b;
    if(i<j)[re[i],re[j]]=[re[j],re[i]];
  }
  for(let len=2;len<=n;len*=2){
    for(let j=0;j<len/2;j++){
      const c=Math.cos(-2*Math.PI*j/len),s=Math.sin(-2*Math.PI*j/len);
      for(let k=j;k<n;k+=len){
        const l=k+len/2,r=c*re[l]-s*im[l],v=c*im[l]+s*re[l];
        re[l]=re[k]-r;im[l]=im[k]-v;re[k]+=r;im[k]+=v;
      }
    }
  }
  return re.slice(0,n/2).map((v,i)=>v*v+im[i]*im[i]);
}
function acoustic(pcm,flags=0){
  if(!pcm.length)return {issue:'No audio recorded'};
  if(flags&4)return {issue:'Audio buffer overflow'};
  let prev=0,h=0,clip=0,power=0,buf=[],env=[],bins=Array(256).fill(0);
  for(let i=0;i<pcm.length;i++){
    const x=pcm[i]/32768;
    if(Math.abs(x)>.99)clip++;
    h=.962*(h+x-prev);prev=x;power+=h*h;buf.push(h);
    if(buf.length===512){
      const spec=spectrum(buf);spec.forEach((v,j)=>bins[j]+=v);
      buf=buf.slice(256);
    }
    if(i%160===159){env.push(Math.sqrt(power/160));power=0}
  }
  if(clip/pcm.length>.001)return {issue:'Audio clipping'};
  if(rms(env)<.00002)return {issue:'Audio silent or disconnected'};
  const band=bins.slice(4,129),max=Math.max(...band);
  if(!max)return {issue:'No usable audio band'};
  return {env,bins:band.map(x=>10*Math.log10(1e-9+x/max)),features:{
    peak_hz:(band.indexOf(max)+4)*31.25,level_dbfs:20*Math.log10(rms(env))}};
}
function simulated(fault=false){
  const rows=[],pcm=[];
  let seed=42;
  const noise=()=>((seed=seed*16807%2147483647)/2147483647-.5);
  for(let i=0;i<1500;i++){
    const u=i/100-2,phase=u*Math.PI*2/2.4,active=u>0&&u<12;
    const ang=active?34*(1-Math.cos(phase)):0;
    const g=active?34*2*Math.PI/2.4*Math.sin(phase):0;
    if(!fault||i<670||i>=675)rows.push([i,10*i,noise()*.01,0,9.807,0,noise()*.1,0,-9.807*Math.sin(ang*rad),0,9.807*Math.cos(ang*rad),0,g,0]);
    for(let j=0;j<160;j++)pcm.push(Math.round(noise()*50+Math.sin(2*Math.PI*625*(i*160+j)/16000)*(80+Math.abs(g)*19)));
  }
  return {rows,pcm:fault?[]:pcm,flags:0,source:'Synthetic'};
}
if(typeof module!=='undefined')module.exports={header,parseCSV,crc16,Decoder,analyze,acoustic,simulated};
