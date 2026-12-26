// Run with Node 18+, Playwright and Chrome. Optional first argument is the site URL.
'use strict';
const assert=require('node:assert/strict'), path=require('node:path'), fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const {chromium}=require(require.resolve('playwright',{paths:[process.cwd(),path.dirname(path.dirname(process.execPath))]}));
const root=process.argv[2]||pathToFileURL(path.resolve('.')+path.sep).href;
const screenshots=process.argv[3];
const ids=['red-river','farewell','greensleeves'];

async function check(){
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-audio-output']});
  let context;
  try{
    context=await browser.newContext({viewport:{width:1280,height:900}});
    const page=await context.newPage(), errors=[];
    page.setDefaultTimeout(20000);
    page.on('pageerror',e=>{errors.push(e.message); console.error(e.message)});
    page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('favicon.ico'))errors.push(r.status()+' '+r.url())});
    if(screenshots)fs.mkdirSync(screenshots,{recursive:true});
    async function shot(id){
      if(screenshots)await page.screenshot({path:path.join(screenshots,id+'.png')});
    }
    await page.addInitScript(()=>{
      window.meters=new Map();
      const connect=AudioNode.prototype.connect;
      AudioNode.prototype.connect=function(dest,...args){
        if(this instanceof DynamicsCompressorNode && dest===this.context.destination){
          const meter=this.context.createAnalyser();
          connect.call(this,meter);
          window.meters.set(timbre,meter);
        }
        return connect.call(this,dest,...args);
      };
    });
    const fileMode=root.startsWith('file:');
    await page.goto(fileMode?root+'index.html':root);
    assert.equal(await page.locator('a.demo').count(),3);
    assert.match(await page.locator('.plate').innerText(),/v1\.0/);
    await shot('home');
    await page.click('#language');
    await page.waitForSelector('html[lang=en]');
    await page.click('#language');
    await page.locator('a.demo').first().click();
    await page.waitForSelector('.bar');
    for(const [i,id] of ids.entries()){
      const first=i===1?'nylon':'steel';
      if(i)await page.selectOption('#songs',String(i));
      await page.waitForFunction(([id,first])=>song.study===id && timbre===first && !$('bankState').textContent.includes('加载'),[id,first]);
      assert.equal(await page.evaluate(()=>song.version),'1.0.0');
      assert.equal(await page.locator('.bar').count(),[16,16,32][i]);
      assert(await page.locator('#compare').isHidden());
      assert.equal(await page.inputValue('#mode'),'guitar');
      console.log(id,await page.evaluate(()=>[style,plan.fidelity,plan.difficulty.score,timbre,song.bpm,plan.events.length]));
      await page.setViewportSize({width:1280,height:900});
      await page.evaluate(()=>window.scrollTo(0,0));
      await shot(id);
      await page.setViewportSize({width:390,height:844});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await shot(id+'-mobile');
      await page.click('#preview');
      await page.waitForFunction(()=>!audio.paused && audio.currentTime>0 && ctx.state==='running' && loopSize===4);
      for(const name of [first,'clean',i===1?'steel':'nylon']){
        await page.selectOption('#timbre',name);
        await page.waitForFunction(n=>timbre===n && !audio.paused && meters.has(n),name);
        await page.waitForFunction(n=>{
          const data=new Float32Array(2048);
          meters.get(n).getFloatTimeDomainData(data);
          return data.some(x=>Math.abs(x)>.0005);
        },name);
      }
      await page.evaluate(()=>{
        window.resetCount=0;
        for(const v of voices.values()){
          const old=v.silence;
          v.silence=()=>{window.resetCount++;old()};
        }
      });
      await page.selectOption('#timbre',first);
      await page.waitForFunction(n=>timbre===n,first);
      assert.equal(await page.evaluate(()=>window.resetCount),0);
      await page.selectOption('#mode','mix');
      await page.waitForFunction(()=>!audio.muted && !audio.paused && audio.readyState>=2);
      await page.selectOption('#mode','guitar');
      await page.click('[data-style=pick]');
      await page.locator('#fidelity').fill('63');
      await page.selectOption('#rate','.8');
      assert(await page.evaluate(()=>plan.style==='pick' && plan.fidelity===63 && audio.playbackRate===.8));
      await page.click('#showNotes');
      await page.waitForFunction(()=>plan.tab);
      if(await page.isVisible('#artMode'))await page.selectOption('#artMode','rc');
      await page.click('#play');
      await page.waitForFunction(()=>audio.paused);
      assert(await page.evaluate(()=>ringingStrings.length===0));
      await page.selectOption('#rate','1');
      await page.selectOption('#artMode','base');
    }
    await page.click('#language');
    await page.waitForSelector('html[lang=en]');
    assert.equal(await page.locator('#timbre option').first().innerText(),'Steel string');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.click('#studyNote a');
    await page.waitForSelector('a.demo');
    await page.goto(root+(fileMode?'play/index.html#farewell':'play/#farewell'));
    await page.waitForSelector('.bar');
    await page.waitForFunction(()=>song.study==='farewell'&&timbre==='nylon');
    await page.goto(root+'demo/index.html');
    await page.waitForSelector('#samples button');
    assert.deepEqual(errors,[]);
    console.log('PASS',root);
  } finally {
    try {if(context)await context.close()} finally {await browser.close()}
  }
}
check().catch(e=>{console.error(e);process.exitCode=1});
