// Observatory entry: loads nothing heavy until "Explore in 3D" is pressed.
// Imports no three.js; tour.js (and the vendored files it pulls in) is fetched on demand.
const $ = (id) => document.getElementById(id);
const explore = $('obs-explore');
const stage = $('obs-stage');
const status = $('obs-status');
const NO_WEBGL = '3D view is not available in this browser. The pictures and text above cover the same stops.';
const NO_VIEWER = 'The 3D viewer could not be loaded. The pictures and text above cover the same stops.';

let webgl = null; // cached probe result, so repeated opens do not allocate contexts
let tour = null;
let pending = null;
let openToken = 0;

/** Ask a canvas that is never attached for webgl2, so the probe cannot lock the real canvas. */
function probeWebGL2() {
  if (webgl !== null) return webgl;
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    webgl = !!gl;
    if (gl) {
      const lose = gl.getExtension('WEBGL_lose_context');
      if (lose) lose.loseContext();
    }
  } catch (err) {
    webgl = false;
  }
  return webgl;
}

function hideStage(message) {
  stage.hidden = true;
  delete stage.dataset.state;
  explore.setAttribute('aria-expanded', 'false');
  if (message) status.textContent = message;
}

function setLoadingControls() {
  for (const b of stage.querySelectorAll('button')) b.disabled = b.id !== 'obs-close';
}

async function loadTour() {
  if (tour) return tour;
  pending = pending || import('./tour.js');
  try {
    tour = await pending;
  } catch (err) {
    pending = null;
    throw err;
  }
  return tour;
}

async function onExplore() {
  if (explore.getAttribute('aria-expanded') === 'true') {
    const first = stage.querySelector('button:not(:disabled)');
    if (first) first.focus();
    return;
  }
  if (!probeWebGL2()) {
    status.textContent = NO_WEBGL;
    return;
  }
  const token = ++openToken;
  explore.setAttribute('aria-expanded', 'true');
  stage.hidden = false;
  stage.dataset.state = 'loading';
  setLoadingControls();
  status.textContent = 'Loading the 3D view…';
  let mod;
  try {
    mod = await loadTour();
  } catch (err) {
    if (token === openToken) {
      hideStage(NO_VIEWER);
      explore.focus();
    }
    return;
  }
  if (token !== openToken) return; // closed while the viewer was loading
  mod.open(0);
}

function onClose() {
  openToken += 1; // any viewer import still in flight is now stale
  if (tour) {
    tour.close();
    return;
  }
  // Closed before the viewer finished loading: nothing to dispose yet.
  hideStage('3D view closed.');
  explore.focus();
}

explore.setAttribute('aria-expanded', 'false');
explore.addEventListener('click', onExplore);
$('obs-close').addEventListener('click', onClose);
