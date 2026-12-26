'use strict';
const assert = require('node:assert/strict');
const {arrange,shiftCost,grip,expressEvents,connectNotes} = require('../src/guitar_poc/arranger.js');
const song = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const original = JSON.stringify(song);
const names = Object.keys(song.shapes);
const tuning = [40,45,50,55,59,64];
assert.equal(shiftCost(3,5,.5),10);
assert.equal(shiftCost(3,9,.5),30);
assert(shiftCost(3,5,.25)>shiftCost(3,5,1));
assert.equal(grip('133211').barre,6);
assert(grip('133211').points>grip('xx3211').points);

function verify(plan) {
  let last = -1;
  for (const e of plan.events) {
    const bar = plan.bars[e.bar-1], beat = bar.beats[e.beat-1];
    assert.equal(bar.pattern[e.slot], e.stroke);
    assert.equal(e.chord, beat.chord);
    assert(e.time >= bar.start && e.time < bar.end && e.time < e.until);
    assert(e.time > last && e.velocity > 0);
    last = e.time;
    const frets = plan.shapes[beat.shape];
    const pitches = e.strings.map(string => tuning[6-string]+plan.capo+Number(frets[6-string]));
    assert.deepEqual(pitches,e.pitches);
    assert(pitches.every(Number.isFinite));
    if (/^[1-6]$/.test(e.stroke)) assert.deepEqual(e.strings,[Number(e.stroke)]);
    else if (e.stroke==='U') assert(e.strings[0]<e.strings.at(-1));
    else assert(e.strings[0]>e.strings.at(-1));
  }
  assert.equal(plan.events.length,plan.bars.reduce((n,b)=>n+b.pattern.replace(/-/g,'').length,0));
}
for (const style of ['recorded','strum','pick','mixed']) {
  const easy = arrange(song,style,0,0), full = arrange(song,style,100,0);
  verify(easy);
  verify(full);
  assert(easy.events.length < full.events.length);
  assert.notEqual(easy.events[1].time,full.events[1].time);
  if (style==='recorded') {
    assert.deepEqual(full.bars.map(b=>b.pattern),song.bars.map(b=>b.observed));
    assert.equal(full.events[0].time,.025);
  }
  if (style==='mixed') assert.equal(new Set(full.bars.map(b=>b.technique)).size,2);
}

for (let capo=0; capo<=12; capo++) {
  for (const f of [15,60,100]) {
    const p = arrange(song,'pick',f,capo);
    verify(p);
    for (const [idx,name] of names.entries()) {
      const root = Math.floor(idx/2);
      const shape = names[(idx+24-2*capo)%24];
      const frets = [...p.shapes[shape]];
      const pcs = frets.flatMap((v,i)=>v==='x'?[]:[(tuning[i]+Number(v)+capo)%12]);
      assert.equal(pcs[0],root,name);
      assert.deepEqual(new Set(pcs),new Set([root,(root+4-idx%2)%12,(root+7)%12]));
    }
  }
}
assert.equal(JSON.stringify(song),original);
const inversions = structuredClone(song);
inversions.bars[0].beats.forEach(b=>b.bass_pc=11);
const slash = arrange(inversions,'pick',60,5);
assert.equal(slash.bars[0].beats[0].shape,'D/F#');
assert.equal(slash.events[0].pitches[0],47);
assert.equal(arrange(inversions,'pick',20,5).bars[0].beats[0].shape,'D');
for (const style of ['recorded','strum','pick','mixed']) {
  const regular=arrange(song,style,90,0);
  const easier=arrange(song,style,90,0,'easy',1,true);
  assert(easier.difficulty.score <= regular.difficulty.score);
  assert.equal(arrange(song,style,90,5,'easy').capo,5);
  assert(regular.difficulty.right>arrange(song,style,90,0,'free',.6).difficulty.right);
  assert(regular.bars.every(b=>b.difficulty.score>=0&&b.difficulty.score<=100));
  verify(easier);
}
const silent = structuredClone(song);
silent.bars[0].beats.forEach(b=>b.chord='N');
silent.bars[1].observed='-'.repeat(silent.bars[1].observed.length);
silent.bars[1].attacks={};
for (const style of ['strum','pick','mixed','recorded']) {
  const p = arrange(silent,style,100,0);
  assert.equal(p.bars[0].count,0);
  assert.equal(p.bars[1].count===0,style==='recorded');
}

