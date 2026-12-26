'use strict';
const $ = id => document.getElementById(id);
const book = JSON.parse($('data').textContent);
$('data').remove();
const audio = $('audio');
const styles = {
  recorded:'原曲律动', strum:'扫弦', pick:'分解和弦', mixed:'混合'
};
const help = {
  recorded:'还原度达到 70 且关闭难度适配后，显示逐音六线谱。',
  strum:'按强弱拍上下扫，向右拖动可加入切分和更密的扫弦。',
  pick:'换和弦先拨低音。还原度达到 45 后优先采用录音中能按出的音，数字对应弦号。',
  mixed:'按每四小节的吉他响度和扫弦密度，弱段分解，强段扫弦。'
};
const clock=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
let song, plan, bars, lyrics, index, style = 'strum';
let originalMix, useMix=false, compareBar=-1, compareStyle='pick', beforeCompare=null;
let barNodes=[], cueNodes=[], selected=-1, activeBeat=-1, activeCue=-1, sounding;
let ctx, voice, lastTick=-1, loopSize=0, loopStart=0, follow=true;
let traced = new Map();
const libraries=JSON.parse($('timbres').textContent);
$('timbres').remove();
const sampleSets=new Map(), voices=new Map(), loading=new Map();
const ringingStrings=[];
window.DuskTabSamples={};

async function sampleData(name){
  if(libraries!=='external')return libraries[name];
  if(!['steel','nylon','clean'].includes(name))throw Error('Unknown bank');
  if(!window.DuskTabSamples[name]){
    await new Promise((resolve,reject)=>{
      const tag=document.createElement('script');
      tag.src='../src/guitar_poc/sounds/'+name+'.js';
      tag.onload=resolve;
      tag.onerror=()=>reject(Error('Sample download failed'));
      document.head.appendChild(tag);
    });
  }
  return window.DuskTabSamples[name];
}
const signs={slide:'S',hammer:'H',pull:'P',vibrato:'~'};
const techniqueNames={slide:'滑音',hammer:'击弦',pull:'勾弦',vibrato:'揉弦'};
let timbre='synth', pendingBank=0, bankReady=null, playRequest=0;

async function getSamples(name){
  if(name==='synth')return null;
  if(sampleSets.has(name))return sampleSets.get(name);
  if(!loading.has(name)){
    const task=decodeSamples(name).finally(()=>loading.delete(name));
    loading.set(name,task);
  }
  return loading.get(name);
}
async function decodeSamples(name){
  const samples={}, zones=await sampleData(name), decoder=new OfflineAudioContext(1,1,24000);
  for(const [m,rows] of Object.entries(zones)){
    for(const [a,b,encoded] of rows){
      const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(encoded):Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
      const pcm=await decoder.decodeAudioData(bytes.buffer);
      if(!pcm.length||pcm.sampleRate!==24000)throw Error('Invalid guitar sample');
      samples[m+'_'+a]=pcm.getChannelData(0).slice();
    }
  }
  const result={samples,zones};
  sampleSets.set(name,result);
  return result;
}
function instrument(){
  if(!voices.has(timbre))voices.set(timbre,guitarVoice(ctx,sampleSets.get(timbre)?.samples,ringingStrings));
  return voices.get(timbre);
}
function applyBank(event){
  if(timbre==='synth'||event.stroke==='X')return event;
  const {samples,zones}=sampleSets.get(timbre);
  const keys=event.pitches.map((m,i)=>{
    const root=Math.max(38,Math.min(84,m));
    const velocity=Math.min(127,Math.max(1,Math.round((event.velocities?.[i]??event.velocity)*103)));
    const [layer]=zones[root].find(([a,b])=>a<=velocity&&velocity<=b);
    const key=m+'_'+layer;
    if(!samples[key]){
      const x=samples[root+'_'+layer], step=2**((m-root)/12);
      const y=new Float32Array(Math.floor((x.length-1)/step));
      for(let j=0;j<y.length;j++){
        const t=j*step, k=Math.floor(t);
        y[j]=x[k]+(x[k+1]-x[k])*(t-k);
      }
      samples[key]=y;
    }
    return key;
  });
  return {...event,sampleKeys:keys};
}
function bankState(){
  const tab=!!plan.tab, available=!!song.ornaments;
  $('timbreRow').hidden=!libraries&&!available;
  $('timbreLabel').hidden=!libraries;
  $('artLabel').hidden=!available || !tab;
  $('artMode').disabled=!tab;
  const count=plan.events.reduce((n,e)=>n+(e.art||[]).filter(a=>signs[a?.kind]).length,0);
  $('bankState').textContent=!available||!tab?'':
    $('artMode').value==='base'?'':count?'H / P / S / ~  ·  '+count:'本段未检测到可靠装饰音';
}
async function selectBank(next,manual=false){
  const request=++pendingBank;
  $('timbre').value=next;
  $('bankState').textContent='正在加载音色';
  try{
    await getSamples(next);
    if(request!==pendingBank)return;
    timbre=next;
    // Keep already scheduled notes and their tails. The next unscheduled
    // attack uses the new voice, with string reuse shared across voices.
    if(ctx)voice=instrument();
    if(manual && $('mode').value==='mix'){
      $('mode').value='guitar';
      source();
    }
    bankState();
  }catch(err){
    if(request!==pendingBank)return;
    $('timbre').value=timbre;
    $('bankState').textContent='音源加载失败，已保留原音色';
    console.error(err);
  }
}
$('timbre').onchange=()=>{bankReady=selectBank($('timbre').value,true)};
$('artMode').onchange=()=>{audible();arrange('articulation')};

