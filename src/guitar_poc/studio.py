"""A private, loopback-only workspace for the offline chart pipeline."""
import argparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

import soundfile as sf

MAX_BYTES = 96 * 1024 * 1024
KEY = re.compile(r'\d{8}-\d{6}-[0-9a-f]{8}')
HERE = Path(__file__).parent


def checked_level(obj):
    from .score import LABELS
    extras = ('C/E D/F# Dm/F E/G# Em/G F/A G/B A/C# Am/C Bm/D C7 D7 E7 G7 A7 B7 '
              'Am7 Bm7 Dm7 Em7 Cmaj7 Dmaj7 Emaj7 Gmaj7 Amaj7 Csus2 Dsus2 Gsus2 Asus2 '
              'Csus4 Dsus4 Esus4 Gsus4 Asus4 Cadd9 Gadd9 Dadd9 Aadd9').split()
    allowed = set(LABELS[:-1]+extras)
    for root in LABELS[:-1]:
        allowed.update(root+s for s in (('7','6','9') if root.endswith('m') else ('7','maj7','6','9','add9')))
    if (not isinstance(obj, dict) or type(obj.get('enabled')) is not bool
            or type(obj.get('barre')) is not bool or obj.get('missing') not in ('root', 'rest')
            or obj.get('seconds') not in (.8,.6,.4,.25,.15)
            or not isinstance(obj.get('known'), list) or len(obj['known'])>len(allowed)
            or (obj['enabled'] and not obj['known'])
            or any(chord not in allowed for chord in obj['known'])):
        raise ValueError('请检查演奏设置。')
    return {k:obj[k] for k in ('enabled','known','barre','seconds','missing')}


def check_audio(path):
    info = sf.info(path)
    if info.format not in ('WAV', 'WAVEX', 'FLAC', 'MP3'):
        raise ValueError('请选择 MP3、WAV 或 FLAC 文件。')
    if not 4 <= info.duration <= 600:
        raise ValueError('音频需要在 4 秒到 10 分钟之间。')
    if not (1 <= info.channels <= 2 and 8000 <= info.samplerate <= 96000):
        raise ValueError('请使用单声道或立体声，采样率 8–96 kHz。')


def read_upload(handler, folder):
    """A small UTF-8 header (optional lyrics) followed by unmodified audio."""
    total = int(handler.headers.get('Content-Length', '-1'))
    size = int(handler.headers.get('X-Meta-Size', '-1'))
    if not 1 <= size <= 131072 or not 1 <= total-size <= MAX_BYTES:
        raise ValueError('音频不能超过 96 MB，歌词不能超过 128 KB。')
    meta = json.loads(handler.rfile.read(size))
    if not isinstance(meta, dict):
        raise ValueError('文件信息不完整。')
    title = ' '.join(str(meta.get('title', '')).split())[:120] or '我的录音'
    ext = meta.get('ext', '')
    if ext not in ('mp3', 'wav', 'flac'):
        raise ValueError('请选择 MP3、WAV 或 FLAC 文件。')
    data = folder/('input.'+ext)
    remaining = total-size
    with data.open('xb') as out:
        while remaining:
            block = handler.rfile.read(min(1024*256, remaining))
            if not block:
                raise ValueError('读取中断，请重新选择文件。')
            out.write(block)
            remaining -= len(block)
    check_audio(data)
    lyrics = None
    if meta.get('lyrics'):
        if meta.get('kind') not in ('lrc', 'txt') or not isinstance(meta['lyrics'], str):
            raise ValueError('歌词请使用 LRC 或英文 TXT。')
        lyrics = folder/('lyrics.'+meta['kind'])
        lyrics.write_text(meta['lyrics'], encoding='utf8')
    return title, data, lyrics


