// The phone's key, its registration, and the header every call carries.
const fs = require('fs');
const path = require('path');

let passed = 0;
const failures = [];
function check(name, ok, extra) {
  if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); }
}

const assets = path.join(__dirname, '..', 'app', 'src', 'main', 'assets');
const repo = path.join(__dirname, '..', '..');

function fakeStorage() {
  const map = {};
  return {
    getItem: k => (k in map ? map[k] : null),
    setItem: (k, v) => { map[k] = String(v); },
    removeItem: k => { delete map[k]; }
  };
}

// One fake page element per id, and one fake request per call.
function makePage() {
  const nodes = {};
  const node = id => {
    if (!nodes[id]) { nodes[id] = { id, hidden: false, textContent: '', onclick: null }; }
    return nodes[id];
  };
  return {
    nodes,
    document: {
      getElementById: id => nodes[id] || null,
      addEventListener() {}
    },
    ready: id => { node(id); }
  };
}

let sent = [];
function FakeXHR() {
  this.headers = {};
  this.status = 200;
  this.responseText = '{}';
}
FakeXHR.prototype.open = function (method, url) { this.method = method; this.url = url; };
FakeXHR.prototype.setRequestHeader = function (name, value) { this.headers[name] = value; };
FakeXHR.prototype.send = function (body) {
  this.body = body;
  sent.push(this);
  if (this.onload) { this.onload(); }
};

function load(page, answer) {
  const window = { localStorage: fakeStorage() };
  window.window = window;
  // util.js normally loads before this file; the test brings its two helpers.
  window.SM = {
    state: {},
    read(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } },
    store(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* blocked */ } }
  };
  const sandbox = {
    window,
    document: page.document,
    navigator: { userAgent: 'Mozilla/5.0 (Linux; Android 13; SM-A125F) AppleWebKit' },
    XMLHttpRequest: function () {
      const xhr = new FakeXHR();
      if (answer) { xhr.responseText = JSON.stringify(answer); }
      return xhr;
    }
  };
  global.window = window;
  global.document = sandbox.document;
  global.navigator = sandbox.navigator;
  global.XMLHttpRequest = sandbox.XMLHttpRequest;
  new Function('window', 'document', 'navigator', 'XMLHttpRequest',
    fs.readFileSync(path.join(repo, 'shared', 'web', 'device.js'), 'utf8'))(
    window, sandbox.document, sandbox.navigator, sandbox.XMLHttpRequest);
  new Function('window', fs.readFileSync(path.join(repo, 'shared', 'web', 'http.js'), 'utf8'))(window);
  return window;
}

// ---------------------------------------------------------------- the key
{
  const page = makePage();
  const window = load(page, { status: 'approved', approved: true });
  const first = window.SM.deviceKey();
  check('a key is made on first use', typeof first === 'string' && first.length >= 10, first);
  check('the same key comes back next time', window.SM.deviceKey() === first);
}

// --------------------------------------------------------- the registration
{
  const page = makePage();
  page.ready('login');
  page.ready('device-wait');
  page.ready('device-wait-note');
  page.ready('device-wait-key');
  page.ready('device-retry');
  const window = load(page, { status: 'approved', approved: true });
  let readyCalled = 0;
  window.SM.ensureDevice('http://192.168.1.6:8000', 'manager', 21, '3.0', function () { readyCalled++; });
  const request = sent[sent.length - 1];
  check('it registers before anything else', request.url === 'http://192.168.1.6:8000/api/device/register/');
  const body = JSON.parse(request.body);
  check('it sends the phone key', body.device_id === window.SM.deviceKey());
  check('it says which app and version', body.app === 'manager' && body.version_code === 21 && body.version_name === '3.0');
  check('it names the phone model', /SM-A125F/.test(body.name), body.name);
  check('an approved phone goes on to the sign-in form', readyCalled === 1);
  check('the wait screen stays hidden', page.nodes['device-wait'].hidden === true);
}

// ------------------------------------------------------- the waiting screen
{
  const page = makePage();
  page.ready('login');
  page.ready('shell');
  page.ready('device-wait');
  page.ready('device-wait-note');
  page.ready('device-wait-key');
  page.ready('device-retry');
  page.nodes['login'].hidden = false;
  const window = load(page, { status: 'pending', approved: false });
  let readyCalled = 0;
  window.SM.ensureDevice('http://192.168.1.6:8000', 'manager', 21, '3.0', function () { readyCalled++; });
  check('a waiting phone does not reach the sign-in form', readyCalled === 0);
  check('the wait screen shows', page.nodes['device-wait'].hidden === false);
  check('the sign-in form is put away', page.nodes['login'].hidden === true);
  check('the sentence names the approval step', /موافقة/.test(page.nodes['device-wait-note'].textContent));
  check('the phone key is shown so the manager can match it',
    page.nodes['device-wait-key'].textContent === window.SM.deviceKey());
  check('the retry button is wired', typeof page.nodes['device-retry'].onclick === 'function');
}

// ------------------------------------------------- the phone's own name
{
  const page = makePage();
  const window = load(page, { status: 'approved', approved: true });
  // The Android shell registers its bridge as AndroidApp, so that is the name
  // the page must look for.
  window.AndroidApp = { deviceName: function () { return 'Samsung SM-A125F'; } };
  check('the name comes from the Android bridge when there is one',
    window.SM.deviceName() === 'Samsung SM-A125F', window.SM.deviceName());
  window.AndroidApp = null;
  check('without a bridge the model is read from the user agent',
    /SM-A125F/.test(window.SM.deviceName()), window.SM.deviceName());
}

// ------------------------------------------------------------- the header
{
  const page = makePage();
  const window = load(page, { ok: true });
  window.SM.state.server = 'http://192.168.1.6:8000';
  window.SM.state.token = 'tok';
  window.SM.api('/api/manage/home/', { method: 'GET' }, function () {});
  const request = sent[sent.length - 1];
  check('every call carries the phone key', request.headers['X-Device-Id'] === window.SM.deviceKey());
  check('and still carries the token', request.headers.Authorization === 'Bearer tok');
}

if (failures.length) {
  failures.forEach(f => console.log('FAIL: ' + f));
  console.log(passed + ' passed, ' + failures.length + ' failed');
  process.exit(1);
}
console.log(passed + ' passed, 0 failed');