function el(parent,tag,cls,content){
 const node=document.createElement(tag);
 if(cls)node.className=cls;
 if(content!==undefined)node.textContent=content;
 parent.append(node);return node;
}
function diagram(parent,name){
 const c=el(parent,'div','finger',name),shape=plan.shapes[name];
 const start=Math.max(1,Math.max(...[...shape].map(v=>Number(v)||0))-3);
 c.dataset.shape=name;
 c.title=name+' · '+shape+' (6 → 1)';
 const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg');
 s.setAttribute('viewBox','0 0 76 89');s.setAttribute('role','img');s.setAttribute('aria-label',c.title);c.append(s);
 function mark(type,attrs,label){
  const z=document.createElementNS(ns,type);
  for(const [key,v] of Object.entries(attrs))z.setAttribute(key,v);
  if(label)z.textContent=label;s.append(z);
 }
 const line=(x1,y1,x2,y2,w)=>mark('line',{x1,y1,x2,y2,stroke:'#7a6550','stroke-width':w});
 for(let i=0;i<=4;i++)line(14,18+i*14,69,18+i*14,i===0&&start===1?3:1);
 if(start>1)mark('text',{x:0,y:29,fill:'#774232','font-size':12},String(start));
 [...shape].forEach((f,i)=>{
   const x=14+i*11;line(x,18,x,74,1.2-.1*i);
   if(f==='x'||f==='0')mark('text',{x,y:12,'text-anchor':'middle','font-size':13,fill:'#51372a'},f==='x'?'×':'○');
   else mark('circle',{cx:x,cy:25+(Number(f)-start)*14,r:4.7,fill:'#8c3021'});
   mark('text',{x,y:87,'text-anchor':'middle','font-size':11,fill:'#774232'},f);
 });
}
function locate(arr,t,key){
 let l=0,r=arr.length;while(l<r){let m=(l+r)>>1;if(arr[m][key]<=t)l=m+1;else r=m;}return l-1;
}

