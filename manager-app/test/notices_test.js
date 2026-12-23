const fs = require('fs');
const path = require('path');
let failed = 0, passed = 0;
function check(name, cond, extra) {
  if (cond) { passed++; } else { failed++; console.log('FAIL: ' + name + (extra ? ' -> ' + extra : '')); }
}
function fakeStorage() {
  const map = {};
  return { getItem: k => (k in map ? map[k] : null), setItem: (k, v) => { map[k] = String(v); }, removeItem: k => { delete map[k]; }, _map: map };
}
global.localStorage = fakeStorage();
const src = fs.readFileSync(path.join(__dirname, '..', 'app', 'src', 'main', 'assets', 'notifications.js'), 'utf8');
new Function('window', src)(global);
const N = global.Notices;

let s = N.load();
check('starts empty', s.items.length === 0 && s.last === 0 && s.readUpTo === 0);
check('asks from zero', N.query(s) === '/api/manage/notices/?after=0');

s = N.save(N.merge(s, { items: [{ seq: 1, title: 'a', new: true }, { seq: 2, title: 'b', new: true }], last: 2, read_up_to: 0 }));
check('two messages, two unread', s.items.length === 2 && N.unread(s) === 2);
check('newest first', s.items[0].seq === 2);
check('asks after the last number', N.query(s) === '/api/manage/notices/?after=2');

const again = N.merge(s, { items: [{ seq: 2, title: 'b', new: true }], last: 2, read_up_to: 0 });
check('the same number is not stored twice', again.items.length === 2);

s = N.save(N.markAllRead(s));
check('reading clears the badge', N.unread(s) === 0 && s.readUpTo === 2);

s = N.save(N.merge(s, { items: [{ seq: 3, title: 'c', new: true }], last: 3, read_up_to: 2 }));
check('one new message after reading', N.unread(s) === 1 && s.items[0].seq === 3);

const fresh = N.merge(N.blank(), { items: [{ seq: 1, title: 'a', new: false }], last: 3, read_up_to: 3 });
check('a fresh install trusts the server read marker', N.unread(fresh) === 0 && fresh.readUpTo === 3);

s = N.queueOffline(s, { title: 'مسح أوفلاين', body: 'اتزامن بعدين' });
check('an offline event is kept', s.pending.length === 1);
check('it is shown as unconfirmed', N.unconfirmed(s)[0].unconfirmed === true);
s = N.settle(s, []);
check('and disappears once settled', s.pending.length === 0);

check('sign-out clears everything', N.clear().items.length === 0 && N.load().last === 0);

console.log(passed + ' checks passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
