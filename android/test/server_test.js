// أول تشغيل: مفيش عنوان جوه التطبيق. العنوان بيتحفظ بعد ما السيرفر يرد.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let passed = 0;
const failures = [];
function check(name, ok, extra) {
  if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); }
}

const assets = path.join(__dirname, '..', 'assets');

function makePage() {
  const data = {};
  const nodes = {};
  ['login', 'shell', 'server-setup', 'server-input', 'server-save', 'server-error', 'server-form', 'server-change', 'centers']
    .forEach(id => { nodes[id] = { hidden: false, value: '', textContent: '', innerHTML: '', disabled: false, onclick: null, onsubmit: null }; });
  return {
    nodes,
    localStorage: {
      getItem: key => (Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null),
      setItem: (key, value) => { data[key] = String(value); },
      removeItem: key => { delete data[key]; }
    },
    document: { getElementById: id => nodes[id] || null, querySelectorAll: () => [], addEventListener() {} }
  };
}

function load(page) {
  const window = { localStorage: page.localStorage, scrollTo() {}, setTimeout, clearTimeout };
  const context = { window, document: page.document, setTimeout, clearTimeout, JSON, String, Number, Array, Object };
  vm.createContext(context);
  for (const file of ['js/core.js', 'js/util.js', 'shared/http.js', 'js/server.js']) {
    vm.runInContext(fs.readFileSync(path.join(assets, file), 'utf8'), context, { filename: file });
  }
  const SM = context.window.SM;
  SM.reply = null;
  SM.calls = [];
  SM.api = function (url, options, done) {
    SM.calls.push(url);
    if (SM.reply) { done.apply(null, SM.reply); }
  };
  return SM;
}

const page = makePage();
const SM = load(page);

check('a fresh install has no address', SM.server.needsSetup() === true);
check('nothing was stored by loading the app', page.localStorage.getItem('sm.server') === null);

SM.showServerSetup('');
check('the address screen is the one showing', page.nodes['server-setup'].hidden === false && page.nodes.login.hidden === true);

SM.server.save('', function () {});
check('an empty address is refused before any call', SM.calls.length === 0);
check('and the app says what to type', page.nodes['server-error'].hidden === false);

SM.reply = [null, 200, { api: 1, app: 'student', ok: true }];
let saved = '';
SM.server.save('192.168.1.10:8000', function (address) { saved = address; });
check('a real server is checked before it is kept', SM.calls[SM.calls.length - 1] === '/api/ping/');
check('the address is saved with http', saved === 'http://192.168.1.10:8000');
check('the saved address is the one used', SM.state.server === 'http://192.168.1.10:8000');
check('it is kept on the phone', page.localStorage.getItem('sm.server') === 'http://192.168.1.10:8000');
check('the address screen closes', page.nodes['server-setup'].hidden === true);
check('and a fresh start no longer asks', SM.server.needsSetup() === false);

SM.reply = [null, 200, { ok: true, title: 'some web page' }];
SM.server.save('192.168.1.99:8000', function () { saved = 'WRONG'; });
check('a web page is not accepted as a server', saved !== 'WRONG');
check('and the stored address did not change', page.localStorage.getItem('sm.server') === 'http://192.168.1.10:8000');
check('the app says why', page.nodes['server-error'].hidden === false);

SM.reply = ['network', 0, null];
SM.server.save('192.168.1.77:8000', function () { saved = 'WRONG'; });
check('an address that does not answer is refused', saved !== 'WRONG');

console.log(passed + ' passed, ' + failures.length + ' failed');
if (failures.length) {
  failures.forEach(f => console.log('  ✘ ' + f));
  process.exit(1);
}
