'use strict';

// A plan is immutable from the player's perspective. The grid, the synth and
// the exported arrangement all consume the same strings and attack times.
const Arranger = (() => {
  const tuning = [40, 45, 50, 55, 59, 64];
  const inversions = {
    C:['C/E','032010'], D:['D/F#','2x0232'], Dm:['Dm/F','1x0231'],
    E:['E/G#','4x2400'], Em:['Em/G','322000'], F:['F/A','x03211'],
    G:['G/B','x20033'], A:['A/C#','x42220'], Am:['Am/C','x32210'], Bm:['Bm/D','xx0432']
  };
  // Only name extended chords for which the rendered shape contains that tone.
  const colors = {
    C7:'x32310', D7:'xx0212', E7:'020100', G7:'320001', A7:'x02020', B7:'x21202',
    Am7:'x02010', Bm7:'x20202', Dm7:'xx0211', Em7:'020000',
    Cmaj7:'x32000', Dmaj7:'xx0222', Emaj7:'021100', Gmaj7:'320002', Amaj7:'x02120',
    Csus2:'x30033', Dsus2:'xx0230', Gsus2:'300033', Asus2:'x02200',
    Csus4:'x33011', Dsus4:'xx0233', Esus4:'022200', Gsus4:'330013', Asus4:'x02230',
    Cadd9:'x32033', Gadd9:'320203', Dadd9:'x54230', Aadd9:'x02420'
  };
  const previousColors = {...colors};
  // Movable shells with the root on E or A. Ninth chords may omit the fifth.
  const majors='C Db D Eb E F F# G Ab A Bb B'.split(' ');
  const minors='Cm C#m Dm Ebm Em Fm F#m Gm G#m Am Bbm Bm'.split(' ');
  for (let pc=0;pc<12;pc++) {
    const low=(pc+8)%12, mid=(pc+3)%12;
    for (const minor of [0,1]) {
      const root=(minor?minors:majors)[pc];
      const put=(suffix,frets)=>{ colors[root+suffix]??=frets.join(''); };
      const r=low, a=mid, x='x';
      for(const [suffix,step] of [['7',0],['maj7',1],['6',-1]]) {
        if(minor && suffix==='maj7')continue;
        put(suffix,r>=1&&r<=6?[r,x,r+step,r+1-minor,r,x]:[x,a,a+2,a+step,a+2-minor,x]);
      }
      put('9',r<=6?[r,x,r,r+1-minor,x,r+2]:[x,a,a-1-minor,a,a,x]);
      if(!minor)put('add9',r<=5?[r,x,r+4,r+1,r,x]:[x,a,a-1,x,a,a]);
    }
  }
  const compact = {
    F:'xx3211', Fm:'xx3111', 'F#':'xx4322', 'F#m':'xx4222',
    Ab:'xx6544', 'G#m':'xx6444', Gm:'xx5333',
    Bb:'x1333x', Bbm:'x1332x', B:'x2444x', Bm:'x2443x',
    Cm:'x3554x', Db:'x4666x', 'C#m':'x4665x', Ebm:'x6887x'
  };
  const mean = xs => xs.reduce((a, b) => a+b, 0) / xs.length;
  const clamp = (n, a, b) => Math.min(b, Math.max(a, n));
  const round = n => Math.round(n*10000)/10000;

  // Four full measures per block. Ignore any pickup when locating boundaries.
  function phrases(song) {
    const blocks = [];
    let group = [];
    for (const bar of song.bars) {
      group.push(bar);
      if (group.length === 4 || (bar.number === 1 && bar.beats.length < song.meter)) {
        blocks.push(group);
        group = [];
      }
    }
    if (group.length) blocks.push(group);
    const strengths = blocks.map(block => mean(block.map(b => {
      const density = b.observed.replace(/-/g, '').length / (2*b.beats.length);
      return .7*b.energy + .3*Math.min(density, 1.5);
    })));
    const threshold = [...strengths].sort((a,b) => a-b)[Math.floor(strengths.length/2)];
    return blocks.flatMap((block, i) => block.map(() => strengths[i] >= threshold ? 'strum' : 'pick'));
  }

  function fingering(song, capo, f, profile) {
    const names = Object.keys(song.shapes);
    const library = song.version==='0.6.0' ? previousColors : colors;
    const shapes = {...song.shapes, ...(f < .45 ? compact : {})};
    if (profile && !profile.barre) Object.assign(shapes,compact);
    const voicing = (name,tab) => {
      shapes[name]=tab;
      return {shape:name, frets:tab,strings:[...tab].flatMap((v,i)=>v==='x'?[]:[6-i])};
    };
    const chords = {N: {shape:'N', frets:'xxxxxx', strings:[]}};
    names.forEach((chord, idx) => {
      const shape = names[(idx + names.length - 2*capo) % names.length];
      const frets = shapes[shape];
      chords[chord] = voicing(shape,frets);
      if (inversions[shape] && f >= .45) {
        const [name, tab] = inversions[shape];
        chords[chord].inversion=voicing(name,tab);
      }
      if (f >= .55) {
        for (const suffix of ['7','maj7','sus2','sus4','add9','6','9']) {
          const name=shape+suffix;
          if (library[name]) chords[chord][suffix]=voicing(name,library[name]);
        }
      }
      if (profile) {
        // A single low root preserves the sounding pitch class, without
        // pretending an unfamiliar chord has become a familiar one.
        const root=names[(idx-idx%2+24-2*capo)%24];
        const pc=Math.floor(names.indexOf(root)/2);
        const single=[...'xxxxxx'];
        const pos=tuning.findIndex(m=>(pc-m%12+12)%12<=4);
        single[pos]=String((pc-tuning[pos]%12+12)%12);
        chords[chord].root=voicing(root+'*',single.join(''));
      }
    });
    return {shapes, chords};
  }

  function harmony(song, f, chords, profile) {
    const inputs = song.bars.flatMap(bar => bar.beats);
    return inputs.map((beat,i) => {
      const prev = inputs[i-1]?.chord, next = inputs[i+1]?.chord;
      // Suppress only an isolated, weak passing estimate. Keep rests intact.
      const simplify = !profile && prev && prev === inputs[i-2]?.chord && next && prev !== 'N' && next !== 'N' &&
        beat.chord !== 'N' && beat.chord !== prev && beat.chord !== next &&
        beat.support < (.90 - 1.15*f) * (prev === next ? 1 : .96);
      let chord = simplify ? prev : beat.chord;
      const base=chords[chord];
      let target=(!simplify && (beat.bass_pc!=null ? base.inversion : base[beat.color])) || base;
      let adaptation=null;
      if (profile && chord!=='N') {
        const usable=v=>profile.known.includes(v.shape) && (profile.barre || grip(v.frets).barre<4);
        if (!usable(target)) {
          if (usable(base)) {
            target=base;adaptation='triad';
          } else if (profile.missing==='rest') {
            target=chords.N;chord='N';adaptation='rest';
          } else {
            target=base.root;adaptation='root';
          }
        }
      }
      return {...beat, detected:beat.chord, chord, shape:target.shape, originalShape:base.shape, adaptation};
    });
  }

  function stroke(style, f, j, k, div, count, change, observed, strings) {
    const onBeat = k === 0, eighth = k*2 === div, extra = !onBeat && !eighth;
    if (style === 'recorded') {
      // At full detail every mapped attack, including a mute, survives.
      if (extra && f < .64 || eighth && f < .27) return '-';
      return observed;
    }
    if (style === 'pick') {
      // Indices count from the highest playable string. A chord change resets
      // the thumb to the root, even halfway through a measure.
      if (onBeat && (j === 0 || change)) return String(strings[0]);
      const treble = strings.slice().reverse();
      if (extra) {
        if (f <= .8 || observed === '-') return '-';
        const ornament = [[1,0],[0,1],[1,2],[0,1]][j][k === 1 ? 0 : 1];
        return String(treble[ornament]);
      }
      if (eighth && f < (j%2 ? .40 : .22)) return '-';
      const index = onBeat ? [3,1,0,1][j] : 2;
      if (j === 2 && onBeat && f >= .65 && count === 4) return String(strings[1]);
      if (j === 2 && eighth && f >= .65 && count === 4) return String(treble[0]);
      return String(treble[index]);
    }
    if (extra) {
      if (f < .68 || observed === '-') return '-';
      return observed === 'X' ? 'X' : 'U';
    }
    if (onBeat) {
      if (j === 0 || change) return 'D';
      if (f >= .7 && observed === 'X') return 'X';
      if (f >= .4 && j === 2 && count === 4 && (f < .76 || observed === '-')) return '-';
      return 'D';
    }
    if (f < .24 || j === 0 && (f < .73 || observed === '-')) return '-';
    if (f < .4 && j !== count-1) return '-';
    if (f >= .8 && observed === 'X') return 'X';
    if (div === 4 && f >= .68) return 'D';
    return 'U';
  }

  function makePlan(song, style, fidelity, capo, detail, profile=null) {
    const f = clamp(detail, 0, 100)/100;
    const {shapes, chords} = fingering(song, capo, f, profile);
    const progression = harmony(song, f, chords, profile);
    const mixed = phrases(song), events = [];
    let cursor = 0, stop = song.bars.at(-1).end;
    // Plucked notes may ring across subdivisions but never into a rest.
    for (let i=progression.length-1; i>=0; --i) {
      if (i+1 < progression.length && progression[i].shape !== progression[i+1].shape)
        stop = progression[i+1].time;
      progression[i].until = stop;
    }
    const bars = song.bars.map((bar, bi) => {
      const technique = style === 'mixed' ? mixed[bi] : style;
      const div = bar.subdivision === 4 && f >= (technique === 'pick' ? .8 : .64) ? 4 : 2;
      const beats = progression.slice(cursor, cursor+bar.beats.length);
      let pattern = '', observed = '';
      const offset = events.length;
      beats.forEach((beat, j) => {
        const change = beat.shape !== progression[cursor-1]?.shape;
        cursor++;
        const base = chords[beat.chord];
        const chord = beat.shape === base.shape ? base :
          beat.adaptation==='root' ? base.root : beat.bass_pc!=null ? base.inversion : base[beat.color];
        const pitch=s=>tuning[6-s]+capo+Number(chord.frets[6-s]);
        const step = ((beats[j+1]?.time ?? bar.end) - beat.time) / div;
        for (let k=0; k<div; k++) {
          const slot = (j + k/div)*bar.subdivision;
          const source = bar.observed[slot], hit = bar.attacks[slot];
          let code = beat.chord === 'N' ? '-' :
            stroke(technique, f, j, k, div, beats.length, change, source, chord.strings);
          const matches = (bar.notes?.[slot]??[]).map(([midi,time,weight,duration])=>({
            string:chord.strings.find(s=>pitch(s)===midi), time, weight, midi, duration
          })).filter(n=>n.string).sort((a,b)=>b.weight-a.weight);
          let evidence=null;
          if (beat.adaptation==='root') {
            code=k===0 && (change || j%2===0) ? String(chord.strings[0]) : '-';
          } else if (f>=.45 && matches.length) {
            const best=matches[0];
            if (technique==='recorded' && code==='-' && best.weight>=.54) {
              code=String(best.string);
              evidence=best;
            } else if (technique==='pick' && code!=='-' && best.weight>=.50 &&
                       !(k===0 && (change || j===0))) {
              // Keep the bass at chord changes. Else favor the clearest
              // original pitch, breaking close ties with the picking pattern.
              evidence=matches.find(n=>String(n.string)===code && n.weight>=best.weight-.08)??best;
              code=String(evidence.string);
            }
          }
          pattern += code;
          observed += source;
          if (code === '-') continue;
          const grid = beat.time + k*step;
          const feel = fidelity/100*(technique === 'recorded' ? 1 : .66);
          const targetTime=evidence?.time??hit?.time;
          const drift = targetTime!=null ? clamp(targetTime-grid, -.42*step, .42*step)*feel : 0;
          const time = round(Math.max(bar.start, change ? beat.time : bar.start, grid + drift));
          const accent = k === 0 ? (j === 0 || change ? 1 : .84) : (k*2 === div ? .72 : .57);
          const level = hit?.level ?? bar.energy;
          const velocity = round(accent*(1+fidelity/100*(level-.5)*.82));
          const single=/^[1-6]$/.test(code);
          let strings = single ? [Number(code)] : code === 'U' ?
            chord.strings.slice(-4).reverse() : chord.strings;
          if (!single && code!=='X' && technique==='recorded' && f>=.7) {
            const heard=matches.filter(n=>n.weight>=.5).map(n=>n.string);
            if (new Set(heard).size>=2) {
              const range=chord.strings.filter(s=>s>=Math.min(...heard) && s<=Math.max(...heard));
              strings=code==='U' ? range.reverse() : range;
            }
          }
          const pitches = strings.map(pitch);
          // Use the measured sustain of a pluck, with more legato at lower
          // detail. Never let a detected tail extend across a chord change.
          const until=evidence?.duration ? Math.min(beat.until,round(time+evidence.duration+(1-f)*step)) : beat.until;
          events.push({time, until, stroke:code, chord:beat.chord,
            origin:evidence?'note':beat.adaptation==='root'?'root':source===code?'stroke':'arranged',
            ...(evidence ? {noteTime:evidence.time,noteStrength:evidence.weight,noteDuration:evidence.duration}:{}),
            strings, pitches, velocity, bar:bar.number, beat:j+1, slot:pattern.length-1});
        }
      });
      const {attacks, ...base} = bar;
      return {...base, technique, beats, subdivision:div, observed, pattern,
              count:events.length-offset, simplified:beats.some(x => x.chord !== x.detected || x.adaptation)};
    });
    return {style, fidelity, detail, capo, shapes, bars, events};
  }
  // Fit an onset cluster to one standard-tuned instrument. Search only
  // ascending strings, allowing omissions but never reusing a string.
  function assignStrings(group,capo,position,openStrings) {
    const pitches=[...group].sort((a,b)=>a[1]-b[1]);
    let best=null, bestScore=-Infinity;
    function search(i,next,lo,hi,score,chosen) {
      if(i===pitches.length) {
        const anchor=hi ? lo : position;
        const val=score-.08*Math.abs(anchor-position)-.035*anchor-.1*Math.max(0,hi-lo-2);
        if(val>bestScore){ bestScore=val; best={chosen,anchor}; }
        return;
      }
      const n=pitches[i];
      search(i+1,next,lo,hi,score,chosen);
      for(let string=next;string<6;string++){
        const fret=n[1]-capo-openStrings[string];
        if(fret<0 || fret>20-capo) continue;
        const a=fret?Math.min(lo,fret):lo,b=Math.max(hi,fret);
        if(b-a>4) continue;
        const reward=1+n[2]+(i===0||i===pitches.length-1?.32:0)+(fret===0?.16:0);
        search(i+1,string+1,a,b,score+reward,[...chosen,{n,string:6-string,fret}]);
      }
    }
    search(0,0,99,0,0,[]);
    return best;
  }

  // Dynamic programming over reachable hand positions. Enumerate feasible
  // grips per attack once, merging paths only at equal final positions.
  function stringPath(groups,capo,openStrings) {
    let states=new Map([[1,{score:0}]]);
    for(const group of groups){
      const ordered=[...group].sort((a,b)=>a[1]-b[1]);
      const grips=new Map();
      function visit(i,next,lo,hi,score,chosen){
        if(i===ordered.length){
          const anchor=hi?lo:0, reward=score-.025*anchor-.1*Math.max(0,hi-lo-2);
          if(!grips.has(anchor)||reward>grips.get(anchor).reward)grips.set(anchor,{chosen,reward});
          return;
        }
        const n=ordered[i];
        visit(i+1,next,lo,hi,score,chosen);
        for(let j=next;j<6;j++){
          const fret=n[1]-capo-openStrings[j];
          if(fret<0 || fret>20-capo)continue;
          const a=fret?Math.min(lo,fret):lo,b=Math.max(hi,fret);
          if(b-a>4)continue;
          const probability=capo===0?(n[4]?.[j]??0):0;
          const reward=1+n[2]+.45*probability+(i===0||i===ordered.length-1?.32:0)+(fret===0?.14:0);
          visit(i+1,j+1,a,b,score+reward,[...chosen,{n,string:6-j,fret}]);
        }
      }
      visit(0,0,99,0,0,[]);
      const next=new Map();
      for(const [pos,prev] of states) for(const [fret,grip] of grips){
        const anchor=fret||pos, score=prev.score+grip.reward-.065*Math.abs(pos-anchor);
        if(!next.has(anchor)||score>next.get(anchor).score)
          next.set(anchor,{score,anchor,chosen:grip.chosen,prev});
      }
      states=next;
    }
    let node=[...states.values()].reduce((a,b)=>a.score>b.score?a:b);
    const path=[];
    while(node.prev){path.push({chosen:node.chosen,anchor:node.anchor});node=node.prev;}
    return path.reverse();
  }

  // The played string is known only after fingering. Keep its ringing note
  // until the measured release or the next attack on that string.
  function expressEvents(events,controls,duration) {
    const last=new Map();
    for (const e of events) {
      const values=e.pitches.map((p,i)=>controls[Math.round(10000*(e.time+e.delays[i]))+'-'+p]);
      e.durations=values.map((v,i)=>v?.[0]??e.durations[i]);
      e.velocities=values.map(v=>v?.[1]??e.velocity);
      e.releases=values.map(v=>v?.[2]??'natural');
      e.soft=true;
      e.strings.forEach((s,i)=>{
        const t=e.time+e.delays[i], prev=last.get(s);
        if (prev && prev.t+prev.e.durations[prev.i]>t) {
          prev.e.durations[prev.i]=round(t-prev.t);
          prev.e.releases[prev.i]='repluck';
        }
        e.durations[i]=Math.min(e.durations[i],Math.max(.0001,round(duration-t)));
        last.set(s,{e,i,t});
      });
    }
    for(const e of events) {
      e.until=Math.min(duration,round(e.time+Math.max(...e.durations.map((d,i)=>d+e.delays[i]))));
      e.velocity=round(mean(e.velocities));
    }
    return events;
  }

  // Rendering metadata only. Leave score durations, fretting and attack positions intact.
  function connectNotes(events, levels, mode='full') {
    const full=mode==='full', notes=[];
    for (const event of events) {
      event.joins=event.pitches.map(()=>null);
      event.resonate=full;
      event.pitches.forEach((pitch,i)=>notes.push({event,i,pitch,string:event.strings[i],
        t:event.time+event.delays[i],d:event.durations[i],kind:event.releases[i]}));
    }
    notes.sort((a,b)=>a.t-b.t);
    const level=(t,n)=>{
      const a=Math.max(0,Math.round(t*100)), chunk=levels.slice(a,a+n);
      return chunk.length?10*Math.log10(mean(chunk.map(db=>10**(db/10)))):-70;
    };
    const later=new Map();
    for (let i=notes.length-1;i>=0;i--) {
      const p=notes[i], same=later.get(p.string), end=p.t+p.d;
      later.set(p.string,p);
      if (p.kind==='damped'||p.kind==='decay'||p.d<.045) continue;
      let next=null;
      for(let j=i+1;j<notes.length&&notes[j].t<=end+.085;j++){
        const q=notes[j];
        if(q.t-p.t<.04 || q.t<end-.035)continue;
        if(!next||Math.abs(q.t-end)<Math.abs(next.t-end))next=q;
      }
      if (!next) continue;
      const q=same && Math.abs(same.t-end)<.025 ? same : next;
      const reuse=q===same, gap=q.t-end;
      if(gap>(full ? .075:.018)) continue;
      const before=level(q.t-.105,6), late=level(q.t-.032,3);
      const drop=before-late;
      // Trust an actual gap or a marked damp. Don't turn a rest into legato.
      if(full && (drop>5 || late< -39 || (gap>.025&&drop>2.5)))continue;
      const strength=full?Math.max(0,Math.min(1,(5-drop)/5)):0;
      const width=reuse ? .016:.034;
      let close=q.t-p.t+width, open=q.t-p.t-.006;
      if(full){
        const extra=Math.min(.19,(q.t-p.t)*.38);
        close+=strength*(reuse ? .008:extra);
        open+=strength*(reuse ? .003:extra*.24);
      }
      if(same)close=Math.min(close,same.t-p.t+.022);
      if(close<=0 || open>=close)continue;
      const tail=p.event.joins[p.i]??={};
      tail.from=round(Math.max(.015,open));tail.to=round(close);
      const head=q.event.joins[q.i]??={};
      // A quiet small interval on the same string can be a slur. Keep
      // a fresh attack when the recording has a distinct new transient.
      const slur=full&&reuse&&p.pitch!==q.pitch&&Math.abs(q.pitch-p.pitch)<=5&&
                 q.t-p.t<.55&&level(q.t,3)-late<4.5;
      head.attack=Math.max(head.attack||0,slur ? .021:.005);
    }
    return events;
  }

  // Evidence is keyed to sounding notes. Re-check string, fret and contact
  // after every change to capo or fingering, and never bridge an omitted note.
  function ornamentNotes(events,hints,openStrings,capo=0) {
    if (!hints) return events;
    const last=new Map();
    for (const e of events) {
      e.art=e.pitches.map(()=>null);
      e.pitches.forEach((m,i)=>{
        const t=e.time+e.delays[i], key=Math.round(t*10000)+'-'+m;
        const s=e.strings[i], fret=m-openStrings[6-s]-capo;
        const p=last.get(s), vib=hints[key], move=p&&hints[p.key+'/'+key];
        if (vib?.kind==='vibrato' && fret>0 && vib.delay+vib.span<e.durations[i]-.035)
          e.art[i]={...vib};
        if (move && p && p.fret>=0 && fret>=0 &&
            Math.abs(t-p.end)<.032 && p.e.joins?.[p.i]?.to && !p.e.art[p.i] &&
            !e.art[i] && Math.abs(fret-p.fret)<=5) {
          const step=fret-p.fret;
          if(move.kind==='slide' && fret*p.fret>0 && Math.abs(step)>=2 && t-p.t>move.span+.018){
            p.e.art[p.i]={...move,step,at:round(t-p.t-move.span)};
            e.art[i]={kind:'arrival'};
          }
          if((move.kind==='hammer'&&step>0)||(move.kind==='pull'&&step<0))
            e.art[i]={kind:move.kind};
        }
        last.set(s,{e,i,t,key,fret,end:t+e.durations[i]});
      });
    }
    return events;
  }

  function performancePlan(song, fidelity, capo) {
    const openStrings=song.scene==='drop_d'?[38,45,50,55,59,64]:tuning;
    const chords=fingering(song,capo,1,null);
    const beats=harmony(song,1,chords.chords,null);
    const events=[];
    const filteredGroups=song.performance.map(g=>g.filter(n=>n[2]>=.46+(100-fidelity)*.005));
    const path=song.recognition?.attack_review?.model==='guitar08'?stringPath(filteredGroups,capo,openStrings):null;
    let cursor=0,position=1,index=0,omitted=0;
    const bars=song.bars.map((raw,i)=>{
      const row=beats.slice(cursor,cursor+raw.beats.length);
      cursor+=row.length;
      const bar={...raw,beats:row,technique:'tab',pattern:'',count:0,tab:[],simplified:false};
      if (!i) bar.start=0;
      if (i===song.bars.length-1) bar.end=song.duration;
      while(index<song.performance.length && song.performance[index][0][0]<bar.end) {
        const filtered=filteredGroups[index];
        const fit=path?path[index]:assignStrings(filtered,capo,position,openStrings);
        index++;
        const notes=fit.chosen.sort((a,b)=>a.n[0]-b.n[0]);
        omitted+=filtered.length-notes.length;
        if(!notes.length) continue;
        position=fit.anchor;
        const time=notes[0].n[0];
        let j=0;
        while(j+1<row.length && row[j+1].time<=time)j++;
        const beat=row[j], strings=notes.map(v=>v.string), pitches=notes.map(v=>v.n[1]);
        const delays=notes.map(v=>round(v.n[0]-time));
        const durations=notes.map(v=>v.n[3]);
        const frets=Array(6).fill(null);
        for(const v of notes) frets[6-v.string]=v.fret;
        const stroke=notes.length>1?'P':String(strings[0]);
        const until=Math.min(song.duration,round(Math.max(...notes.map(v=>v.n[0]+v.n[3]))));
        if(time<bar.start || until<=time) continue;
        const event={time,until,stroke,chord:beat.chord,origin:'performed',strings,pitches,
          frets,delays,durations,velocity:round(.46+.61*mean(notes.map(v=>v.n[2]))),
          bar:bar.number,beat:j+1,slot:bar.count,offbeat:Math.abs(time-beat.time)>.08};
        bar.tab.push(event);
        events.push(event);
        bar.pattern+=stroke;
        bar.count++;
      }
      return bar;
    });
    if (song.expression) expressEvents(events,song.expression,song.duration);
    if (song.expression && song.phraseLevels) connectNotes(events,song.phraseLevels);
    if (song.ornaments) ornamentNotes(events,song.ornaments,openStrings,capo);
    return {style:'recorded',fidelity,detail:fidelity,capo,shapes:chords.shapes,bars,events,tab:true,omitted,openStrings};
  }


  // Transparent practice estimates, not a learned measure of player ability.
  function grip(frets) {
    const pressed = [...frets].map(Number).filter(x=>x>0);
    const anchor = pressed.length ? Math.min(...pressed) : 1;
    const span = pressed.length ? Math.max(...pressed)-anchor : 0;
    const cells=Array.isArray(frets)?frets.map(f=>f??'x'):[...frets];
    const first=cells.findIndex(f=>Number(f)===anchor), last=cells.map(Number).lastIndexOf(anchor);
    const barre=last>first && cells.slice(first,last+1).every(f=>Number(f)>0)?last-first+1:0;
    frets=cells;
    const fingers = pressed.length - (barre ? pressed.filter(x=>x===anchor).length-1 : 0);
    const points = 5*fingers + 4*span + (barre>=4 ? 22 : barre ? 9 : 0)
                   + Math.min(10,2*(anchor-1));
    return {frets,anchor,fingers,span,barre,points};
  }
  function shiftCost(from, to, seconds) {
    const distance = Math.abs(from-to);
    const pressure = clamp(.5/Math.max(seconds,.1), .7, 1.6);
    return Math.round(Math.min(30,5*distance)*pressure);
  }
  function evaluate(plan, rate) {
    let prev=null, last=null, cursor=0;
    const grips = {};
    for (const b of plan.bars) {
      const attacks = plan.events.slice(cursor,cursor+b.count);
      cursor += b.count;
      let left=0, rhythm=0, leaps=0, fastest=0, hardest=null;
      for (const e of attacks) {
        const name = b.beats[e.beat-1].shape;
        const g = e.frets ? grip(e.frets) : (grips[name] ??= grip(plan.shapes[name]));
        const gap = last ? (e.time-last.time)/rate : Infinity;
        const heldUntil=last && (plan.tab?last.until:plan.bars[last.bar-1].beats[last.beat-1].until);
        if (gap > 1.8 || heldUntil < e.time-.1) prev=null;
        const change = prev && prev.frets.some((v,i)=>v!==g.frets[i]);
        const slide = change ? shiftCost(prev.anchor,g.anchor,gap) : 0;
        const moved = change ? [...prev.frets].filter((v,i)=>v!==g.frets[i]).length : 0;
        const changeCost = Math.round(moved*clamp(.5/gap, .7, 1.6)*3);
        const points = Math.min(100,g.points+slide+changeCost);
        if (points>left) {
          hardest={shape:name,from:change?prev.anchor:g.anchor,to:g.anchor,
            gap:change?round(gap):null,shift:slide,reposition:changeCost,grip:g.points,
            fingers:g.fingers,barre:g.barre,span:g.span};
          left=points;
        }
        if (prev && gap>0) fastest=Math.max(fastest,1/gap);
        if (e.offbeat ?? (e.slot%b.subdivision!==0)) rhythm++;
        if (e.stroke==='X') rhythm+=1.25;
        if (prev && e.strings.length===1 && last.strings.length===1)
          leaps+=Math.max(0,Math.abs(e.strings[0]-last.strings[0])-1);
        prev=g;
        last=e;
      }
      const density = b.count*rate/(b.end-b.start);
      const right = Math.min(100,Math.round(8*density+2*fastest+
        (17*rhythm+6*leaps)/Math.max(1,b.count)));
      b.difficulty = {left,right,score:Math.round(.55*left+.45*right),
        hardest,perSecond:round(density),offbeatsAndMutes:rhythm,stringSkips:leaps};
    }
    const played = plan.bars.filter(b=>b.count);
    const summarize = key => {
      const sorted=played.map(b=>b.difficulty[key]).sort((a,b)=>a-b);
      return sorted.length ? Math.round(.65*mean(sorted)+.35*sorted[Math.ceil(sorted.length*.9)-1]) : 0;
    };
    const left=summarize('left'), right=summarize('right');
    const peak=played.reduce((best,b)=>!best || b.difficulty.score>best.difficulty.score ? b : best,null);
    return {left,right,score:Math.round(.55*left+.45*right), peak:peak?.number??null,rate};
  }
  function adaptTiming(plan, profile, rate) {
    const events=[], runs=[], unknown=new Set();
    const beats=plan.bars.flatMap(b=>b.beats);
    for (const b of beats) {
      if (b.adaptation==='root' || b.adaptation==='rest') unknown.add(b.originalShape);
    }
    for (const e of plan.events) {
      const beat=plan.bars[e.bar-1].beats[e.beat-1];
      if (runs.at(-1)?.shape!==beat.shape || runs.at(-1)?.until<e.time-.02) {
        runs.push({shape:beat.shape,grip:grip(plan.shapes[beat.shape]),until:beat.until,events:[]});
      }
      runs.at(-1).events.push(e);
    }
    let dropped=0,tooFast=0,changes=0,limit=1;
    for (const [i,run] of runs.entries()) {
      const next=runs[i+1];
      if (next && next.shape!==run.shape) {
        const a=run.grip,b=next.grip;
        const distance=Math.abs(a.anchor-b.anchor);
        const changed=[...a.frets].filter((f,j)=>f!==b.frets[j]).length;
        // Profile specifies time for a two-fret move with two fingers changing.
        const need=profile.seconds*(.4+.25*distance+.05*changed+(b.barre>=4?.2:0));
        const start=next.events[0].time;
        const gap=()=>start-run.events.at(-1).time;
        changes++;
        // Leave the first attack of each harmony in place. Only shorten
        // the end of a run if the next chord cannot be reached in time.
        while (run.events.length>1 && gap()/rate<need) {
          const e=run.events.pop(),bar=plan.bars[e.bar-1];
          bar.pattern=bar.pattern.slice(0,e.slot)+'-'+bar.pattern.slice(e.slot+1);
          bar.count--;
          bar.simplified=true;
          bar.space=(bar.space??0)+1;
          dropped++;
        }
        limit=Math.min(limit,gap()/need);
        if (gap()/rate<need) {
          tooFast++;
          plan.bars[next.events[0].bar-1].quick=true;
        }
      }
      events.push(...run.events);
    }
    plan.events=events;
    const count=kind=>beats.filter(b=>b.adaptation===kind).length;
    const missing=count('root')+count('rest');
    const voiced=beats.filter(b=>b.detected!=='N').length;
    plan.fit={unknown:[...unknown],missing,voiced,roots:count('root'),rests:count('rest'),
      triads:count('triad'),dropped,tooFast,changes,limit:Math.floor(limit*100)/100};
  }

  function arrange(song,style,fidelity,capo=song.auto_capo,goal='free',rate=1,auto=false,profile=null) {
    function candidate(position,detail,player=null) {
      const p=makePlan(song,style,fidelity,position,detail,player);
      if (player) adaptTiming(p,player,rate);
      p.difficulty=evaluate(p,rate);
      p.goal=goal;
      return p;
    }
    if (style==='recorded' && fidelity>=70 && goal==='free' && song.performance?.length) {
      const p=performancePlan(song,fidelity,auto?0:capo);
      p.goal=goal;
      p.difficulty=evaluate(p,rate);
      return p;
    }
    const base=candidate(capo,fidelity);
    if (goal==='personal' && profile?.known?.length) {
      // First minimize unfamiliar beats, then favor reachable changes and
      // keep the original pulse and voicings wherever possible.
      const positions=auto ? [capo,...Array.from({length:8},(_,i)=>i).filter(i=>i!==capo)] : [capo];
      let winner=null;
      function cost(p) {
        const fit=p.fit;
        return fit.missing*100 + fit.tooFast*12 + fit.dropped*.45 + fit.triads*.4 +
               p.difficulty.left*.14+p.capo*.22;
      }
      for (const pos of positions) {
        const p=candidate(pos,fidelity,profile);
        if (!winner || cost(p)<cost(winner)) winner=p;
      }
      winner.unconstrained=base.difficulty.score;
      return winner;
    }
    if (goal!=='easy' || !base.events.length) return base;
    // Prefer a lighter grip and rhythm, keeping the closest plan on a tie.
    let best=base;
    const cost=p=>p.difficulty.score + .09*(fidelity-p.detail) + .22*p.capo;
    const options = auto ? [capo,...Array.from({length:8},(_,i)=>i).filter(i=>i!==capo)] : [capo];
    for (const fret of options) {
      for (const detail of new Set([fidelity,Math.min(fidelity,40),Math.min(fidelity,20)])) {
        if (fret===capo && detail===fidelity) continue;
        const p=candidate(fret,detail);
        if (p.events.length && p.difficulty.score<=base.difficulty.score && cost(p)<cost(best)) best=p;
      }
    }
    best.unconstrained=base.difficulty.score;
    return best;
  }
  return {arrange,shiftCost,grip,colors,expressEvents,connectNotes,ornamentNotes};
})();
if (typeof module !== 'undefined') module.exports = Arranger;
