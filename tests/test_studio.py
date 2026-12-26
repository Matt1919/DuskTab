import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest

import numpy as np
import soundfile as sf

from guitar_poc.studio import Studio, read_upload
from guitar_poc.evidence import annotate_bass, annotate_notes, color_tone, fuse
from guitar_poc.score import LABELS


class EvidenceTests(unittest.TestCase):
    def test_color_requires_stable_harmony_and_repeated_tone(self):
        notes = [[i*.12, pitch, .78, .71, .18]
                 for i, pitch in enumerate([48, 52, 59, 55, 52, 59, 48, 59])]
        self.assertEqual(color_tone(notes, 0), 'maj7')
        self.assertIsNone(color_tone(notes[:-1], 0))
        self.assertIsNone(color_tone([[0]+n[1:] for n in notes], 0))
        bar = dict(beats=[dict(time=t,chord='C',support=.9) for t in (0.,.5)],
                   end=1.,subdivision=2)
        audit = annotate_notes([bar], {'guitar_notes':notes}, LABELS)
        self.assertEqual(audit['color_bars'], 1)
        self.assertEqual(bar['beats'][1]['color'], 'maj7')

    def test_notes_are_assigned_once_across_a_bar_line(self):
        bars = [dict(beats=[dict(time=t, chord='C', support=.75)], end=t+1.,subdivision=4)
                for t in (0.,1.)]
        notes = [[.98, 55, .9, .7, .25], [1.01, 60, .21, .9, .2], [1.25, 48, .9, .9, .03]]
        audit = annotate_notes(bars, {'guitar_notes':notes}, LABELS)
        self.assertEqual(audit['note_slots'], 1)
        self.assertEqual(bars[0]['notes'], {})
        self.assertEqual(bars[1]['notes'], {0:[[55,.98,.81,.25]]})

    def test_guitar_and_bass_can_correct_a_weak_beat(self):
        spans = [(i, i+1) for i in range(10)]
        raw = dict(guitar_chords=[[i+.1, 0, .8, .7] for i in range(10)],
                   bass=[[9.1, 0, .55, -23], [9.2, 0, .62, -24]])
        probs = np.zeros((10,25))
        probs[:,0] = 1
        probs[9,:2] = [.36,.64]

        def decode(p):
            return np.argmax(p, axis=1).tolist()

        labels, _, audit = fuse(raw, spans, probs, decode(probs), decode)
        self.assertEqual(labels, [0]*10)
        self.assertEqual(audit['changed'], 1)
        self.assertEqual(probs[9,0], .36)
        # Reject the very same proposed change on an unreliable stem.
        probs[:9,0], probs[:9,3] = 0., 1.
        labels, _, audit = fuse(raw, spans, probs, decode(probs), decode)
        self.assertFalse(audit['enabled'])
        self.assertEqual(labels, decode(probs))

    def test_guitar_bass_needs_sustained_support(self):
        rows = np.zeros((20,18),dtype=int)
        rows[:,7] = 75  # B2 below D3 over a G major chord
        rows[:,10] = 100
        raw = dict(guitar_low=rows, guitar_chords=[[.2, 14, .8, .7]])
        def check(want):
            beats = [dict(time=i, chord='G', guitar_vote='G') for i in [0.,1.]]
            annotate_bass([dict(beats=beats, end=2.)],raw,LABELS)
            self.assertEqual([b.get('bass_pc') for b in beats], [want,want])
        check(11)
        raw['bass'] = [[i/10,7,.8,-23] for i in range(20)]
        check(None)
        raw['bass'] = []
        rows[:,3] = 85  # Stronger low G rules out G/B.
        check(None)
        rows[:,3] = 0
        rows[5:,7] = 0
        check(None)


