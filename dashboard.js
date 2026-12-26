const $=id=>document.getElementById(id),put=(id,x)=>$(id).textContent=String(x);
function serialReady(){
 const ready=location.protocol==='http:'&&location.hostname==='127.0.0.1'&&!!navigator.serial;
 put('serialhelp',ready?'Browser ready. Plug in the ESP32 with a USB data cable and close Arduino Serial Monitor.':
   'To capture from an ESP32, launch KneeMotion locally and open the printed 127.0.0.1 address in desktop Chrome or Edge. Demo and file import still work.');
 $('start').disabled=!ready;
 return ready;
}
let current,result,sound,reference,reader,recording=false,activeCalibration=null;
function calibrationStatus(){
 put('calstatus',activeCalibration?'Calibration ready • both sensors must remain mounted. '+activeCalibration.created_at:
 'No active calibration. Record two to three locked, whole-assembly swings after the quiet baseline. Fixed-Y fixture mode is explicit.');
}
function trace(d,mode,cal){
 const prior=d.provenance;
 return {schema:2,recorded_at:prior?.recorded_at??null,firmware:prior?.firmware??null,
  analyzed_at:new Date().toISOString(),analysis_version:ANALYSIS_VERSION,mode,
  thresholds:{...THRESHOLDS},calibration:cal??null,original_analysis:prior?.original_analysis??prior?.analysis_version??null};
}

function chart(id,values,step,start,color,unit,empty){
 const c=$(id),w=c.clientWidth,h=c.clientHeight,d=window.devicePixelRatio||1;
 c.width=w*d;c.height=h*d;
 const g=c.getContext('2d');g.scale(d,d);g.font='12px system-ui';g.fillStyle='#466177';
 if(!values.length){g.fillText(empty,12,h/2);return}
 let lo=Math.min(...values),hi=Math.max(...values);
 if(id==='motion'){lo=Math.floor(Math.min(lo,0)/10)*10;hi=Math.ceil(Math.max(hi,0)/10)*10}
 if(id==='audio')lo=0;
 if(hi===lo)hi=lo+1;
 const x=i=>50+i/(values.length-1)*(w-78),y=v=>16+(hi-v)/(hi-lo)*(h-48);
 g.strokeStyle='#dce6eb';g.textAlign='right';
 for(let i=0;i<=4;i++){
  const v=lo+(hi-lo)*i/4;
  g.beginPath();g.moveTo(50,y(v));g.lineTo(w-28,y(v));g.stroke();
  g.fillText(v.toFixed(id==='audio'?3:0),43,y(v)+4);
 }
 g.textAlign='center';
 for(let i=0;i<=4;i++){let k=(values.length-1)*i/4;g.fillText((start+k*step).toFixed(unit==='s'?1:0)+unit,x(k),h-8)}
 g.beginPath();values.forEach((v,i)=>g.lineTo(x(i),y(v)));g.strokeStyle=color;g.lineWidth=2;g.stroke();
 g.lineTo(x(values.length-1),h-32);g.lineTo(50,h-32);g.closePath();g.fillStyle=color+'15';g.fill();
}
function draw(){
 if(!result)return;
 chart('motion',result.angle,result.t.at(-1)/(result.t.length-1),0,'#007d72','s','Motion withheld pending quality review');
 chart('audio',sound.env||[],.01,0,'#2868b9','s',sound.issue);
 chart('spec',sound.bins||[],31.25,125,'#8853af',' Hz',sound.issue);
}
function compare(){
 let text='';
 if(reference){
   text='Reference: '+reference.source+' / '+reference.features.excursion_deg.toFixed(1)+'°';
   if(result.features&&reference.mode===current.provenance.mode)text+='    •    Excursion change: '+(result.features.excursion_deg-reference.features.excursion_deg).toFixed(1)+'°    •    Cycle difference: '+(result.features.cycles-reference.features.cycles);
 }
 put('history',text);
 put('reportcompare',text||'No pinned recording. Compare only runs collected using the same rig and protocol.');
}
function showStatus(s,bad=false){put('status',s);$('status').className=bad?'warn':''}
let localModel=null;
function featureRecord(){
 if(!current||!result?.features)throw Error('Signal quality review required.');
 return {protocol:featureProtocol(current.provenance.mode),source:current.source,
  provenance:current.provenance,...result.features,...sound.features};
}

