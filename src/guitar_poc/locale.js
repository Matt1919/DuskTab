// UI strings only. Never rewrite a lyric, chord symbol, uploaded title or recording.
(() => {
 const words={
 '音色和许可':'Samples and licenses',
 '吉他音色':'Guitar voice','演奏细节':'Articulation','民谣钢弦':'Steel string','古典尼龙':'Classical nylon',
 '电吉他清音':'Clean electric','原合成音色':'Original synth','原连奏':'Legato','智能装饰音':'Ornaments',
 '正在加载音色':'Loading samples','音源加载失败，已保留原音色':'Sample error, prior voice kept',
 '本段未检测到可靠装饰音':'No confident ornaments here','逐音六线谱可用装饰音':'Ornaments available in note tab',
 '滑音':'Slide','击弦':'Hammer-on','勾弦':'Pull-off','揉弦':'Vibrato',
 '识别方案':'Transcription','B · v0.9 减少重复':'B · v0.9 Fewer repeats','A · v0.8 原版':'A · v0.8 Baseline',
 'C · 增加训练数据':'C · More training data','D · 增加参数':'D · Wider network',
 '从录音到吉他谱':'Audio to guitar tabs','更多本地曲谱':'More local charts',
 '稳定扫弦':'Steady strumming','低音与旋律':'Bass and melody','三拍指弹':'Fingerstyle in three',
 '入门':'Easy','中级':'Intermediate','进阶':'Advanced','送别':'Farewell',
 '输入是合成练习曲。可切换原曲和编配试听。':'Synthesized input. Switch between the input and the arrangement. ',
 '节拍按编配校正。':'Beat grid corrected to the arranged tempo. ','返回曲目':'Back to studies',
 '示例曲谱':'Sample charts','逐小节试听':'Compare bars','添加歌词':'Add lyrics','导入与保存':'Import and storage',
 '练习设置':'Practice settings','指法图':'Chord diagrams','谱面说明':'Reading the chart','更多选项':'More options',
 '逐小节实测 · v0.8 与 v0.9':'Bar comparison · v0.8 and v0.9',
 '对照真人原声、曲谱与生成音符 · 中文评测':'Compare the performance, score and generated notes · Report in Chinese',
 '月亮代表我的心':'The Moon Represents My Heart',
 '切到原曲律动 100，暂时关闭个人适配。可在难度菜单切回。':'As played at 100. Temporarily disables player adaptation. Restore it in the level menu.',
 '请使用单声道或立体声，采样率 8–96 kHz。':'Use mono or stereo at 8–96 kHz.',
 '音频不能超过 96 MB，歌词不能超过 128 KB。':'Maximum 96 MB audio and 128 KB lyrics.',
 '歌词请使用 LRC 或英文 TXT。':'Choose LRC or English TXT lyrics.',
 '歌词对齐失败，请检查格式或先去掉歌词。':'Check the lyric format or try without lyrics.',
 '显存不足，请关闭占用显卡的程序后重试。':'Close other GPU applications and try again.',
 '已有一首歌正在分析。':'A track is already being analyzed.',
 '这一小节识别到的扫弦很少':'Few strums detected in this bar',
 '拍点过密，已合并估算':'Dense pulses grouped, meter estimated',
 '吉他小模型识别独奏，第六弦降到 D。和弦编配使用标准调弦。':'The guitar model uses Drop D for solo tab. Chord arrangements use standard tuning.',
 '标准调弦编配':'Standard tuning arrangement','第六弦降到 D':'Sixth string tuned to D',
 '本机运行':'Local','退出':'Exit','把音乐变成弹唱谱':'Turn music into guitar charts',
 '导入或录一段音乐，自动识别和弦与节奏。生成后可切换弹法，调节难度，跟着原曲练习。':'Import or record music to detect chords and rhythm. Choose a style and level, then play along.',
 '吉他小模型':'Guitar model','录音类型':'Recording type','综合混音':'Full mix','指弹独奏':'Solo acoustic','民谣弹唱':'Voice + acoustic',
 '电吉他独奏':'Solo electric','乐队合并':'Band · one guitar',
 '分离吉他和贝斯，结合整曲识别和弦。适合不确定的录音。':'Isolate guitar and bass, then check harmony against the mix. Start here if unsure.',
 '吉他小模型识别拨弦和延音，适合干净的木吉他独奏。':'The guitar model detects attacks and sustain in clean acoustic solos.',
 '先分离伴奏中的吉他，再筛掉短促弱音，减少人声串入。':'Isolate the guitar and filter short, weak notes to reduce vocal bleed.',
 '适合单独电吉他。直通原音，抑制失真带来的弱泛音。':'Use a solo electric recording directly and suppress weak distortion overtones.',
 '从混音提取合并吉他，优先保留高低声部，最多同时四个音。':'Combine guitars from a mix. Keep outer voices first and up to four simultaneous pitches.',
 '从文件生成':'Import a file','拖入 MP3、WAV 或 FLAC，选好即开始。':'Drop an MP3, WAV or FLAC to start.','选择歌曲':'Choose audio',
 '用麦克风录音':'Use your microphone','录下弹奏或环境音乐，建议至少 15 秒。':'Record at least 15 seconds of music for best results.',
 '开始录音':'Record','放弃':'Discard','可选歌词':'Optional lyrics','先选 LRC 或英文 TXT':'Choose LRC or English TXT first','移除':'Remove',
 '4 秒至 10 分钟 · 最大 96 MB':'4 seconds to 10 minutes · 96 MB max','打开谱面':'Open chart','我的曲谱':'My charts','首已保存':'saved',
 '试听三首完整示例':'Try three full songs','十三首吉他独奏':'Thirteen guitar solos','打开':'Open','保存离线谱':'Save offline',
 '音频只在本机分析，生成的离线谱含原音频，保存在项目的 output/my-songs。请使用有权处理的素材。':'Audio is analyzed locally. Offline files in output/my-songs include your recording. Use material you have permission to process.',
 '未添加歌词时生成纯和弦谱。停止录音后开始分析。服务闲置 30 分钟后自动退出，也可点右上角退出。':'Lyrics are optional. Analysis starts when recording stops. The server exits after 30 idle minutes or when you click Exit.',
 '暂时无法生成':'Unable to create chart','完成后自动打开谱面':'The chart opens when ready','已生成':'Ready','读取音频':'Reading audio',
 '读取录音':'Reading recording','加载本机模型':'Loading local models','识别拍点与和弦':'Detecting beats and chords',
 '分离吉他、贝斯并分析扫弦':'Separating guitar and bass, detecting strums','直接分析独奏吉他':'Analyzing guitar directly',
 '识别吉他单音和延音':'Detecting guitar notes and sustain','对齐歌词':'Aligning lyrics','编排小节与指法':'Building bars and fingerings',
 '停止并生成':'Stop and analyze','正在录音，最长 10 分钟。':'Recording · up to 10 minutes','现场录音':'Live take',
 '本地服务已关闭，请重新打开 DuskTab。':'Server closed. Reopen DuskTab.','音频超过 96 MB，请缩短录音或换用 MP3。':'Audio exceeds 96 MB. Shorten it or use MP3.',
 '歌词文件过大。':'Lyrics file too large.','音频无法读取。':'Cannot read audio.','请选择 MP3、WAV 或 FLAC。':'Choose MP3, WAV or FLAC.',
 '录音不足 4 秒，请再录一遍。':'Record at least 4 seconds.','浏览器无法解码录音，请使用 Chrome 或 Edge。':'Recording decode failed. Use Chrome or Edge.',
 '请允许此页面使用麦克风，或改用本地文件。':'Allow microphone access or select a file.','未能启动麦克风，请检查输入设备并使用 Chrome 或 Edge。':'Check the input device and use Chrome or Edge.',
 '本地服务已退出，曲谱已保存在电脑上。可以关闭这个标签页。':'Server closed. Your charts are saved locally. You can close this tab.',
 '退出失败，请检查是否有任务正在运行。':'A task may still be running. Try exiting again later.',
 '处理失败，请检查音频和本机模型。':'Check your audio and local models.','录音接近静音，请检查麦克风或靠近音源。':'Near-silent input. Check the mic or move closer.',
 '拍点不够稳定，请换一段节奏更清楚的录音。':'Try a recording with a clearer pulse.','检测到的拍点太少，建议录制 15 秒以上。':'Too few beats. Record at least 15 seconds.',
 '音频需要在 4 秒到 10 分钟之间。':'Choose audio lasting 4 seconds to 10 minutes.','请选择 MP3、WAV 或 FLAC 文件。':'Choose MP3, WAV or FLAC.',
 '我的演奏水平':'My playing level','未启用':'Off','选择会弹的和弦、横按能力和换把速度':'Choose shapes, barre ability and shift speed',
 '我会弹的和弦指法':'Shapes I know','会弹的和弦指法':'Shapes I know','常用 8 个':'Common 8','全选':'All','清空':'Clear',
 '转位与扩展和弦':'Inversions and extensions','能大横按':'Full barres','可大横按':'Full barres','避免大横按':'No full barres','换把速度':'Shift time',
 '按移动两品估算':'For a two-fret move','陌生和弦':'Unknown shapes','只拨根音':'Root only','留空跟唱':'Rest',
 '保存并按我的水平编配':'Save and adapt','停用适配':'Disable','按夹位后的和弦指法匹配。关闭大横按仍可使用小横按。':'Shapes are relative to the capo. Partial barres are still allowed.',
 '有未应用的设置，保存后重新编配。':'Save changes to rearrange.','请至少选一个会弹的和弦。':'Choose at least one shape.',
 '已启用':'On','已停用':'Off','保存在本机，工作台和新曲谱共用。':'Saved on this computer for the studio and new charts.',
 '保存在当前浏览器。':'Saved in this browser.','已应用到当前页面，未能持久保存。':'Applied to this page only. Storage unavailable.',
 '很快':'Very fast','较慢':'Slower','适中':'Moderate','慢':'Slow','快':'Fast','两品':'Two frets','个指法':'shapes',
 '回到工作台':'Back to studio','切换歌曲':'Songs','试听 4 小节':'Preview 4 bars','主拍号':'meter','标准调弦':'Standard tuning',
 '变调夹':'Capo','不夹变调夹 · 原调':'No capo · original key','不夹':'No capo','夹':'Capo','品':'fret',
 '演奏方式':'Style','原曲律动':'As played','扫弦':'Strum','分解和弦':'Picking','混合':'Hybrid','还原度':'Detail','好弹':'Easy','贴近原曲':'Original',
 '按强弱拍上下扫，向右拖动可加入切分和更密的扫弦。':'Increase detail for syncopation and denser strums.',
 '换和弦先拨低音。还原度达到 45 后优先采用录音中能按出的音，数字对应弦号。':'Bass first. From 45, favor playable recorded pitches. Numbers indicate strings.',
 '按每四小节的吉他响度和扫弦密度，弱段分解，强段扫弦。':'Switch between picking and strumming based on the energy of four-bar phrases.',
 '还原度达到 70 且关闭难度适配后，显示逐音六线谱。':'Use detail 70+ with no difficulty adjustment for tab.',
 '按实测起音与延音播放，指法为估计值。':'Recorded timing and sustain, estimated fingering.',
 '次拨扫':'attacks','个人指法':'My shapes','简易指法':'Compact shapes','完整指法':'Full shapes',
 '播放位置':'Position','播放':'Play','暂停':'Pause','音源':'Audio','只听编配':'Guitar only','原曲 + 编配':'Both','只听原曲':'Original only',
 '速度':'Speed','原速':'1×','循环关':'Loop off','循环':'Loop','跟随':'Follow','准备':'Ready','尾音':'Outro',
 '编配难度':'Difficulty','按还原度编配':'Follow detail','优先好弹':'Easier','按我的水平':'My level','我的水平':'My level',
 '分数怎么算？':'Scoring','左手':'Left','右手':'Right','原方案':'Original','无拨弦动作':'No attacks','难度':'Difficulty',
 '练最难的第':'Practice bar','按我的水平编配':'Adapt','定位换把难点':'Find fast shift','拍可用已会指法。':'beats covered. ',
 '还不熟悉':'Unfamiliar','拍只用根音。':'beats use roots. ','拍留空。':'beats left silent. ','拍改用基础和弦。':'beats simplified. ',
 '为换把留出':'Removed','次拨扫的时间。':'attacks for shifts. ','仍有':'Remaining','处换把偏快。':'fast changes.','标 * 的':'* marks',
 '听 A':'Hear A','听 B':'Hear B','结束对照':'End A/B','对比第':'Compare bar','和弦编配':'Chord chart','逐音六线谱':'Note tab','逐音':'Notes',
 '结束后恢复你的设置':'restores settings on exit','导出编配':'Export','打印':'Print','自动':'Auto',
 '还原度调节节奏、指法与延音。和弦斜线后为低音，* 只拨根音。点小节或歌词可定位。':'Detail adjusts rhythm, shapes and sustain. Slash means bass, * means root only. Click a bar or lyric.',
 '下扫':'Down','上扫':'Up','闷音':'Mute','不拨':'Rest','数字为弦号，6 弦最粗':'6 is the lowest string','橙色箭头为编配':'Orange arrows are arranged',
 '和弦待核':'Check chord','休止':'Rest','带下划线的':'Underlined','次拨弦与分轨音高一致':'plucks match the stem',
 '六线谱 · 上方为 1 弦，数字为品位，同列一起弹。点击数字定位。和弦为参考，N 表示和声不确定。':'Tab · High E on top. Numbers are frets. Play each column together. Click to seek. N means uncertain harmony.',
 '受弦数、夹位或跨度限制，省略':'Unplayable pitches omitted','个音。':'notes.','六线谱':'Tab','原律动':'Original',
 '分解':'Pick','稀疏':'Sparse','简':'Easy','换把快':'Fast shift','小节难度':'Bar difficulty','和弦支持度':'Chord support',
 '识别':'Detected','指法':'Shape','原指法':'Original shape','低音候选':'Bass','整曲模型':'Mix','吉他分轨':'Guitar stem','起音':'onset','估计延音':'sustain',
 '从第一句附近循环四小节，随时切换弹法':'Loop four bars near the first line and switch styles',
 '循环试听两种弹法的交接处':'Loop a style transition','依次切换单小节循环、四小节循环和关闭':'Loop 1 bar, 4 bars or off',
 '自动弹唱初稿，含部分转位与扩展和弦候选。稀疏表示扫弦信号不足，简表示已简化，* 表示单根音。数字为弦号。':'Draft chart. Sparse indicates weak strumming evidence. Easy indicates simplification. * is a single root. In tab view, numbers are frets.',
 '歌词按人声自动对齐。':'Lyrics aligned to vocals.','自动编配及歌词对齐':'Automatic arrangement and lyric alignment',
 '第':'Bar','小节':'bars','拍':'beat','秒':'s','节':'bars','弦':'string','按 ':'At ','练习':'practice',
 '，':', ','。':'. ','、':', '
 };
 const terms=new RegExp(Object.keys(words).sort((a,b)=>b.length-a.length).map(k=>k.replace(/[.*+?^$()|[\]\\]/g,'\\$&')).join('|'),'g');
 function translate(s){
   if(s.startsWith('这是练习难度估计')) return 'Estimated difficulty. Left hand 55%, right hand 45%. Each uses 65% mean and 35% 90th percentile. Grips, shifts, rhythm and string skips contribute.';
   return s.replace(/练最难的第 (\d+) 小节/g,'Practice bar $1').replace(/对比第 (\d+) 小节/g,'Compare bar $1').replace(/第 (\d+) 小节/g,'Bar $1').replace(/(\d+) 品/g,'fret $1').replace(/(\d+) 拍　/g,'Beat $1  ').replace(terms,k=>words[k]);
 }
 const saved=new WeakMap(),button=document.getElementById('language');
 let en=false;
 try{en=localStorage.getItem('guitarLab.language')==='en';}catch{}
 function render(node,key,src,write){
   if(!src)return;
   const memory=saved.get(node)||{};
   if(memory[key]?.shown===src) src=memory[key].source;
   if(!/[\u4e00-\u9fff]/.test(src))return;
   const shown=en?translate(src):src;
   memory[key]={source:src,shown};
   saved.set(node,memory);
   write(shown);
 }
 function update(n){
   if(n.nodeType===3){
     if(!n.parentElement||n.parentElement.closest('style,script,svg,#language,#notices pre,#title,#songs,#live,.cue,.chord,.finger,.song a:first-child,#history .song a:first-child'))return;
     render(n,'text',n.data,x=>{if(x!==n.data)n.data=x;});
   }else if(n.nodeType===1){
     if(n.matches('script,style,svg,#language'))return;
     for(const attr of ['title','aria-label'])render(n,attr,n.getAttribute(attr),x=>{if(x!==n.getAttribute(attr))n.setAttribute(attr,x);});
     for(const child of n.childNodes)update(child);
   }
 }
 function apply(){
   document.documentElement.lang=en?'en':'zh-CN';
   button.textContent=en?'中文':'English';
   update(document.body);
 }
 button.onclick=()=>{en=!en;try{localStorage.setItem('guitarLab.language',en?'en':'zh')}catch{}apply()};
 apply();
 new MutationObserver(list=>{
   for(const r of list){
     if(r.type==='childList'){for(const child of r.addedNodes)update(child);}
     else update(r.target);
   }
 }).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['title','aria-label']});
})();
