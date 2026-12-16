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
const ui={},context={...a,...require("../screening"),gaitModel:require("../gait-model"),relativeModel:require("../relative-model"),console,confirm:()=>true,Uint8Array,window:{devicePixelRatio:1},
 document:{getElementById(id){return ui[id]??={clientWidth:600,clientHeight:180,getContext:()=>new Proxy({},{get:()=>()=>{}})}}},
 setInterval,clearInterval,setTimeout};
let reads=0,closed=false;
context.navigator={serial:{requestPort:async()=>({open:async()=>{},close:async()=>{closed=true},
 writable:{getWriter:()=>({write:async()=>{},releaseLock(){}})},
 readable:{getReader:()=>({read:async()=>{if(!reads++)return {value:b};ui.stop.onclick();return {done:true}},
 cancel:async()=>{},releaseLock(){}})}})}};
let script=fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0];
vm.runInNewContext(script,context);
ui.walk.onclick();assert(ui.margin.textContent.includes('Relative margin'));assert(!ui.margin.textContent.includes('withheld'));ui.demo.onclick();assert.equal(ui.count.textContent,'5');ui.pin.onclick();ui.fault.onclick();assert(ui.features.disabled);
ui.demo.onclick();assert(ui.history.textContent.includes('change'));context.document.getElementById('mic').checked=true;
(async()=>{
 await ui.start.onclick();assert(closed);assert.equal(ui.count.textContent,'2');assert.equal(ui.origin.textContent,'ESP32 bench recording');
 assert(ui.peak.textContent.includes('1000'));
 ui.mode.value='feet';ui.mode.onchange();
 const demo=context.footDemo(),data=Buffer.alloc(demo.rows.length*360);
 demo.rows.forEach((row,i)=>{
  const frame=data.subarray(i*360,i*360+360);
  frame.write('KM2!');frame.writeUInt32LE(i,4);frame.writeUInt32LE(i*10000,8);frame.writeUInt16LE(40,12);
  for(const j of [4,10])frame.writeInt16LE(Math.round(row[j]*2048/9.80665),14+2*(j-2));
  frame.writeUInt16LE(a.crc16(frame.subarray(0,358)),358);
 });
 const commands=[];let ready;
 const gate=new Promise(resolve=>{ready=resolve});
 context.navigator.serial.requestPort=async()=>({
  open:async()=>{},close:async()=>{},
  writable:{getWriter:()=>({write:async c=>{commands.push(c[0]);ready()},releaseLock(){}})},
  readable:{getReader:()=>({read:async()=>{await gate;if(!reads++)return {value:data};ui.stop.onclick();return {done:true}},
    cancel:async()=>{},releaseLock(){}})}
 });
 reads=0;await ui.start.onclick();
 assert.equal(commands[0],70);assert.equal(commands.at(-1),88);
 assert(ui.margin.textContent.includes('margin'));
 assert(ui.kneepanel.hidden);ui.fault.onclick();assert.equal(ui.margin.textContent,'Withheld');
 reads=0;
 const packet=data.subarray(3600,3960);
 packet.writeUInt16LE(8,12);
 packet.writeUInt16LE(a.crc16(packet.subarray(0,358)),358);
 await ui.start.onclick();assert.equal(ui.margin.textContent,'Withheld');
 assert(ui.status.textContent.includes('Unexpected sensor mode'));
 assert(ui.print.disabled&&ui.save.disabled);
 ui.walk.onclick();assert(!ui.print.disabled);
 console.log('Simulated dashboard, knee and foot Web Serial capture passed');
})();

const offAxis=structuredClone(d.rows);
for(const row of offAxis) row[11]=row[12];
assert(a.analyze(offAxis).issues.some(x=>x.includes('hinge axis')));
assert.equal(r.features.cycle_times_s.length,5);
assert(r.features.cycle_duration_cv_pct<1);
assert(r.features.cycle_peaks_deg.every(x=>Math.abs(x-68)<1));
console.log('Hinge alignment and cycle repeatability passed');
