'use strict';
const $ = id => document.getElementById(id);
let en = false;
try { en = localStorage.getItem('guitarLab.language') === 'en'; } catch {}
const tr = (zh,english) => en ? english : zh;
const labels = [...document.querySelectorAll('[data-en]')];
for (const e of labels) e.dataset.zh = e.textContent;
let song, ctx, player, position = 0, loop = null, mode = 'fit', busy = false;
let frame, visible, section = -1, job;
function translate() {
  document.documentElement.lang = tr('zh-CN','en');
  document.title = tr('录音转六线谱','Audio to tab')+' · DuskTab';
  $('language').textContent = tr('English','中文');
  for (const e of labels) e.textContent = tr(e.dataset.zh,e.dataset.en);
  if (song) { section = -1; describe(); update(); }
}
$('language').onclick = () => {
  en = !en;
  try { localStorage.setItem('guitarLab.language',tr('zh','en')); } catch {}
  translate();
};
translate();

// Two continuous sources on one audio clock. Switching only changes the
// gain matrix, so A/B comparisons never seek, reload or drift.
function changeMode(id) {
  mode = id;
  for (const b of $('modes').children) b.setAttribute('aria-pressed',b.dataset.mode===mode);
  $('hint').textContent = {
    original:tr('只听原录音','Original only'),
    fit:tr('只听六线谱演奏','Generated guitar only'),
    mix:tr('原声和拟合各一半','Equal mix'),
    split:tr('左耳原声 · 右耳拟合','Left original · Right fitted')
  }[id];
  if (!player) return;
  const values = {original:[1,0,0,0],fit:[0,1,0,0],mix:[.5,.5,0,0],split:[0,0,1,1]}[id];
  player.gains.forEach((g,i) => {
    const value = values[i]*(i%2===0 ? song.gain : 1);
    g.gain.setTargetAtTime(value,ctx.currentTime,.006);
  });
}
for (const b of $('modes').children) b.onclick = () => changeMode(b.dataset.mode);

function now() {
  if (!player) return position;
  const t = player.offset + Math.max(0,ctx.currentTime-player.start);
  return loop && t>=loop.end ? loop.start + (t-loop.start)%(loop.end-loop.start) : Math.min(song.length,t);
}
function pause() {
  if (!player) return;
  position = now();
  const old = player;
  player = null;
  cancelAnimationFrame(frame);
  old.master.gain.setTargetAtTime(0,ctx.currentTime,.004);
  for (const source of old.sources) source.stop(ctx.currentTime+.03);
  setTimeout(() => old.master.disconnect(),100);
  update();
}
function start() {
  if (busy || player || !song) return;
  if (!ctx) ctx = new AudioContext();
  ctx.resume().catch(() => fail(tr('浏览器无法开始播放','Playback unavailable')));
  if (position >= song.length-.005) position = loop?.start ?? 0;
  const master = ctx.createGain(), merger = ctx.createChannelMerger(2);
  const gains = Array.from({length:4},() => ctx.createGain());
  for (const g of gains) g.gain.value = 0;
  merger.connect(master);
  master.connect(ctx.destination);
  const sources = [song.source,song.buffer].map((buffer,i) => {
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    if (loop) { src.loop = true; src.loopStart = loop.start; src.loopEnd = loop.end; }
    src.connect(gains[i]).connect(master);
    // Downmix both recordings before assigning one to each ear.
    gains[i+2].channelCount = 1;
    gains[i+2].channelCountMode = 'explicit';
    src.connect(gains[i+2]).connect(merger,0,i);
    return src;
  });
  const time = ctx.currentTime+.025;
  player = {sources,gains,master,offset:position,start:time};
  changeMode(mode);
  for (const src of sources) src.start(time,position);
  tick();
}
function tick() {
  if (!player) return;
  if (!loop && now()>=song.length) { pause(); return; }
  update();
  frame = requestAnimationFrame(tick);
}
function seek(t) {
  const playing = !!player;
  pause();
  position = clamp(t,0,song.length);
  if (loop) setLoop(true);
  if (playing) start();
  update();
}
function setLoop(enabled) {
  const a = Math.min(segmentCount(song)-1,Math.floor(position/segmentSeconds))*segmentSeconds;
  loop = enabled ? {start:a,end:Math.min(song.length,a+segmentSeconds)} : null;
  $('loop').setAttribute('aria-pressed',enabled);
}
$('loop').onclick = () => {
  const playing = !!player;
  pause();
  setLoop(!loop);
  if (loop) position = loop.start;
  if (playing) start();
  update();
};
$('play').onclick = () => player ? pause() : start();
$('seek').oninput = e => seek(+e.target.value);
$('prev').onclick = () => seek((section-1)*segmentSeconds);
$('next').onclick = () => seek((section+1)*segmentSeconds);
$('segment').onchange = e => seek(+e.target.value*segmentSeconds);
$('score').onclick = e => {
  const part = e.target.closest('.fret');
  if (!part) return;
  const n = song.notes[part.dataset.ix];
  seek(n.t);
  $('inspect').textContent = noteLabel(n);
};
document.addEventListener('keydown',e => {
  if (!song || busy || e.altKey || e.metaKey || e.ctrlKey || e.target.closest('input,button,select,a')) return;
  if (e.code==='Space') { e.preventDefault(); $('play').click(); }
  if (/^[1-4]$/.test(e.key)) $('modes').children[+e.key-1]?.click();
});