class Studio(ThreadingHTTPServer):
    def __init__(self, root, models, demo=None, port=0, *, review=None, moon=None, solos=None):
        super().__init__(('127.0.0.1', port), Handler)
        self.root, self.models, self.demo = root.resolve(), models, demo
        self.review, self.moon, self.solos = review, moon, solos
        self.root.mkdir(exist_ok=True, parents=True)
        self.host = '127.0.0.1:'+str(self.server_port)
        self.origin = 'http://'+self.host
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.level_path = self.root/'playing-level.json'
        self.profile_lock = threading.Lock()
        self.job = {}
        self.last_used = time.monotonic()

    def service_actions(self):
        if not self.lock.locked() and time.monotonic()-self.last_used > 1800:
            threading.Thread(target=self.shutdown, daemon=True).start()

    def bind_level(self, page):
        try:
            data = checked_level(json.loads(self.level_path.read_bytes()))
        except (OSError,ValueError):
            data = None
        header = (f'<meta name="studio-key" content="{self.token}">'
                  f'<script id="studio-level" type="application/json">{json.dumps(data)}</script>')
        return page.replace(b'<head>', b'<head>'+header.encode(), 1)

    def history(self):
        recent = []
        for path in sorted(self.root.glob('*/chart.json'), reverse=True):
            key = path.parent.name
            if not KEY.fullmatch(key) or not path.with_name('index.html').is_file():
                continue
            try:
                chart = json.loads(path.read_bytes())
                recent.append(dict(key=key, title=chart['title'], bpm=chart['bpm'],
                                   bars=len(chart['bars'])))
            except (OSError, KeyError, ValueError):
                continue
        return recent

    def analyze(self, work, title, audio, lyrics, key, scene, variant='B'):
        try:
            dest = Path(work.name)/'chart'
            args = [sys.executable, '-u', '-m', 'guitar_poc.cli', 'chart', str(audio),
                    '--out', str(dest), '--title='+title, '--scene', scene, '--variant',variant]
            if self.models:
                args.extend(['--models', str(self.models)])
            if lyrics:
                args.extend(['--lyrics', str(lyrics)])
            env = dict(os.environ, PYTHONUTF8='1', HF_HUB_OFFLINE='1')
            stages = {'Beat This!': '识别拍点与和弦', 'Guitar stem': '分离吉他、贝斯并分析扫弦',
                      'Direct guitar': '直接分析独奏吉他',
                      'Guitar notes': '识别吉他单音和延音', 'Lyric alignment': '对齐歌词',
                      'Writing chart': '编排小节与指法'}
            log = []
            with subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding='utf8', errors='replace',
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as p:
                for line in p.stdout:
                    for prefix, label in stages.items():
                        if line.startswith(prefix):
                            self.job = dict(key=key, state='running', title=title, stage=label)
                    log = (log+[line])[-18:]
                if p.wait() or not (dest/'index.html').is_file():
                    raise RuntimeError(''.join(log))
            dest.rename(self.root/key)
            self.job = dict(key=key, state='ready', title=title)
        except Exception as err:
            detail = str(err)
            message = '处理失败，请检查音频和本机模型。'
            for term, msg in [('Basic Pitch 0.4.0', '请检查本机 Basic Pitch 音符模型 nmp.onnx。'),
                              ('nmp.onnx', '缺少本机音符模型，请按 README 安装 Basic Pitch 0.4.0。'),
                              ('silent', '录音接近静音，请检查麦克风或靠近音源。'),
                              ('pulse', '拍点不够稳定，请换一段节奏更清楚的录音。'),
                              ('Too few beats', '检测到的拍点太少，建议录制 15 秒以上。'),
                              ('CUDA out of memory', '显存不足，请关闭占用显卡的程序后重试。'),
                              ('lyric', '歌词对齐失败，请检查格式或先去掉歌词。')]:
                if term in detail:
                    message = msg
                    break
            self.job = dict(key=key, state='error', message=message)
            (self.root/'last-error.log').write_text(detail[-4000:], encoding='utf8')
        finally:
            try:
                work.cleanup()
            finally:
                self.last_used = time.monotonic()
                self.lock.release()


