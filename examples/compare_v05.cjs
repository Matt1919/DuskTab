// Run from the repository root. Pass the frozen v0.4 arranger as argument 1.
const assert = require('node:assert/strict');
const path = require('node:path');
const current = require('../src/guitar_poc/arranger.js');
const prior = process.argv[2] ? require(path.resolve(process.argv[2])) : current;
const example = {known:'C D E G A Dm Em Am'.split(' '),barre:false,seconds:.6,missing:'root'};
const results = [];
for (const name of ['OdeToFebruary','LittleMissLovelyEyes','PerfectRecipe']) {
  const a=require('../output/songbook-v04/'+name+'/chart.json');
  const b=require('../output/songbook-v05/'+name+'/chart.json');
  assert.equal(a.source_sha256,b.source_sha256);
  const times=s=>s.bars.map(x=>x.beats.map(t=>t.time));
  assert.deepEqual(times(a),times(b));
  function plans(style, f) {
    const old=prior.arrange(a,style,f,a.auto_capo);
    const preview=current.arrange(a,style,f,a.auto_capo);
    const actions=p=>p.events.map(e=>[e.bar,e.slot,e.time,e.until,e.pitches,e.strings,e.stroke,e.velocity]);
    assert.deepEqual(actions(old),actions(preview),'v0.4 playback differs from embedded baseline');
    return [old,current.arrange(b,style,f,b.auto_capo)];
  }
  const recorded=plans('recorded',100), pick=plans('pick',100), strum=plans('strum',60);
  const personalized=seconds=>current.arrange(b,'strum',60,b.auto_capo,'personal',1,true,{...example,seconds});
  const personal=personalized(.6), fast=personalized(.25);
  const anchors={7:'Am',8:'C',9:'G',11:'Am',12:'D/F#',13:'G',15:'C',17:'G',19:'Am',20:'D/F#'};
  const summary=p=>({
    attacks:p.events.length, silent:p.bars.filter(x=>!x.count).length,
    sparseToTwo:p.bars.filter(x=>x.suggested && x.count>=2).length,
    noteEvents:p.events.filter(e=>e.origin==='note').length,
    anchors:name==='OdeToFebruary'?Object.keys(anchors).filter(i=>p.bars[i-1].beats[0].shape===anchors[i]).length:null
  });
  const key=e=>e.bar+'-'+e.slot;
  const oldNotes=new Map(pick[0].events.map(e=>[key(e),e.pitches[0]]));
  const samples=[];
  for(const e of pick[1].events) {
    const bar=pick[1].bars[e.bar-1], beat=bar.beats[e.beat-1], end=bar.beats[e.beat]?.time??bar.end;
    const time=beat.time+(e.slot%bar.subdivision)*(end-beat.time)/bar.subdivision;
    if(oldNotes.has(key(e)))samples.push([time,oldNotes.get(key(e)),e.pitches[0]]);
  }
  const additions=recorded[1].events.filter(e=>e.origin==='note').map(e=>[e.time,e.pitches[0]]);
  const oldStrokes=recorded[0].events.map(e=>[key(e),e.stroke,e.time]);
  assert.deepEqual(recorded[1].events.filter(e=>e.origin!=='note').map(e=>[key(e),e.stroke,e.time]),oldStrokes);
  assert.equal(samples.length,pick[0].events.length);
  assert.equal(samples.length,pick[1].events.length);
  results.push({name,recorded:recorded.map(summary),score:strum.map(p=>p.difficulty.score),
    example:{capo:personal.capo,score:personal.difficulty.score,...personal.fit,fastDrops:fast.fit.dropped},
    candidates:b.recognition.note_candidates,colors:b.recognition.color_bars,samples,additions});
}
process.stdout.write(JSON.stringify(results));
