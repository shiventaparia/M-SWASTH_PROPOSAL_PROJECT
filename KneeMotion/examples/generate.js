// Rebuild the two synthetic CSV fixtures without storing participant data in Git.
const fs=require('node:fs'),path=require('node:path');
const {header,simulated}=require('../analysis');
for(const gap of [false,true]){
 const data=simulated(gap);
 fs.writeFileSync(path.join(__dirname,gap?'gap.csv':'steady.csv'),[header,...data.rows].map(r=>r.join(',')).join('\n'));
}
