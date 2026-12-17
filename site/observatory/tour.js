// Observatory 3D tour. Loaded only after "Explore in 3D" is pressed (see main.js).
// Draws a frame only when something changed; nothing rotates on its own.
import * as THREE from '../vendor/three/build/three.module.js';
import { GLTFLoader } from '../vendor/three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from '../vendor/three/examples/jsm/controls/OrbitControls.js';

const $ = (id) => document.getElementById(id);
const STEP = Math.PI / 12; // 15 degrees
const ZOOM = 1.2;
const MIN_FACTOR = 0.5;
const MAX_FACTOR = 3;
const MOVE_SECONDS = 0.6;
const MAX_PIXEL_RATIO = 2;
const FALLBACK = 'The pictures and text above cover the same stops.';
const UP = new THREE.Vector3(0, 1, 0);
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

let S = null; // the one open view, or null when closed
let bound = false;

function readStops() {
  const rows = Array.from(document.querySelectorAll('#obs-stops > li'));
  const stops = rows.map((li) => {
    const [pos, target] = li.dataset.camera.split(';').map((part) => part.split(',').map(Number));
    return {
      title: li.querySelector('h2').textContent.trim(),
      model: new URL(li.dataset.model, document.baseURI).href,
      pos: new THREE.Vector3(...pos),
      target: new THREE.Vector3(...target),
      fov: Number(li.dataset.fov),
      near: Number(li.dataset.near),
      far: Number(li.dataset.far),
    };
  });
  const finite = (v) => [v.x, v.y, v.z].every(Number.isFinite);
  if (!stops.length || !stops.every((s) => finite(s.pos) && finite(s.target) && s.fov > 0 && s.near > 0 && s.far > s.near)) {
    throw new Error('stop data is not valid');
  }
  return stops;
}

function say(text) {
  $('obs-status').textContent = text;
}

function disposeObject(root) {
  root.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
    for (const m of mats) m.dispose();
  });
}

/** Neutral shaded look: swap the glTF materials for plain Lambert ones with the same base color. */
function flatten(root) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    if (!o.geometry.attributes.normal) o.geometry.computeVertexNormals();
    const swap = (m) => {
      const flat = new THREE.MeshLambertMaterial({ color: m.color, side: m.side });
      m.dispose();
      return flat;
    };
    o.material = Array.isArray(o.material) ? o.material.map(swap) : swap(o.material);
  });
}

function create(stops) {
  const canvas = $('obs-canvas');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(stops[0].fov, 16 / 9, stops[0].near, stops[0].far);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x7f8fa5, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  scene.add(sun, sun.target);
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false;
  controls.enableDamping = false;
  const s = {
    renderer, scene, camera, controls, sun, canvas, stops,
    loader: new GLTFLoader(), index: 0, gen: 0, model: null, raf: 0, dirty: false,
    tween: null, disposed: false, ro: null, baseDistance: 1,
  };
  controls.addEventListener('change', () => request(s));
  s.onLost = (event) => {
    event.preventDefault();
    fail(`The 3D view stopped because the browser reset the graphics hardware. ${FALLBACK}`);
  };
  canvas.addEventListener('webglcontextlost', s.onLost);
  s.ro = new ResizeObserver(() => resize(s));
  s.ro.observe(canvas);
  return s;
}

function resize(s) {
  if (S !== s || s.disposed) return;
  const w = Math.max(1, Math.round(s.canvas.clientWidth));
  const h = Math.max(1, Math.round(s.canvas.clientHeight));
  s.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO));
  s.renderer.setSize(w, h, false);
  s.camera.aspect = w / h;
  s.camera.updateProjectionMatrix();
  request(s);
}

function request(s) {
  if (S !== s || s.disposed) return;
  s.dirty = true;
  if (!s.raf) s.raf = requestAnimationFrame(() => frame(s));
}

function draw(s) {
  const { camera, controls, sun } = s;
  sun.position.copy(camera.position);
  sun.position.y += camera.position.distanceTo(controls.target) * 0.4;
  sun.target.position.copy(controls.target);
  s.renderer.render(s.scene, camera);
  window.__obsCamera = [camera.position.x, camera.position.y, camera.position.z]; // the one test hook
}

function frame(s) {
  s.raf = 0;
  if (S !== s || s.disposed) return;
  if (s.tween) stepTween(s);
  if (s.dirty) {
    s.dirty = false;
    draw(s);
  }
  if (s.tween) request(s);
}

function stepTween(s) {
  const t = Math.min(1, (performance.now() - s.tween.start) / (MOVE_SECONDS * 1000));
  const e = t * t * (3 - 2 * t);
  s.camera.position.lerpVectors(s.tween.fromPos, s.tween.toPos, e);
  s.controls.target.lerpVectors(s.tween.fromTarget, s.tween.toTarget, e);
  s.camera.lookAt(s.controls.target);
  s.dirty = true;
  if (t >= 1) {
    s.tween = null;
    s.controls.enabled = true;
    setPose(s, s.stops[s.index]);
  }
}

/** Put the camera exactly on a stop's pose. */
function setPose(s, stop) {
  const { camera, controls } = s;
  camera.fov = stop.fov;
  camera.near = stop.near;
  camera.far = stop.far;
  camera.updateProjectionMatrix();
  camera.position.copy(stop.pos);
  controls.target.copy(stop.target);
  s.baseDistance = stop.pos.distanceTo(stop.target);
  controls.minDistance = s.baseDistance * MIN_FACTOR;
  controls.maxDistance = s.baseDistance * MAX_FACTOR;
  camera.lookAt(controls.target);
  controls.update();
  request(s);
}

