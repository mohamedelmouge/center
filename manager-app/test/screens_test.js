// Every screen file loads, in the order index.html loads them, and the shell
// comes up. Catches a module that throws on load, a script tag left out of
// index.html, and a function that moved but was never exported.
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..', 'app', 'src', 'main', 'assets');
let failed = 0, passed = 0;
function check(name, cond, extra) {
  if (cond) { passed++; } else { failed++; console.log('FAIL: ' + name + (extra ? ' -> ' + extra : '')); }
}

const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const scripts = [...html.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => m[1]);
check('index.html loads the app identity', scripts.includes('app.js'));
check('index.html loads the shared state before any screen',
  scripts.indexOf('js/core.js') > -1 && scripts.indexOf('js/core.js') < scripts.indexOf('js/util.js'));
check('the start-up file loads last', scripts[scripts.length - 1] === 'js/boot.js', scripts[scripts.length - 1]);
check('index.html loads more than one screen file', scripts.length > 5, String(scripts.length));
for (const file of scripts) {
  check('script exists: ' + file, fs.existsSync(path.join(root, file)));
}
const screenFiles = scripts.filter(f => f.startsWith('js/'));
check('every js/ file on disk is loaded', fs.readdirSync(path.join(root, 'js')).filter(f => f.endsWith('.js')).every(f => scripts.includes('js/' + f)));

function element() {
  const el = {
    style: {}, dataset: {}, classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    setAttribute() {}, removeAttribute() {}, getAttribute() { return null; },
    appendChild() {}, removeChild() {}, insertBefore() {}, addEventListener() {},
    querySelector() { return null; }, querySelectorAll() { return []; },
    innerHTML: '', textContent: '', value: '', hidden: false, focus() {}, click() {}, reset() {}, submit() {}
  };
  return el;
}
const doc = {
  readyState: 'complete', documentElement: element(), body: element(), head: element(),
  getElementById() { return element(); }, querySelector() { return null; }, querySelectorAll() { return []; },
  createElement() { return element(); }, addEventListener() {}, createTextNode() { return element(); }
};
const store = { _m: {}, getItem(k) { return k in this._m ? this._m[k] : null; }, setItem(k, v) { this._m[k] = String(v); }, removeItem(k) { delete this._m[k]; } };
const sandbox = global;
Object.assign(sandbox, {
  window: null, document: doc,
  localStorage: store, sessionStorage: store,
  setTimeout() { return 0; }, clearTimeout() {}, setInterval() { return 0; }, clearInterval() {},
  fetch() { return new Promise(() => {}); }, addEventListener() {}
});
sandbox.window = sandbox;
global.ServerAddr = undefined;
sandbox.XMLHttpRequest = function () { this.open = () => {}; this.send = () => {}; this.setRequestHeader = () => {}; this.addEventListener = () => {}; };
sandbox.AndroidApp = undefined;

let loadError = null;
for (const file of scripts) {
  const src = fs.readFileSync(path.join(root, file), 'utf8');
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
check('the app namespace exists', !!SM);
const screens = ['start', 'showLogin', 'showShell', 'show', 'goTab', 'setTab', 'setView', 'goBack',
  'screenHome', 'screenStudents', 'screenMoney', 'screenReports', 'screenAttendance', 'openGroup',
  'openStudentForm', 'openPaymentForm', 'openNotices', 'renderNotices', 'noticeBadge', 'wire',
  'signOut', 'esc', 'api', 'paintSync', 'runSync', 'scanResultHTML', 'screenAssistants', 'openAssistant', 'renderGroupSheet'];
const missing = screens.filter(name => typeof SM[name] !== 'function');
check('every screen function is exported', missing.length === 0, missing.join(','));
check('escaping still works', SM && SM.esc('<a&b>') === '&lt;a&amp;b&gt;', SM && SM.esc('<a&b>'));
check('state is shared', SM && SM.state && typeof SM.state === 'object');
check('the offline queue is reachable', !!sandbox.Offline);
check('the notice inbox is reachable', !!sandbox.Notices);

console.log(passed + ' passed, ' + failed + ' failed');
if (failed) { process.exit(1); }
