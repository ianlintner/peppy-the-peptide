#!/usr/bin/env python3
"""Render checked editorial JSON into a static course site; no network or model API."""
from __future__ import annotations
import html, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import games_data

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTENT = ROOT / 'content'
GAMES = CONTENT / 'games'
SITE = ROOT / 'site'
E = html.escape

def load_lessons():
    lessons = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(CONTENT.glob('*.json'))]
    if not lessons:
        raise ValueError('No lessons')
    slugs = [l['slug'] for l in lessons]
    if len(slugs) != len(set(slugs)):
        raise ValueError('Duplicate lesson slug')
    for lesson in lessons:
        assert lesson['number'].isdigit() and lesson['title'] and lesson['objective']
        assert 2 <= len(lesson['panels']) <= 3
        assert set(lesson['depths']) == {'curious', 'college', 'mechanism'}
        assert lesson['sources']
        for panel in lesson['panels']:
            if not (SITE / 'assets' / panel['image']).is_file():
                raise ValueError(f"Missing image: {panel['image']}")
        for source in lesson['sources']:
            if not source['url'].startswith('https://'):
                raise ValueError('Source URL must be HTTPS')
    return lessons

HAS_GAMES = False  # set by main(): the nav shows "Games" only once a game is public, so pages stay byte-stable until then

def shell(title, root, body):
    games_link = f'<a href="{root}games/index.html">Games</a>' if HAS_GAMES else ''
    review_link = f'<a href="{root}games/review.html">Daily Review</a>' if HAS_GAMES else ''
    obs_link = f'<a href="{root}observatory/index.html">Observatory</a>'
    nav = f'<a href="{root}index.html#course">Course</a>{games_link}{review_link}{obs_link}<a href="{root}index.html#approach">Approach</a><a href="{root}index.html#safety">Safety</a>'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Peppy the Peptide: sourced, comic-first science lessons from amino-acid sequence to molecular signaling."><title>{E(title)} · Peppy the Peptide</title><link rel="stylesheet" href="{root}styles.css"></head><body><a class="skip-link" href="#main">Skip to content</a><header class="site-header"><div class="wrap nav"><a class="brand" href="{root}index.html">PEPPY <span>the peptide</span></a><nav aria-label="Main navigation">{nav}</nav></div></header><main id="main">{body}</main><footer class="site-footer">Peppy the Peptide · Not medical advice. · Original mascot supplied by Ian Lintner · <a href="{root}rights.html">Art rights and disclosure</a></footer></body></html>'''

def render_index(lessons):
    rows=''.join(f'''<li data-course-lesson="{E(l['slug'])}"><span class="number">{E(l['number'])}</span><div><h3>{E(l['title'])}</h3><p>{E(l['subtitle'])}</p><p class="course-game-progress" data-game-progress="{E(l['slug'])}" aria-live="polite"></p></div><a href="lessons/{E(l['slug'])}.html">Read lesson →</a></li>''' for l in lessons)
    body=f'''<section class="wrap hero"><div><div class="eyebrow">A comic-first molecular biology classroom</div><h1>Small chain.<br><em>Big character.</em></h1><p class="lede">Follow Peppy from amino-acid chains through hormone signaling and GLP-1. The joke opens the door; sourced explanations carry the lesson.</p><div class="catchphrase">“My personality is sequence-dependent!”</div><div class="actions"><a class="button" href="lessons/{E(lessons[0]['slug'])}.html">Start at lesson 01 ↓</a><a class="button light" href="#course">View course map</a><a class="button light" href="observatory/index.html">Explore molecules in 3D</a></div></div><div class="cover"><img src="assets/peppy-original.jpg" alt="Peppy, a smiling blue-headed seven-sphere chain in a white lab coat and red sneakers" width="1254" height="1254"></div></section><div class="stripe" aria-hidden="true">SEQUENCE ✦ SHAPE ✦ SIGNAL ✦ EVIDENCE ✦ LIMITS</div><section class="wrap section" id="course"><div class="section-title"><div class="eyebrow">The course</div><h2>One question at a time</h2><p>Each lesson pairs original comic panels with three depths of explanation, a misconception check, and primary sources.</p></div><ol class="course-list">{rows}</ol></section><section class="learning" id="approach"><div class="wrap learning-grid"><div><div class="eyebrow">How to read Peppy</div><h2>Laugh first.<br>Look closer.</h2></div><div><p>At <strong>Curious</strong> depth, learn the central idea. At <strong>College</strong> depth, name the components. At <strong>Mechanism</strong> depth, test where the analogy stops and what evidence a professional would need.</p><p>The images are AI-generated with a consistent Peppy reference. Dialogue, citations, labels and corrections are editable text outside the art. The comic panels and game art are analogies. See how the beads compare with <a href="observatory/index.html">three real structures of GLP-1</a> in the Observatory. Colors are symbolic.</p></div></div></section><section class="science" id="safety"><div class="wrap learning-grid"><div><div class="eyebrow" style="color:var(--gold)">A boundary worth keeping</div><h2>Peppy is not your prescriber.</h2></div><div><p>Not medical advice. Endogenous hormones and manufactured medicines are different subjects. Specific clinical decisions belong with qualified professionals and official drug labeling.</p><p>Detailed treatment comparisons, dosing and claims of efficacy are deliberately out of scope for this MVP. <a href="rights.html">About the art and its rights →</a></p></div></div></section>'''
    (SITE/'index.html').write_text(shell('Course', '', body).replace('</body>', '<script type="module" src="games/hub.js"></script></body>'),encoding='utf-8')

