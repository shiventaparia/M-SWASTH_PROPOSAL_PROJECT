"use strict";
// Browser and Node use the same coefficient-only format. No executable model uploads.
const kneeKeys=['excursion_deg','peak_relative_dps','five_cycles_s'];
const soundKeys=['peak_hz','level_dbfs'];
const footKeys=['0_3','3_6','6_10'].flatMap(b=>['mean_'+b,'difference_'+b]);
const relativeKeys=['share','asymmetry'].flatMap(stat=>['0_3','3_6','6_10'].map(k=>stat+'_'+k));
function normaliseBands(f){
 const raw=footKeys.map(k=>f[k]);
 if(!raw.every(Number.isFinite)||raw.some((v,i)=>i%2?v<0:v<=0))throw Error('Invalid band strengths.');
 const total=raw[0]+raw[2]+raw[4];
 return Object.fromEntries(relativeKeys.map((k,i)=>{
   const j=(i%3)*2;
   return [k,i<3?raw[j]/total:raw[j+1]/raw[j]];
 }));
}
function checkModel(m,protocol){
  const names=protocol==='feet85-v1'?(m.mode==='relative'?relativeKeys:footKeys):m.mode==='knee_audio'?[...kneeKeys,...soundKeys]:kneeKeys;
  if(m.schema!==1||m.protocol!==protocol||
     !(protocol==='feet85-v1'?['feet','relative'].includes(m.mode):['knee','knee_audio'].includes(m.mode))||
     JSON.stringify(m.features)!==JSON.stringify(names)||!Number.isFinite(m.intercept))
    throw Error('Incompatible model or sensor placement.');
  for(const key of ['coef','center','scale','low','high']){
    if(!Array.isArray(m[key])||m[key].length!==names.length||!m[key].every(Number.isFinite))
      throw Error('Invalid model parameters.');
  }
  if(m.scale.some((x,i)=>x<=0||m.low[i]>m.high[i]))throw Error('Invalid calibration.');
}
function infer(m,protocol,f){
  checkModel(m,protocol);
  let margin=m.intercept;
  for(let i=0;i<m.features.length;i++){
    const x=f[m.features[i]];
    if(!Number.isFinite(x))throw Error('Missing input: '+m.features[i]);
    if(x<m.low[i]||x>m.high[i])throw Error('Outside training range: '+m.features[i]);
    margin+=m.coef[i]*(x-m.center[i])/m.scale[i];
  }
  if(!Number.isFinite(margin))throw Error('Invalid model output');
  return margin;
}
// Second-order 20 Hz Butterworth at 100 Hz, odd extension and forward/backward filtering.
function smooth(x){
  const y=[...x.slice(1,10).reverse().map(v=>2*x[0]-v),...x,
    ...x.slice(-10,-1).reverse().map(v=>2*x.at(-1)-v)];
  for(let pass=0;pass<2;pass++){
    let p=.793427916173852*y[0],q=.01075637117031485*y[0];
    for(let i=0;i<y.length;i++){
      const u=y[i],v=.20657208382614792*u+p;
      p=.41314416765229584*u+.3695273773512414*v+q;
      q=.20657208382614792*u-.19581571265583306*v;
      y[i]=v;
    }
    y.reverse();
  }
  return y.slice(9,-9);
}
function loading(samples){
  const n=Math.max(512,2**Math.ceil(Math.log2(samples.length)));
  const real=new Float64Array(n),imag=new Float64Array(n);
  real.set(smooth(samples));
  for(let i=1,j=0;i<n;i++){
    let b=n>>1;while(j&b){j^=b;b>>=1}j^=b;
    if(i<j)[real[i],real[j]]=[real[j],real[i]];
  }
  for(let size=2;size<=n;size*=2){
    for(let j=0;j<size/2;j++){
      const w=-2*Math.PI*j/size,c=Math.cos(w),s=Math.sin(w);
      for(let k=j;k<n;k+=size){
        const l=k+size/2,u=c*real[l]-s*imag[l],v=s*real[l]+c*imag[l];
        real[l]=real[k]-u;imag[l]=imag[k]-v;real[k]+=u;imag[k]+=v;
      }
    }
  }
  return [[0,3],[3,6],[6,10]].map(([low,high])=>{
    let total=0;
    for(let k=Math.floor(low*n/100);k<=Math.floor(high*n/100);k++)
      total+=Math.hypot(real[k],imag[k])*(2/n)*(100*k/n);
    return total;
  });
}
function feet(rows,flags){
  if(flags!==40||rows.length<800||rows.length>6000)throw Error('Require 8–60 s in foot mode with no packet errors.');
  const rate=1000*(rows.length-1)/(rows.at(-1)[1]-rows[0][1]);
  if(!(rate>=99&&rate<=101)||rows.some((r,i)=>r.length!==14||!r.every(Number.isFinite)||r[0]!==i||
      (i&&(r[1]<=rows[i-1][1]||r[1]-rows[i-1][1]>20))))throw Error('Unreliable timing or packet loss.');
  const signals=[2,8].map(j=>rows.map(r=>{
    const v=r.slice(j,j+3);
    if(v.some(x=>Math.abs(x)>15.8*9.80665))throw Error('Accelerometer clipping.');
    return Math.hypot(...v)/9.80665;
  }));
  for(const signal of signals){
    const avg=signal.reduce((s,x)=>s+x,0)/signal.length;
    if(avg<.65||avg>2.5||Math.max(...signal)-Math.min(...signal)<.2)throw Error('Check activity and accelerometer scale.');
  }
  if(signals.every(a=>a.every((v,i)=>v===signals[0][i])))throw Error('Duplicate channels.');
  const [a,b]=signals.map(loading),f={};
  a.forEach((v,i)=>{f[footKeys[2*i]]=(v+b[i])/2;f[footKeys[2*i+1]]=Math.abs(v-b[i])});
  return {features:f,signals,rate};
}
function footDemo(){
  let seed=5;
  function noise(){seed=seed*16807%2147483647;return seed/2147483647-.5}
  const rows=Array.from({length:2000},(_,i)=>{
    const row=[i,i*10];
    for(let side of [0,1]){
      const phase=2*Math.PI*(i/100*(.92+.001*side)+side/2);
      const pulse=Math.max(0,Math.sin(phase))**18;
      const mag=1+(2.2+.65*side)*pulse+.32*Math.cos(2*phase)+(.35+.08*side)*Math.sin(7*phase)+noise()*.68;
      row.push(0,0,9.80665*mag,0,0,0);
    }
    return row;
  });
  return {rows,flags:40,pcm:[],source:'Synthetic • two foot channels'};
}
if(typeof module!=='undefined')module.exports={normaliseBands,feet,footDemo,infer,loading,checkModel};
