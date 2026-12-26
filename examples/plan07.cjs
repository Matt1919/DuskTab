'use strict';
const {arrange}=require(require('path').resolve(process.argv[2]));
const s=JSON.parse(require('fs').readFileSync(0,'utf8'));
const p=arrange(s,'recorded',100,s.auto_capo,'free',1,true);
const plain='C C# D Eb E F F# G Ab A Bb B'.split(' ');
const chord=x=>{const i=Object.keys(s.shapes).indexOf(x);return i<0?'N':plain[i>>1]+(i%2?'m':'')};
const labels=detail=>p.bars.flatMap(b=>b.beats.map((e,i)=>[e.time,b.beats[i+1]?.time??b.end,
  chord(e.chord)+(detail?e.color||'':'')]));
const attacks=p.events.map(e=>[e.time,0]);
const notes=p.events.flatMap(e=>e.stroke==='X'?[]:e.pitches.map((m,k)=>[e.time+(e.delays?.[k]??k*(e.stroke==='U'?.007:.0095)),m]));
const starts=p.bars.map(b=>b.start);
const audio=p.events.map(e=>[e.time,e.until,e.stroke,e.pitches,e.strings,e.velocity,e.delays,e.durations]);
process.stdout.write(JSON.stringify({chords:labels(false),full:labels(true),notes,attacks,starts,audio,audit:s.recognition}));
