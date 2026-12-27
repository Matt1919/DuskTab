'use strict';
const pitchName = m => ['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'][m%12];
const clock = t => Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
const segmentSeconds = 4;
const segmentCount = song => Math.ceil(song.length/segmentSeconds);
const noteLabel = n => [
  tr(n.s+' 弦 '+(n.f ? n.f+' 品' : '空弦'),'String '+n.s+' · fret '+n.f),
  pitchName(n.m)+(Math.floor(n.m/12)-1), Math.round(1000*n.d)+' ms',
  n.t.toFixed(2)+' s'
].join(' · ');

// Leave room for two-digit frets. The cursor follows the same piecewise
// time-to-position mapping as the notes, including at busy chord changes.
function timingMap(notes,a,b,left,right){
 const columns=[];
 for(const n of notes){
   let last=columns.at(-1);
   if(!last||n.t-last.t>.031||last.strings.has(n.s)){last={t:n.t,strings:new Set()};columns.push(last)}
   last.strings.add(n.s);
 }
 const gap=Math.min(24,(right-left-32)/Math.max(1,columns.length-1));
 const times=columns.map(h=>h.t),x=[];
 for(let i=0;i<times.length;i++){
   const want=left+16+(times[i]-a)/(b-a)*(right-left-32);
   x.push(Math.min(right-16-(times.length-1-i)*gap,Math.max((x.at(-1)??(left+16-gap))+gap,want)));
 }
 const pos=new Map();let j=-1;
 for(const n of notes){if(j<0||n.t>=times[j+1])j++;pos.set(n,x[j])}
 const xs=[left,...x,right],ts=[a,...times,b];
 function tx(t){
   if(t<a)return left;if(t>=b)return right;
   const p=ts.findLastIndex(v=>v<=t);
   return lerp(xs[p],xs[p+1],(t-ts[p])/Math.max(.00001,ts[p+1]-ts[p]));
 }
 return {tx,pos};
}

function staff(song,first,count) {
  const start = first*segmentSeconds, end = Math.min(song.length,start+segmentSeconds*count);
  const width = 510*count+48, left = 44, y = s => 12+s*26;
  const el = document.createElementNS('http://www.w3.org/2000/svg','svg');
  el.setAttribute('viewBox','0 0 '+width+' 190');
  el.setAttribute('aria-label',tr('六线谱','Guitar tab')+' '+clock(start)+' – '+clock(end));
  el.classList.add('staff');
  const maps = [], indices = new Map();
  const line = (x,y,x2,y2,stroke,w) => '<path d="M'+x+' '+y+'L'+x2+' '+y2+'" stroke="'+stroke+'" stroke-width="'+w+'"/>';
  let grid = '', tails = '', frets = '';
  for (let i=1; i<=6; i++) {
    grid += '<text x="4" y="'+(y(i)+5)+'">'+i+' '+pitchName(song.tuning[6-i])+'</text>';
    grid += line(left,y(i),width-4,y(i),'#a19586',1);
  }
  for (let k=0; k<count; k++) {
    const a = start + k*segmentSeconds, b = Math.min(a+segmentSeconds,end), x = left+k*510;
    if (a >= end) continue;
    const group = song.notes.filter(n => n.t >= a && n.t < b);
    const map = timingMap(group,a,b,x,x+510);
    maps.push(map);
    for (const n of group) indices.set(n,map.pos.get(n));
    grid += line(x,y(1),x,y(6),'#786650',1.5);
    grid += '<text x="'+x+'" y="17">'+clock(a)+'</text>';
  }
  grid += line(width-4,y(1),width-4,y(6),'#786650',1.5);
  const tx = t => t<=start ? left : t>=end ? left+maps.length*510 : maps[Math.floor((t-start)/segmentSeconds)].tx(t);
  song.notes.forEach((n,i) => {
    if (n.t>=end || n.finish<=start) return;
    const p = indices.get(n), x = p ?? left, h = y(n.s);
    if (tx(n.finish)>x+7) tails += line(x,h,tx(n.finish),h,'#c7a370',3.5);
    if (p===undefined) return;
    const w = n.f<10 ? 17 : 23;
    frets += '<g class="fret" data-ix="'+i+'"><title>'+noteLabel(n)+'</title>'+
      '<rect x="'+(x-w/2)+'" y="'+(h-10)+'" width="'+w+'" height="20" rx="4"/>'+
      '<text x="'+x+'" y="'+(h+6)+'" text-anchor="middle">'+n.f+'</text></g>';
  });
  el.innerHTML = grid+tails+frets+'<line class="pointer" y1="23" y2="179" stroke="#b53b23" stroke-width="2"/>';
  const cursor = el.querySelector('.pointer');
  return {el, move(t) { cursor.setAttribute('x1',tx(t)); cursor.setAttribute('x2',tx(t)); }};
}

function sheets(song) {
  const pages = $('pages');
  pages.replaceChildren();
  if (!song) return;
  const total = segmentCount(song);
  for (let i=0; i<total; i+=10) {
    const page = document.createElement('section');
    page.className = 'sheet';
    const heading = document.createElement('h2');
    heading.textContent = song.name;
    const meta = document.createElement('div');
    meta.textContent = ['DuskTab',song.tuning.map(pitchName).join(' '),clock(i*segmentSeconds),
      (i/10+1)+' / '+Math.ceil(total/10)].join('    ·    ');
    page.append(heading,meta);
    for (let k=i; k<Math.min(i+10,total); k+=2) page.append(staff(song,k,2).el);
    const foot = document.createElement('footer');
    foot.textContent = tr('每格 4 秒，按原声时间排列。第一行是 1 弦，数字是品位，0 为空弦。横线表示延音。弦位为估计值。',
      '4 s per section. String 1 on top. Numbers indicate frets, 0 means open. Lines show sustain. Fingering is estimated.');
    page.append(foot);
    pages.append(page);
  }
}
