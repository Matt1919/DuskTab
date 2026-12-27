'use strict';
const RATE = 24000;
const clamp = (x,a,b) => Math.max(a,Math.min(b,x));
const lerp = (a,b,u) => a + (b-a)*u;
const rms = x => Math.sqrt(x.reduce((s,v) => s + v*v, 0)/x.length);
const peak = x => x.reduce((s,v) => Math.max(s,Math.abs(v)), 0);

window.DuskTabSamples = {};
const banks = new Map();
async function loadBank(id) {
  if (banks.has(id)) return banks.get(id);
  if (!window.DuskTabSamples[id]) {
    await new Promise((resolve,reject) => {
      const tag = document.createElement('script');
      tag.src = '../src/guitar_poc/sounds/' + id + '.js';
      tag.onload = resolve;
      tag.onerror = reject;
      document.head.appendChild(tag);
    });
  }
  const ctx = new OfflineAudioContext(1,1,RATE);
  const data = await Promise.all(Object.entries(window.DuskTabSamples[id]).map(async ([m,takes]) => {
    const raw = Uint8Array.from(atob(takes[0][2]), c => c.charCodeAt(0));
    const buffer = await ctx.decodeAudioData(raw.buffer);
    return [m,buffer.getChannelData(0).slice()];
  }));
  banks.set(id,Object.fromEntries(data));
  return banks.get(id);
}

// Compare actual and resynthesized attacks in pitch-specific frequency bands.
// A Hann taper suppresses leakage from the edges of the short observation.
function partials(pcm,sr,n) {
  const start = Math.round(n.t*sr), length = Math.min(Math.floor(sr*clamp(n.d,.065,.115)),pcm.length-start);
  const hz = 440*2**((n.m-69)/12);
  let power = 0;
  for (const h of [1,2,3]) {
    const c = 2*Math.cos(2*Math.PI*hz*h/sr);
    let a = 0, b = 0;
    for (let j=0; j<length; j++) {
      const y = pcm[start+j]*(1-Math.cos(2*Math.PI*j/length)) + c*a - b;
      b = a;
      a = y;
    }
    power += (a*a + b*b - c*a*b)/h;
  }
  return Math.sqrt(Math.max(0,power))/Math.max(1,length);
}

function performanceAt(events, strength) {
  const u = strength/100;
  return events.map(n => {
    const near = n.next <= n.d + .11;
    const short = !near && n.d < .15;
    const extra = near ? Math.min(.055,Math.max(0,n.next-n.d)+.018) : short ? .006 : .032;
    const d = n.d + u*extra;
    const tail = Math.min(d*.56, lerp(.028,short ? .017 : near ? .058 : .105,u));
    return {...n, d, finish:n.t+d, r:short ? 'damped' : near ? 'repluck' : 'ring',
      v:.74*(n.factor ?? 1)**u, join:{attack:lerp(.002,.005,u),from:d-tail,to:d}};
  });
}

async function synth(notes, bank, duration) {
  const length = Math.round(duration*RATE);
  // Preroll plus the Web Audio dynamics compressor's 6 ms lookahead.
  const lead = .05, skip = Math.round((lead+.006)*RATE);
  const ctx = new OfflineAudioContext(1,length+skip+512,RATE);
  const voice = guitarVoice(ctx,bank);
  for (const n of notes) {
    voice.play({time:n.t,until:n.finish,stroke:String(n.s),strings:[n.s],
      pitches:[n.m],delays:[0],velocities:[n.v],joins:[n.join],releases:[n.r],
      soft:true,resonate:true},n.t+lead,1);
  }
  return (await ctx.startRendering()).getChannelData(0).slice(skip,skip+length);
}

async function fit(song,id,strength) {
  const data = await loadBank(id);
  if (song.fitted !== id) {
    const first = await synth(performanceAt(song.events,0),data,song.length);
    const scale = rms(first)/Math.max(1e-8,rms(song.mono));
    const ratios = song.events.map(n => {
      const target = partials(song.mono,16000,n)*scale;
      const estimate = partials(first,RATE,n);
      return (target+.0002)/(estimate+.0002);
    });
    const median = [...ratios].sort((a,b)=>a-b)[Math.floor(ratios.length/2)];
    song.events.forEach((n,i) => { n.factor = clamp((ratios[i]/median)**.78,.32,1.62); });
    song.fitted = id;
  }
  const notes = performanceAt(song.events,strength);
  const pcm = await synth(notes,data,song.length);
  // Equalize average level. Leave headroom on BOTH tracks, including when summed.
  const ratio = rms(song.mono)/Math.max(rms(pcm),1e-8);
  const gain = .94/Math.max(song.peak,peak(pcm)*ratio,.1);
  for (let i=0; i<pcm.length; i++) pcm[i] *= gain*ratio;
  const buffer = new AudioBuffer({numberOfChannels:1,length:pcm.length,sampleRate:RATE});
  buffer.copyToChannel(pcm,0);
  return {notes,buffer,gain,strength,id};
}

function waveFile(buffer) {
  const x = buffer.getChannelData(0), raw = new ArrayBuffer(44+2*x.length), v = new DataView(raw);
  function text(i,s) { for (const c of s) v.setUint8(i++,c.charCodeAt(0)); }
  const u32 = (i,k) => v.setUint32(i,k,true), u16 = (i,k) => v.setUint16(i,k,true);
  text(0,'RIFF'); u32(4,raw.byteLength-8); text(8,'WAVEfmt '); u32(16,16); u16(20,1); u16(22,1);
  u32(24,RATE); u32(28,2*RATE); u16(32,2); u16(34,16); text(36,'data'); u32(40,x.length*2);
  x.forEach((y,i) => v.setInt16(44+2*i,Math.round(32767*clamp(y,-1,1)),true));
  return new Blob([raw],{type:'audio/wav'});
}