function barNode(parent,b){
 const node=el(parent,'button','bar'); node.dataset.number=b.number;
 const heading=el(node,'span','bar-header');
 el(heading,'span','',String(b.number).padStart(2,'0')+'  '+clock(b.start));
 const tag=el(heading,'span',b.uncertain?'warn':'',[
   b.beats.length!==song.meter?b.beats.length+'拍':'',
   b.quick?'换把快':!b.tab&&b.suggested?'稀疏':'',b.simplified?'简':'',b.uncertain?'△':'',
   !b.tab && style==='mixed' ? (b.technique==='pick'?'分解':'扫弦'):''
 ].filter(Boolean).join(' '));
 if(!b.tab && b.suggested)tag.title='这一小节识别到的扫弦很少';
 const group=el(node,'span','beats');
 b.beats.forEach((beat,i)=>{
   const cell=el(group,'span','beat'),repeat=i>0&&b.beats[i-1].shape===beat.shape;
   const label=el(cell,'span',repeat?'chord cont':'chord',repeat?'–':beat.shape);
   if (!repeat && beat.shape.length>2) label.classList.add('long');
   if (beat.shape.includes('/')) label.classList.add('slash');
   if (beat.shape.length>=5) label.classList.add('wide');
   const bass=beat.bass_pc!=null ? ' · 低音候选 '+Object.keys(song.shapes)[2*beat.bass_pc] : '';
   cell.title='识别 '+beat.detected+(beat.color||'')+' · 指法 '+beat.shape+bass+
     (beat.adaptation?' · 原指法 '+beat.originalShape:'')+' · 和弦支持度 '+beat.support+
     (beat.mix_chord?' · 整曲模型 '+beat.mix_chord:'')+' · 小节难度 '+b.difficulty.score;
   if(b.tab)return;
   const hits=el(cell,'span','hitline'),counts=el(cell,'span','hitline');
   for(let k=0;k<b.subdivision;k++){
     const idx=i*b.subdivision+k,code=b.pattern[idx];
     const h=el(hits,'span',b.technique==='pick'||/[1-6]/.test(code)?'hit pick':(code==='-'||code===b.observed[idx])?'hit':'hit added');
     if(code==='D'||code==='U'){
       h.innerHTML='<svg viewBox="0 0 12 22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2v17m-4-6 4 6 4-6"/></svg>';
       if(code==='U')h.firstChild.style.transform='rotate(180deg)';
     }else h.textContent=code==='X'?'×':code==='-'?'·':code;
     const note=traced.get(b.number+'-'+idx);
     if(note){
       h.classList.add('traced');
       h.title='吉他分轨 · 第 '+code+' 弦 · '+note.noteTime.toFixed(2)+' 秒起音'+
         (note.noteDuration?' · 估计延音 '+note.noteDuration.toFixed(2)+' 秒':'');
     }
     el(counts,'span','count',k===0?i+1:b.subdivision===2?'&':['','e','&','a'][k]);
   }
 });
 if(b.tab){
   const staff=el(node,'span','tabStaff');
   const tuning=el(staff,'span','stringNames');
   for(const s of (plan.openStrings[0]===38?'eBGDAD':'eBGDAE'))el(tuning,'span','',s);
   for(const e of b.tab){
     const hit=el(staff,'span','hit tabColumn');
     if(!e.offbeat)hit.classList.add('onBeat');
     hit.title=e.time.toFixed(2)+'s · '+e.strings.map((s,i)=>s+'/'+e.frets[6-s]).join('  ');
     for(let s=1;s<=6;s++){
       const fret=e.frets[6-s],art=e.art?.[e.strings.indexOf(s)]?.kind;
       const sign=signs[art]||'';
       const note=el(hit,'span',sign?'orn':'',fret==null?'':String(fret)+sign);
       if(sign){note.title=techniqueNames[art];hit.classList.add('hasArt');}
     }
     hit.onclick=ev=>{ev.stopPropagation();seekTo(e.time);};
   }
   if(!b.tab.length) el(staff,'span','emptyTab','—');
 }
 node.onclick=()=>seekTo(b.start);
 node.setAttribute('aria-label','第 '+b.number+' 小节 '+b.beats.map(v=>v.shape).join(' ')+' '+b.pattern);
 return node;
}

function header(){
 $('meta').replaceChildren();$('library').replaceChildren();
 [song.artist,song.bpm+' BPM',song.meter+'/4 主拍号',bars.length+' 小节',plan.openStrings?.[0]===38?'Drop D · 第六弦降到 D':song.scene==='drop_d'?'标准调弦编配':'标准调弦',plan.capo?'变调夹 '+plan.capo+' 品':'不夹变调夹 · 原调'].filter(Boolean).forEach(t=>el($('meta'),'b','',t));
 const types=new Map();
 for(const b of bars)for(const v of b.beats)if(v.chord!=='N'){
   const n=v.shape;types.set(n,(types.get(n)||0)+1);
 }
 for(const [n] of [...types].sort((a,b)=>b[1]-a[1]))diagram($('library'),n);
}
function render(){
 $('systems').replaceChildren();
 const rows=Math.ceil(bars.length/4),pages=1+Math.ceil(Math.max(0,rows-6)/9);
 let pos=0;
 const cues=Array.from({length:rows},()=>[]);
 for(const line of lyrics){
   const ix=Math.max(0,locate(bars,line.time,'start'));
   cues[Math.floor(ix/4)].push({line,bar:ix+1});
 }
 for(let p=0;p<pages;p++){
   const page=el($('systems'),'div','sheet');
   const head=el(page,'div','print-title');el(head,'b','',song.title);el(head,'span','',$('selection').textContent+'  ·  '+song.bpm+' BPM  ·  Capo '+plan.capo);
   const size=p===0?Math.min(6,rows):Math.ceil((rows-pos)/(pages-p));
   for(let n=0;n<size;n++,pos++){
     const sys=el(page,'div','system'),staff=el(sys,'div','staff');
     bars.slice(4*pos,4*pos+4).forEach(b=>barNode(staff,b));
     const line=el(sys,'div','cues');
     for(const cue of cues[pos]){
       const btn=el(line,'button','cue');el(btn,'small','',String(cue.bar).padStart(2,'0'));
       el(btn,'span','',cue.line.text);btn.onclick=()=>seekTo(cue.line.time);
     }
   }
   const foot=el(page,'div','print-foot');el(foot,'span','',song.credit||'DuskTab · '+song.artist);
   el(foot,'span','',String(p+1)+' / '+pages);
 }
 barNodes=[...document.querySelectorAll('.bar')];cueNodes=[...document.querySelectorAll('.cue')];
 activeCue=-1;
}