const phone = matchMedia('(max-width:680px)');
phone.onchange = () => { section = -1; if (song) update(); };
function update() {
  const t = now(), count = segmentCount(song), current = Math.min(count-1,Math.floor(t/segmentSeconds));
  $('seek').value = t;
  $('time').textContent = clock(t)+' / '+clock(song.length);
  $('play').textContent = player ? tr('暂停','Pause') : tr('播放','Play');
  if (current!==section) {
    section = current;
    $('prev').disabled = section===0;
    $('next').disabled = section===count-1;
    $('segment').value = section;
    const first = phone.matches ? section : section-section%2;
    visible = staff(song,first,phone.matches ? 1 : 2);
    $('score').replaceChildren(visible.el);
    $('inspect').textContent = tr('点击品位跳到对应位置','Click a fret to seek');
  }
  visible.move(t);
}

function draw() {
  const canvas = $('waves'), g = canvas.getContext('2d'), w = canvas.width, h = canvas.height/2;
  g.clearRect(0,0,w,2*h);
  const tracks = [song.mono,song.buffer.getChannelData(0)];
  const levels = tracks.map((x,i) => {
    const a = [];
    for (let k=0; k<w; k+=4) {
      const start = Math.floor(k*x.length/w), end = Math.ceil((k+4)*x.length/w);
      a.push(rms(x.subarray(start,end))*(i?1:song.gain));
    }
    return a;
  });
  const scale = (h-6)/Math.max(1e-5,...levels.flat());
  levels.forEach((values,i) => {
    g.fillStyle = i ? '#f27451' : '#efd5a6';
    values.forEach((v,k) => {
      const size = Math.max(1.2,scale*v);
      g.fillRect(4*k,h*(i+.5)-size/2,3,size);
    });
  });
}
function describe() {
  $('meta').textContent = [song.notes.length+tr(' 个音',' notes'),song.tuning.map(pitchName).join(' '),
    tr('浏览器本地处理','Processed in browser')].join('  ·  ');
  $('fitStatus').textContent = tr('调整力度和延音，保留音符','Adjusts dynamics and sustain');
  changeMode(mode);
}
function fail(message) {
  $('error').textContent = message;
  $('error').hidden = false;
}
function lock(value) {
  busy = value;
  for (const id of ['open','example','tuning','play','tone','strength','replace','wav','print','language']) $(id).disabled = value;
}
function stage(message,percent) {
  $('stage').textContent = message;
  $('meter').value = percent;
}
function home() {
  pause();
  job?.abort();
  job = null;
  song = null;
  loop = null;
  position = 0;
  section = -1;
  visible = null;
  lock(false);
  $('pages').replaceChildren();
  $('score').replaceChildren();
  $('progress').hidden = $('result').hidden = $('error').hidden = true;
  $('drop').hidden = $('setup').hidden = false;
}
$('replace').onclick = $('cancel').onclick = home;

function recognize(audio,tuning,signal) {
  return new Promise((resolve,reject) => {
    const worker = new Worker('worker.js');
    const stop = () => { worker.terminate(); reject(new Error('cancelled')); };
    signal.addEventListener('abort',stop,{once:true});
    const done = () => { worker.terminate(); signal.removeEventListener('abort',stop); };
    worker.onerror = e => { done(); reject(new Error(e.message)); };
    worker.onmessage = ({data}) => {
      if (data.progress !== undefined) {
        stage(tr('识别音高、起音和弦位','Detecting notes and strings'),8+72*data.progress);
        return;
      }
      done();
      if (data.error) reject(new Error(data.error)); else resolve(data.notes);
    };
    worker.postMessage({audio,tuning});
  });
}

