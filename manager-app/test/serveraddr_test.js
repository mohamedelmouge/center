const fs = require('fs'), path = require('path');
let failed = 0, passed = 0;
function check(n, c, x) { if (c) { passed++; } else { failed++; console.log('FAIL: ' + n + (x ? ' -> ' + x : '')); } }
new Function('window', fs.readFileSync(path.join(__dirname, '..', 'app', 'src', 'main', 'assets', 'serveraddr.js'), 'utf8'))(global);
const A = global.ServerAddr;
check('no address is built into the app', A.DEFAULT === '');
check('a fresh install has no address at all', A.resolve('') === '');
check('nothing stored means the app must ask', !A.resolve(''));
check('a stored address wins', A.resolve('http://192.168.1.20:8000') === 'http://192.168.1.20:8000');
check('a bare host gets http', A.resolve('192.168.1.20:8000') === 'http://192.168.1.20:8000');
check('trailing slash is dropped', A.resolve('http://192.168.1.20:8000/') === 'http://192.168.1.20:8000');
check('junk is refused, not turned into an address', A.resolve('not a server') === '');
check('a server snapshot address is read', A.fromSnapshot({ server_base: 'http://192.168.1.9:8000' }) === 'http://192.168.1.9:8000');
check('a snapshot with no address changes nothing', A.fromSnapshot({}) === '');
check('a junk snapshot address is ignored', A.fromSnapshot({ server_base: 'javascript:alert(1)' }) === '');
check('the printed code is read', A.fromCode('SRV:192.168.1.9:8000') === 'http://192.168.1.9:8000');
check('the code with a scheme works too', A.fromCode('srv:http://192.168.1.9:8000') === 'http://192.168.1.9:8000');
check('an ordinary card is not a server code', A.fromCode('1001#G3') === '');
check('a junk code changes nothing', A.fromCode('SRV:nonsense') === '');
check('one of our servers is recognised by its answer',
  A.looksLikeServer({ api: 1, app: 'manager' }) && A.looksLikeServer({ api: 1, app: 'student' }));
check('a web page is not one of our servers',
  !A.looksLikeServer({ api: 1, app: 'shop' }) && !A.looksLikeServer({ ok: true }) && !A.looksLikeServer(null));
console.log(passed + ' checks passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
