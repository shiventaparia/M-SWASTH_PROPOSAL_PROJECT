'use strict';
// Run a predeclared manifest of synchronized IMU + optical reference trials.
// No file downloads or fitting to the reference, and no result for rejected trials.
const fs=require('node:fs'), path=require('node:path'), {parseCSV,calibrate,analyzeCalibrated,ANALYSIS_VERSION,THRESHOLDS}=require('./analysis');
function metrics(errors){
 if(errors.length<2)return null;
 const bias=errors.reduce((s,e)=>s+e,0)/errors.length;
 const sd=Math.sqrt(errors.reduce((s,e)=>s+(e-bias)**2,0)/(errors.length-1));
 return {n:errors.length,mae_deg:errors.reduce((s,e)=>s+Math.abs(e),0)/errors.length,bias_deg:bias,loa_deg:[bias-1.96*sd,bias+1.96*sd]};
}
function evaluate(manifest,base){
 if(!manifest.dataset||!manifest.version||!Array.isArray(manifest.trials)||!manifest.trials.length)throw Error('Dataset identifier, version and trials required');
 const results=[],all=[],people=new Map(),seen=new Set();
 for(const t of manifest.trials){
  if(!t.id||!t.participant||seen.has(t.id)||![1,-1].includes(t.sign)||!Number.isFinite(t.offset_ms)||!t.calibration||t.calibration===t.imu)throw Error('Unique trial, participant, independent calibration, predetermined sign and synchronization offset required');
  seen.add(t.id);
  const read=f=>fs.readFileSync(path.resolve(base,f),'utf8');
  const cal=calibrate(parseCSV(read(t.calibration)),8),rows=parseCSV(read(t.imu)),r=analyzeCalibrated(rows,8,cal);
  if(!r.features){results.push({id:t.id,participant:t.participant,accepted:false,issues:r.issues});continue}
  const lines=read(t.reference).trim().split(/\r?\n/);
  if(lines.shift()!=='timestamp_ms,knee_deg')throw Error('Require optical reference CSV: timestamp_ms,knee_deg');
  const ref=lines.map(l=>l.split(',').map(Number));
  if(ref.length<2||ref.some((v,i)=>v.length!==2||!v.every(Number.isFinite)||(i&&v[0]<=ref[i-1][0])))throw Error('Invalid reference timeline');
  let j=0;const matched=[];
  for(let i=0;i<rows.length;i++){
   const time=rows[i][1]+t.offset_ms;
   while(j+1<ref.length&&ref[j+1][0]<time)j++;
   if(j+1===ref.length||time<ref[j][0]||ref[j+1][0]-ref[j][0]>25)continue;
   const fraction=(time-ref[j][0])/(ref[j+1][0]-ref[j][0]);
   matched.push([i,ref[j][1]+fraction*(ref[j+1][1]-ref[j][1])]);
  }
  if(matched.length<.95*rows.length||matched.filter(([i])=>i<150).length<140){results.push({id:t.id,participant:t.participant,accepted:false,issues:['Insufficient optical overlap or baseline']});continue}
  const baseline=matched.filter(([i])=>i<150).map(x=>x[1]),zero=baseline.reduce((a,b)=>a+b,0)/baseline.length;
  const errors=matched.filter(([i])=>i>=150).map(([i,angle])=>t.sign*r.angle[i]-(angle-zero));
  all.push(...errors);
  if(!people.has(t.participant))people.set(t.participant,[]);
  people.get(t.participant).push(...errors);
  results.push({id:t.id,participant:t.participant,accepted:true,coverage:matched.length/rows.length,...metrics(errors)});
 }
 return {dataset:manifest.dataset,dataset_version:manifest.version,analysis_version:ANALYSIS_VERSION,thresholds:THRESHOLDS,
  note:'Frame-level descriptive Bland-Altman limits; repeated frames are not independent. Not clinical or hardware validation.',
  attempted:results.length,accepted:results.filter(r=>r.accepted).length,participants_attempted:new Set(results.map(r=>r.participant)).size,
  pooled:metrics(all),participant_metrics:[...people].map(([id,e])=>({id,...metrics(e)})),trials:results};
}
if(require.main===module){
 const file=process.argv[2];if(!file)throw Error('Usage: node validate_mocap.js manifest.json');
 console.log(JSON.stringify(evaluate(JSON.parse(fs.readFileSync(file,'utf8')),path.dirname(file)),null,2));
}
module.exports={metrics,evaluate};
