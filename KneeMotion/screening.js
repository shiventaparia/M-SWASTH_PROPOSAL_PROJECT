"use strict";
// Browser and Node use the same coefficient-only format. No executable model uploads.
const kneeKeys=['excursion_deg','peak_relative_dps','five_cycles_s'];
const soundKeys=['peak_hz','level_dbfs'];
const supportedProtocols=['hinge5-v1','hinge5-pca-v2'];
const pcaModelVersion='hinge-pca-2.0';
function featureProtocol(mode){
  if(mode==='pca')return supportedProtocols[1];
  if(mode==='fixed-y')return supportedProtocols[0];
  throw Error('Calibration required or select fixed-Y fixture mode.');
}
function validateFeatureRecord(f){
  if(!supportedProtocols.includes(f.protocol)||f.source!=='ESP32 bench recording'||f.cycles!==5)
    throw Error('A fresh five-cycle ESP32 recording is required for a local model.');
  const p=f.provenance||{};
  if(f.protocol===supportedProtocols[0]){
    if(Object.keys(p).length&&p.mode!=='fixed-y')throw Error('Fixed-Y protocol requires fixed-Y measurements.');
    return;
  }
  const c=p.calibration||{},dates=[c.recorded_at,c.created_at,p.recorded_at].map(x=>
    typeof x==='string'&&/T.*(?:Z|[+-]\d{2}:\d{2})$/.test(x)?Date.parse(x):NaN);
  if(p.mode!=='pca'||p.analysis_version!==pcaModelVersion||c.version!==pcaModelVersion||
     c.source!=='ESP32 bench recording'||typeof p.firmware!=='string'||!p.firmware||
     c.firmware!==p.firmware||c.frames?.length!==2||!dates.every(Number.isFinite)||
     dates[0]>dates[1]||dates[1]>dates[2])
    throw Error('PCA requires matching live calibration, firmware, analysis version and timestamps; recalibrate and record again.');
}

function checkModel(m,protocol){
  const names=m.mode==='knee_audio'?[...kneeKeys,...soundKeys]:kneeKeys;
  if(m.schema!==1||m.protocol!==protocol||
     !supportedProtocols.includes(protocol)||(protocol===supportedProtocols[1]&&m.analysis_version!==pcaModelVersion)||!['knee','knee_audio'].includes(m.mode)||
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
if(typeof module!=='undefined')module.exports={infer,checkModel,featureProtocol,validateFeatureRecord};
