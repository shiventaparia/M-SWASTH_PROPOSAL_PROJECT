'use strict';
// Deterministic synthetic rigid hinge. This is not empirical patient/device evidence.
const {calibrate,analyzeCalibrated,THRESHOLDS}=require('../analysis');
const assert=require('node:assert/strict'),fs=require('node:fs');
const rad=Math.PI/180, g=9.80665;
function rotation(v,deg,axis){
 const a=deg*rad,c=Math.cos(a),s=Math.sin(a),d=v.reduce((a,b,i)=>a+b*axis[i],0);
 const x=[axis[1]*v[2]-axis[2]*v[1],axis[2]*v[0]-axis[0]*v[2],axis[0]*v[1]-axis[1]*v[0]];
 return v.map((p,i)=>p*c+x[i]*s+axis[i]*d*(1-c));
}
const unit=v=>v.map(x=>x/Math.hypot(...v));
function mountAxes(seed){
 let state=seed;
 const rand=()=>((state=state*16807%2147483647)/2147483647-.5)*2;
 return [0,1].map(()=>unit([rand(),rand(),rand()]));
}
function fixture({mount=0,axes=mountAxes(7),remount=0,slip=0,axis='cross',
 drift=0,noise=0,impact=0,drops=0,speed=1,calibration=false,seed=42}={}){
 let rows=[],truth=[];
 const rand=()=>((seed=seed*16807%2147483647)/2147483647-.5)*2;
 const duration=calibration?9:2+12/speed+1;
 for(let i=0;i<Math.round(duration*100);i++){
  const t=i/100,u=t-2,active=u>0&&u<(calibration?6:12/speed),omega=2*Math.PI/(calibration?2:2.4/speed);
  const ang=active?34*(1-Math.cos(u*omega)):0,vel=active?34*omega*Math.sin(u*omega):0;
  // Smooth one-way slippage over a half second near the middle of measurement.
  const q=Math.max(0,Math.min(1,(t-(2+6/speed))/.5));
  const slipAngle=calibration?0:slip*(.5-.5*Math.cos(Math.PI*q));
  const slipRate=calibration?0:slip*Math.PI*Math.sin(Math.PI*q); // deg/s
  const values=[0,1].flatMap(k=>{
   const a=calibration||k?ang:0,v=calibration||k?vel:0;
   let acc=[-g*Math.sin(a*rad),0,g*Math.cos(a*rad)],gyro=[0,v+(calibration?0:k*drift*Math.max(0,u)/Math.max(1,duration-2)),0];
   if(!calibration&&k&&i===450)acc[0]+=impact*g;
   acc=acc.map(x=>x+(noise*.12+.001)*rand());gyro=gyro.map(x=>x+(noise+.01)*rand());
   const base=x=>rotation(x,k?-mount:mount,axes[k]);
   const turnAxis=base(axis==='hinge'?[0,1,0]:[1,0,0]);
   // Positive coordinate rotation corresponds to negative relative sensor angular velocity.
   const turn=x=>rotation(base(x),k?remount+slipAngle:0,turnAxis);
   const aa=turn(acc),gg=turn(gyro).map((v,i)=>v-(k?slipRate*turnAxis[i]:0));
   return [...aa,...gg];
  });
  if(!calibration&&drops&&i>=350&&i<350+drops)continue;
  rows.push([i,i*10,...values]);truth.push(calibration?0:ang);
 }
 return {rows,truth};
}
function run(opts={}){
 const seed=opts.seed??42,axes=mountAxes(seed),mount=opts.mount??0;
 // The physical mounting is shared only for stable-mount controls. Calibration/test
 // samples have independent noise, and remount/slip perturbations are measurement-only
 // unless explicit recalibration is selected.
 const cal=calibrate(fixture({mount,axes,remount:opts.recalibrate?opts.remount:0,
  axis:opts.axis,noise:opts.noise,calibration:true,seed:seed+100003}).rows,8);
 const {rows,truth}=fixture({...opts,mount,axes,seed});
 const r=analyzeCalibrated(rows,8,cal);
 // Ground truth sign is predetermined by the positive first locked calibration swing.
 // Never flip a test prediction to minimize error or choose the larger excursion.
 const errors=r.angle.map((a,i)=>a-truth[i]);
 return {accepted:!!r.features,mae:errors.length?errors.reduce((s,v)=>s+Math.abs(v),0)/errors.length:null,
  max_error:errors.length?Math.max(...errors.map(Math.abs)):null,issues:r.issues};
}
const sweeps=[
 ['stable_mount_control',[0,10,20,45,60,90],level=>({mount:level})],
 ['stale_remount_cross_axis',[0,5,10,15,20,30,45,60,90],level=>({mount:30,remount:level})],
 ['recalibrated_remount_control',[0,10,30,60,90],level=>({mount:30,remount:level,recalibrate:true})],
 ['stale_remount_hinge_axis',[0,10,30,60,90],level=>({mount:30,remount:level,axis:'hinge'})],
 ['dynamic_slip_cross_axis',[0,5,10,15,20,30,45],level=>({mount:30,slip:level})],
 ['dynamic_slip_hinge_axis',[0,5,10,15,20,30,45],level=>({mount:30,slip:level,axis:'hinge'})],
 ['drift',[0,1,3,6,12,24,40],level=>({drift:level})],
 ['noise',[0,1,3,6,10,20],level=>({noise:level})],
 ['impact',[0,.5,1,2,3,4],level=>({impact:level})],
 ['drops',[0,1,2,5,20],level=>({drops:level})],
 ['speed',[.25,.5,1,1.5,2,3,5],level=>({speed:level})],
];
function sweep(){
 const results=[];
 for(const [factor,levels,options] of sweeps)for(const level of levels){
  const trials=[];for(const seed of [7,42,91]){
   try{trials.push(run({...options(level),seed}))}catch(e){trials.push({accepted:false,mae:null,max_error:null,issues:[e.message]})}
  }
  const valid=trials.filter(t=>t.accepted);
  results.push({factor,level,accepted:valid.length,trials:trials.length,mae:valid.length?valid.reduce((s,t)=>s+t.mae,0)/valid.length:null,
   max_error:valid.length?Math.max(...valid.map(t=>t.max_error)):null,issues:[...new Set(trials.flatMap(t=>t.issues))]});
 }
 return results;
}
if(require.main===module){
 const results=sweep();
 const stable=run({mount:60}),stale=run({mount:30,remount:60}),remounted=run({mount:30,remount:60,recalibrate:true});
 assert(stable.accepted&&stable.mae<1);
 assert(!stale.accepted);
 assert(remounted.accepted&&remounted.mae<1);
 // A small hinge-axis slip can evade axis-share gates. Assert the simulation really
 // perturbs the signal, not that the current algorithm magically rejects everything.
 const slip=run({mount:30,slip:10,axis:'hinge'});
 assert(!slip.accepted||slip.max_error>stable.max_error+2);
 assert(!run({drops:1}).accepted);
 assert(!run({impact:4}).accepted);
 assert(!run({drift:12}).accepted);
 assert(run({drift:3}).accepted);
 assert.throws(()=>calibrate(fixture({calibration:false}).rows,8),/BOTH|calibration/);
 if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify({thresholds:THRESHOLDS,results},null,2));
 console.log('Independent calibration, stable mount, stale remount, dynamic slip and deterministic stress checks passed');
}
module.exports={fixture,run,sweep,mountAxes};
