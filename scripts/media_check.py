"""Publication checks for self-hosted lesson videos. No codec tools required on CI."""
import json
import math
import re
from pathlib import Path

import games_data


def boxes(data):
    """Yield bounded ISO BMFF boxes, excluding their headers."""
    while data:
        if len(data) < 8:
            raise ValueError('truncated MP4 box header')
        size = int.from_bytes(data[:4], 'big') or len(data)
        offset = 8
        if size == 1:
            size = int.from_bytes(data[8:16], 'big')
            offset = 16
        if not offset <= size <= len(data):
            raise ValueError('invalid MP4 box length')
        yield bytes(data[4:8]), data[offset:size]
        data = data[size:]


def child(data, *path):
    for key in path:
        data = next((v for k, v in boxes(data) if k == key), None)
        if data is None:
            raise ValueError(f'missing MP4 box {key!r}')
    return data


def check_mp4(data, seconds):
    movie = None
    payload = False
    for key, value in boxes(memoryview(data)):
        if key == b'moov':
            movie = value
        if key == b'mdat':
            if movie is None:
                raise ValueError('MP4 must be fast-start (moov before mdat)')
            payload |= bool(value)
    if not payload:
        raise ValueError('missing media data')
    header = child(movie, b'mvhd')
    if not header or header[0] not in (0, 1):
        raise ValueError('unknown movie header')
    pos, width = (20, 8) if header[0] else (12, 4)
    scale = int.from_bytes(header[pos:pos+4], 'big')
    duration = int.from_bytes(header[pos+4:pos+4+width], 'big')
    if not scale or not duration or len(header) < pos+4+width or abs(duration / scale - seconds) > .5:
        raise ValueError('movie duration does not match duration_s')
    tracks = set()
    for kind, track in boxes(movie):
        if kind != b'trak':
            continue
        handler = bytes(child(track, b'mdia', b'hdlr')[8:12])
        if handler not in (b'vide', b'soun'):
            continue
        desc = child(track, b'mdia', b'minf', b'stbl', b'stsd')
        entries = list(boxes(desc[8:]))
        if not entries or len(entries) != int.from_bytes(desc[4:8], 'big'):
            raise ValueError('invalid sample description')
        for codec, sample in entries:
            if handler == b'vide' and (codec != b'avc1' or sample[24:28] != b'\x05\x00\x02\xd0'):
                raise ValueError('expected 1280×720 AVC video')
            if handler == b'soun' and (codec != b'mp4a' or len(sample) < 28):
                raise ValueError('expected mp4a audio')
        tracks.add(handler)
    if tracks != {b'vide', b'soun'}:
        raise ValueError('video and audio tracks required')


def timestamp(token):
    match = re.fullmatch(r'(?:(\d{2,}):)?([0-5]\d):([0-5]\d\.\d{3})', token)
    if not match:
        raise ValueError(f'invalid VTT timestamp {token!r}')
    h, m, s = match.groups('0')
    return int(h)*3600 + int(m)*60 + float(s)


def captions(text, seconds):
    blocks = re.split(r'\n[ \t]*\n+', text.strip())
    if blocks[0] != 'WEBVTT' or len(blocks) < 2:
        raise ValueError('expected WEBVTT with captions')
    end = 0
    lines = []
    for block in blocks[1:]:
        rows = block.splitlines()
        if '-->' not in rows[0]:
            rows.pop(0)  # optional cue identifier
        if len(rows) < 2 or not ' '.join(rows[1:]).strip():
            raise ValueError('missing caption text or timing')
        start, stop = map(timestamp, rows[0].split(' --> '))
        if not end <= start < stop <= seconds + .5:
            raise ValueError('out-of-order or out-of-bounds caption')
        end = stop
        lines.extend(rows[1:])
    return ' '.join(lines)


def asset(site, name, suffix, limit):
    if not isinstance(name, str) or not re.fullmatch(r'video/[a-z0-9][a-z0-9_-]*\.' + suffix, name):
        raise ValueError(f'invalid video asset path: {name!r}')
    site = site.resolve()
    file = site / 'assets' / name
    # Resolve the whole path (intermediate symlinked directories included) and require it stays under site.
    if (file.resolve() != file or not file.resolve().is_relative_to(site) or not file.is_file()
            or not 0 < file.stat().st_size <= limit):
        raise ValueError(f'{name}: missing, symlinked, empty or over {limit} bytes')
    return file


def check(site_dir, content_dir):
    site = Path(site_dir).resolve()
    errors = []
    if sum(p.stat().st_size for p in site.rglob('*') if p.is_file()) > 60_000_000:
        errors.append('site exceeds 60 MB')
    for path in sorted(Path(content_dir).glob('*.json')):
        lesson = json.loads(path.read_text(encoding='utf-8'))
        if 'video' not in lesson:
            continue
        try:
            v = lesson['video']
            if not isinstance(v, dict):
                raise ValueError('video must be an object')
            seconds = v['duration_s']
            if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
                raise ValueError('invalid duration_s')
            if not isinstance(v['transcript'], list) or not v['transcript']:
                raise ValueError('expected transcript paragraphs')
            copy = [v['title'], v['poster_alt'], v['credits'], *v['transcript']]
            if not all(isinstance(t, str) and t.strip() for t in copy) or len(v['poster_alt'].strip()) < 25:
                raise ValueError('missing video text or short poster_alt')
            poster = asset(site, v['poster'], 'webp', 200_000).read_bytes()
            if poster[:4] != b'RIFF' or poster[8:12] != b'WEBP':
                raise ValueError('expected a WebP poster')
            cues = asset(site, v['captions'], 'vtt', 200_000).read_text(encoding='utf-8-sig')
            copy.append(captions(cues, seconds))
            for rx in (games_data.DOSE, games_data.BRANDS):
                if rx.search(' '.join(copy)):
                    raise ValueError('dose or product name in video copy')
            check_mp4(asset(site, v['src'], 'mp4', 10_000_000).read_bytes(), seconds)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, IndexError, AttributeError) as exc:
            errors.append(f'{path.name}: video: {exc}')
    return errors
