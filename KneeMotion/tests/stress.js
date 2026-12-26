'use strict';
// Deterministic rigid hinge stress simulation; not empirical patient/device evidence.
const {calibrate,analyzeCalibrated,THRESHOLDS}=require('../analysis');
const assert=require('node:assert/strict'),fs=require('node:fs');
const rad=Math.PI/180, g=9.80665;
function rotation(v,deg,axis){
 const a=deg*rad,c=Math.cos(a),s=Math.sin(a),d=v.reduce((a,b,i)=>a+b*axis[i],0);
 const x=[axis[1]*v[2]-axis[2]*v[1],axis[2]*v[0]-axis[0]*v[2],axis[0]*v[1]-axis[1]*v[0]];
 return v.map((p,i)=>p*c+x[i]*s+axis[i]*d*(1-c));
}
function fixture({misalignment=0,drift=0,noise=0,impact=0,drops=0,speed=1,calibration=false,seed=42}={}){
 let rows=[],truth=[];
 const rand=()=>((seed=seed*16807%2147483647)/2147483647-.5)*2;
 const duration=calibration?8:2+12/speed+1;
 for(let i=0;i<Math.round(duration*100);i++){
  const t=i/100,u=t-2,active=u>0&&u<(calibration?6:12/speed),omega=2*Math.PI/(calibration?2:2.4/speed);
  const ang=active?34*(1-Math.cos(u*omega)):0,vel=active?34*omega*Math.sin(u*omega):0;
  const values=[0,1].flatMap(k=>{
   const a=calibration||k?ang:0,v=calibration||k?vel:0;
   let acc=[-g*Math.sin(a*rad),0,g*Math.cos(a*rad)],gyro=[0,v+(calibration?0:k*drift*Math.max(0,u)/Math.max(1,duration-2)),0];
   if(!calibration&&k&&i===450)acc[0]+=impact*g;
   acc=acc.map(x=>x+(noise*.12+.001)*rand());gyro=gyro.map(x=>x+(noise+.01)*rand());
   return [acc,gyro].flatMap(x=>rotation(x,k?-misalignment:misalignment,[.6,0,.8]));
  });
  if(!calibration&&drops&&i>=350&&i<350+drops)continue;
  rows.push([i,i*10,...values]);truth.push(calibration?0:ang);
 }
 return {rows,truth};
}
function run(opts){
 const cal=calibrate(fixture({...opts,calibration:true}).rows,8),{rows,truth}=fixture(opts);
 const r=analyzeCalibrated(rows,8,cal);
 const direction=r.angle.length&&Math.max(...r.angle)<-Math.min(...r.angle)?-1:1;
 const errors=r.angle.map((a,i)=>direction*a-truth[i]);
 return {accepted:!!r.features,mae:errors.length?errors.reduce((s,v)=>s+Math.abs(v),0)/errors.length:null,
  max_error:errors.length?Math.max(...errors.map(Math.abs)):null,issues:r.issues};
}
const grid={misalignment:[0,10,20,45,60,90],drift:[0,1,3,6,12,24,40],noise:[0,1,3,6,10,20],impact:[0,.5,1,2,3,4],drops:[0,1,2,5,20],speed:[.25,.5,1,1.5,2,3,5]};
const results=[];
for(const [factor,levels] of Object.entries(grid))for(const level of levels){
 const trials=[];for(const seed of [7,42,91]){
  try{trials.push(run({[factor]:level,seed}))}catch(e){trials.push({accepted:false,mae:null,max_error:null,issues:[e.message]})}
 }
 const valid=trials.filter(t=>t.accepted);
 results.push({factor,level,accepted:valid.length,trials:trials.length,mae:valid.length?valid.reduce((s,t)=>s+t.mae,0)/valid.length:null,
  max_error:valid.length?Math.max(...valid.map(t=>t.max_error)):null,issues:[...new Set(trials.flatMap(t=>t.issues))]});
}
assert(run({misalignment:60}).accepted && run({misalignment:60}).mae<1);
assert(!run({drops:1}).accepted);
assert(!run({impact:4}).accepted);
assert(!run({drift:12}).accepted);
assert(run({drift:3}).accepted);
assert.throws(()=>calibrate(fixture({calibration:false}).rows,8),/BOTH|calibration/);
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify({thresholds:THRESHOLDS,results},null,2));
console.log('PCA rotation and deterministic stress checks passed');
module.exports={fixture,run};