def render_games_section(lesson, games, root='../'):
    """Mount points for the public games of one lesson, plus their module scripts.

    Returns ('', '') when the lesson has no public game so existing pages stay byte-stable.
    """
    mine = [g for g in games if g['lesson'] == lesson['slug']]
    if not mine:
        return '', ''
    nojs = ('<noscript><p>This practice game needs JavaScript. Without it, reread the lesson and use the '
            'self-check above; nothing here is required to finish the lesson.</p></noscript>')
    mounts = ''.join(
        f'<div class="game-mount" id="game-{E(g["game"])}" data-game="{E(g["game"])}" data-lesson="{E(lesson["slug"])}" '
        f'data-items="{root}games/data/{E(g["game"])}.json"><h3>{E(g["title"])}</h3><p>{E(g["summary"])}</p>{nojs}</div>'
        for g in mine)
    section = (f'<section class="wrap section games" id="games" aria-labelledby="games-title"><div class="eyebrow">Practice</div>'
               f'<h2 id="games-title">Try it yourself</h2>{mounts}</section>')
    scripts = ''.join(f'<script type="module" src="{root}games/{E(g["game"])}/main.js"></script>' for g in mine)
    return section, scripts

def render_games_hub(lessons, games):
    by_slug = {l['slug']: l for l in lessons}
    if games:
        rows = ''.join(
            f'<li><span class="number">{E(by_slug[g["lesson"]]["number"])}</span><div><h3>{E(g["title"])}</h3><p>{E(g["summary"])}</p>'
            f'<p class="game-mastery" data-mastery="{E(g["game"])}"></p></div>'
            f'<a href="../lessons/{E(g["lesson"])}.html#game-{E(g["game"])}">Play in lesson →</a></li>' for g in games)
        listing = f'<ol class="course-list">{rows}</ol>'
    else:
        listing = '<p>Practice games are on the way. Each one will sit inside the lesson it practices, and every question will carry sources and a named misconception.</p>'
    body = (f'<section class="wrap section" id="games-hub"><div class="eyebrow">Practice</div><h1>Peppy games</h1>'
            f'<p class="lede">Short, source-linked practice for the misconceptions each lesson names. Nothing is timed or locked, and your progress stays in this browser.</p>'
            f'<p><a class="button" href="review.html">Start Daily Review →</a></p>'
            f'{listing}<p class="small">Not medical advice. <a href="../index.html#course">Back to the course map</a></p></section>'
            f'<div id="hub-status" role="status" aria-live="polite" class="sr-only"></div>')
    (SITE/'games').mkdir(exist_ok=True)
    (SITE/'games'/'index.html').write_text(
        shell('Games', '../', body).replace('</body>', '<script type="module" src="hub.js"></script></body>'), encoding='utf-8')
    render_review_page(lessons, games)
    write_manifest(lessons, games)


def render_review_page(lessons, games):
    """Static shell for Daily Review. Queue and progress are hydrated from localStorage in review.js."""
    body = (f'<section class="wrap section" id="review"><div class="eyebrow">Spaced retrieval</div><h1>Daily Review</h1>'
            f'<p class="lede">A few questions drawn from the games you have played and each lesson’s own check. Mixed across lessons, never timed. '
            f'Answer, say how sure you are, and the next review date follows how well you did.</p>'
            f'<div id="review-mount" aria-live="polite"><p>Loading your review queue…</p></div>'
            f'<div id="review-status" role="status" aria-live="polite" class="sr-only"></div>'
            f'<section class="review-tools" aria-label="Progress controls"><h2>Your progress</h2>'
            f'<p class="small">Everything stays in this browser. No account, no network, no analytics.</p>'
            f'<div class="review-buttons">'
            f'<button type="button" id="review-export">Export progress (JSON)</button>'
            f'<label class="button light" for="review-import">Import progress (JSON)'
            f'<input type="file" id="review-import" accept="application/json,.json" hidden></label>'
            f'<button type="button" id="review-reset">Reset progress</button>'
            f'</div><p id="review-tools-status" role="status" aria-live="polite"></p></section>'
            f'<p class="small"><a href="index.html">← Back to games</a></p></section>')
    (SITE/'games'/'review.html').write_text(
        shell('Daily Review', '../', body)
        .replace('</head>', '<link rel="stylesheet" href="../review.css"></head>')
        .replace('</body>', '<script type="module" src="review.js"></script></body>'), encoding='utf-8')


