'use strict';

// Render a short, deterministic guitar sample once per pitch. The excitation
// point sets the partials. Higher modes decay faster than the fundamental.
function guitarVoice(ctx) {
  const cache = new Map();
  const output = ctx.createDynamicsCompressor();
  output.threshold.value = -13;
  output.ratio.value = 3;
  output.knee.value = 9;
  output.attack.value = .004;
  output.release.value = .18;
  output.connect(ctx.destination);
  let bus, active = [];

  function sample(midi, muted) {
    const key = muted ? -midi : midi;
    if (cache.has(key)) return cache.get(key);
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
      const old = bus;
      old.gain.setTargetAtTime(0, ctx.currentTime, .006);
      setTimeout(() => old.disconnect(), 65);
    }
    bus = ctx.createGain();
    bus.connect(output);
    active = [];
  }
  silence();

  function play(event, when, rate) {
    const muted = event.stroke === 'X', picking = event.strings.length === 1;
    const spread = muted ? .003 : event.stroke === 'U' ? .007 : .0095;
    event.pitches.forEach((midi,i) => {
      const string = event.strings[i], start = when + (event.delays ? event.delays[i]/rate : spread*i);
      const end = Math.min(when+(event.until-event.time)/rate,
                           event.durations ? start+event.durations[i]/rate : Infinity);
      if (start >= end) return;
      const prior = active[string];
      if (prior && prior.end > start) {
        prior.gain.cancelScheduledValues(start);
        prior.gain.setTargetAtTime(0,start,.008);
        prior.source.stop(start+.048);
      }
      const source = ctx.createBufferSource(), vol = ctx.createGain();
      source.buffer = sample(midi,muted);
      vol.gain.value = event.velocity*(picking ? .425 : .178)*(1-.038*i);
      vol.gain.setTargetAtTime(0,Math.max(start,end-.022),.008);
      source.connect(vol);
      vol.connect(bus);
      source.start(start);
      source.stop(end+.025);
      active[string] = {source,gain:vol.gain,end:Math.min(end,start+source.buffer.duration)};
    });
  }
  return {silence, play};
}
