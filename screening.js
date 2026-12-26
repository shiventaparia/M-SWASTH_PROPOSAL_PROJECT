"use strict";
// Browser and Node use the same coefficient-only format. No executable model uploads.
const kneeKeys=['excursion_deg','peak_relative_dps','five_cycles_s'];
const soundKeys=['peak_hz','level_dbfs'];
function checkModel(m,protocol){
  const names=m.mode==='knee_audio'?[...kneeKeys,...soundKeys]:kneeKeys;
  if(m.schema!==1||m.protocol!==protocol||
     protocol!=='hinge5-v1'||!['knee','knee_audio'].includes(m.mode)||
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
if(typeof module!=='undefined')module.exports={infer,checkModel};