function practice() {
  const d=plan.difficulty;
  const fit=plan.fit, detail=$('fit');
  detail.hidden=!fit;
  if(fit){
    detail.textContent='按我的水平 · '+(plan.capo?'夹 '+plan.capo+' 品':'不夹')+
      ' · '+(fit.voiced-fit.missing)+' / '+fit.voiced+' 拍可用已会指法。'+
      (fit.unknown.length?'还不熟悉 '+fit.unknown.join('、')+'，'+
        (fit.roots?'标 * 的 '+fit.roots+' 拍只用根音。':fit.rests+' 拍留空。'):'')+
      (fit.triads?fit.triads+' 拍改用基础和弦。':'')+
      (fit.dropped?'为换把留出 '+fit.dropped+' 次拨扫的时间。':'')+
      (fit.tooFast?'仍有 '+fit.tooFast+' 处换把偏快。':'');
    if(fit.tooFast){
      const quick=el(detail,'button','','定位换把难点');
      quick.onclick=()=>{
        const i=Math.max(0,bars.findIndex(b=>b.quick)-1);
        setLoop(4,i);seekTo(bars[i].start,true);audible();if(audio.paused)play();
      };
    }
    if(fit.tooFast && fit.limit>=.5){
      const slow=el(detail,'button','','按 '+Math.floor(fit.limit*100)+'% 练习');
      slow.onclick=()=>{
        const rate=String(fit.limit);
        if(![...$('rate').options].some(o=>o.value===rate))$('rate').add(new Option(rate+'×',rate));
        $('rate').value=rate;$('rate').onchange();
      };
    }
  }
  $('difficulty').textContent=d.peak ? '难度 '+d.score+' / 100' : '无拨弦动作';
  $('hands').textContent='左手 '+d.left+'　右手 '+d.right+
    (plan.unconstrained!=null?'　原方案 '+plan.unconstrained:'');
  $('hardest').hidden=!d.peak;
  $('hardest').textContent='练最难的第 '+d.peak+' 小节';
  const peak=bars[d.peak-1]?.difficulty, g=peak?.hardest;
  $('reason').textContent=$('practice').querySelector('details').open ?
    '这是练习难度估计，分数越高越难。全曲左手占 55%，右手占 45%。各手取有声小节均值的 65% 加上第 90 百分位的 35%。左手按指型、横按、跨度和换把用时计分，右手按每秒拨扫、最快间隔、反拍、闷音和跳弦计分。'+
    (g?'第 '+d.peak+' 小节，左手最难动作 '+g.shape+'，指型 '+g.grip+' 分，'+
     (g.gap!=null?g.from+' 品移至 '+g.to+' 品（'+g.gap.toFixed(2)+' 秒），':'')+
     '换把 '+g.shift+' 分，换指 '+g.reposition+' 分。右手每秒 '+peak.perSecond.toFixed(1)+' 次。':'') : '';
}
function arrange(reason) {
  if (reason!=='compare' && reason!=='speed' && beforeCompare) {
    const changed={slider:'fidelity',capo:'capo',goal:'goal',profile:'goal'}[reason];
    const value=changed ? $(changed).value : null, nextStyle=style;
    endComparison();
    if (changed) $(changed).value=value;
    if (reason==='style') style=nextStyle;
    audible();
  }
  const fidelity = Number($('fidelity').value);
  const capo = $('capo').value === 'auto' ? song.auto_capo : Number($('capo').value);
  const prev = plan;
  const input=useMix?originalMix:song;
  const score=$('artMode').value==='rc'?input:{...input,ornaments:null};
  plan = Arranger.arrange(score,style,fidelity,capo,$('goal').value,Number($('rate').value),$('capo').value==='auto',GuitarProfile.value);
  bankState();
  plan.harmonySource=useMix?(song.baseline?'v0.8':'chord-grid'):'v0.9';
  document.body.classList.toggle('showTab',!!plan.tab);
  $('showNotes').setAttribute('aria-pressed',!!plan.tab);
  if(plan.tab && $('shapePanel').classList.contains('open'))setPanel(null);
  $('tabHint').hidden=!plan.tab;
  $('tabHint').textContent='六线谱 · 上方为 1 弦，数字为品位，同列一起弹。点击数字定位。和弦为参考，N 表示和声不确定。'+
    (plan.omitted?'受弦数、夹位或跨度限制，省略 '+plan.omitted+' 个音。':'');
  $('old').setAttribute('aria-pressed',useMix);
  if(plan.tab && $('artMode').value==='rc' && song.ornaments)
    $('tabHint').textContent+='　S 滑音 · H 击弦 · P 勾弦 · ~ 揉弦';
  $('new').setAttribute('aria-pressed',!useMix);
  bars = plan.bars;
  const oldTrace=traced;
  traced=new Map(plan.events.filter(e=>e.origin==='note').map(e=>[e.bar+'-'+e.slot,e]));
  $('traceCount').hidden=!traced.size;
  $('traceCount').textContent='带下划线的 '+traced.size+' 次拨弦与分轨音高一致';
  practice();
  $('capo').options[0].textContent='自动 · '+(plan.capo ? plan.capo+' 品' : '不夹');
  if (reason !== 'slider') resetVoice();
  $('selection').textContent = styles[style]+' · 还原度 '+fidelity+' · 难度 '+plan.difficulty.score+
    (plan.fit?' · 我的水平':'');
  $('fval').value = fidelity;
  $('help').textContent = plan.tab?'按实测起音与延音播放，指法为估计值。':help[style];
  $('preview').title = style==='mixed' ? '循环试听两种弹法的交接处' : '从第一句附近循环四小节，随时切换弹法';
  $('summary').textContent = plan.events.length+' 次拨扫  ·  '+
    (plan.tab?'六线谱':plan.fit?'个人指法':plan.detail < 45 ? '简易指法' : '完整指法')+'  ·  '+(plan.capo ? '夹 '+plan.capo+' 品' : '不夹');
  for (const btn of $('styles').children) btn.setAttribute('aria-pressed', btn.dataset.style === style);
  if (selected >= 0) {
    barNodes[selected].classList.remove('selected');
    barNodes[selected].querySelector('.current')?.classList.remove('current');
  }
  selected=activeBeat=-1;
  if (reason === 'song' || plan.tab || prev?.tab) {
    header();
    render();
  } else {
    // Keep the transport, lyrics and unchanged bars mounted while dragging.
    let redrawChords = prev.capo !== plan.capo || (prev.detail < 45) !== (plan.detail < 45) ||
      JSON.stringify(prev.shapes)!==JSON.stringify(plan.shapes);
    const fragment = document.createDocumentFragment();
    bars.forEach((b,i) => {
      const old = prev.bars[i];
      const different = old.beats.some((x,j) => x.shape !== b.beats[j].shape);
      redrawChords ||= different;
      const traceChanged=[...b.pattern].some((_,k)=>oldTrace.has(b.number+'-'+k)!==traced.has(b.number+'-'+k));
      if (different || traceChanged || reason==='compare' || old.quick!==b.quick || old.simplified!==b.simplified || old.pattern !== b.pattern || old.technique !== b.technique || old.difficulty.score!==b.difficulty.score) {
        const node = barNode(fragment,b);
        barNodes[i].replaceWith(node);
        barNodes[i]=node;
      }
    });
    if (redrawChords) header();
    for (const span of document.querySelectorAll('.print-title span'))
      span.textContent = $('selection').textContent+'  ·  '+song.bpm+' BPM  ·  Capo '+plan.capo;
  }
  refresh(false);
  tick();
}