def write_manifest(lessons, games):
    """Offline manifest so hub/review/course map can compute mastery without extra network calls."""
    manifest = {
        'lessons': [{'slug': l['slug'], 'number': l['number'], 'title': l['title'],
                     'check_question': l.get('check_question', ''), 'check_answer': l.get('check_answer', ''),
                     'sources': l.get('sources', [])} for l in lessons],
        'games': [{'game': g['game'], 'lesson': g['lesson'], 'title': g['title'], 'summary': g['summary'],
                   'concepts': sorted({i['concept'] for i in g['items']})} for g in games],
    }
    out = SITE/'games'/'data'/'manifest.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')

def write_game_data(games):
    """Publish only reviewed items as JSON for the game modules; clears stale copies."""
    out = SITE/'games'/'data'
    if out.is_dir():
        for stale in out.glob('*.json'):
            if stale.name == 'manifest.json':
                continue
            stale.unlink()
    for g in games:
        out.mkdir(parents=True, exist_ok=True)
        public = dict(g, items=games_data.publishable_items(g))
        (out/f'{g["game"]}.json').write_text(json.dumps(public, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')

def lesson_video(lesson):
    if 'video' not in lesson:
        return ''
    v = lesson['video']
    paragraphs = ''.join(f'<p>{E(line)}</p>' for line in v['transcript'])
    return (
        '<section class="wrap lesson-video" aria-labelledby="lesson-video-title">'
        f'<h2 id="lesson-video-title">Watch: {E(v["title"])}</h2>'
        '<video controls playsinline preload="none" width="1280" height="720" '
        f'poster="../assets/{E(v["poster"])}" aria-label="{E(v["poster_alt"])}" aria-details="episode-transcript">'
        f'<source src="../assets/{E(v["src"])}" type="video/mp4">'
        f'<track kind="captions" srclang="en" label="English" src="../assets/{E(v["captions"])}" default>'
        f'<a href="../assets/{E(v["src"])}">Download the episode (MP4)</a></video>'
        f'<p class="small lesson-video-credits">{E(v["credits"])}</p>'
        '<details id="episode-transcript" class="lesson-video-transcript">'
        f'<summary>Read the transcript</summary>{paragraphs}</details></section>'
    )


def render_lesson(l, previous, following, games=()):
    games_html, games_scripts = render_games_section(l, games)
    panels=''.join(f'''<figure class="panel"><img src="../assets/{E(p['image'])}" alt="{E(p['alt'])}" loading="lazy"><figcaption><span class="panel-num">{E(l['number'])} / {E(p['label'])}</span><strong>“{E(p['dialogue'].strip('“”'))}”</strong><small>{E(p['note'])}</small></figcaption></figure>''' for p in l['panels'])
    depth_sections=''.join(f'<div class="depth-pane" id="{key}" data-depth="{key}" {"hidden" if key!="curious" else ""}><h3>{label}</h3>{l["depths"][key]}</div>' for key,label in [('curious','The clean version'),('college','One level deeper'),('mechanism','Mechanism lens')])
    sources=''.join(f'<li><a href="{E(s["url"])}" target="_blank" rel="noopener">{E(s["title"])}</a> — {E(s["note"])}</li>' for s in l['sources'])
    prior=f'<a href="{E(previous["slug"])}.html">← {E(previous["title"])}</a>' if previous else '<a href="../index.html">← Course map</a>'
    nxt=f'<a href="{E(following["slug"])}.html">{E(following["title"])} →</a>' if following else '<a href="../index.html">Back to course map →</a>'
    body=f'''<article><div class="wrap lesson-head"><div class="breadcrumbs"><a href="../index.html">Course</a> / {E(l['number'])}</div><div class="eyebrow">Lesson {E(l['number'])}</div><h1>{E(l['title'])}</h1><p class="lede">{E(l['objective'])}</p></div>{lesson_video(l)}<div class="wrap"><div class="panel-strip" aria-label="Comic panels in reading order">{panels}</div><section class="depth" aria-label="Explanation depth"><div class="eyebrow">Turn the page deeper</div><h2>What the comic means</h2><div class="depth-controls" role="group" aria-label="Select explanation depth"><button type="button" data-select="curious" aria-pressed="true">Curious</button><button type="button" data-select="college" aria-pressed="false">College</button><button type="button" data-select="mechanism" aria-pressed="false">Mechanism</button></div><div class="depth-copy" aria-live="polite">{depth_sections}</div></section></div><section class="learning"><div class="wrap learning-grid"><div><div class="eyebrow">Where the metaphor stops</div><h2>Beads aren't biology.</h2><p>{E(l['metaphor'])}</p></div><div class="check"><h3>Check your understanding</h3><p>{E(l['check_question'])}</p><details><summary>Reveal answer</summary><p>{E(l['check_answer'])}</p></details></div></div></section>{games_html}<section class="wrap section sources" id="sources"><div class="eyebrow">Source shelf</div><h2>Check the science</h2><ol>{sources}</ol><p class="small">Sources support the biology; comic poses and colored beads are illustrative. Not medical advice.</p></section><div class="wrap next">{prior}{nxt}</div></article><script src="../lesson.js" defer></script>{games_scripts}'''
    (SITE/'lessons'/f"{l['slug']}.html").write_text(shell(l['title'],'../',body),encoding='utf-8')

def _num(v):
    return f'{v:g}'

def render_observatory(lessons):
    """Plain-HTML Observatory: every stop is readable without JavaScript; main.js adds the 3D view on demand."""
    stops = json.loads((CONTENT/'observatory'/'stops.json').read_text(encoding='utf-8'))['stops']
    titles = {l['slug']: l['title'] for l in lessons}
    items = ''
    for s in stops:
        c = s['camera']
        cam = ','.join(_num(x) for x in c['position']) + ';' + ','.join(_num(x) for x in c['target'])
        items += (f'<li id="stop-{E(s["slug"])}" data-model="{E(s["model"])}" data-camera="{cam}" data-fov="{_num(c["fov_deg"])}" '
                  f'data-near="{_num(c["near"])}" data-far="{_num(c["far"])}"><h2>{E(s["title"])}</h2>'
                  f'<img src="{E(s["poster"])}" alt="{E(s["poster_alt"])}" width="960" height="540" loading="lazy"><p>{E(s["text"])}</p>'
                  f'<p class="small obs-credit">Shown: {E(s["shown"])}. Method: {E(s["method"])}. {E(s["caveat"])} Credit: {E(s["credit"])}. '
                  f'<a href="{E(s["source"]["url"])}" target="_blank" rel="noopener">{E(s["source"]["title"])}</a></p>'
                  f'<p class="small"><a href="../lessons/{E(s["lesson"])}.html">Lesson: {E(titles[s["lesson"]])}</a></p></li>')
    buttons = ''.join(f'<button type="button" id="obs-{i}">{label}</button>' for i, label in (
        ('prev', 'Previous stop'), ('next', 'Next stop'), ('left', 'Rotate left'), ('right', 'Rotate right'),
        ('in', 'Zoom in'), ('out', 'Zoom out'), ('reset', 'Reset view'), ('close', 'Close 3D view')))
    body = (f'<section class="wrap observatory" id="observatory"><div class="eyebrow">Real structures, symbolic colors</div><h1>The Observatory</h1>'
            f'<p class="lede">Three published structures of GLP-1, from the lone peptide to the full receptor. Read the stops below, or open the 3D view and turn each one yourself. Not medical advice.</p>'
            f'<ol id="obs-stops">{items}</ol>'
            f'<button type="button" class="button" id="obs-explore">Explore in 3D</button>'
            f'<p id="obs-status" role="status" aria-live="polite"></p>'
            f'<div id="obs-stage" hidden><canvas id="obs-canvas" aria-hidden="true"></canvas>'
            f'<div role="group" aria-label="3D view controls">{buttons}</div></div></section>'
            f'<script type="module" src="main.js"></script>')
    (SITE/'observatory').mkdir(exist_ok=True)
    (SITE/'observatory'/'index.html').write_text(
        shell('Observatory', '../', body).replace('</head>', '<link rel="stylesheet" href="observatory.css"></head>'), encoding='utf-8')

def main():
    global HAS_GAMES
    lessons=load_lessons()
    import media_check
    problems = media_check.check(SITE, CONTENT)
    if problems:
        raise SystemExit('\n'.join(problems))
    games=games_data.public_games(GAMES, lessons)
    HAS_GAMES=bool(games)
    render_index(lessons)
    for i,lesson in enumerate(lessons): render_lesson(lesson,lessons[i-1] if i else None,lessons[i+1] if i+1<len(lessons) else None,games)
    render_games_hub(lessons, games)
    render_observatory(lessons)
    write_game_data(games)
    print(f'Built {len(lessons)} lesson(s) and {len(games)} public game(s) in {SITE}')
if __name__=='__main__': main()
