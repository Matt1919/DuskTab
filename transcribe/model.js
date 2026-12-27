// Browser inference for guitar08. Mirrors spectrum.py and the fixed ONNX graph.
// No general ONNX runtime or separate copy of the model weights is required.
'use strict';
const HOP = 320, PITCHES = 51, LOW = 38, CHANNELS = 27, BLOCK = 384;
const sigmoid = x => 1 / (1 + Math.exp(-x));

function spectrum(size) {
  const n = 2 * size, re = new Float64Array(n), im = new Float64Array(n);
  const rev = new Uint16Array(n), win = new Float64Array(size);
  const cos = new Float64Array(size), sin = new Float64Array(size);
  for (let i = 0; i < n; i++) rev[i] = (rev[i >> 1] >> 1) | ((i & 1) * size);
  for (let i = 0; i < size; i++) {
    win[i] = (1 - Math.cos(2 * Math.PI * i / (size - 1))) / (size - 1);
    cos[i] = Math.cos(-Math.PI * i / size);
    sin[i] = Math.sin(-Math.PI * i / size);
  }
  return (audio, center) => {
    re.fill(0);
    im.fill(0);
    const start = center - size / 2;
    for (let i = Math.max(0, -start); i < Math.min(size, audio.length - start); i++) {
      re[rev[i]] = win[i] * audio[i + start];
    }
    for (let d = 1; d < n; d *= 2) {
      const step = size / d;
      for (let k = 0; k < n; k += 2 * d) {
        for (let a = k, w = 0; a < k + d; a++, w += step) {
          const b = a + d, x = re[b] * cos[w] - im[b] * sin[w], y = im[b] * cos[w] + re[b] * sin[w];
          re[b] = re[a] - x;
          im[b] = im[a] - y;
          re[a] += x;
          im[a] += y;
        }
      }
    }
    for (let i = 0; i <= size; i++) re[i] = Math.sqrt(re[i] ** 2 + im[i] ** 2);
    return re;
  };
}

function features(audio, progress) {
  const frames = Math.ceil(audio.length / HOP);
  const x = new Float32Array(frames * PITCHES * CHANNELS), peaks = new Float32Array(frames);
  const groups = new Map(), multiples = [1, 2, 3, 4, 5, 6, 7, .5, 1/3, 1, 2, 3, 4];
  for (let p = 0; p < PITCHES; p++) {
    for (let i = 0; i < 13; i++) {
      const f = 440 * 2 ** ((p + LOW - 69) / 12) * multiples[i];
      if (f >= 7950) continue;
      const size = i >= 9 ? 512 : Math.min(4096, Math.max(256, 2 ** Math.round(Math.log2(16000 * 23 / f))));
      const bin = f * size / 8000, k = Math.floor(bin);
      if (!groups.has(size)) groups.set(size, []);
      groups.get(size).push([p * CHANNELS + i, k, bin - k]);
    }
  }
  let done = 0;
  for (const [size, bins] of groups) {
    const fft = spectrum(size);
    for (let t = 0; t < frames; t++) {
      const mag = fft(audio, t * HOP), base = t * PITCHES * CHANNELS;
      let peak = peaks[t];
      for (const [i, k, alpha] of bins) {
        const v = mag[k] * (1 - alpha) + mag[k + 1] * alpha;
        x[base + i] = v;
        peak = Math.max(peak, v);
      }
      peaks[t] = peak;
      if (t % 256 === 0) progress(.38 * (done + t / frames) / groups.size);
    }
    done++;
  }
  peaks.sort();
  const q = (frames - 1) * .95, a = Math.floor(q);
  const ref = Math.max(1e-6, peaks[a] + (q - a) * (peaks[Math.ceil(q)] - peaks[a]), .025 * peaks.at(-1));
  const prev = new Float32Array(PITCHES * 13);
  for (let t = 0; t < frames; t++) {
    for (let p = 0; p < PITCHES; p++) {
      const base = (t * PITCHES + p) * CHANNELS;
      for (let j = 0; j < 13; j++) {
        const v = Math.log1p(x[base + j] * (1000 / ref));
        x[base + j] = (v - 2) * .55;
        x[base + j + 13] = t ? v - prev[p * 13 + j] : 0;
        prev[p * 13 + j] = v;
      }
      x[base + 26] = (p + LOW - 63) / 20;
    }
  }
  return x;
}

