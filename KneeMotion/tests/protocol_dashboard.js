// Dashboard -> exported feature JSON -> trainer -> dashboard inference.
// All recordings here are generated mock ESP32 input, never physical evidence.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const a=require('../analysis'),s=require('../screening'),{fixture,mountAxes}=require('./stress');
const ui={},downloads=[];
const context={...a,...s,location:{protocol:'file:',hostname:''},navigator:{},window:{devicePixelRatio:1},
 document:{getElementById(id){return ui[id]??={clientWidth:600,clientHeight:180,
 getContext:()=>new Proxy({},{get:()=>()=>{}})}}},console,confirm:()=>true,setTimeout};
vm.createContext(context);
vm.runInContext(fs.readFileSync('dashboard.js','utf8'),context);
context.capture=(name,json)=>downloads.push({name,json:JSON.parse(json)});
vm.runInContext('download=capture',context);
const firmware='kneemotion-km2-usb-v3',calAt='2026-01-01T00:00:00Z',measAt='2026-01-01T00:01:00Z';
function session(protocol,i){
 const pca=protocol==='hinge5-pca-v2',mount=pca?30+i*2:0,axes=mountAxes(7+i);
 const {rows}=fixture({mount,axes,speed:.8+i*.035,seed:i+7});
 const pcm=Array.from({length:rows.length*160},(_,i)=>Math.round(1200*Math.sin(2*Math.PI*625*i/16000)));
 const calibration=pca?{...a.calibrate(fixture({mount,axes,calibration:true,seed:1007+i}).rows,8),
  created_at:calAt,recorded_at:calAt,source:'ESP32 bench recording',firmware}:null;
 return {rows,pcm,flags:0,source:'ESP32 bench recording',provenance:{mode:pca?'pca':'fixed-y',calibration,recorded_at:measAt,firmware}};
}
function show(d){context.input=d;vm.runInContext('show(input)',context)}
function getFeatures(){ui.features.onclick();return downloads.at(-1).json}
if(process.argv[2]==='export'){
 const data=[];
 for(const protocol of ['hinge5-v1','hinge5-pca-v2'])for(let i=0;i<12;i++){
  show(session(protocol,i));assert.equal(ui.count.textContent,'5');assert(!ui.features.disabled);
  const x=getFeatures();assert.equal(x.protocol,protocol);s.validateFeatureRecord(x);data.push(x);
 }
 console.log(JSON.stringify(data));
}else{
 const model=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),other=model.protocol==='hinge5-v1'?'hinge5-pca-v2':'hinge5-v1';
 (async()=>{
  show(session(model.protocol,5));
  await ui.uploadmodel.onchange({target:{files:[{size:JSON.stringify(model).length,text:async()=>JSON.stringify(model)}],value:''}});
  const f=getFeatures(),expected=s.infer(model,model.protocol,f);
  assert.equal(ui.reportprotocol.textContent,model.protocol);
  assert.equal(ui.margin.textContent,'Model margin '+expected.toFixed(3));
  show(session(other,5));assert.equal(ui.margin.textContent,'Withheld');assert.match(ui.interpret.textContent,/does not match/);
  const replay=session(model.protocol,5);replay.source='Reopened session • origin unverified';show(replay);
  assert.equal(ui.margin.textContent,'Withheld');
  const bad=session(model.protocol,5);bad.flags=1;show(bad);assert.equal(ui.margin.textContent,'Withheld');assert(ui.features.disabled);
  const demo=a.simulated();show(demo);assert.equal(ui.margin.textContent,'Withheld');
  if(model.protocol==='hinge5-pca-v2'){
   const stale=session(model.protocol,5);stale.provenance.calibration.firmware='wrong';show(stale);
   assert.equal(ui.margin.textContent,'Withheld');assert.match(ui.interpret.textContent,/matching live calibration/);
   assert.throws(()=>s.checkModel({...model,analysis_version:'older'},model.protocol),/Incompatible/);
  }
  console.log('Dashboard export and matching model scoring passed; mismatched, replay, degraded and synthetic scoring withheld');
 })().catch(e=>{console.error(e);process.exitCode=1});
}
