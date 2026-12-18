"""media_check validators and lesson_video rendering, driven by synthetic minimal MP4/VTT/WebP fixtures."""
import json, os, struct, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build
import media_check as mc


def box(kind: bytes, payload: bytes = b'') -> bytes:
    return struct.pack('>I', 8 + len(payload)) + kind + payload


def track(handler: bytes, entry: bytes) -> bytes:
    hdlr = box(b'hdlr', b'\0' * 8 + handler + b'\0' * 12)
    stsd = box(b'stsd', b'\0\0\0\0' + struct.pack('>I', 1) + entry)
    return box(b'trak', box(b'mdia', hdlr + box(b'minf', box(b'stbl', stsd))))


def mp4(seconds=5, fast_start=True, video=b'avc1', audio=b'mp4a', width_height=(1280, 720), tracks=('v', 'a')) -> bytes:
    mvhd = box(b'mvhd', b'\0' * 12 + struct.pack('>II', 1000, seconds * 1000) + b'\0' * 80)
    vid = box(video, b'\0' * 24 + struct.pack('>HH', *width_height) + b'\0' * 50)
    aud = box(audio, b'\0' * 28)
    parts = [mvhd]
    if 'v' in tracks:
        parts.append(track(b'vide', vid))
    if 'a' in tracks:
        parts.append(track(b'soun', aud))
    moov, mdat = box(b'moov', b''.join(parts)), box(b'mdat', b'data')
    return box(b'ftyp', b'isom\0\0\0\0') + (moov + mdat if fast_start else mdat + moov)


VTT = 'WEBVTT\n\n00:00.000 --> 00:02.000\nHello there.\n\n00:02.000 --> 00:04.500\nSecond cue.\n'
WEBP = b'RIFF\x10\0\0\0WEBPVP8 ' + b'\0' * 20