class StudioTests(unittest.TestCase):
    def test_raw_upload_and_duration(self):
        def prepare(seconds):
            audio = io.BytesIO()
            sf.write(audio,np.zeros(seconds*8000),8000,format='WAV')
            head = json.dumps(dict(title='../original',ext='wav',kind='lrc',lyrics='[00:00]test')).encode()
            body = head+audio.getvalue()
            req = type('Request', (), {'headers':{'Content-Length':len(body),'X-Meta-Size':len(head)},
                                      'rfile':io.BytesIO(body)})
            with tempfile.TemporaryDirectory() as temp:
                title, data, words = read_upload(req,Path(temp))
                self.assertEqual(data, Path(temp)/'input.wav')
                self.assertEqual(words.read_text(encoding='utf8'), '[00:00]test')
                self.assertEqual(title,'../original')
        prepare(5)
        with self.assertRaises(ValueError):
            prepare(1)

    def test_loopback_permissions_and_recovery(self):
        with tempfile.TemporaryDirectory() as root, Studio(Path(root),None) as s:
            server = threading.Thread(target=s.serve_forever,daemon=True)
            server.start()
            try:
                def req(path, method='GET', body=None, **headers):
                    c = http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=4)
                    try:
                        c.request(method, path, body=body, headers=headers)
                        res = c.getresponse()
                        res.read()
                        return res.status
                    finally:
                        c.close()
                self.assertEqual(req('/'),200)
                self.assertEqual(req('/view/..'),404)
                for name in ('steel', 'nylon', 'clean'):
                    self.assertEqual(req(f'/src/guitar_poc/sounds/{name}.js'), 200)
                for name in ('other.js', '../player.js', 'APP.txt'):
                    self.assertEqual(req(f'/src/guitar_poc/sounds/{name}'), 404)
                self.assertEqual(req('/state',Host='other.invalid'),403)
                self.assertEqual(req('/analyze','POST',Origin=s.origin),403)
                h = {'Origin':s.origin,'X-Studio':s.token}
                self.assertEqual(req('/analyze','POST',**h),400)
                self.assertEqual(req('/analyze','POST',**{**h,'X-Guitar-Scene':'--other'}),400)
                invalid = {'X-Guitar-Scene':'solo','X-DuskTab-Variant':'unknown'}
                self.assertEqual(req('/analyze','POST',**{**h, **invalid}),400)
                self.assertFalse(s.lock.locked())
                with s.lock:
                    self.assertEqual(req('/analyze','POST',**h),409)
                self.assertEqual(req('/state'),200)
                self.assertEqual(list(Path(root).iterdir()),[])
                with tempfile.TemporaryDirectory() as preview:
                    s.review = Path(preview)
                    (s.review/'listen-data').mkdir()
                    (s.review/'listen-data/00.js').write_bytes(b'void 0')
                    (s.review/'express-data').mkdir()
                    (s.review/'express-data/00.js').write_bytes(b'void 0')
                    (s.review/'express.html').write_bytes(b'<!doctype html>')
                    (s.review/'smooth-data').mkdir()
                    (s.review/'smooth-data/00.js').write_bytes(b'void 0')
                    (s.review/'smooth.html').write_bytes(b'<!doctype html>')
                    (s.review/'smooth-report.html').write_bytes(b'<!doctype html>')
                    (s.review/'listen.html').write_bytes(b'<!doctype html>')
                    self.assertEqual(req('/review/listen.html'), 200)
                    self.assertEqual(req('/review/listen-data/00.js'), 200)
                    self.assertEqual(req('/review/listen-data/01.js'), 404)
                    self.assertEqual(req('/review/listen-data/../00.js'), 404)
                    self.assertEqual(req('/review/listen-data/test.js'), 404)
                    self.assertEqual(req('/review/express.html'), 200)
                    self.assertEqual(req('/review/express-data/00.js'), 200)
                    self.assertEqual(req('/review/express-data/00.js/../00.js'), 404)
                    self.assertEqual(req('/review/express-data/test.js'), 404)
                    self.assertEqual(req('/review/smooth.html'), 200)
                    self.assertEqual(req('/review/smooth-report.html'), 200)
                    self.assertEqual(req('/review/smooth-data/00.js'), 200)
                    self.assertEqual(req('/review/smooth-data/00.js/../00.js'), 404)
                    self.assertEqual(req('/review/smooth-data/other.js'), 404)
                    (s.review/'rc-data').mkdir()
                    for name in ['rc.html', 'rc-report.html', 'rc-bars.csv', 'rc-data/00.js']:
                        (s.review/name).write_bytes(b'fixture')
                        self.assertEqual(req('/review/'+name), 200)
                    for name in ['00.js/../00.js', 'x.js', '01.js', '0.js']:
                        self.assertEqual(req('/review/rc-data/'+name), 404)
                    s.review = None
                profile = dict(enabled=True, known=['G','Am','D/F#','Gadd9'], barre=False,
                               seconds=.6, missing='root')
                self.assertEqual(req('/level','POST',json.dumps(profile)),403)
                self.assertEqual(req('/level','POST',json.dumps(profile),**h),200)
                for bad in [dict(seconds=0),dict(known=[]),dict(known=['</script>']),dict(barre='no')]:
                    self.assertEqual(req('/level','POST',json.dumps(profile | bad),**h),400)
                self.assertEqual(json.loads(s.level_path.read_bytes()),profile)
                self.assertIn(b'Gadd9',s.bind_level(b'<head>'))
                self.assertEqual(list(Path(root).resolve().iterdir()),[s.level_path])
            finally:
                s.shutdown()
                server.join(3)


if __name__ == '__main__':
    unittest.main()