function moveTo(s, stop, animate) {
  s.tween = null;
  s.controls.enabled = true;
  if (!animate || reducedMotion()) {
    setPose(s, stop);
    if (reducedMotion()) draw(s); // a cut: the new camera is observable at once
    return;
  }
  s.camera.fov = stop.fov;
  s.camera.near = stop.near;
  s.camera.far = stop.far;
  s.camera.updateProjectionMatrix();
  s.baseDistance = stop.pos.distanceTo(stop.target);
  s.controls.minDistance = s.baseDistance * MIN_FACTOR;
  s.controls.maxDistance = s.baseDistance * MAX_FACTOR;
  s.controls.enabled = false;
  s.tween = {
    start: performance.now(),
    fromPos: s.camera.position.clone(), toPos: stop.pos.clone(),
    fromTarget: s.controls.target.clone(), toTarget: stop.target.clone(),
  };
  request(s);
}

function clearModel(s) {
  if (!s.model) return;
  s.scene.remove(s.model);
  disposeObject(s.model);
  s.model = null;
}

function refreshButtons(s) {
  const prev = $('obs-prev');
  const next = $('obs-next');
  prev.disabled = s.index <= 0;
  next.disabled = s.index >= s.stops.length - 1;
  for (const id of ['obs-left', 'obs-right', 'obs-in', 'obs-out', 'obs-reset', 'obs-close']) $(id).disabled = false;
  // A button that just disabled itself must not strand keyboard focus on <body>.
  const active = document.activeElement;
  if (active === prev || active === next) {
    if (active.disabled) (active === prev ? next : prev).focus();
  }
}

function goTo(s, index, animate) {
  s.index = Math.max(0, Math.min(s.stops.length - 1, index));
  const gen = ++s.gen; // monotonic token: older loads see a different value and discard themselves
  const stop = s.stops[s.index];
  say(`Stop ${s.index + 1} of ${s.stops.length}: ${stop.title}`);
  $('obs-stage').dataset.state = 'loading';
  clearModel(s);
  moveTo(s, stop, animate);
  refreshButtons(s);
  s.loader.loadAsync(stop.model).then((gltf) => {
    if (S !== s || s.disposed || s.gen !== gen) {
      disposeObject(gltf.scene); // stale: a newer stop was chosen or the view closed
      return;
    }
    flatten(gltf.scene);
    s.model = gltf.scene;
    s.scene.add(s.model);
    $('obs-stage').dataset.state = 'ready';
    request(s);
  }).catch((err) => {
    if (S !== s || s.disposed || s.gen !== gen) return;
    fail(`The 3D model for this stop could not be loaded. ${FALLBACK}`);
  });
}

function teardown() {
  const s = S;
  S = null;
  if (!s) return;
  s.disposed = true;
  s.gen += 1;
  if (s.raf) cancelAnimationFrame(s.raf);
  s.raf = 0;
  s.ro.disconnect();
  s.canvas.removeEventListener('webglcontextlost', s.onLost);
  s.controls.dispose();
  clearModel(s);
  s.scene.clear();
  s.renderer.dispose();
  delete window.__obsCamera;
}

function hide(message) {
  const stage = $('obs-stage');
  stage.hidden = true;
  delete stage.dataset.state;
  $('obs-explore').setAttribute('aria-expanded', 'false');
  if (message) say(message);
  $('obs-explore').focus();
}

/** Any failure: drop the 3D view, keep the posters and text, say why, put focus somewhere safe. */
function fail(message) {
  teardown();
  hide(message);
}

function onClick(id, fn) {
  $(id).addEventListener('click', () => {
    if (S && !S.disposed) fn(S);
  });
}

function bind() {
  if (bound) return;
  bound = true;
  onClick('obs-prev', (s) => goTo(s, s.index - 1, true));
  onClick('obs-next', (s) => goTo(s, s.index + 1, true));
  onClick('obs-left', (s) => orbit(s, -STEP));
  onClick('obs-right', (s) => orbit(s, STEP));
  onClick('obs-in', (s) => dolly(s, 1 / ZOOM));
  onClick('obs-out', (s) => dolly(s, ZOOM));
  onClick('obs-reset', (s) => {
    moveTo(s, s.stops[s.index], true);
    say(`Stop ${s.index + 1} of ${s.stops.length}: ${s.stops[s.index].title}. View reset.`);
  });
}

function orbit(s, angle) {
  s.tween = null;
  s.controls.enabled = true;
  const offset = s.camera.position.clone().sub(s.controls.target).applyAxisAngle(UP, angle);
  s.camera.position.copy(s.controls.target).add(offset);
  s.camera.lookAt(s.controls.target);
  s.controls.update();
  request(s);
}

function dolly(s, factor) {
  s.tween = null;
  s.controls.enabled = true;
  const offset = s.camera.position.clone().sub(s.controls.target);
  const length = Math.min(s.baseDistance * MAX_FACTOR, Math.max(s.baseDistance * MIN_FACTOR, offset.length() * factor));
  s.camera.position.copy(s.controls.target).add(offset.setLength(length));
  s.controls.update();
  request(s);
}

export function open(index = 0) {
  teardown();
  let stops;
  try {
    stops = readStops();
    S = create(stops);
  } catch (err) {
    S = null;
    hide(`3D view is not available in this browser. ${FALLBACK}`);
    return;
  }
  bind();
  resize(S);
  goTo(S, index, false);
}

export function close() {
  teardown();
  hide('3D view closed.');
}
