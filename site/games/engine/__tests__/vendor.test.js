// Proves the vendored Preact + hooks + htm resolve and run under plain node (no bundler, no npm).
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { h, options } from '../../../vendor/preact/preact.mjs';
import { useState } from '../../../vendor/preact/hooks.mjs';
import htm from '../../../vendor/htm/htm.mjs';

const vendor = (p) => new URL(`../../../vendor/${p}`, import.meta.url);

test('htm builds Preact vnodes', () => {
  const html = htm.bind(h);
  const vnode = html`<button class="x" aria-pressed="false">Go</button>`;
  assert.equal(vnode.type, 'button');
  assert.equal(vnode.props.class, 'x');
  assert.equal(typeof useState, 'function');
  assert.ok(options);
});

const PATHS = [
  'preact/preact.mjs', 'preact/hooks.mjs', 'htm/htm.mjs',
  'three/build/three.core.js', 'three/build/three.module.js',
  'three/examples/jsm/loaders/GLTFLoader.js', 'three/examples/jsm/utils/BufferGeometryUtils.js',
  'three/examples/jsm/utils/SkeletonUtils.js', 'three/examples/jsm/controls/OrbitControls.js',
];
const sha = (bytes) => createHash('sha256').update(bytes).digest('hex');

// Map `site/vendor/...` path -> SHA-256 from the "SHA-256 (as committed)" column of its own table row.
// Digests elsewhere in the document (upstream column, other rows, prose) are never consulted.
function parsePins(arch) {
  const pins = new Map();
  let col = -1;
  for (const line of arch.split('\n')) {
    if (!line.startsWith('|')) { col = -1; continue; }
    const cells = line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    if (cells[0] === 'File' && cells.some((c) => c.startsWith('SHA-256 (as committed)'))) {
      col = cells.findIndex((c) => c.startsWith('SHA-256 (as committed)'));
      continue;
    }
    const file = /^`(site\/vendor\/[^`]+)`$/.exec(cells[0] || '');
    const digest = col >= 0 ? /^`([0-9a-f]{64})`$/.exec(cells[col] || '') : null;
    if (file && digest) pins.set(file[1], digest[1]);
  }
  return pins;
}

function verify(arch, read) {
  const pins = parsePins(arch);
  const problems = [];
  for (const rel of PATHS) {
    const key = `site/vendor/${rel}`;
    if (!pins.has(key)) problems.push(`${key}: no committed pin`);
    else if (sha(read(rel)) !== pins.get(key)) problems.push(`${key}: hash differs from its own row`);
  }
  return problems;
}

const arch = () => readFileSync(new URL('../../../../ARCHITECTURE.md', import.meta.url), 'utf8');

test('each vendored path matches the SHA-256 committed in its own ARCHITECTURE.md row', () => {
  assert.deepEqual(verify(arch(), (rel) => readFileSync(vendor(rel))), []);
});

test('the upstream (unpatched) file is rejected even though its digest is printed in ARCHITECTURE.md', () => {
  const text = arch();
  const rel = 'three/examples/jsm/loaders/GLTFLoader.js';
  const upstream = text.match(/`site\/vendor\/three\/examples\/jsm\/loaders\/GLTFLoader\.js`.*\|\s*`([0-9a-f]{64})`\s*\|\s*$/m)[1];
  const patched = readFileSync(vendor(rel), 'utf8');
  const unpatched = patched.replace("} from '../../../build/three.module.js';", "} from 'three';");
  assert.notEqual(unpatched, patched, 'fixture must actually reintroduce the bare import');
  assert.ok(text.includes('`' + upstream + '`'), 'upstream digest is documented');
  const problems = verify(text, (r) => (r === rel ? Buffer.from(unpatched) : readFileSync(vendor(r))));
  assert.deepEqual(problems, [`site/vendor/${rel}: hash differs from its own row`]);
});

test('a digest from a different row does not satisfy a path', () => {
  const swapped = arch().replace(/(`site\/vendor\/htm\/htm\.mjs`.*?\| )`[0-9a-f]{64}`/, '$1`4902aa69508f92cf9c2a9b7a03a34ca871e335266c318bd2d3bd950519fe67d8`');
  const problems = verify(swapped, (rel) => readFileSync(vendor(rel)));
  assert.deepEqual(problems, ['site/vendor/htm/htm.mjs: hash differs from its own row']);
});