const personal = {known:['F','G'],barre:false,seconds:.6,missing:'root'};
const exercise = structuredClone(song);
for(const b of exercise.bars) b.beats.forEach((beat,i)=>beat.chord=['F','F','G','G'][i]);
const adapt=(overrides={},auto=false)=>arrange(exercise,'strum',100,0,'personal',1,auto,{...personal,...overrides});
const slow=adapt(), fast=adapt({seconds:.15});
verify(slow);
verify(fast);
assert.equal(slow.capo,0);
assert.equal(slow.fit.missing,0);
assert(slow.fit.dropped>fast.fit.dropped);
assert(grip(slow.shapes.F).barre<4);
assert.equal(grip(adapt({barre:true}).shapes.F).barre,6);
const roots=adapt({known:['G']});
verify(roots);
assert(roots.fit.roots>0);
assert(roots.events.some(e=>e.origin==='root'));
assert(roots.events.filter(e=>e.origin==='root').every(e=>e.pitches.length===1 && e.pitches[0]%12===5));
const rests=adapt({known:['G'],missing:'rest'});
verify(rests);
assert.equal(rests.fit.rests,roots.fit.roots);
assert(rests.events.every(e=>e.chord==='G'));
const shifted=adapt({known:['C','D']},true);
assert.equal(shifted.capo,5);
assert.equal(shifted.fit.missing,0);
assert.equal(shifted.events[0].pitches[0]%12,5);
const annotated=structuredClone(exercise);
const first=annotated.bars[0];
first.beats.forEach(beat=>{beat.chord='C';beat.color='maj7';});
first.observed='-'.repeat(first.observed.length);
first.attacks={};
first.notes={0:[[59,first.start,.83,.19]],1:[[71,first.start+.125,.96,.2]],2:[[64,first.start+.25,.42,.2]]};
const heard=arrange(annotated,'recorded',100,0);
verify(heard);
assert.equal(heard.bars[0].beats[0].shape,'Cmaj7');
assert.equal(heard.bars[0].count,1);
assert.equal(heard.events[0].origin,'note');
assert(Math.abs(heard.events[0].until-heard.events[0].time-.19)<.0001);
assert.deepEqual(heard.events[0].pitches,[59]);
assert.equal(arrange(annotated,'recorded',40,0).bars[0].count,0);
const plain=arrange(annotated,'pick',100,0,'personal',1,false,{...personal,known:['C']});
assert.equal(plain.bars[0].beats[0].shape,'C');
assert.equal(plain.fit.triads,4);
for (const [symbol,tab] of Object.entries(require('../src/guitar_poc/arranger.js').colors)) {
  const [,root,minor,suffix]=symbol.match(/^([A-G][b#]?)(m?)(6|7|9|maj7|add9|sus2|sus4)$/);
  assert.match(tab,/^[0-9x]{6}$/);
  const pc=Math.floor(names.indexOf(root+minor)/2);
  assert(pc>=0);
  const intervals=[0,7,...(suffix.startsWith('sus')?[]:[minor?3:4]),{6:9,7:10,9:10,maj7:11,add9:2,sus2:2,sus4:5}[suffix]];
  if(suffix==='9') {intervals.splice(1,1);intervals.push(2)}
  const actual=[...tab].flatMap((v,i)=>v==='x'?[]:[(tuning[i]+Number(v)-pc)%12]);
  // The usual open C7 fingering x32310 omits the fifth.
  if(symbol==='C7') intervals.splice(1,1);
  assert.deepEqual(new Set(actual),new Set(intervals),symbol);
}

const performanceSong=structuredClone(song);
performanceSong.scene='solo';
performanceSong.auto_capo=4;
performanceSong.duration=performanceSong.bars.at(-1).end;
performanceSong.bars[0].beats.forEach(v=>v.chord='N');
performanceSong.performance=[[[.1,40,.91,.2],[.115,55,.81,.4],[.127,64,.87,.3]],[[.42,61,.75,.6]]];
const capture=(f=100,capo=4,auto=true)=>arrange(performanceSong,'recorded',f,capo,'free',1,auto);
const tab=capture();
assert(tab.tab);
assert.equal(tab.capo,0);
assert.equal(tab.events.length,2);
assert.deepEqual(tab.events[0].pitches,[40,55,64]);
assert.deepEqual(tab.events[0].delays,[0,.015,.027]);
assert.equal(tab.events[0].chord,'N');
assert.equal(tab.bars[0].tab[0],tab.events[0]);
assert.equal(capture(100,5,false).capo,5);
assert(capture(100,5,false).omitted>=1);
assert(!capture(60).tab);
assert(!arrange(performanceSong,'recorded',100,4,'personal',1,true,personal).tab);
performanceSong.scene='drop_d';
performanceSong.performance[0][0][1]=38;
const lowered=capture();
assert.equal(lowered.events[0].frets[0],0);
assert.equal(lowered.events[0].pitches[0],38);
assert.equal(lowered.openStrings[0],38);
assert.equal(lowered.events[0].velocities,undefined);
const pair=[
  {time:0,pitches:[40,59],strings:[6,2],delays:[0,.01],durations:[.4,.4],velocity:.6},
  {time:.25,pitches:[43],strings:[6],delays:[0],durations:[.5],velocity:.7}
];
const timing=e=>[e.time,e.pitches,e.strings,e.delays];
const before=JSON.stringify(pair.map(timing));
expressEvents(pair,{'0-40':[.8,.5,'ring'],'100-59':[.52,.9,'ring']},.6);
assert.equal(JSON.stringify(pair.map(timing)),before);
assert.deepEqual(pair[0].durations,[.25,.52]);
assert.deepEqual(pair[0].velocities,[.5,.9]);
assert.deepEqual(pair[0].releases,['repluck','ring']);
assert.equal(pair[0].until,.53);
assert.equal(pair[1].until,.6);
assert.deepEqual(pair[1].velocities,[.7]);
const levels=new Array(100).fill(-15);
const prepare=()=>JSON.parse(JSON.stringify(pair));
const cross=connectNotes(prepare(),levels,'cross');
assert.equal(cross[0].resonate,false);
assert.equal(cross[1].joins[0].attack,.005);
assert(cross[0].joins[0].from<.25&&cross[0].joins[0].to>.25);
const played=connectNotes(prepare(),levels);
assert.equal(played[0].resonate,true);
assert(played[0].joins[0].to<=.272);
assert.equal(played[0].joins[1],null);
assert(played[1].joins[0].attack>cross[1].joins[0].attack);
assert.equal(JSON.stringify(played.map(timing)),before);
const different=prepare();
different[1].strings=[5];
assert(connectNotes(different,levels)[0].joins[0].to>.29);
const gap=levels.slice();
gap.fill(-45,21,25);
assert.equal(connectNotes(prepare(),gap)[0].joins[0],null);
const damped=prepare();
damped[0].releases[0]='damped';
assert.equal(connectNotes(damped,levels)[0].joins[0],null);
assert.equal(connectNotes(damped,levels,'cross')[0].joins[0],null);
for(const p of [tab,lowered,capture(100,3,false)]){
  for(const e of p.events){
    assert.equal(new Set(e.strings).size,e.strings.length);
    assert(e.time<e.until && e.pitches.length===e.durations.length);
    for(const [i,s] of e.strings.entries())
      assert.equal(p.openStrings[6-s]+p.capo+e.frets[6-s],e.pitches[i]);
  }
}

{
  const {ornamentNotes} = require('../src/guitar_poc/arranger.js');
  const link = (p, q, kind, s=6, capo=0, opens=tuning, hold=.3) => {
    const event = (time, pitch, string) => ({
      time, pitches:[pitch], strings:[string], delays:[0], durations:[hold], joins:[{to:true}]
    });
    const events = [event(0, p, 6), event(.3, q, s)];
    const before = JSON.stringify(events);
    assert.equal(ornamentNotes(events, null, opens, capo), events);
    assert.equal(JSON.stringify(events), before);
    const hints = {['0-'+p+'/3000-'+q]:{kind, span:.08}};
    ornamentNotes(events, hints, opens, capo);
    assert.deepEqual(events.map(e=>e.pitches[0]), [p, q]);
    return events.map(e=>e.art[0]?.kind || null);
  };
  const plain = [null, null];
  assert.deepEqual(link(42,45,'slide'), ['slide','arrival']);
  assert.deepEqual(link(42,45,'slide',5), plain);
  assert.deepEqual(link(42,45,'slide',6,2), plain);
  assert.deepEqual(link(40,43,'slide'), plain);
  assert.deepEqual(link(40,43,'slide',6,0,[38,...tuning.slice(1)]), ['slide','arrival']);
  assert.deepEqual(link(40,43,'hammer'), [null,'hammer']);
  assert.deepEqual(link(43,40,'pull'), [null,'pull']);
  assert.deepEqual(link(43,40,'hammer'), plain);
  assert.deepEqual(link(40,43,'pull'), plain);
  assert.deepEqual(link(42,45,'hammer',6,0,tuning,.1), plain);
}