function updateML(){
 if(!current)return;
 const model=localModel;
 put('margin','Withheld');put('interpret','');
 try{
  if(!result?.features)throw Error('Signal quality review required.');
  if(!model)throw Error('No knee model loaded. Motion and sound analysis work independently. See RESEARCH.md for training.');
  const record=featureRecord();
  validateFeatureRecord(record);
  if(model.protocol!==record.protocol)throw Error('Model protocol '+model.protocol+' does not match recording '+record.protocol+'.');
  const margin=infer(model,record.protocol,record);
  put('margin',(current.source.includes('Synthetic')?'Simulated input • ':'')+'Model margin '+margin.toFixed(3));
  put('interpret','Local model ('+record.protocol+'). Positive values lean toward reference label 1. Research only. No device validation.');
 }catch(e){put('interpret',e.message)}
}
$('uploadmodel').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;
 try{
   if(file.size>50000)throw Error('File too large.');
   const m=JSON.parse(await file.text());checkModel(m,m.protocol);localModel=m;updateML();
 }catch(err){localModel=null;updateML();put('live',err.message)}
 e.target.value='';
};
$('unload').onclick=()=>{localModel=null;updateML()};
function invalidate(message){
 put('margin','Withheld');put('interpret',message);
 $('print').disabled=true;$('features').disabled=true;
 $('kneepanel').hidden=true;
 current=null;result=null;sound=null;
 $('csv').disabled=true;$('save').disabled=true;
 put('origin','No active recording');put('meta','');showStatus(message,true);
}
function show(d){
 if(!Number.isInteger(d.flags)||d.flags<0||d.flags>31)throw Error('Only thigh and shin recordings are supported.');
 $('print').disabled=false;$('save').disabled=false;put('live','');
 const synthetic=d.source.includes('Synthetic');
 const cal=d.provenance?.calibration??(synthetic||d.provenance?.mode==='fixed-y'?null:activeCalibration);
 const mode=cal?'pca':synthetic||d.provenance?.mode==='fixed-y'||$('legacy').checked?'fixed-y':'uncalibrated';
 let r=mode==='pca'?analyzeCalibrated(d.rows,d.flags,cal):analyze(d.rows,d.flags);
 if(mode==='uncalibrated'){r.issues.push('Calibration required (or explicitly select fixed-Y fixture mode)');r.features=null;r.angle=[];r.cycles=[]}
 d.provenance=trace(d,mode,cal);
 const a=(d.flags&16)?{issue:"Damaged serial frame"}:acoustic(d.pcm,d.flags);
 $('kneepanel').hidden=false;current=d;result=r;sound=a;$('csv').disabled=!!(d.flags&23);
 const f=r.features;
 put('reportprotocol',mode==='uncalibrated'?'Uncalibrated':featureProtocol(mode));
 put('reportsource',d.source+' • '+d.rows.length+' samples • '+r.t.at(-1).toFixed(2)+' s');
 put('reporttrace',JSON.stringify(d.provenance));
 put('reportquality',f?'Motion quality checks passed.':'Measurements withheld: '+r.issues.join(' / '));
 put('reportmotion',f?f.excursion_deg.toFixed(1)+'° excursion • '+f.peak_relative_dps.toFixed(1)+'°/s peak speed • '+f.cycles+' completed cycles'+
   (f.five_cycles_s?' • First five cycles: '+f.five_cycles_s.toFixed(2)+' s':''):'None reported.');
 put('origin',d.source);put('meta',d.provenance.mode+' • '+(d.provenance.firmware||'firmware unknown')+' • '+d.rows.length+' samples   /   '+r.t.at(-1).toFixed(2)+' s   /   '+(Number.isFinite(r.rate)?r.rate.toFixed(1):'—')+' Hz');
 showStatus(f?'Motion checks passed. '+(a.issue||'Audio available for exploration.'):'Review recording • '+r.issues.join(' / '),!f||!!(d.pcm.length&&a.issue));
 put('rom',f?f.excursion_deg.toFixed(1)+'°':'—');put('speed',f?f.peak_relative_dps.toFixed(1)+'°/s':'—');
 put('count',f?f.cycles:'—');put('five',f?.five_cycles_s?f.five_cycles_s.toFixed(2)+' s':'—');
 put('consistency',f?'Hinge-axis share '+f.hinge_axis_percent.toFixed(1)+'%'+(f.cycle_duration_cv_pct===null?'':' • Cycle time variation '+f.cycle_duration_cv_pct.toFixed(1)+'%'):'');
 put('cyclelist',f?f.cycle_times_s.slice(0,10).map((v,i)=>'#'+(i+1)+'   '+v.toFixed(2)+' s, '+f.cycle_peaks_deg[i].toFixed(1)+'°').join('    /    '):'');
 put('peak',a.features?a.features.peak_hz.toFixed(1)+' Hz peak':'');put('level',a.features?a.features.level_dbfs.toFixed(1)+' dBFS':'');
 $('features').disabled=$('pin').disabled=!f;draw();compare();updateML();
}
$('calibrate').onclick=()=>{
 try{
  if(!current||current.source.includes('Synthetic'))throw Error('Select a non-synthetic locked-hinge calibration recording');
  activeCalibration={...calibrate(current.rows,current.flags),created_at:new Date().toISOString(),
    source:current.source,recorded_at:current.provenance?.recorded_at,firmware:current.provenance?.firmware};
  $('legacy').checked=false;calibrationStatus();put('live','Calibration saved in memory. Capture separate movement without remounting.');
 }catch(e){activeCalibration=null;calibrationStatus();put('live',e.message)}
};
$('resetcal').onclick=()=>{activeCalibration=null;calibrationStatus()};
$('legacy').onchange=()=>{if($('legacy').checked)activeCalibration=null;calibrationStatus()};
function download(name,text){
 let link=document.createElement('a');link.href=URL.createObjectURL(new Blob([text],{type:'application/octet-stream'}));
 link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
$('print').onclick=()=>window.print();
$('csv').onclick=()=>download('motion.csv',[header,...current.rows].map(r=>r.join(',')).join('\n'));
$('save').onclick=()=>{if(!current.pcm.length||confirm("This file contains raw microphone samples. Save locally?"))download('session.json',JSON.stringify(current))};
$('features').onclick=()=>download('features.json',JSON.stringify(featureRecord(),null,2));
$('pin').onclick=()=>{reference={features:result.features,source:current.source,mode:current.provenance.mode};compare()};
$('clear').onclick=()=>{reference=null;compare()};
$('demo').onclick=()=>show(simulated());
$('fault').onclick=()=>show(simulated(true));
$('file').onchange=async e=>{
 const f=e.target.files[0];if(!f)return;
 try{
  if(f.size>24000000)throw Error('File too large');
  const str=await f.text();
  if(f.name.toLowerCase().endsWith('.csv'))show({rows:parseCSV(str),pcm:[],source:'Imported CSV • origin unverified',flags:0});
  else{
   const d=JSON.parse(str);
   if(!Array.isArray(d.rows)||!Array.isArray(d.pcm)||!Number.isInteger(d.flags)||d.rows.some(x=>!Array.isArray(x)||x.length!==14||!x.every(v=>Number.isFinite(v)&&Math.abs(v)<1e12))||(d.pcm.length&&d.pcm.length!==160*d.rows.length)||d.pcm.some(x=>!Number.isInteger(x)||Math.abs(x)>32768))throw Error("Invalid recording");
   d.source=String(d.source).includes('Synthetic')?'Synthetic • reopened':'Reopened session • origin unverified';show(d);
  }
  put('live','');
 }catch(ex){invalidate('Open failed. '+ex.message)}
 e.target.value='';
};
window.onresize=draw;window.onbeforeprint=draw;window.onafterprint=draw;
