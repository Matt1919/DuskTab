'use strict';

// Render a short, deterministic guitar sample once per pitch. The excitation
// point sets the partials. Higher modes decay faster than the fundamental.
function guitarVoice(ctx, sampleBank = null, active = []) {
  const cache = new Map();
  const output = ctx.createDynamicsCompressor();
  output.threshold.value = -13;
  output.ratio.value = 3;
  output.knee.value = 9;
  output.attack.value = .004;
  output.release.value = .18;
  output.connect(ctx.destination);
  let bus, body;

  // Quiet, short soundboard response. No original recording is mixed in.
  function soundboard() {
    if (body) return body;
    body=ctx.createConvolver();
    body.normalize=false;
    const sr=ctx.sampleRate, ir=ctx.createBuffer(1,Math.round(sr*.165),sr);
    const h=ir.getChannelData(0);
    let seed=431, low=0, sum=0;
    for(let j=Math.ceil(.005*sr);j<h.length;j++){
      const t=j/sr;
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      low+=.32*(seed/2147483648-1-low);
      h[j]=low*Math.exp(-t/.032)*Math.min(1,(h.length-j)/(.01*sr));
      sum+=h[j]*h[j];
    }
    const scale=.079/Math.sqrt(sum);
    for(let i=0;i<h.length;i++)h[i]*=scale;
    body.buffer=ir;
    body.connect(bus);
    return body;
  }

  function cosine(gain,t,span,level,up) {
    // Half Hann, with zero slope at both ends.
    const values=new Float32Array(33);
    for(let j=0;j<=32;j++)values[j]=level*(1+(up?-1:1)*Math.cos(Math.PI*j/32))/2;
    gain.setValueCurveAtTime(values,t,span);
  }

  // A gently tilted high shelf and rounded pick transient, cached per key.
  // The same filter is used for tone-only and expressive playback.
  function mellow(midi) {
    const key='warm'+midi;
    if (cache.has(key)) return cache.get(key);
    const original=sample(midi,false), sr=original.sampleRate;
    const out=ctx.createBuffer(1,original.length,sr);
    const x=original.getChannelData(0), y=out.getChannelData(0);
    const a=1-Math.exp(-2*Math.PI*1450/sr);
    let low=0;
    for(let i=0;i<x.length;i++) {
      low+=a*(x[i]-low);
      const pick=i<sr*.08?Math.exp(-i/(sr*.010)):0;
      const mix=.48+.28*pick;
      y[i]=((1-mix)*x[i]+mix*low)*(1-.23*pick)*Math.min(1,i/(sr*.0038));
    }
    cache.set(key,out);
    return out;
  }

  function sample(midi, muted) {
    const key = muted ? -midi : midi;
    if (cache.has(key)) return cache.get(key);
    if (!muted && sampleBank) {
      const pcm = sampleBank[midi];
      if (!pcm) throw new Error('Missing guitar sample for MIDI ' + midi);
      const buffer = ctx.createBuffer(1, pcm.length, 24000);
      buffer.copyToChannel(pcm, 0);
      cache.set(key, buffer);
      return buffer;
    }
    const sr = ctx.sampleRate, duration = muted ? .095 : 2.65;
    const buffer = ctx.createBuffer(1, Math.ceil(sr*duration), sr);
    const y = buffer.getChannelData(0);
    const fundamental = 440*2**((midi-69)/12);
    const modes = Math.min(24, Math.floor(6500/fundamental));
    for (let n=1; n<=modes; n++) {
      const hz = fundamental*n*Math.sqrt(1+.000035*n*n);
      const omega = 2*Math.PI*hz/sr;
      const damping = muted ? 65 : 2.1 + .18*n + .019*n*n + hz*.00066;
      const r = Math.exp(-damping/sr);
      const a = 2*r*Math.cos(omega), b = r*r;
      const body = 1 + .34*Math.exp(-(((hz-187)/50)**2)) + .2*Math.exp(-(((hz-102)/19)**2));
      const weight = body*Math.sin(Math.PI*.195*n)/n**1.24;
      let x = 0, z = -weight*Math.sin(omega)/r;
      const end = Math.min(y.length, Math.ceil(sr*9/damping));
      for (let i=0; i<end; i++) {
        const next = a*x-b*z;
        z=x;
        x=next;
        y[i] += x;
      }
    }
    // Short filtered pick noise and a smooth release at both ends.
    let seed = midi+1, noise = 0;
    for (let i=0; i<y.length; i++) {
      if (i < sr*.07) {
        seed = (Math.imul(seed,1664525)+1013904223)>>>0;
        noise = .73*noise + .27*(seed/2147483648-1);
        y[i] += noise*(muted ? 2.6 : .43)*Math.exp(-i/(sr*(muted ? .019 : .009)));
      }
      y[i] *= Math.min(1,i/(.0018*sr),(y.length-i)/(.025*sr));
    }
    cache.set(key, buffer);
    return buffer;
  }

  function silence() {
    if (bus) {
      active.length = 0;
      const old = bus;
      old.gain.setTargetAtTime(0, ctx.currentTime, .006);
      setTimeout(() => old.disconnect(), 65);
    }
    bus = ctx.createGain();
    body = null;
    bus.connect(output);
  }
  silence();

  // Pitch moves on the existing string. Never move an attack or change
  // the final target note, envelope timing or the other ringing strings.
  function pitchMotion(source, art, start, rate) {
    if(art?.kind==='slide'){
      const cents=new Float32Array(41);
      for(let j=0;j<cents.length;j++){
        const u=j/(cents.length-1);
        cents[j]=art.step*100*u*u*(3-2*u);
      }
      source.detune.setValueCurveAtTime(cents,start+art.at/rate,art.span/rate);
    }else if(art?.kind==='vibrato'){
      const cents=new Float32Array(Math.ceil(art.span*200)+1);
      for(let j=0;j<cents.length;j++){
        const t=art.span*j/(cents.length-1);
        const edge=Math.min(1,t/.08,(art.span-t)/.08);
        cents[j]=edge*art.cents*Math.sin(2*Math.PI*art.hz*t+art.phase);
      }
      source.detune.setValueCurveAtTime(cents,start+art.delay/rate,art.span/rate);
    }
  }

  function play(event, when, rate) {
    const muted = event.stroke === 'X', picking = event.strings.length === 1;
    const spread = muted ? .003 : event.stroke === 'U' ? .007 : .0095;
    event.pitches.forEach((midi,i) => {
      const string = event.strings[i], start = when + (event.delays ? event.delays[i]/rate : spread*i);
      const end = Math.min(when+(event.until-event.time)/rate,
                           event.durations ? start+event.durations[i]/rate : Infinity);
      if (start >= end) return;
      const prior = active[string];
      if (prior && !prior.joined && prior.end > start) {
        prior.gain.cancelScheduledValues(start);
        prior.gain.setTargetAtTime(0,start,.008);
        prior.source.stop(start+.048);
      }
      const source = ctx.createBufferSource(), vol = ctx.createGain();
      const key=event.sampleKeys?.[i]??midi;
      source.buffer = event.soft&&!muted ? mellow(key) : sample(key,muted);
      const release=event.releases?.[i];
      if (event.velocities) {
        // Per-note levels are measured independently, even within a grip.
        vol.gain.value=event.velocities[i]*.392/Math.pow(event.pitches.length,.32);
      } else {
        vol.gain.value = event.velocity*(picking ? .425 : .178)*(1-.038*i);
      }
      const tail=release==='damped'||release==='repluck' ? .004 :
                 release==='ring' ? .027 : release==='decay' ? .020 : release ? .014 : .008;
      const fade=release?Math.min(tail*3,(end-start)*.45):.022;
      const join=event.joins?.[i], level=vol.gain.value;
      const art=event.art?.[i];
      pitchMotion(source,art,start,rate);
      // Keep each sample intact. A short ramp softens the pick without
      // skipping the attack or shortening the decay.
      const rise=({hammer:.016,pull:.010,arrival:.018})[art?.kind]||join?.attack;
      const fadeAt=join?.to ? start+join.from/rate : Math.max(start,end-fade);
      if(rise && fadeAt-start>.001)
        cosine(vol.gain,start,Math.min(rise,(fadeAt-start)*.8),level,true);
      if(join?.to)cosine(vol.gain,fadeAt,(join.to-join.from)/rate,level,false);
      else vol.gain.setTargetAtTime(0,fadeAt,tail);
      source.connect(vol);
      vol.connect(bus);
      if(event.resonate)vol.connect(soundboard());
      source.start(start);
      source.stop(join?.to ? start+join.to/rate+.002 : end+.025);
      active[string] = {source,gain:vol.gain,joined:!!join?.to,end:Math.min(end,start+source.buffer.duration)};
    });
  }
  return {silence, play};
}