class Mp4(unittest.TestCase):
    def test_valid(self):
        mc.check_mp4(mp4(), 5)

    def test_rejects(self):
        for name, data in {
            'duration mismatch': mp4(9),
            'not fast-start': mp4(fast_start=False),
            'wrong codec': mp4(video=b'hvc1'),
            'wrong size': mp4(width_height=(640, 360)),
            'no audio': mp4(tracks=('v',)),
            'no video': mp4(tracks=('a',)),
            'wrong audio': mp4(audio=b'ac-3'),
            'truncated': mp4()[:-3],
            'empty': b'',
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                mc.check_mp4(data, 5)


class Captions(unittest.TestCase):
    def test_valid(self):
        self.assertIn('Second cue.', mc.captions(VTT, 5))

    def test_rejects(self):
        for name, text in {
            'no header': '00:00.000 --> 00:01.000\nHi\n',
            'no cues': 'WEBVTT\n',
            'overrun': VTT.replace('00:04.500', '00:09.000'),
            'out of order': 'WEBVTT\n\n00:03.000 --> 00:04.000\nA\n\n00:01.000 --> 00:02.000\nB\n',
            'bad timestamp': 'WEBVTT\n\n0:00.0 --> 00:01.000\nHi\n',
            'empty text': 'WEBVTT\n\n00:00.000 --> 00:01.000\n \n',
            'zero length': 'WEBVTT\n\n00:01.000 --> 00:01.000\nHi\n',
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                mc.captions(text, 5)

    def test_timestamp(self):
        self.assertEqual(mc.timestamp('01:02:03.500'), 3723.5)
        with self.assertRaises(ValueError):
            mc.timestamp('00:61.000')


class Site(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.site, self.content = self.tmp / 'site', self.tmp / 'content'
        (self.site / 'assets' / 'video').mkdir(parents=True)
        self.content.mkdir()
        self.video = {
            'title': 'Episode one', 'duration_s': 5, 'credits': 'Made by Peppy.',
            'poster_alt': 'A cartoon peptide waves hello at the camera.',
            'transcript': ['Hello there.', 'Second cue.'],
            'poster': 'video/ep.webp', 'captions': 'video/ep.vtt', 'src': 'video/ep.mp4',
        }
        vdir = self.site / 'assets' / 'video'
        (vdir / 'ep.webp').write_bytes(WEBP)
        (vdir / 'ep.vtt').write_text(VTT)
        (vdir / 'ep.mp4').write_bytes(mp4())

    def run_check(self, video):
        (self.content / 'l.json').write_text(json.dumps({'video': video}))
        return mc.check(self.site, self.content)

    def test_valid(self):
        self.assertEqual(self.run_check(self.video), [])

    def test_no_video_key_skipped(self):
        (self.content / 'l.json').write_text('{}')
        self.assertEqual(mc.check(self.site, self.content), [])

    def test_rejects(self):
        cases = {
            'null video': None,
            'list video': [],
            'bad duration': dict(self.video, duration_s=float('nan')),
            'empty transcript': dict(self.video, transcript=[]),
            'short alt': dict(self.video, poster_alt='short'),
            'missing key': {k: v for k, v in self.video.items() if k != 'credits'},
            'dose in copy': dict(self.video, transcript=['Take 5 mg daily.']),
            'brand in copy': dict(self.video, credits='Ozempic explained.'),
            'path traversal': dict(self.video, src='video/../../x.mp4'),
            'wrong suffix': dict(self.video, poster='video/ep.png'),
            'missing file': dict(self.video, src='video/nope.mp4'),
        }
        for name, video in cases.items():
            with self.subTest(name):
                errors = self.run_check(video)
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith('l.json: video: '), errors)

    def test_bad_webp(self):
        (self.site / 'assets' / 'video' / 'ep.webp').write_bytes(b'not a webp')
        self.assertEqual(len(self.run_check(self.video)), 1)

    def test_symlinked_file_rejected(self):
        vdir = self.site / 'assets' / 'video'
        real = self.tmp / 'real.mp4'
        real.write_bytes(mp4())
        (vdir / 'ep.mp4').unlink()
        (vdir / 'ep.mp4').symlink_to(real)
        self.assertEqual(len(self.run_check(self.video)), 1)

    def test_symlinked_parent_dir_rejected(self):
        outside = self.tmp / 'outside'
        (self.site / 'assets' / 'video').rename(outside)
        (self.site / 'assets' / 'video').symlink_to(outside, target_is_directory=True)
        errors = self.run_check(self.video)
        self.assertEqual(len(errors), 1, errors)

    def test_oversize_asset(self):
        (self.site / 'assets' / 'video' / 'ep.webp').write_bytes(WEBP + b'\0' * 200_000)
        self.assertEqual(len(self.run_check(self.video)), 1)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls, self.video = [], {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'video':
            self.video = d
        for k in ('href', 'src', 'poster'):
            if k in d:
                self.urls.append(d[k])


class Render(unittest.TestCase):
    video = {
        'title': 'Episode <one>', 'duration_s': 5, 'credits': 'Made by Peppy.',
        'poster_alt': 'A cartoon peptide waves hello at the camera.',
        'transcript': ['Hello there.', 'Second & cue.'],
        'poster': 'video/ep.webp', 'captions': 'video/ep.vtt', 'src': 'video/ep.mp4',
    }

    def test_absent_video_renders_nothing(self):
        self.assertEqual(build.lesson_video({}), '')

    def test_markup_satisfies_check_assertions(self):
        out = build.lesson_video({'video': self.video})
        parser = Links()
        parser.feed(out)
        self.assertGreaterEqual(len(parser.video['aria-label'].strip()), 25)
        self.assertIn('aria-details', parser.video)
        self.assertIn('id="episode-transcript"', out)
        self.assertIn('Episode &lt;one&gt;', out)
        self.assertIn('Second &amp; cue.', out)
        self.assertIn('<track kind="captions"', out)
        self.assertEqual(
            sorted(set(parser.urls)),
            ['../assets/video/ep.mp4', '../assets/video/ep.vtt', '../assets/video/ep.webp'])
        # Same relative-link resolution scripts/check.py applies to rendered lesson pages.
        site = Path('/s')
        page = site / 'lessons' / 'x.html'
        for url in parser.urls:
            self.assertTrue((page.parent / url).resolve().is_relative_to(site), url)


if __name__ == '__main__':
    unittest.main()