function resetVoice() {
  for(const instrument of voices.values())instrument.silence();
  lastTick = audio.currentTime-.028;
}
function loopEnd() {
  return loopSize ? bars[Math.min(bars.length,loopStart+loopSize)-1].end : Infinity;
}
function tick() {
  if (!voice || audio.paused || audio.seeking || $('mode').value === 'mix') return;
  const t=audio.currentTime, rate=audio.playbackRate, limit=t+.09*rate;
  const events=plan.events, stop=loopEnd();
  for (let i=locate(events,Math.max(lastTick,t-.095),'time')+1; i<events.length; i++) {
    const event=events[i];
    if (event.time > limit || event.time >= stop) break;
    voice.play(applyBank(event),ctx.currentTime+Math.max(0,(event.time-t)/rate),rate);
  }
  lastTick=limit;
}

function refresh(scroll) {
  const t=audio.currentTime;
  $('clock').textContent=clock(t);
  $('seek').value=t;
  const i=t >= bars.at(-1).end ? -1 : locate(bars,t,'start');
  if (i !== selected) {
    if (selected >= 0) {
      barNodes[selected].classList.remove('selected');
      barNodes[selected].querySelector('.current')?.classList.remove('current');
    }
    selected=i;
    activeBeat=-1;
    if (i>=0) barNodes[i].classList.add('selected');
  }
  if (i >= 0) {
    const b=bars[i], j=Math.max(0,locate(b.beats,t,'time')), node=barNodes[i];
    if (j !== activeBeat) {
      activeBeat=j;
      node.querySelectorAll('.beat').forEach((cell,k) => cell.classList.toggle('current',j===k));
      $('now').textContent='第 '+b.number+' 小节  ·  '+(j+1)+' 拍　'+b.beats[j].shape+
        (style==='mixed' ? '  ·  '+(b.technique==='pick'?'分解':'扫弦') : '');
      for (const d of $('library').children) d.classList.toggle('active',d.dataset.shape===b.beats[j].shape);
      if (scroll && follow && !document.hidden) {
        const box=node.getBoundingClientRect(), top=$('transport').getBoundingClientRect().bottom;
        if (box.top < top || box.bottom > innerHeight-16)
          window.scrollBy({top:box.top-top-24,behavior:'smooth'});
      }
    }
    const attack=plan.events[locate(plan.events,t,'time')];
    const next=attack && attack.bar===b.number && t-attack.time<.16 ?
      node.querySelectorAll('.hit')[attack.slot] : null;
    if (next!==sounding) {
      sounding?.classList.remove('sounding');
      sounding=next;
      sounding?.classList.add('sounding');
      if(sounding && b.tab && follow){
        const staff=sounding.parentElement;
        const left=sounding.getBoundingClientRect().left-staff.getBoundingClientRect().left;
        if(left<0||left>staff.clientWidth-20) staff.scrollLeft+=left-staff.clientWidth*.4;
      }
    }
  } else {
    $('now').textContent=t<bars[0].start?'准备':'尾音';
    sounding?.classList.remove('sounding');
    $('library').querySelector('.active')?.classList.remove('active');
  }
  let line=locate(lyrics,t,'time');
  if (line>=0 && t-lyrics[line].time>8) line=-1;
  if (line !== activeCue) {
    if (activeCue>=0) cueNodes[activeCue].classList.remove('active');
    activeCue=line;
    if (line>=0) cueNodes[line].classList.add('active');
    $('live').textContent=line>=0 ? lyrics[line].text : '';
  }
}

