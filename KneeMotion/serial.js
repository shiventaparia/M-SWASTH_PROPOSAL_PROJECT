$('stop').onclick=()=>{recording=false;reader?.cancel()};
$('start').onclick=async()=>{
 let port,writer,timer,timeout,stalled=false;
 const d={rows:[],pcm:[],source:'ESP32 bench recording',flags:0,provenance:{recorded_at:null,firmware:null}},decoder=new Decoder(),mic=$('mic').checked;
 try{
  if(!serialReady())return;
  $('start').disabled=true;port=await navigator.serial.requestPort();
  await port.open({baudRate:921600,bufferSize:65536});writer=port.writable.getWriter();reader=port.readable.getReader();
  invalidate('New recording in progress. Model output paused.');
  recording=true;$('stop').disabled=false;
  for(const id of ['mic','demo','fault','file','calibrate','resetcal','legacy'])$(id).disabled=true;
  put('live','Waiting for board…');
  let last=Date.now();
  const send=c=>writer.write(Uint8Array.of(c.charCodeAt(0)));
  // No streaming until version + both sensor diagnostics are confirmed.
  await new Promise(resolve=>setTimeout(resolve,1500));
  await send('X');await send('V');
  let lineBuffer='',lines=[];
  async function nextLine(){
    while(!lines.length){
      const {value,done}=await reader.read();if(done)throw Error('USB diagnostics timed out');
      for(const byte of value){
        if(byte===10){lines.push(lineBuffer.trim());lineBuffer=''}
        else if(byte>=32&&byte<=126&&lineBuffer.length<160)lineBuffer+=String.fromCharCode(byte);
      }
    }
    return lines.shift();
  }
  let marker;
  const diagTimeout=setTimeout(()=>reader?.cancel(),8000);
  try{
    do{marker=await nextLine()}while(!marker.startsWith('KM_FW '));
    d.provenance.firmware=marker.slice(6);
    if(!/^kneemotion-km2-usb-v3$/.test(d.provenance.firmware))throw Error('Unexpected firmware: '+d.provenance.firmware);
    await send('D');
    const sensors={};
    while(true){
      const line=await nextLine();if(line==='KM_DIAG_END')break;
      const m=line.match(/^KM_IMU (68|69) ([0-5]) (-1|[0-9]{1,3}) ([01])$/);
      if(m)sensors[m[1]]=m[2]==='0'&&m[3]==='104'&&m[4]==='1';
    }
    const failed=['68','69'].filter(a=>!sensors[a]);
    if(failed.length)throw Error('IMU failed at '+failed.map(a=>'0x'+a).join(', ')+'. Check wiring and AD0; reconnect and retry.');
  }finally{clearTimeout(diagTimeout)}
  if(!recording)throw Error('Capture cancelled');
  d.provenance.recorded_at=new Date().toISOString();
  if(activeCalibration?.firmware&&activeCalibration.firmware!==d.provenance.firmware)throw Error('Firmware changed: clear and repeat calibration');
  await send(mic?'A':'M');last=Date.now();
  timer=setInterval(()=>{if(recording)send('K').catch(()=>reader?.cancel())},600);
  timeout=setInterval(()=>{if(Date.now()-last>6000){stalled=true;reader?.cancel()}},500);
  while(recording&&d.rows.length<12000){
    const {value,done}=await reader.read();if(done){if(recording)stalled=true;break;}
    decoder.push(value,(row,pcm,flag)=>{
      if(d.rows.length>=12000)return;
      if((flag&8)!==(mic?0:8)||(flag&~15)!==0)throw Error('Unexpected sensor mode in packet. Check firmware and start again.');
      last=Date.now();d.rows.push(row);d.flags|=flag;
      if(mic)d.pcm.push(...pcm);
    });
    if(d.rows.length)put('live', (d.rows.length<200?'Hold still • ':'Recording • ')+(d.rows.length/100).toFixed(1)+' s');
  }
  if(stalled||!d.rows.length)throw Error('Board stalled. Check firmware, wiring and COM port.');
  if(decoder.bad||d.rows[0][0]!==0||decoder.buf.length)d.flags|=16;
  if(mic&&(d.flags&8))throw Error('Microphone mode mismatch');
  show(d);put('live',d.flags&3?'Sensor read failure at '+[d.flags&1?'0x68':'',d.flags&2?'0x69':''].filter(Boolean).join(', '):'Capture ended');
 }catch(ex){
  if(!port&&ex.name==='NotFoundError')put('live','No port selected. Check the USB data cable and try again.');
  else{put('live','');invalidate('Capture failed. '+ex.message)}
 }
 finally{
  clearInterval(timer);clearInterval(timeout);recording=false;
  if(writer){try{await writer.write(new Uint8Array([88]))}catch{}writer.releaseLock()}
  if(reader){try{await reader.cancel()}catch{}reader.releaseLock();reader=null}
  if(port)try{await port.close()}catch{}
  for(const id of ['demo','fault','file','calibrate','resetcal','legacy'])$(id).disabled=false;
  $('mic').disabled=false;
  $('stop').disabled=true;serialReady();
 }
};

show(simulated());serialReady();calibrationStatus();
