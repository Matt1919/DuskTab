// Run from the repo root with Node, Playwright and Chrome. Pass --live to
// check GitHub Pages using only the existing synthetic study as file input.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const assert = require('node:assert/strict');
const {chromium} = require(require.resolve('playwright', {
  paths:[process.cwd(),path.dirname(path.dirname(process.execPath))]
}));
const root = process.cwd(), live = process.argv.includes('--live');
const out = path.join(root,'output','verify-upload');
fs.mkdirSync(out,{recursive:true});
const allowed = new Set([
  '', 'index.html', 'play/index.html', 'docs/dusktab.svg',
  'transcribe/', 'transcribe/index.html', 'transcribe/app.js', 'transcribe/worker.js',
  'transcribe/style.css', 'transcribe/render.js', 'transcribe/score.js', 'transcribe/model.js',
  'transcribe/layers.json', 'transcribe/row.wasm', 'src/guitar_poc/guitar08.onnx',
  'src/guitar_poc/brand.css', 'src/guitar_poc/guitar.js', 'src/guitar_poc/sunset.svg',
  ...['nylon','steel','clean'].map(t => 'src/guitar_poc/sounds/'+t+'.js')
]);
const server = http.createServer((req,res) => {
  const name = req.url.slice(1);
  if (!allowed.has(name)) { res.writeHead(404); return res.end(); }
  const file = name && !name.endsWith('/') ? name : name+'index.html';
  const type = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css',
    '.wasm':'application/wasm','.svg':'image/svg+xml','.json':'application/json'};
  res.writeHead(200,{'Content-Type':type[path.extname(file)]||'application/octet-stream'});
  fs.createReadStream(file).pipe(res);
});

