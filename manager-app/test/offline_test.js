/* Tests for the phone's offline layer (assets/offline.js).
   Plain node, no phone needed:  node test/offline_test.js  */
'use strict';

var Offline = require('../app/src/main/assets/offline.js');

var passed = 0;
var failed = 0;
var failures = [];

function check(name, ok, detail) {
  if (ok) { passed++; console.log('  ok   ' + name + (detail ? ' (' + detail + ')' : '')); }
  else { failed++; failures.push(name + (detail ? ' (' + detail + ')' : '')); console.log('  FAIL ' + name + (detail ? ' (' + detail + ')' : '')); }
}

function memoryStorage() {
  var data = {};
  return {
    getItem: function (k) { return Object.prototype.hasOwnProperty.call(data, k) ? data[k] : null; },
    setItem: function (k, v) { data[k] = String(v); },
    removeItem: function (k) { delete data[k]; },
    _data: data
  };
}

var FIXED = new Date('2026-12-14T17:00:00Z');
function clock() { return new Date(FIXED.getTime()); }

function snapshot() {
  return {
    server_time: '2026-12-14T16:59:00Z',
    today: '2026-12-14',
    groups: [
      { code: 'G1', name: 'رياضيات أ' },
      { code: 'G2', name: 'فيزياء أ' },
      { code: 'G3', name: 'كيمياء أ' }
    ],
    students: [
      { code: '1001', name: 'علي', groups: ['G1', 'G2'], active: true },
      { code: '1002', name: 'منى', groups: ['G2'], active: true }
    ],
    attendance: [
      { student: '1002', group: 'G2', date: '2026-12-14', slot: 1, status: 'present' }
    ]
  };
}

function build(http) {
  var storage = memoryStorage();
  var offline = new Offline({ storage: storage, http: http, now: clock });
  return { offline: offline, storage: storage };
}

console.log('== reading a card on the device');
(function () {
  var kit = build(function () {});
  kit.offline.saveSnapshot(snapshot());

  var ok = kit.offline.resolve('1001#G2');
  check('a card for a subject he is in reads as ok', ok.status === 'ok' && ok.group.code === 'G2');
  check('the card names the student', ok.student.name === 'علي');

  var notEnrolled = kit.offline.resolve('1001#G3');
  check('a subject he is not in is refused', notEnrolled.status === 'not_enrolled');
  check('the refusal lists the subjects he is in',
    notEnrolled.enrolled.join(',') === 'رياضيات أ,فيزياء أ', notEnrolled.enrolled.join(','));

  check('an old card still reads', kit.offline.resolve('1001').status === 'ok');
  check('an old card uses his main group', kit.offline.resolve('1001').group.code === 'G1');
  check('an unknown number is unknown', kit.offline.resolve('9999').status === 'unknown');
  check('an empty card is empty', kit.offline.resolve('').status === 'empty');
  check('no snapshot yet means no data', build(function () {}).offline.resolve('1001').status === 'no_data');
  check('a mark already on the server counts as already',
    kit.offline.resolve('1002#G2').status === 'already');
})();

console.log('== marking with no server');
(function () {
  var kit = build(function () {});
  kit.offline.saveSnapshot(snapshot());
  var item = kit.offline.queue('1001', 'G2');
  check('the scan is queued', kit.offline.pendingCount() === 1);
  check('the queued item carries its own id', /^m[0-9a-z]+-/.test(item.client_id), item.client_id);
  check('the queue uses today', item.date === '2026-12-14');
  check('a second scan of the same subject is already', kit.offline.resolve('1001#G2').status === 'already');
  check('another subject is still free', kit.offline.resolve('1001#G1').status === 'ok');

  var other = build(function () {});
  other.offline.saveSnapshot(snapshot());
  var mine = kit.offline.queue('1001', 'G2');
  var theirs = other.offline.queue('1001', 'G2');
  check('two phones make two different ids', mine.client_id !== theirs.client_id,
    mine.client_id + ' / ' + theirs.client_id);
})();

console.log('== syncing');
(function () {
  var answers;
  var kit = build(function (path, options, done) {
    check('the sync posts to the marks endpoint', path === '/api/manage/sync/marks/');
    check('it sends the card the phone read', options.body.marks[0].card === '1001#G2');
    done(null, 200, answers);
  });
  kit.offline.saveSnapshot(snapshot());
  var item = kit.offline.queue('1001', 'G2');

  answers = { results: [{ client_id: item.client_id, outcome: 'synced' }], counts: {} };
  var got = null;
  kit.offline.sync(function (error, body) { got = body; });
  check('a synced item leaves the queue', kit.offline.pendingCount() === 0);
  check('the answer comes back to the caller', got && got.results.length === 1);

  var lost = build(function (path, options, done) { done('network', 0, null); });
  lost.offline.saveSnapshot(snapshot());
  lost.offline.queue('1001', 'G2');
  var error = null;
  lost.offline.sync(function (err) { error = err; });
  check('a lost connection keeps the item', lost.offline.pendingCount() === 1);
  check('the failure is reported', error === 'network');

  var dup = build(function (path, options, done) {
    done(null, 200, { results: [{ client_id: options.body.marks[0].client_id, outcome: 'duplicate' }] });
  });
  dup.offline.saveSnapshot(snapshot());
  dup.offline.queue('1001', 'G2');
  dup.offline.sync(function () {});
  check('a duplicate answer empties the queue', dup.offline.pendingCount() === 0);

  var rejected = build(function (path, options, done) {
    done(null, 200, { results: [{ client_id: options.body.marks[0].client_id, outcome: 'rejected', reason: 'not_enrolled' }] });
  });
  rejected.offline.saveSnapshot(snapshot());
  rejected.offline.queue('1001', 'G3');
  rejected.offline.sync(function () {});
  check('a rejected item is kept for a human', rejected.offline.reviewCount() === 1);
  check('it is not counted as waiting', rejected.offline.pendingCount() === 0);
  var sentAgain = 0;
  rejected.offline.sync(function () { sentAgain++; });
  check('a rejected item is not sent again', sentAgain === 1);
})();

console.log('== what stays on the phone');
(function () {
  var kit = build(function () {});
  kit.offline.saveSnapshot(snapshot());
  kit.offline.queue('1001', 'G2');
  check('the last sync time is recorded', !!kit.offline.lastSync());
  check('its age is worked out', Math.abs(kit.offline.ageHours()) < 0.01);
  check('the device has an id', /^d[0-9a-z]+$/.test(kit.offline.deviceId()));

  kit.offline.clear();
  check('signing out clears the snapshot', kit.offline.snapshot() === null);
  check('signing out clears the queue', kit.offline.pendingCount() === 0);
  check('signing out clears the sync time', kit.offline.lastSync() === null);
})();

console.log('');
console.log('required checks: passed ' + passed + ', failed ' + failed);
failures.forEach(function (name) { console.log('  FAIL ' + name); });
process.exit(failed === 0 ? 0 : 1);
