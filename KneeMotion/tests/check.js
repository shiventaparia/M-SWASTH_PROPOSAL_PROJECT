const a=require('../analysis'),assert=require('node:assert/strict'),fs=require('fs'),vm=require('vm');
let d=a.simulated(),r=a.analyze(d.rows);
assert(Math.abs(r.features.excursion_deg-68)<.5);
assert.equal(r.features.cycles,5);
assert.equal(a.acoustic(d.pcm).features.peak_hz,625);
assert(a.acoustic(Array(2048).fill(0)).issue);
assert(a.acoustic(Array(2048).fill(32767)).issue);
assert(a.analyze(a.simulated(true).rows).issues.length);
assert(a.analyze(d.rows,1).issues.length);
assert(a.analyze(d.rows,16).issues.length);
assert(a.acoustic(d.pcm,4).issue);
assert.throws(()=>a.parseCSV('invalid'));
assert.equal(a.parseCSV('startup\n'+fs.readFileSync('examples/steady.csv','utf8')).length,1500);
let bad=structuredClone(d.rows);bad[0][6]=50;assert(!a.analyze(bad).features);
const b=fs.readFileSync(process.argv[2]),dec=new a.Decoder(),rows=[],pcm=[];
for(let k=0;k<b.length;k+=497)dec.push(b.subarray(k,k+497),(x,p)=>{rows.push(x);pcm.push(...p)});
assert.equal(rows.length,800);assert.equal(rows.at(-1)[1],7990);
assert.equal(a.acoustic(pcm).features.peak_hz,1000);
assert.equal(a.analyze(rows).features.cycles,2);
let corrupt=Buffer.from(b);corrupt[999]^=1;
const recover=new a.Decoder();let n=0;
recover.push(corrupt,()=>n++);
assert.equal(n,799);assert.equal(recover.bad,1);
console.log('Motion, audio, CSV, fault handling, C++ frame, CRC, rollover and recovery passed');
// Mock Web Serial with actual C++ packets, and invoke dashboard event handlers.
const ui={},context={location:{protocol:'http:',hostname:'127.0.0.1'},...a,...require("../screening"),console,confirm:()=>true,Uint8Array,window:{devicePixelRatio:1},
 document:{getElementById(id){return ui[id]??={clientWidth:600,clientHeight:180,getContext:()=>new Proxy({},{get:()=>()=>{}})}}},
 setInterval,clearInterval,setTimeout};
let reads=0,closed=false,pending=[],failure=false,commands=[];
context.navigator={serial:{requestPort:async()=>({open:async()=>{},close:async()=>{closed=true},
 writable:{getWriter:()=>({write:async data=>{
 const c=String.fromCharCode(...data);commands.push(c);
 if(c==='V')pending.push(Buffer.from('KM_FW kneemotion-km2-usb-v3\r\n'));
 if(c==='D')pending.push(Buffer.from('KM_IMU 68 0 104 1\r\n'+(failure?'KM_IMU 69 2 -1 0':'KM_IMU 69 0 104 1')+'\r\nKM_DIAG_END\r\n'));
},releaseLock(){}})},
 readable:{getReader:()=>({read:async()=>{if(pending.length)return {value:pending.shift()};if(!reads++)return {value:b};ui.stop.onclick();return {done:true}},
 cancel:async()=>{},releaseLock(){}})}})}};
context.setTimeout=(fn,ms)=>setTimeout(fn,ms===1500?0:ms);context.clearTimeout=clearTimeout;
vm.runInNewContext(fs.readFileSync('dashboard.js','utf8'),context);
vm.runInNewContext(fs.readFileSync('serial.js','utf8'),context);
assert(!ui.start.disabled);assert(ui.serialhelp.textContent.includes('Browser ready'));
ui.demo.onclick();assert.equal(ui.count.textContent,'5');ui.pin.onclick();ui.fault.onclick();assert(ui.features.disabled);
ui.demo.onclick();assert(ui.history.textContent.includes('change'));context.document.getElementById('mic').checked=true;ui.legacy.checked=true;
(async()=>{
 await ui.start.onclick();assert(closed);assert.equal(ui.count.textContent,'2');assert.equal(ui.origin.textContent,'ESP32 bench recording');
 assert(ui.peak.textContent.includes('1000'));assert(ui.reporttrace.textContent.includes('kneemotion-km2-usb-v3'));
 assert(commands.indexOf('V')<commands.indexOf('D')&&commands.indexOf('D')<commands.indexOf('A'));
 failure=true;await ui.start.onclick();assert(ui.status.textContent.includes('0x69'));assert(ui.save.disabled);failure=false;
 // Reject a legacy bilateral packet even when the CRC is valid.
 reads=0;
 const packet=b.subarray(3600,3960);
 packet.writeUInt16LE(40,12);
 packet.writeUInt16LE(a.crc16(packet.subarray(0,358)),358);
 await ui.start.onclick();assert.equal(ui.margin.textContent,'Withheld');
 assert(ui.status.textContent.includes('Unexpected sensor mode'));
 assert(ui.print.disabled&&ui.save.disabled);
 ui.demo.onclick();assert(!ui.print.disabled);
 assert.throws(()=>vm.runInNewContext('show({...simulated(),flags:40})',context),/Only thigh/);
 console.log('Single-leg serial capture and incompatible recording rejection passed');
})();

const offAxis=structuredClone(d.rows);
for(const row of offAxis) row[11]=row[12];
assert(a.analyze(offAxis).issues.some(x=>x.includes('hinge axis')));
assert.equal(r.features.cycle_times_s.length,5);
assert(r.features.cycle_duration_cv_pct<1);
assert(r.features.cycle_peaks_deg.every(x=>Math.abs(x-68)<1));
console.log('Hinge alignment and cycle repeatability passed');