async function network(model, index, wasm) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', model));
  if (Array.from(digest, v => v.toString(16).padStart(2, '0')).join('') !== index.sha256)
    throw new Error('Model and index differ');
  const {instance} = await WebAssembly.instantiate(wasm);
  const {memory, row} = instance.exports;
  const heap = new Float32Array(memory.buffer);
  let offset = 0;
  const layers = index.layers.map(([wo, bo, out, cin, h, w, step]) => {
    const count = out * cin * h * w;
    const weights = new Float32Array(model.slice(wo, wo + 4 * count));
    const bias = new Float32Array(model.slice(bo, bo + 4 * out));
    const ptr = offset;
    if (out === 32) {
      // Reorder OIHW filters to H W I O for the SIMD inner loop.
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++)
        for (let i = 0; i < cin; i++) for (let j = 0; j < out; j++)
          heap[offset++] = weights[((j * cin + i) * h + y) * w + x];
    }
    return {ptr, weights, bias, out, cin, h, w, step};
  });
  const width = PITCHES + 2, slot = (BLOCK + 40) * width * 32;
  const A = offset, B = A + slot, C = B + slot;
  if (C + slot > heap.length) throw new Error('Insufficient SIMD scratch space');

  function conv(layer, input, output, frames, residual = -1) {
    const {bias, cin, h, w, ptr, step} = layer;
    const stride = width * 32;
    heap.fill(0, output, output + frames * stride);
    for (let t = 0; t < frames; t++) {
      const start = output + t * stride + 32, end = start + 32 * PITCHES;
      for (let i = start; i < end; i += 32) heap.set(bias, i);
      for (let y = 0; y < h; y++) {
        const j = t + (y - (h >> 1)) * step;
        if (j < 0 || j >= frames) continue;
        const src = input + (j * width + 1 - (w >> 1)) * cin;
        row(4 * src, 4 * (ptr + y * w * cin * 32), 4 * start, w * cin * 4, cin * 4);
      }
      for (let i = start; i < end; i++) {
        const v = heap[i] + (residual >= 0 ? heap[i - output + residual] : 0);
        heap[i] = v * sigmoid(v);
      }
    }
  }

  function dense(layer, src, dst, pos, activate) {
    for (let o = 0; o < layer.out; o++) {
      let v = layer.bias[o];
      for (let j = 0; j < layer.cin; j++) v += src[j] * layer.weights[o * layer.cin + j];
      dst[pos + o] = activate ? v * sigmoid(v) : v;
    }
  }

  return function infer(spec, progress) {
    const total = spec.length / (PITCHES * CHANNELS), pred = new Float32Array(total * PITCHES * 8);
    const z = new Float32Array(33), hidden = new Float32Array(24);
    for (let start = 0; start < total; start += BLOCK) {
      const base = Math.max(0, start - 20), frames = Math.min(total, start + BLOCK + 20) - base;
      heap.fill(0, A, A + frames * width * CHANNELS);
      for (let t = 0; t < frames; t++) {
        const j = (base + t) * PITCHES * CHANNELS;
        heap.set(spec.subarray(j, j + PITCHES * CHANNELS), A + (t * width + 1) * CHANNELS);
      }
      conv(layers[0], A, B, frames);
      let input = B, output = C;
      for (let k = 1; k <= 9; k += 2) {
        conv(layers[k], input, A, frames);
        conv(layers[k + 1], A, output, frames, input);
        [input, output] = [output, input];
      }
      for (let t = start; t < Math.min(start + BLOCK, total); t++) {
        for (let p = 0; p < PITCHES; p++) {
          const pos = input + ((t - base) * width + p + 1) * 32, ix = (t * PITCHES + p) * 8;
          for (let j = 0; j < 32; j++) z[j] = heap[pos + j];
          z[32] = (p + LOW - 63) / 20;
          dense(layers[11], z, pred, ix, false);
          pred[ix] = sigmoid(pred[ix]);
          pred[ix + 1] = sigmoid(pred[ix + 1]);
          dense(layers[12], z, hidden, 0, true);
          dense(layers[13], hidden, pred, ix + 2, false);
        }
      }
      progress(.38 + .62 * Math.min(1, (start + BLOCK) / total));
    }
    return pred;
  };
}
