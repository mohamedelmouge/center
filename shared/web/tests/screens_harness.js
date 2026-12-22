/* The screen-split check both phone apps run, in one place.
 *
 *   require('../../shared/web/tests/screens_harness').run({
 *     appDir: __dirname,                 // the folder holding this test
 *     assets: 'app/src/main/assets',     // where index.html lives, relative to appDir/..
 *     screens: ['start', 'showLogin'],   // functions that must exist on the app object
 *     globals: ['Offline', 'Notices']    // other files that must have loaded
 *   });
 *
 * It reads index.html, loads every script it names in order against a small
 * fake page, and fails when a file is missing from the page, when a script
 * throws on load, or when a screen function was never exported.
 */
'use strict';
const fs = require('fs');
const path = require('path');

function element() {
  return {
    style: {}, dataset: {}, classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    setAttribute() {}, removeAttribute() {}, getAttribute() { return null; },
    appendChild() {}, removeChild() {}, insertBefore() {}, addEventListener() {},
    querySelector() { return null; }, querySelectorAll() { return []; },
    innerHTML: '', textContent: '', value: '', hidden: false, focus() {}, click() {}, reset() {}, submit() {}
  };
}

function run(options) {
  const appRoot = path.join(options.appDir, '..');
  const root = path.join(appRoot, options.assets);
  const repo = path.join(appRoot, '..');
  const where = file => file.startsWith('shared/')
    ? path.join(repo, 'shared', 'web', file.slice('shared/'.length))
    : path.join(root, file);
  let passed = 0;
  const failures = [];
  const check = (name, ok, extra) => { if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); } };

  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  const scripts = [...html.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => m[1]);
  check('index.html loads the app identity', scripts.includes('app.js'));
  check('index.html loads the shared state first among the screens',
    scripts.indexOf('js/core.js') > -1 && scripts.indexOf('js/core.js') < scripts.indexOf('js/util.js'));
  check('the start-up file loads last', scripts[scripts.length - 1] === 'js/boot.js', scripts[scripts.length - 1]);
  check('index.html loads more than one screen file', scripts.length > 5, String(scripts.length));
  for (const file of scripts) { check('script exists: ' + file, fs.existsSync(where(file))); }
  check('every js/ file on disk is loaded',
    fs.readdirSync(path.join(root, 'js')).filter(f => f.endsWith('.js')).every(f => scripts.includes('js/' + f)));

  const doc = {
    readyState: 'complete', documentElement: element(), body: element(), head: element(),
    getElementById() { return element(); }, querySelector() { return null; }, querySelectorAll() { return []; },
    createElement() { return element(); }, addEventListener() {}, createTextNode() { return element(); }
  };
  const store = { _m: {}, getItem(k) { return k in this._m ? this._m[k] : null; }, setItem(k, v) { this._m[k] = String(v); }, removeItem(k) { delete this._m[k]; } };
  const sandbox = global;
  Object.assign(sandbox, {
    window: null, document: doc, localStorage: store, sessionStorage: store,
    setTimeout() { return 0; }, clearTimeout() {}, setInterval() { return 0; }, clearInterval() {},
    fetch() { return new Promise(() => {}); }, addEventListener() {}
  });
  sandbox.window = sandbox;
  sandbox.XMLHttpRequest = function () { this.open = () => {}; this.send = () => {}; this.setRequestHeader = () => {}; this.addEventListener = () => {}; };
  sandbox.AndroidApp = undefined;

  let loadError = null;
  for (const file of scripts) {
    const src = fs.readFileSync(where(file), 'utf8');
    try {
      new Function('window', 'document', 'navigator', 'location', 'localStorage', 'sessionStorage',
        'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'fetch', 'XMLHttpRequest',
        'addEventListener', 'console', src).call(sandbox,
        sandbox, doc, { userAgent: 'node' }, { href: 'http://127.0.0.1:8000/', reload() {}, replace() {} }, store, store,
        sandbox.setTimeout, sandbox.clearTimeout, sandbox.setInterval, sandbox.clearInterval,
        sandbox.fetch, sandbox.XMLHttpRequest, sandbox.addEventListener, console);
    } catch (e) {
      loadError = file + ': ' + e.message;
      break;
    }
  }
  check('the app loads without throwing', loadError === null, loadError);

  const SM = sandbox.SM;
  check('the app object exists', !!SM);
  const missing = (options.screens || []).filter(name => typeof SM[name] !== 'function');
  check('every screen function is exported', missing.length === 0, missing.join(','));
  check('escaping still works', SM && SM.esc('<a&b>') === '&lt;a&amp;b&gt;', SM && SM.esc('<a&b>'));
  check('state is shared', SM && SM.state && typeof SM.state === 'object');
  for (const name of (options.globals || [])) { check(name + ' loaded', !!sandbox[name]); }
  return { passed, failures };
}

function report(result) {
  for (const failure of result.failures) { console.log('FAIL: ' + failure); }
  console.log(result.passed + ' passed, ' + result.failures.length + ' failed');
  if (result.failures.length) { process.exit(1); }
}

module.exports = { run, report };