class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, *args):
        pass

    def allow(self, write=False):
        s = self.server
        if self.headers.get('Host') != s.host or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return False
        if write and (self.headers.get('Origin') != s.origin or
                      self.headers.get('X-Studio') != s.token or self.headers.get('Transfer-Encoding')):
            return False
        s.last_used = time.monotonic()
        return True

    def reply(self, data, status=200, mime='application/json', download=False):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Permissions-Policy', 'microphone=(self)')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                         "style-src 'self' 'unsafe-inline'; media-src data: blob:; img-src 'self' data:; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if download:
            self.send_header('Content-Disposition', 'attachment; filename="dusktab.html"')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.allow():
            return self.reply({}, 403)
        s = self.server
        bank = re.fullmatch(r'/src/guitar_poc/sounds/(steel|nylon|clean)\.js', self.path)
        if bank:
            return self.reply((HERE/'sounds'/bank[1]).with_suffix('.js').read_bytes(),
                              mime='text/javascript')
        if self.path == '/sunset.svg':
            return self.reply((HERE/'sunset.svg').read_bytes(),mime='image/svg+xml')
        if self.path == '/':
            home = (HERE/'studio.html').read_text(encoding='utf8').replace('__TOKEN__', s.token)
            home = home.replace('__BRAND__', (HERE/'brand.css').read_text(encoding='utf8'))
            home = home.replace('__PROFILE__', (HERE/'profile.html').read_text(encoding='utf8'))
            home = home.replace('__LOCALE__', (HERE/'locale.js').read_text(encoding='utf8'))
            return self.reply(s.bind_level(home.encode()), mime='text/html')
        if self.path == '/state':
            from .neural import available
            return self.reply(dict(job=s.job, variants=available(), demo=bool(s.demo and s.demo.is_file()),
                                   moon=bool(s.moon and s.moon.is_file()),
                                   solos=bool(s.solos and s.solos.is_file()),
                                   review=bool(s.review and (s.review/'index.html').is_file()),
                                   listening=bool(s.review and (s.review/'listen.html').is_file()),
                                   expressive=bool(s.review and (s.review/'express.html').is_file()),
                                   smooth=bool(s.review and (s.review/'smooth.html').is_file()),
                                   rc=bool(s.review and (s.review/'rc.html').is_file()),
                                   history=[] if s.lock.locked() else s.history()))
        if s.review and re.fullmatch(r'/review/(?:listen|express|smooth|rc)-data/[0-9]{2}\.js', self.path):
            file = s.review.joinpath(*self.path.split('/')[-2:])
            if not file.is_file():
                return self.reply({},404)
            return self.reply(file.read_bytes(),mime='text/javascript')
        if s.review and self.path in ('/review/rc.html','/review/rc-report.html',
                                      '/review/rc-techniques.csv','/review/rc-totals.csv','/review/rc-bars.csv',
                                      '/review/smooth.html','/review/smooth-report.html',
                                      '/review/smooth-totals.csv','/review/smooth-bars.csv',
                                      '/review/smooth-transitions.csv','/review/smooth-moon.csv',
                                      '/review/express.html','/review/express-report.html',
                                      '/review/express-totals.csv','/review/express-bars.csv',
                                      '/review/express-notes.csv','/review/express-moon.csv','/review/express-detail.csv',
                                      '/review/listen.html','/review/listen-report.html',
                                      '/review/listen-totals.csv','/review/listen-notation.csv','/review/listen-routing.csv',
                                      '/review/listen-bars.csv','/review/index.html','/review/results.html','/review/tracks.csv',
                                      '/review/bars.csv','/review/arms.csv','/review/moon.csv'):
            file = s.review/self.path.split('/')[-1]
            if not file.is_file():
                return self.reply({},404)
            return self.reply(file.read_bytes(),mime='text/csv' if file.suffix=='.csv' else 'text/html')
        if self.path == '/favicon.ico':
            return self.reply(b'', 204)
        route = self.path.split('/')
        if len(route)==3 and route[1] in ('view', 'save'):
            key = route[2]
            path = {'demo':s.demo,'moon':s.moon,'solos':s.solos}.get(key)
            if KEY.fullmatch(key):
                path = s.root/key/'index.html'
            if path and path.is_file():
                page = path.read_bytes()
                if key == 'demo' and route[1] == 'save':
                    from .chart import offline_banks
                    marker = b'<script id="timbres" type="application/json">'
                    page = page.replace(marker + b'"external"', marker + offline_banks().encode(), 1)
                if route[1]=='view':
                    nav = '<a class="home" href="/">‹ 回到工作台</a>'
                    page = s.bind_level(page.replace(b'<header>', b'<header>'+nav.encode(), 1))
                return self.reply(page, mime='text/html', download=route[1]=='save')
        return self.reply({}, 404)

    def do_POST(self):
        s = self.server
        if not self.allow(True):
            return self.reply({}, 403)
        if self.path == '/level':
            try:
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size < 4096:
                    raise ValueError()
                data = checked_level(json.loads(self.rfile.read(size)))
                with s.profile_lock:
                    tmp = s.level_path.with_suffix('.'+s.token[:8]+'.tmp')
                    tmp.write_text(json.dumps(data),encoding='utf8')
                    tmp.replace(s.level_path)
            except (OSError,ValueError):
                return self.reply({},400)
            return self.reply({})
        if not s.lock.acquire(blocking=False):
            return self.reply(dict(message='已有一首歌正在分析。'), 409)
        work = None
        handed_off = False
        failure = None
        try:
            if self.path == '/quit':
                self.reply({})
                threading.Thread(target=s.shutdown, daemon=True).start()
                return
            if self.path != '/analyze':
                return self.reply({}, 404)
            work = tempfile.TemporaryDirectory(prefix='.incoming-', dir=s.root)
            from .performance import SCENES
            scene = self.headers.get('X-Guitar-Scene','mix')
            if scene not in SCENES:
                raise ValueError('请选择有效的录音类型。')
            from .neural import available
            variant=self.headers.get('X-DuskTab-Variant','B') if scene in ('solo','drop_d') else 'B'
            if variant not in available():
                raise ValueError('请选择已安装的模型。')
            title, path, lyrics = read_upload(self, Path(work.name))
            key = datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(4)
            s.job = dict(key=key, state='running', title=title, stage='加载本机模型')
            threading.Thread(target=s.analyze, args=(work,title,path,lyrics,key,scene,variant), daemon=False).start()
            handed_off = True
        except (OSError, ValueError, sf.LibsndfileError) as err:
            msg = str(err) if type(err) is ValueError else '文件无法解码，请检查音频格式。'
            failure = msg
        finally:
            if not handed_off:
                try:
                    if work:
                        work.cleanup()
                finally:
                    s.lock.release()
        if failure is not None:
            return self.reply(dict(message=failure), 400)
        self.reply(dict(key=key), 202)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, default=Path('output/my-songs'))
    p.add_argument('--models', type=Path)
    p.add_argument('--demo', type=Path, default=Path('play/index.html'))
    p.add_argument('--review', type=Path, help='Directory of the offline bar comparison')
    p.add_argument('--moon', type=Path, help='Optional Drop D study chart')
    p.add_argument('--solos', type=Path, help='Optional solo guitar songbook')
    p.add_argument('--no-browser', action='store_true')
    args = p.parse_args()
    with Studio(args.library, args.models, args.demo, review=args.review, moon=args.moon, solos=args.solos) as srv:
        print(srv.origin, flush=True)
        if not args.no_browser:
            webbrowser.open(srv.origin)
        srv.serve_forever()


if __name__ == '__main__':
    main()
