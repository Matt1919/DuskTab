'use strict';
importScripts('model.js');

// GuitarSet validation sweep, no Basic Pitch side input. Use the range of
// the distributed sample banks. A note must be both playable and audible.
const THRESHOLD = .92;
function attacks(pred, tuning) {
  const rows = [], total = pred.length / (PITCHES * 8);
  const at = (t, k) => 8 * (t * PITCHES + k);
  for (let t = 0; t < total; t++) {
    for (let k = tuning[0] - LOW; k <= 84 - LOW; k++) {
      const start = at(t, k), peak = pred[start];
      if (peak < .9) continue;
      let isPeak = true, held = 0;
      for (let j = Math.max(0, t - 3); j <= Math.min(total - 1, t + 3); j++) {
        const p = pred[at(j, k)];
        if (p > peak || (p === peak && j < t)) isPeak = false;
      }
      if (!isPeak) continue;
      for (let j = 1; j <= 4; j++) held += pred[at(Math.min(total - 1, t + j), k) + 1];
      const score = .87 * peak + .13 * held / 4;
      if (score < THRESHOLD) continue;
      let frames = Math.min(total - t, 100);
      for (let i = 3; i + 1 < frames; i++) {
        if (pred[at(t+i,k)+1] < .37 && pred[at(t+i+1,k)+1] < .37) { frames = i; break; }
      }
      const logits = new Array(6).fill(0), size = Math.min(frames, 6);
      for (let i = 0; i < size; i++) {
        for (let j = 0; j < 6; j++) logits[j] += pred[at(t+i,k)+2+j] / size;
      }
      rows.push({t:t / 50, m:k + LOW, score, logits, d:Math.max(.08, frames / 50)});
    }
  }
  return rows;
}

function finger(rows, tuning, duration) {
  const notes = [], last = [], byPitch = new Map();
  let hand = 3;
  for (let i = 0; i < rows.length;) {
    // Solve simultaneous notes together. A beam allows a high note with
    // only one feasible string to displace an earlier tentative fingering.
    let j = i + 1;
    while (j < rows.length && rows[j].t - rows[i].t <= .031) j++;
    const group = rows.slice(i, j).sort((a,b) => b.m - a.m);
    let beam = [{cost:0, chosen:[], mask:0, high:0, low:Infinity}];
    for (const n of group) {
      const next = [], best = Math.max(...n.logits);
      for (const state of beam) {
        next.push({...state, cost:state.cost + 14 + 65 * (n.score - THRESHOLD)});
        for (let k = 0; k < 6; k++) {
          const f = n.m - tuning[k], s = 6 - k;
          if (f < 0 || f > 20 || (state.mask & (1 << k))) continue;
          const prior = last[s];
          const overlap = prior && prior.m !== n.m ? Math.max(0, prior.t + prior.d - n.t) : 0;
          const high = Math.max(state.high,f), low = f ? Math.min(state.low,f) : state.low;
          const cost = .56 * Math.min(10,best - n.logits[k]) + .09*f + (f ? .24*Math.abs(f-hand) : 0)
            + Math.min(3.5, 11*overlap) + 1.2*Math.max(0,high-low-4)
            + (state.chosen.at(-1)?.s > s ? 1.8 : 0);
          next.push({cost:state.cost+cost, mask:state.mask|(1<<k), high, low,
            chosen:[...state.chosen,{t:n.t,m:n.m,s,f,d:n.d}]});
        }
      }
      beam = next.sort((a,b) => a.cost-b.cost).slice(0,32);
    }
    const grip = beam[0];
    if (grip.high) hand = .3*hand + .7*(grip.low + grip.high)/2;
    for (const n of grip.chosen.sort((a,b) => a.t-b.t || a.m-b.m)) {
      if (duration - n.t < .015) continue;
      for (const prev of new Set([last[n.s], byPitch.get(n.m)])) {
        if (prev) {
          const gap = n.t - prev.t;
          prev.d = Math.min(prev.d, gap);
          prev.next = Math.min(prev.next, gap);
        }
      }
      n.next = duration - n.t;
      n.d = Math.min(n.d,n.next);
      notes.push(n);
      last[n.s] = n;
      byPitch.set(n.m,n);
    }
    i = j;
  }
  return notes;
}

async function file(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url);
  return r;
}
self.onmessage = async ({data:{audio,tuning}}) => {
  try {
    const [model, index, wasm] = await Promise.all([
      file('../src/guitar_poc/guitar08.onnx').then(r => r.arrayBuffer()),
      file('layers.json').then(r => r.json()),
      file('row.wasm').then(r => r.arrayBuffer())
    ]);
    const infer = await network(model, index, wasm);
    const progress = value => postMessage({progress:value});
    const pred = infer(features(audio, progress), progress);
    postMessage({notes:finger(attacks(pred, tuning), tuning, audio.length / 16000)});
  } catch (e) {
    postMessage({error:String(e)});
  }
};
