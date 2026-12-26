"use strict";
const header=['sample','timestamp_ms',...['thigh','shin'].flatMap(s=>['ax','ay','az','gx','gy','gz'].map(k=>s+'_'+k))];
const mean=a=>a.reduce((v,x)=>v+x,0)/a.length;
const rms=a=>Math.sqrt(mean(a.map(x=>x*x)));
const rad=Math.PI/180;
const ANALYSIS_VERSION='hinge-pca-2.0';
const THRESHOLDS=Object.freeze({baselineCount:150,rateMin:95,rateMax:105,maxGapMs:20,
 baselineAccelTolerance:1.3,baselineGyroMax:6,axisShareMin:.8,calibrationShareMin:.95,
 calibrationGyroRmsMin:15,calibrationCorrelationMin:.9,calibrationGravityAxisMax:.25,
 maxAccelNorm:19.62,maxRelativeAngle:175,endQuietSamples:75,endGyroBiasMax:6,
 saturationAccel:39,saturationGyro:498,minRelativeSpeed:5,minExcursion:8,
 fusionAccelTolerance:1.2,fusionTimeConstant:.48,cycleOutDeg:20,cycleReturnDeg:8,minCycleSeconds:.35});
const dot3=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
const norm3=a=>Math.hypot(...a);
const unit3=a=>{const n=norm3(a);if(n<1e-8)throw Error('Degenerate calibration axis');return a.map(x=>x/n)};
const cross3=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
function principal(samples){
 const cov=Array.from({length:3},(_,i)=>Array.from({length:3},(_,j)=>mean(samples.map(v=>v[i]*v[j]))));
 const trace=cov.reduce((v,r,i)=>v+r[i],0);
 if(trace<1e-8)throw Error('No calibration movement');
 // Start at largest diagonal to avoid a zero projection on the dominant eigenvector.
 let k=cov.map((r,i)=>r[i]).indexOf(Math.max(...cov.map((r,i)=>r[i])));
 let u=[0,0,0];u[k]=1;
 for(let i=0;i<60;i++)u=unit3(cov.map(r=>dot3(r,u)));
 return {axis:u,share:dot3(u,cov.map(r=>dot3(r,u)))/trace,rms:Math.sqrt(trace)};
}
// Stand still, then swing the locked hinge assembly together about its hinge axis.
// Both sensors must move in the same physical direction; no independent flexion here.
function calibrate(rows,flags=0){
 if(flags&23||rows.length<400||rows.length>12000)throw Error('Use an intact calibration recording of at least four seconds');
 if(rows.some((r,i)=>r.length!==14||!r.every(Number.isFinite)||(i&&(r[0]!==rows[i-1][0]+1||r[1]<=rows[i-1][1]||r[1]-rows[i-1][1]>THRESHOLDS.maxGapMs))))throw Error('Calibration timing or data gap');
 const rate=(rows.length-1)*1000/(rows.at(-1)[1]-rows[0][1]);
 if(!Number.isFinite(rate)||rate<THRESHOLDS.rateMin||rate>THRESHOLDS.rateMax)throw Error('Calibration sampling rate');
 const axes=[2,8].map(j=>{
  const base=rows.slice(0,150);
  if(base.some(r=>Math.abs(norm3(r.slice(j,j+3))-9.80665)>1.3||norm3(r.slice(j+3,j+6))>6))throw Error('Calibration: hold both sensors still initially');
  if(rows.some(r=>r.slice(j+3,j+6).some(v=>Math.abs(v)>498)||norm3(r.slice(j,j+3))>THRESHOLDS.maxAccelNorm))throw Error('Calibration saturation or impact');
  const bias=Array.from({length:3},(_,k)=>mean(base.map(r=>r[j+3+k])));
  const g=rows.slice(150).map(r=>r.slice(j+3,j+6).map((v,k)=>v-bias[k]));
  const avg=[0,1,2].map(k=>mean(g.map(w=>w[k])));
  const centered=g.map(v=>v.map((x,k)=>x-avg[k]));
  const p=principal(centered);
  if(p.share<THRESHOLDS.calibrationShareMin||p.rms<THRESHOLDS.calibrationGyroRmsMin)throw Error('Calibration: swing BOTH sensors in a single plane');
  const gravity=unit3(Array.from({length:3},(_,k)=>mean(base.map(r=>r[j+k]))));
  if(Math.abs(dot3(gravity,p.axis))>THRESHOLDS.calibrationGravityAxisMax)throw Error('Calibration: hinge axis must be near horizontal');
  return {...p,gravity,signal:centered.map(v=>dot3(v,p.axis))};
 });
 const [a,b]=axes, corr=dot3(a.signal,b.signal)/(norm3(a.signal)*norm3(b.signal));
 if(Math.abs(corr)<THRESHOLDS.calibrationCorrelationMin)throw Error('Calibration: lock hinge and swing sensors together');
 if(corr<0)b.axis=b.axis.map(v=>-v);
 // PCA sign is arbitrary; standardize both together from first dominant swing.
 const first=a.signal.find(v=>Math.abs(v)>15);if(first<0)for(const x of axes)x.axis=x.axis.map(v=>-v);
 return {version:ANALYSIS_VERSION,rate,correlation:Math.abs(corr),frames:axes.map(({axis,gravity,share,rms})=>{
  const x=unit3(cross3(axis,gravity)),z=cross3(x,axis);
  return {basis:[x,axis,z],share,rms};
 })};
}
function calibratedRows(rows,cal){
 if(cal?.version!==ANALYSIS_VERSION||cal.frames?.length!==2)throw Error('Current two-sensor calibration required');
 if(cal.frames.some(f=>f.basis?.length!==3||f.basis.some(v=>v.length!==3||!v.every(Number.isFinite)||Math.abs(norm3(v)-1)>1e-5)||Math.abs(dot3(f.basis[0],f.basis[1]))>1e-5||dot3(cross3(f.basis[0],f.basis[1]),f.basis[2])<.99999))throw Error('Invalid calibration basis');
 return rows.map(r=>[...r.slice(0,2),...cal.frames.flatMap((f,i)=>[2+i*6,5+i*6].flatMap(j=>f.basis.map(v=>dot3(v,r.slice(j,j+3)))))]);
}
function analyzeCalibrated(rows,flags,cal){
 const projected=calibratedRows(rows,cal),r=analyze(projected,flags);
 if(rows.some(row=>[2,8].some(j=>norm3(row.slice(j,j+3))>THRESHOLDS.maxAccelNorm)))r.issues.push('Impact or excessive acceleration');
 // Check each moving sensor separately; common off-axis motion can cancel in the difference.
 for(const j of [2,8]){
  const bias=[3,4,5].map(k=>mean(projected.slice(0,150).map(row=>row[j+k])));
  const e=[0,1,2].map(k=>mean(projected.slice(150).map(row=>(row[j+3+k]-bias[k])**2)));
  const total=e.reduce((a,b)=>a+b,0);
  const end=projected.slice(-THRESHOLDS.endQuietSamples);
  if(norm3([0,1,2].map(k=>mean(end.map(row=>row[j+3+k]-bias[k]))))>THRESHOLDS.endGyroBiasMax ||
     Math.sqrt(mean(end.map(row=>norm3(row.slice(j+3,j+6).map((v,k)=>v-bias[k]))**2)))>THRESHOLDS.endGyroBiasMax)
     r.issues.push('End pose moving or gyro bias changed; finish with one second still');
  if(total>25&&e[1]/total<THRESHOLDS.axisShareMin)r.issues.push('Individual sensor off hinge axis');
 }
 if(r.issues.length){r.angle=[];r.features=null;r.cycles=[]}
 return r;
}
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
      emit([u(4),this.t,...Array.from({length:12},(_,i)=>s(14+i*2)*(i%6<3?9.80665/8192:1/65.5))],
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
if(typeof module!=='undefined')module.exports={header,parseCSV,crc16,Decoder,analyze,acoustic,simulated,calibrate,calibratedRows,analyzeCalibrated,ANALYSIS_VERSION,THRESHOLDS};
