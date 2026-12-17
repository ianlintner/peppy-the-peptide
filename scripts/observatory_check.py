#!/usr/bin/env python3
"""Observatory validators: stops data, built page, assets, code budgets and path-pinned vendor hashes.

`check(site, content)` returns a list of problems (empty = pass). `verify_vendor(root)` binds each
vendored file's relative path to the SHA-256 committed in ARCHITECTURE.md; a digest that appears
anywhere else in the document (for example the upstream column) never satisfies another row.
"""
from __future__ import annotations
import hashlib, json, re, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import games_data

SLUG = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
PDB = re.compile(r'^[A-Z0-9]{4}$')
SHA = re.compile(r'^[0-9a-f]{64}$')
GLB_MAX, GLB_TOTAL_MAX, POSTER_MAX = 1_500_000, 6_000_000, 200_000
CODE_FILES = ('main.js', 'tour.js', 'observatory.css')
CODE_MAX_LINES, CODE_MAX_BYTES = 400, 40_000
LINT_KEYS = ('title', 'text', 'caveat', 'shown', 'poster_alt')
THREE_FILES = tuple(f'three/{p}' for p in (
    'build/three.core.js', 'build/three.module.js', 'examples/jsm/loaders/GLTFLoader.js',
    'examples/jsm/utils/BufferGeometryUtils.js', 'examples/jsm/utils/SkeletonUtils.js',
    'examples/jsm/controls/OrbitControls.js'))
REQUIRED_VENDOR = tuple(f'site/vendor/{p}' for p in ('preact/preact.mjs', 'preact/hooks.mjs', 'htm/htm.mjs') + THREE_FILES)
PAGE_IDS = ('observatory', 'obs-stops', 'obs-explore', 'obs-status', 'obs-stage', 'obs-canvas', 'obs-prev', 'obs-next',
            'obs-left', 'obs-right', 'obs-in', 'obs-out', 'obs-reset', 'obs-close')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_vendor_pins(arch: str) -> dict[str, str]:
    """Map `site/vendor/...` path -> committed SHA-256 from the ARCHITECTURE.md vendor table.

    Only the column headed "SHA-256 (as committed)" counts; other columns (upstream hashes) are ignored.
    """
    pins: dict[str, str] = {}
    col = None
    for line in arch.splitlines():
        if not line.startswith('|'):
            col = None
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and cells[0] == 'File' and any(c.startswith('SHA-256 (as committed)') for c in cells):
            col = next(i for i, c in enumerate(cells) if c.startswith('SHA-256 (as committed)'))
            continue
        if col is None or len(cells) <= col:
            continue
        m = re.fullmatch(r'`(site/vendor/[^`]+)`', cells[0])
        d = re.fullmatch(r'`([0-9a-f]{64})`', cells[col])
        if m and d:
            pins[m.group(1)] = d.group(1)
    return pins


def verify_vendor(root: Path, required=REQUIRED_VENDOR) -> list[str]:
    pins = parse_vendor_pins((root / 'ARCHITECTURE.md').read_text(encoding='utf-8'))
    problems = []
    for rel in required:
        f = root / rel
        if rel not in pins:
            problems.append(f'{rel}: no committed SHA-256 row in ARCHITECTURE.md')
        elif not f.is_file():
            problems.append(f'{rel}: missing')
        elif sha256(f) != pins[rel]:
            problems.append(f'{rel}: SHA-256 {sha256(f)} does not match the committed pin {pins[rel]}')
    return problems


def three_exempt(root: Path) -> tuple[set[Path], list[str]]:
    """Files under site/vendor/three/ allowed to skip the network-URL scan: only hash-verified pinned files."""
    pins = parse_vendor_pins((root / 'ARCHITECTURE.md').read_text(encoding='utf-8'))
    ok, bad = set(), []
    base = root / 'site' / 'vendor' / 'three'
    for f in sorted(base.rglob('*')) if base.is_dir() else []:
        if not f.is_file():
            continue
        rel = f.relative_to(root).as_posix()
        if rel == 'site/vendor/three/LICENSE':
            continue
        if rel in pins and sha256(f) == pins[rel]:
            ok.add(f)
        else:
            bad.append(f'{rel}: not a hash-pinned vendored file; cannot skip the network-URL scan')
    return ok, bad


