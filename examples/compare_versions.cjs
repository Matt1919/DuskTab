const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {arrange}=require('../src/guitar_poc/arranger.js');
const results=[];
for (const name of ['OdeToFebruary','LittleMissLovelyEyes','PerfectRecipe']) {
 const read=version=>JSON.parse(fs.readFileSync(path.resolve('output/songbook-'+version,name,'chart.json')));
 const a=read('v03'), b=read('v04');
 assert.equal(a.source_sha256,b.source_sha256);assert.equal(a.bars.length,b.bars.length);
 const run=(s,goal='free')=>arrange(s,'strum',60,s.auto_capo,goal,1,true);
 const p=run(a), q=run(b), easy=run(b,'easy');
 const change=[], bass=[];
 for (const [i,bar] of q.bars.entries()) {
  const old=p.bars[i];
  assert.equal(old.start,bar.start);assert.equal(old.observed,bar.observed);
  for (const [j,t] of bar.beats.entries()) {
   const before=old.beats[j];
   assert.equal(t.mix_chord??t.chord,before.chord);
   if(t.chord!==before.chord)change.push({bar:i+1,beat:j+1,from:before.chord,to:t.chord});
   if(t.shape.includes('/')&&!bass.some(o=>o.bar===i+1))bass.push({bar:i+1,shape:t.shape});
  }
 }
 const entry={name,modelReview:b.recognition,bars:q.bars.length,change,bass,unchangedSparse:q.bars.filter(v=>v.suggested).length,base:q.difficulty,easier:easy.difficulty};
 if(name==='OdeToFebruary'){
   // Manual first-verse alignment with the composer's un-timed chord list.
   const starts=[7,8,9,11,12,13,15,17,19,20];
   const reference=['Am','C','G','Am','D/F#','G','C','G','Am','D/F#'];
   const check=r=>starts.map(n=>r.bars[n-1].beats[0].shape);
   const score=r=>check(r).filter((v,i)=>v===reference[i]).length;
   entry.spotCheck={starts,reference,old:check(p),updated:check(q),oldMatches:score(p),updatedMatches:score(q)};
 }
 results.push(entry);
 console.log(JSON.stringify(entry));
}
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(results,null,2));