// Use only the audio bytes of the existing public study. Its precomputed
// notes, timing and fingering are never passed to this page's recognizer.
async function example(signal) {
  const page = await (await fetch('../play/index.html',{signal})).text();
  const raw = page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
  const sample = JSON.parse(raw).find(s => s.study==='red-river');
  return Uint8Array.from(atob(sample.recording.split(',')[1]), c => c.charCodeAt(0)).buffer;
}
async function analyze(file) {
  if (busy || song) return;
  if (file && file.size>120000000) return fail(tr('文件超过 120 MB，请先截取一段。','Choose a file under 120 MB.'));
  job = new AbortController();
  const {signal} = job;
  lock(true);
  $('drop').hidden = $('setup').hidden = $('error').hidden = true;
  $('progress').hidden = false;
  stage(tr('读取录音','Reading audio'),2);
  let message = tr('无法读取音频，请换用 MP3、WAV 或 FLAC。','Cannot read audio. Try MP3, WAV or FLAC.');
  try {
    const bytes = await (file ? file.arrayBuffer() : example(signal));
    signal.throwIfAborted();
    const source = await new OfflineAudioContext(2,1,48000).decodeAudioData(bytes);
    signal.throwIfAborted();
    const length = source.duration;
    if (length<.5 || length>360) {
      message = tr('请选择 0.5 秒到 6 分钟的音频。','Choose 0.5 seconds to 6 minutes of audio.');
      throw new Error('duration');
    }
    const tuning = [+$('tuning').value,45,50,55,59,64];
    const monoCtx = new OfflineAudioContext(1,Math.round(16000*length),16000);
    const src = monoCtx.createBufferSource();
    src.buffer = source;
    src.connect(monoCtx.destination);
    src.start();
    const mono = (await monoCtx.startRendering()).getChannelData(0).slice();
    signal.throwIfAborted();
    message = tr('未找到清晰的吉他音符。试试音量较大的独奏录音。','No clear notes. Try a louder solo guitar recording.');
    if (!(peak(mono)>1e-5)) throw new Error('silence');
    message = tr('识别模型加载失败。请使用新版 Chrome 或 Edge，通过 HTTPS 或 localhost 打开。','Could not load model. Use a recent Chrome or Edge over HTTPS or localhost.');
    const events = await recognize(mono,tuning,signal);
    signal.throwIfAborted();
    if (!events.length) {
      message = tr('未识别出可演奏的音符，请尝试更清晰的吉他独奏。','No playable notes detected. Try a clearer solo.');
      throw new Error('empty');
    }
    const name = file ? file.name.replace(/\.[^.]+$/,'') : tr('红河谷 · 合成示例','Red River Valley · synthetic study');
    const draft = {name,events,tuning,source,length,mono,
      peak:Math.max(...Array.from({length:source.numberOfChannels},(_,i)=>peak(source.getChannelData(i))))};
    stage(tr('对照原声，拟合力度与延音','Fitting guitar dynamics and sustain'),86);
    message = tr('无法合成回放，请检查音源连接或换用较短的录音。','Rendering failed. Check the sample download or try a shorter file.');
    const audio = await fit(draft,$('tone').value,+$('strength').value);
    signal.throwIfAborted();
    song = {...draft,...audio};
    $('title').textContent = name;
    $('seek').max = length;
    $('segment').replaceChildren(...Array.from({length:segmentCount(song)},(_,i)=>new Option(clock(i*segmentSeconds),i)));
    $('progress').hidden = true;
    $('result').hidden = false;
    mode = 'fit';
    setLoop(false);
    draw();
    describe();
    update();
    lock(false);
    job = null;
  } catch (e) {
    if (signal.aborted) return;
    console.warn(e);
    home();
    fail(message);
  }
}
$('open').onclick = () => $('file').click();
$('file').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (f) analyze(f);
};
$('example').onclick = () => analyze(null);
document.ondragover = e => { e.preventDefault(); if (!busy && !song) $('drop').classList.add('drag'); };
document.ondragleave = () => $('drop').classList.remove('drag');
document.ondrop = e => {
  e.preventDefault();
  $('drop').classList.remove('drag');
  if (e.dataTransfer.files.length) analyze(e.dataTransfer.files[0]);
};

async function refit() {
  const playing = !!player;
  pause();
  lock(true);
  $('error').hidden = true;
  $('fitStatus').textContent = tr('重新渲染中…','Rendering…');
  try {
    Object.assign(song,await fit(song,$('tone').value,+$('strength').value));
    draw();
    section = -1;
    update();
  } catch(e) {
    console.warn(e);
    $('tone').value = song.id;
    $('amount').textContent = $('strength').value = song.strength;
    fail(tr('切换失败，已保留上一次回放。','Could not switch. Previous performance retained.'));
  } finally {
    lock(false);
    describe();
    if (playing) start();
  }
}
$('tone').onchange = $('strength').onchange = refit;
$('strength').oninput = () => { $('amount').textContent = $('strength').value; };
$('wav').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(waveFile(song.buffer));
  a.download = song.name.replace(/[<>:"/\\|?*]/g,'_')+'-DuskTab.wav';
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
};
window.onbeforeprint = () => { if (song) { pause(); sheets(song); } };
window.onafterprint = () => $('pages').replaceChildren();
$('print').onclick = () => window.print();