def _glb_problems(path: Path) -> list[str]:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b'glTF':
        return [f'{path.name}: not a binary glTF']
    length, ctype = struct.unpack('<II', data[12:20])
    if ctype != 0x4E4F534A:
        return [f'{path.name}: first chunk is not JSON']
    try:
        doc = json.loads(data[20:20 + length])
    except ValueError:
        return [f'{path.name}: unreadable glTF JSON']
    return [f'{path.name}: embedded {k} are not allowed' for k in ('images', 'textures') if doc.get(k)]


def _is_num_list(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def fmt(v: float) -> str:
    return f'{v:g}'


def camera_attr(cam: dict) -> str:
    return ','.join(fmt(x) for x in cam['position']) + ';' + ','.join(fmt(x) for x in cam['target'])


def check_stops(site: Path, content: Path) -> list[str]:
    p: list[str] = []
    src = content / 'observatory' / 'stops.json'
    if not src.is_file():
        return [f'{src}: missing']
    stops = json.loads(src.read_text(encoding='utf-8')).get('stops')
    if not isinstance(stops, list) or len(stops) < 3:
        return ['stops.json: needs a "stops" list of at least 3 tour stops']
    lessons = {json.loads(f.read_text(encoding='utf-8'))['slug'] for f in content.glob('*.json')}
    seen, total = set(), 0
    for s in stops:
        tag = s.get('slug', '?')
        if not isinstance(s.get('slug'), str) or not SLUG.match(s['slug']) or s['slug'] in seen:
            p.append(f'{tag}: slug must be unique and match {SLUG.pattern}')
        seen.add(s.get('slug'))
        if not PDB.match(s.get('pdb', '')) or s['pdb'] != s['pdb'].upper():
            p.append(f'{tag}: pdb must be four upper-case characters')
        if s.get('source', {}).get('url') != f"https://www.rcsb.org/structure/{s.get('pdb')}":
            p.append(f'{tag}: source.url must be https://www.rcsb.org/structure/<pdb>')
        if not s.get('source', {}).get('title'):
            p.append(f'{tag}: source.title missing')
        if s.get('lesson') not in lessons:
            p.append(f"{tag}: lesson {s.get('lesson')!r} is not an existing lesson slug")
        for key in ('title', 'text', 'shown', 'method', 'caveat', 'credit'):
            if not str(s.get(key, '')).strip():
                p.append(f'{tag}: {key} is empty')
        if len(s.get('poster_alt', '').strip()) < 25:
            p.append(f'{tag}: poster_alt needs at least 25 characters')
        cam = s.get('camera', {})
        if not (_is_num_list(cam.get('position')) and _is_num_list(cam.get('target'))):
            p.append(f'{tag}: camera needs position and target lists of three numbers')
        if cam.get('position') == cam.get('target'):
            p.append(f'{tag}: camera position equals target')
        for k in ('fov_deg', 'near', 'far'):
            if not isinstance(cam.get(k), (int, float)) or cam[k] <= 0:
                p.append(f'{tag}: camera.{k} must be a positive number')
        if isinstance(cam.get('fov_deg'), (int, float)) and not 10 <= cam['fov_deg'] <= 90:
            p.append(f'{tag}: camera.fov_deg outside 10-90')
        if isinstance(cam.get('near'), (int, float)) and isinstance(cam.get('far'), (int, float)) and cam['near'] >= cam['far']:
            p.append(f'{tag}: camera.near must be below far')
        for key in LINT_KEYS:
            for rx, what in ((games_data.DOSE, 'dose-like quantity'), (games_data.BRANDS, 'drug/brand name')):
                if rx.search(str(s.get(key, ''))):
                    p.append(f'{tag}: {key} contains a {what}')
        obs = site / 'observatory'
        for key, limit in (('model', GLB_MAX), ('poster', POSTER_MAX)):
            rel = s.get(key, '')
            f = (obs / rel).resolve()
            if not rel or not f.is_relative_to(obs.resolve()) or not f.is_file():
                p.append(f'{tag}: {key} {rel!r} does not exist under site/observatory/')
                continue
            if f.stat().st_size > limit:
                p.append(f'{tag}: {rel} is {f.stat().st_size} bytes, over the {limit} limit')
            if key == 'model':
                total += f.stat().st_size
                p.extend(f'{tag}: {m}' for m in _glb_problems(f))
    if total > GLB_TOTAL_MAX:
        p.append(f'GLBs total {total} bytes, over the {GLB_TOTAL_MAX} limit')
    return p


def check_code(site: Path) -> list[str]:
    p, total = [], 0
    for name in CODE_FILES:
        f = site / 'observatory' / name
        if not f.is_file():
            p.append(f'site/observatory/{name}: missing')
            continue
        text = f.read_text(encoding='utf-8')
        total += len(text.encode())
        if len(text.splitlines()) > CODE_MAX_LINES:
            p.append(f'site/observatory/{name}: {len(text.splitlines())} lines, over the {CODE_MAX_LINES}-line ceiling')
        if re.search(r'autoRotate\s*=\s*true', text):
            p.append(f'site/observatory/{name}: nothing may rotate on its own')
    main = (site / 'observatory' / 'main.js')
    if main.is_file() and re.search(r"from\s+['\"][^'\"]*three", main.read_text(encoding='utf-8')):
        p.append('site/observatory/main.js: must not import three.js statically')
    if total > CODE_MAX_BYTES:
        p.append(f'site/observatory JS+CSS is {total} bytes, over the {CODE_MAX_BYTES} budget')
    return p


def check_page(site: Path, content: Path) -> list[str]:
    page = site / 'observatory' / 'index.html'
    if not page.is_file():
        return ['site/observatory/index.html: missing (run scripts/build.py)']
    html = page.read_text(encoding='utf-8')
    p = [f'observatory page lacks id="{i}"' for i in PAGE_IDS if f'id="{i}"' not in html]
    if 'href="observatory.css"' not in html or 'src="main.js"' not in html:
        p.append('observatory page must link observatory.css and main.js')
    if html.find('id="obs-status"') > html.find('id="obs-stage"') >= 0 or html.find('id="obs-stage"') < 0:
        p.append('#obs-status must come before, and sit outside, #obs-stage')
    stage = re.search(r'<div id="obs-stage"[^>]*>', html)
    if stage and ' hidden' not in stage.group(0):
        p.append('#obs-stage must start hidden')
    stops = json.loads((content / 'observatory' / 'stops.json').read_text(encoding='utf-8')).get('stops', [])
    for s in stops:
        cam = s.get('camera', {})
        if not all(k in cam for k in ('position', 'target', 'fov_deg', 'near', 'far')):
            continue
        li = re.search(r'<li id="stop-%s"[^>]*>' % re.escape(s['slug']), html)
        if not li:
            p.append(f"observatory page lacks stop-{s['slug']}")
            continue
        for attr, want in (('data-model', s['model']), ('data-camera', camera_attr(cam)), ('data-fov', fmt(cam['fov_deg'])),
                           ('data-near', fmt(cam['near'])), ('data-far', fmt(cam['far']))):
            if f'{attr}="{want}"' not in li.group(0):
                p.append(f"stop-{s['slug']}: {attr} is not {want!r}")
    order = [m for m in re.findall(r'<li id="stop-([a-z0-9-]+)"', html)]
    if order != [s['slug'] for s in stops]:
        p.append('observatory page stops are not in stops.json order')
    return p


def check(site: Path, content: Path) -> list[str]:
    site, content = Path(site), Path(content)
    return check_stops(site, content) + check_code(site) + check_page(site, content)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    probs = check(root / 'site', root / 'content') + verify_vendor(root)
    for x in probs:
        print('FAIL', x, file=sys.stderr)
    raise SystemExit(1 if probs else 0)
