// The center list on the phone: one entry per center, one-tap switching, and a
// message that names the center when its key is refused.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let passed = 0;
const failures = [];
function check(name, ok, extra) {
  if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); }
}

const assets = path.join(__dirname, '..', 'assets');

function makeStore() {
  const data = {};
  return {
    data,
    getItem: key => (Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null),
    setItem: (key, value) => { data[key] = String(value); },
    removeItem: key => { delete data[key]; }
  };
}

function makePage() {
  const nodes = {};
  ['shell', 'centers', 'centers-list', 'login', 'toast'].forEach(id => {
    nodes[id] = { hidden: false, innerHTML: '', textContent: '', value: '', style: {}, onclick: null };
  });
  return {
    nodes,
    document: { getElementById: id => nodes[id] || null, querySelectorAll: () => [], addEventListener() {} },
    localStorage: makeStore()
  };
}

function load(page) {
  const window = { localStorage: page.localStorage, scrollTo() {}, setTimeout, clearTimeout };
  const context = { window, document: page.document, setTimeout, clearTimeout, JSON, String, Number, Array, Object };
  context.window.document = page.document;
  vm.createContext(context);
  for (const file of ['js/core.js', 'js/util.js', 'js/centers.js']) {
    vm.runInContext(fs.readFileSync(path.join(assets, file), 'utf8'), context, { filename: file });
  }
  const SM = context.window.SM;
  SM.offline = { cleared: 0, clear() { this.cleared++; } };
  SM.showShell = function () { SM.shown = true; };
  SM.showLogin = function (message) { SM.loginMessage = message || ''; };
  SM.openTab = function () { SM.opened = true; };
  return SM;
}

const page = makePage();
const SM = load(page);
const NORTH = 'http://192.168.1.10:8000/c/noor-abc123';
const SOUTH = 'http://192.168.1.10:8000/c/amal-def456';

function signedInto(server, name, token) {
  SM.state.server = server;
  SM.state.token = token;
  SM.state.student = { code: '1001' };
  SM.state.center = { name: name };
  return SM.centers.remember({
    server, name, token, student: { code: '1001' }, center: { name }
  });
}

check('a fresh install has no centers', SM.centers.list().length === 0);

signedInto(NORTH, 'سنتر النور', 'token-north');
check('a sign-in puts the center in the list', SM.centers.list().length === 1);
check('the row keeps the center name', SM.centers.list()[0].name === 'سنتر النور');
check('the row keeps its own token', SM.centers.list()[0].token === 'token-north');

signedInto(SOUTH, 'سنتر الأمل', 'token-south');
check('a second center is added, not replaced', SM.centers.list().length === 2);

signedInto(NORTH, 'سنتر النور', 'token-north-2');
check('signing in again replaces its own row', SM.centers.list().length === 2);
check('the newer token wins', SM.centers.find(NORTH).token === 'token-north-2');

check('switching sets the server', SM.centers.activate(NORTH) === true && SM.state.server === NORTH);
check('switching sets that center\'s token', SM.state.token === 'token-north-2');
check('switching shows the shell', SM.shown === true);
check('switching clears the data cached for the other center', SM.offline.cleared > 0);
check('the stored server follows the switch', page.localStorage.getItem('sm.server') === NORTH);
check('the stored token follows the switch', page.localStorage.getItem('sm.token') === 'token-north-2');

check('a center that is not in the list cannot be opened', SM.centers.activate('http://nowhere:8000') === false);
check('a failed switch leaves the server alone', SM.state.server === NORTH);

SM.centers.markStale(NORTH);
check('a refused key empties that center\'s token', SM.centers.find(NORTH).token === '');
check('a refused key marks the row', SM.centers.find(NORTH).stale === true);
check('the other center is untouched', SM.centers.find(SOUTH).token === 'token-south');

check('the message names the center', SM.centers.expiredMessage('سنتر النور') ===
  'المفتاح خلص في سنتر النور. سجّل الدخول تاني للسنتر ده.');
check('without a name the message still works', SM.centers.expiredMessage('') ===
  'المفتاح خلص. سجّل الدخول تاني.');

SM.renderCenters();
const html = page.nodes['centers-list'].innerHTML;
check('the list shows every center', html.indexOf('سنتر النور') > -1 && html.indexOf('سنتر الأمل') > -1);
check('a center with a key gets an open button', html.indexOf('data-open="' + SOUTH + '"') > -1);
check('a center whose key is gone gets a sign-in button', html.indexOf('data-login="' + NORTH + '"') > -1);

SM.openCenters();
check('opening the picker hides the shell', page.nodes.shell.hidden === true);
check('opening the picker shows the list', page.nodes.centers.hidden === false);

SM.pickCenter(SOUTH, 'open');
check('tapping a center opens it', SM.state.server === SOUTH && SM.state.token === 'token-south');

SM.centers.forget(SOUTH);
check('forgetting a center removes only that one', SM.centers.list().length === 1);

page.localStorage.setItem('sm.centers', 'not json at all');
check('a broken list never breaks the app', SM.centers.list().length === 0);

const empty = makePage();
const emptyApp = load(empty);
emptyApp.openCenters();
check('with no centers the picker sends him to sign in', empty.nodes.login.hidden === false);

console.log(passed + ' passed, ' + failures.length + ' failed');
if (failures.length) {
  failures.forEach(f => console.log('  ✘ ' + f));
  process.exit(1);
}