function setLoop(size, start) {
  loopSize=size;
  loopStart=Math.max(0,start);
  $('loop').setAttribute('aria-pressed',size>0);
  $('loop').textContent=size ? '循环 '+size+' 节' : '循环关';
  $('loop').title='依次切换单小节循环、四小节循环和关闭';
}
function seekTo(t, keepLoop=false) {
  if (!keepLoop && !$('exitAB').hidden) { endComparison(); arrange('compare'); }
  if (loopSize && !keepLoop) setLoop(loopSize,locate(bars,t,'start'));
  audio.currentTime=Math.max(0,t);
  resetVoice();
  refresh(false);
}
function source() {
  audio.muted=$('mode').value==='guitar';
  audio.volume=$('mode').value==='both' ? .33 : 1;
  resetVoice();
}
function audible() {
  if ($('mode').value==='mix') {
    $('mode').value='both';
    source();
  }
}
async function play() {
  const request=++playRequest;
  try {
    if (!ctx) {
      ctx=new AudioContext();
      voice=instrument();
    }
    if (audio.ended) seekTo(loopSize ? bars[loopStart].start : 0,true);
    await ctx.resume();
    // A click during the first download must not start with a different guitar.
    while(bankReady && $('mode').value!=='mix'){
      const ready=bankReady;
      await ready;
      if(request!==playRequest)return;
      if(ready===bankReady)break;
    }
    if(request!==playRequest)return;
    source();
    await audio.play();
    tick();
    refresh(true);
  } catch(e) {
    if (e.name!=='AbortError') $('now').textContent='无法播放，请在 Chrome 或 Edge 中打开';
  }
}
function toggle() {
  if (audio.paused) play();
  else audio.pause();
}
function loadSong(number) {
  playRequest++;
  audio.pause();
  if (beforeCompare) endComparison();
  index=number;
  song=book[index];
  const msg=$('studyNote');
  msg.hidden=!song.study;
  if(song.study){
    msg.textContent='输入是合成练习曲。可切换原曲和编配试听。';
    if(song.study==='greensleeves')msg.textContent+=' 节拍按编配校正。';
    if(!document.querySelector('header .home')){
      const back=el(msg,'a','','返回曲目');
      back.href='../index.html';
    }
  }
  lyrics=song.lyrics;
  useMix=false;
  originalMix=song.baseline??{...song,performance:[]};
  // The three full mixes have unchanged note stems. Compare the playable
  // chord voicings at the same position instead of replaying identical tab.
  compareStyle=song.baseline?'strum':'recorded';
  const testPlan=s=>Arranger.arrange(s,compareStyle,100,song.auto_capo,'free',1,true);
  const a=testPlan(originalMix), b=testPlan(song);
  const changes=b.bars.filter((bar,i)=>a.bars[i].pattern!==bar.pattern ||
    bar.beats.some((beat,k)=>beat.shape!==a.bars[i].beats[k].shape));
  const first=changes.find(bar=>bar.suggested && bar.count>=2 && a.bars[bar.number-1].count>0) ??
    changes.find(bar=>bar.count>=3 && a.bars[bar.number-1].count>=2 && bar.number>=3) ??
    changes.find(bar=>bar.beats.some(v=>v.color) && a.bars[bar.number-1].count>0) ??
    changes.find(bar=>a.bars[bar.number-1].count>0) ?? changes[0];
  compareBar=first ? first.number-1 : -1;
  $('old').textContent=song.baseline?'听 A · v0.8':'听 A · 和弦编配';
  $('new').textContent=song.baseline?'听 B · v0.9':'听 B · 逐音';
  $('showNotes').hidden=!song.performance?.length;
  $('showNotes').title='切到原曲律动 100，暂时关闭个人适配。可在难度菜单切回。';
  $('sceneName').textContent=({mix:'综合混音',solo:'指弹独奏',drop_d:'Drop D',folk:'民谣弹唱',electric:'电吉他独奏',band:'乐队合并'})[song.scene]||'综合混音';
  $('compare').hidden=!!song.study||!first;
  $('diff').dataset.label=first ? '对比第 '+first.number+' 小节 · '+styles[compareStyle]+' · 还原度 100，结束后恢复你的设置' : '';
  $('diff').textContent=$('diff').dataset.label;
  $('live').textContent='';
  $('songs').value=String(index);
  $('title').textContent=song.title;
  if(song.recognition?.attack_review?.model==='guitar08')$('sceneName').textContent+=' · 吉他小模型 · '+(song.recognition.variant||'B');
  if(song.recognition?.folded_pulse)$('sceneName').textContent+=' · 拍点过密，已合并估算';
  document.title=song.title+' · DuskTab';
  $('total').textContent=clock(song.duration);
  $('seek').max=song.duration;
  $('capo').options[0].textContent='自动 · '+(song.auto_capo ? song.auto_capo+' 品' : '不夹');
  $('capo').value=song.use_auto ? 'auto' : String(song.capo);
  document.querySelector('footer').textContent=[
    song.credit,'自动弹唱初稿，含部分转位与扩展和弦候选。稀疏表示扫弦信号不足，简表示已简化，* 表示单根音。数字为弦号。',
    song.lyric_source==='aligned-en'?'歌词按人声自动对齐。':''
  ].join(' ');
  setLoop(0,0);
  audio.src=song.recording;
  audio.playbackRate=Number($('rate').value);
  if(song.study){
    $('mode').value='guitar';
    $('artMode').value='base';
  }
  source();
  if(['solo','electric','drop_d'].includes(song.scene) && !GuitarProfile.value.enabled){
    style=({'red-river':'strum',farewell:'pick'})[song.study]||'recorded';
    $('fidelity').value=({'red-river':35,farewell:65})[song.study]||100;
  }
  arrange('song');
  if(song.study && libraries)bankReady=selectBank(song.study==='farewell'?'nylon':'steel');

}
const panelButtons=[...$('tools').querySelectorAll('[aria-controls]')];
function setPanel(next){
  for(const button of panelButtons){
    const opened=next===button;
    $(button.getAttribute('aria-controls')).classList.toggle('open',opened);
    button.setAttribute('aria-expanded',String(opened));
  }
}
for(const button of panelButtons){
  button.onclick=()=>setPanel(button.getAttribute('aria-expanded')==='true'?null:button);
}
book.forEach((s,i)=>$('songs').add(new Option(s.title,i)));
$('songs').onchange=()=>loadSong(Number($('songs').value));
$('songs').hidden=book.length===1;
function endComparison() {
  if (beforeCompare){
    style=beforeCompare.style;
    for(const id of ['goal','capo','fidelity','mode'])$(id).value=beforeCompare[id];
    source();
  }
  beforeCompare=null;
  $('exitAB').hidden=true;
  $('reason').after($('compare'));
  $('diff').textContent=$('diff').dataset.label;
  useMix=false;
  setLoop(0,0);
}
$('exitAB').onclick=()=>{audio.pause();endComparison();arrange('compare');};
function compare(mixOnly) {
  if (compareBar<0) return;
  beforeCompare??={style,goal:$('goal').value,capo:$('capo').value,fidelity:$('fidelity').value,mode:$('mode').value};
  useMix=mixOnly;
  style=compareStyle;
  $('goal').value='free';
  $('capo').value='auto';
  $('fidelity').value=100;
  $('mode').value='guitar';
  source();
  arrange('compare');
  $('exitAB').hidden=false;
  $('transport').append($('compare'));
  $('diff').textContent='第 '+(compareBar+1)+' 小节 · '+bars[compareBar].beats.map(b=>b.shape)
    .filter((n,i,all)=>n!==all[i-1]).join(' → ');
  setLoop(1,compareBar);
  seekTo(bars[compareBar].start,true);
  if (audio.paused) play();
}
$('old').onclick=()=>compare(true);
$('new').onclick=()=>compare(false);
$('showNotes').onclick=()=>{
  if(beforeCompare)endComparison();
  $('goal').value='free';$('capo').value='auto';$('fidelity').value=100;
  style='recorded';audible();arrange('notes');
};
$('capo').add(new Option('自动','auto'));
for (let i=0; i<=12; i++) $('capo').add(new Option(i?i+' 品':'不夹',String(i)));
$('capo').onchange=() => { audible(); arrange('capo'); };
for (const btn of $('styles').children) btn.onclick=() => {
  audible();
  style=btn.dataset.style;
  arrange('style');
};
$('fidelity').oninput=() => { audible(); arrange('slider'); };
$('play').onclick=toggle;
$('preview').onclick=() => {
  if (!$('exitAB').hidden) { endComparison(); arrange('compare'); }
  const first=lyrics[0]?.time ?? plan.events[0]?.time ?? bars[0].start;
  let start=Math.max(0,Math.min(bars.length-4,locate(bars,first,'start')));
  if (style==='mixed') {
    const changes=bars.flatMap((b,i) => i>=2 && i<=bars.length-2 &&
      b.technique!==bars[i-1].technique ? [i-2] : []);
    if (changes.length) start=changes.sort((a,b)=>Math.abs(a-start)-Math.abs(b-start))[0];
  }
  setLoop(4,start);
  audible();
  seekTo(bars[start].start,true);
  if (audio.paused) play();
};
$('seek').oninput=() => seekTo(Number($('seek').value));
$('rate').onchange=() => { audio.playbackRate=Number($('rate').value); arrange('speed'); };
$('practice').querySelector('details').ontoggle=practice;
$('goal').onchange=() => {
  if ($('goal').value==='personal' && !GuitarProfile.value.enabled) {
    $('goal').value=plan.goal;
    setPanel($('practiceButton'));
    GuitarProfile.open();
    return;
  }
  audible(); arrange('goal');
};
document.addEventListener('levelchange',event=>{
  $('goal').value=event.detail.enabled?'personal':'free';
  audible();
  arrange('profile');
});
$('hardest').onclick=() => {
  if (!$('exitAB').hidden) { endComparison(); arrange('compare'); }
  const i=plan.difficulty.peak-1;
  if (i<0) return;
  audible();
  setLoop(1,i);
  seekTo(bars[i].start,true);
  if (audio.paused) play();
};
$('mode').onchange=source;
$('loop').onclick=() => {
  if (!$('exitAB').hidden) { endComparison(); arrange('compare'); return; }
  setLoop(loopSize===0 ? 1 : loopSize===1 ? 4 : 0,selected);
  if (loopSize && selected<0) seekTo(bars[0].start,true);
};
$('follow').onclick=() => { follow=!follow; $('follow').setAttribute('aria-pressed',follow); };
$('save').onclick=() => {
  const {recording, baseline, ...meta}=useMix ? originalMix : song;
  const result={...meta,...plan,timbre,ornamentMode:$('artMode').value,use_auto:$('capo').value==='auto'};
  const link=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));
  const a=document.createElement('a');
  a.download=song.title+'-'+style+'-'+plan.fidelity+'.json';
  a.href=link;
  a.click();
  setTimeout(() => URL.revokeObjectURL(link),2000);
};
$('print').onclick=() => window.print();
audio.onplay=() => { $('play').textContent='Ⅱ 暂停'; };
audio.onpause=() => { $('play').textContent='▶ 播放'; resetVoice(); };
audio.onseeked=() => { resetVoice(); tick(); activeBeat=-1; refresh(!audio.paused); };
audio.onended=() => { if (loopSize) { seekTo(bars[loopStart].start,true); play(); } };
audio.onloadedmetadata=() => { audio.playbackRate=Number($('rate').value); refresh(false); };
document.addEventListener('keydown',e => {
  if (e.code==='Space' && !e.repeat && e.target===document.body) { e.preventDefault(); toggle(); }
});
if(GuitarProfile.value.enabled)$('goal').value='personal';
function openStudy(){
  const i=book.findIndex(s=>s.study&&s.study===location.hash.slice(1));
  loadSong(i<0?0:i);
}
openStudy();
if(book[0].study){
  window.addEventListener('hashchange',openStudy);
  $('songs').onchange=()=>{
    const i=Number($('songs').value);
    if(book[i].study)location.hash=book[i].study;
  };
}
setInterval(() => {
  if (audio.paused || audio.seeking) return;
  if (audio.currentTime>=loopEnd()) seekTo(bars[loopStart].start,true);
  tick();
  refresh(true);
},20);