async function run() {
  const browser = await chromium.launch({channel:'chrome',headless:true,
    downloadsPath:path.join(out,'downloads'),args:['--disable-audio-output']});
  let context;
  try {
    context = await browser.newContext({acceptDownloads:true,viewport:{width:1140,height:920}});
    const p = await context.newPage(), errors = [];
    p.on('pageerror',e=>errors.push(e.message));
    p.on('response',r=>{if (r.status()>=400) errors.push(r.status()+' '+r.url());});
    if (!live) await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
    const site = live ? 'https://matt1919.github.io/DuskTab/' : 'http://127.0.0.1:'+server.address().port+'/';
    await context.route('**/*',route=>{
      const r = route.request();
      if (!r.url().startsWith(site) || r.method()!=='GET' || !allowed.has(r.url().slice(site.length))) {
        errors.push(r.method()+' '+r.url().slice(0,140));
        return route.abort();
      }
      return route.continue();
    });
    const shot = name => p.screenshot({path:path.join(out,name+'.png'),fullPage:true});
    const wait = async () => {
      await p.waitForFunction(()=>!busy && (!!song || !$('error').hidden),null,{timeout:90000});
      assert.equal(await p.locator('#error').isVisible(),false,await p.locator('#error').innerText());
    };
    await p.goto(site);
    await shot('home');
    await p.click('a[href="transcribe/"]',{timeout:10000});
    await p.waitForURL('**/transcribe/');
    await shot('welcome');
    const app = () => p.evaluate(()=>({count:song.notes.length, length:song.length, name:song.name,
      valid:song.notes.every(n=>n.f>=0 && n.f<=20 && n.m===song.tuning[6-n.s]+n.f && n.d>0 && n.v>0),
      peak:peak(song.buffer.getChannelData(0)), t:now(), mode, tone:song.id, strength:song.strength,
      playing:!!player, loop, overflow:document.body.scrollWidth>innerWidth}));
    const study = JSON.parse(fs.readFileSync(path.join(root,'play/index.html'),'utf8')
      .split('<script id="data" type="application/json">')[1].split('</script>')[0])[0];
    const buffer = Buffer.from(study.recording.split(',')[1],'base64');
    const input = {name:'Study <1> & guitar.mp3',mimeType:'audio/mpeg',buffer};
    // Invalid input and cancellation must leave the page ready for another file.
    if(!live){
      await p.setInputFiles('#file',{...input,buffer:Buffer.alloc(16)});
      await p.locator('#error').waitFor();
      await p.setInputFiles('#file',input);
      await p.click('#cancel');
      await p.locator('#open').waitFor();
    }
    await p.setInputFiles('#file',input);
    await wait();
    const state=await app();
    console.log('file',state);
    assert.ok(state.valid && state.count>20 && state.peak>.01 && state.peak<=.95 && !state.overflow);
    assert.equal(state.name,'Study <1> & guitar');
    assert.ok(await p.locator('#score .fret').count()>0);
    await shot('player');
    await p.click('#play');
    await p.waitForFunction(()=>!!player && now()>.2);
    await p.evaluate(()=>{
      window.firstPlayer=player;
      const splitter=ctx.createChannelSplitter(2);
      player.master.connect(splitter);
      window.taps=[0,1].map(i=>{
        const a=ctx.createAnalyser();
        a.fftSize=8192;
        splitter.connect(a,i);
        return a;
      });
    });
    for(const [mode,levels] of [['original',[1,0,0,0]],['mix',[.5,.5,0,0]],['split',[0,0,1,1]],['fit',[0,1,0,0]]]){
      const before=(await app()).t;
      await p.click('[data-mode="'+mode+'"]');
      await p.waitForTimeout(220);
      const current=await p.evaluate(()=>({mode,t:now(),same:firstPlayer===player,
        gains:player.gains.map((g,i)=>g.gain.value/(i%2 ? 1:song.gain))}));
      assert.equal(current.mode,mode);
      if(mode==='split'){
        const channels=await p.evaluate(()=>taps.map(a=>{
          const x=new Float32Array(a.fftSize);
          a.getFloatTimeDomainData(x);
          return x;
        }).map(a=>rms(a)));
        assert.ok(channels.every(v=>v>1e-5) && Math.abs(channels[0]-channels[1])>1e-6);
      }
      assert.ok(current.t>before && current.same && levels.every((v,i)=>Math.abs(current.gains[i]-v)<.005),JSON.stringify(current));
    }
    await p.click('#play');
    await p.evaluate(()=>seek(0));
    await p.click('#next');assert.equal((await app()).t,4);
    await p.click('#loop');
    await p.evaluate(()=>seek(7.8));await p.click('#play');await p.waitForTimeout(650);
    assert.ok((await app()).t>=4 && (await app()).t<6);
    await p.click('#play');
    await p.click('#loop');
    await p.locator('#score .fret').first().click();
    assert.ok((await p.locator('#inspect').textContent()).includes(' ms'));
    await p.setViewportSize({width:360,height:820});
    await shot('mobile');
    assert.ok(!(await app()).overflow);
    await p.click('#language');
    assert.equal(await p.locator('html').getAttribute('lang'),'en');
    await p.setViewportSize({width:1140,height:920});
    for(const tone of ['steel','clean']){
      await p.selectOption('#tone',tone);
      await wait();
      assert.equal((await app()).tone,tone);
    }
    await p.locator('#strength').fill('0');
    await wait();
    assert.equal((await app()).strength,0);
    const downloaded=p.waitForEvent('download');
    await p.click('#wav');
    const download=await downloaded;
    const raw=fs.readFileSync(await download.path());
    assert.equal(raw.toString('ascii',0,4),'RIFF');
    assert.ok(Math.abs((raw.length-44)/48000-state.length)<.01);
    await download.delete();
    const pdf=await p.pdf({preferCSSPageSize:true,printBackground:true});
    assert.ok(pdf.length>10000);
    fs.writeFileSync(path.join(out,'study.pdf'),pdf);
    console.log('export',raw.length,pdf.length);
    await p.click('#replace');
    await p.selectOption('#tuning','38');
    await p.click('#example'); await wait();
    assert.equal(await p.evaluate(()=>song.tuning[0]),38);
    console.log('example',await app());
    assert.deepEqual(errors,[]);
    console.log('PASS');
  } finally {
    if (server.listening) server.close();
    try { if (context) await context.close(); } finally { await browser.close(); }
  }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
