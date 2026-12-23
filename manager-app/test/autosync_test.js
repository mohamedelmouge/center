const fs = require('fs'), path = require('path');
let failed = 0, passed = 0;
function check(n, c, x) { if (c) { passed++; } else { failed++; console.log('FAIL: ' + n + (x ? ' -> ' + x : '')); } }
new Function('window', fs.readFileSync(path.join(__dirname, '..', 'app', 'src', 'main', 'assets', 'autosync.js'), 'utf8'))(global);
const P = global.AutoSync.plan;

check('nothing waiting, nothing to do', P({ pending: 0, online: true }).act === 'idle');
check('waiting and online: sync now', P({ pending: 3, online: true, now: 100000 }).act === 'sync');
check('waiting, phone says offline: wait and check again', (() => { const r = P({ pending: 1, online: false }); return r.act === 'wait' && r.delay > 0; })());
check('already syncing: do not stack a second one', P({ pending: 2, online: true, syncing: true }).act === 'wait');
check('just tried: back off instead of hammering', (() => { const r = P({ pending: 2, online: true, now: 10000, lastAttemptAt: 0 }); return r.act === 'sync'; })());
check('a try two seconds ago waits the rest', (() => {
  const r = P({ pending: 2, online: true, now: 12000, lastAttemptAt: 10000 });
  return r.act === 'wait' && r.delay === global.AutoSync.RETRY_MS - 2000;
})());
check('a try long ago goes now', P({ pending: 2, online: true, now: 99000, lastAttemptAt: 10000 }).act === 'sync');
check('empty state is safe', P(null).act === 'idle');
console.log(passed + ' checks passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
