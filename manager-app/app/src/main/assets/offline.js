/* الشغل من غير سيرفر.
   نسخة من بيانات السنتر بتتخزن على الموبايل، والمسح بيشتغل من غير نت،
   والتسجيلات بتترفع لوحدها أول ما السيرفر يرجع.
   الكود هنا مش بيعرف حاجة عن الشاشات: بياخد storage وhttp من بره عشان
   يتجرّب في Node على نفس الملف اللي بيشتغل جوه التطبيق. */
(function (root) {
  'use strict';

  var KEYS = {
    snapshot: 'sm.snapshot',
    pending: 'sm.pending',
    lastSync: 'sm.lastsync',
    device: 'sm.device'
  };

  function Offline(options) {
    options = options || {};
    this.storage = options.storage || (root && root.localStorage) || null;
    this.http = options.http || null;
    this.now = options.now || function () { return new Date(); };
  }

  Offline.KEYS = KEYS;

  // ------------------------------------------------------------------ store
  Offline.prototype.get = function (key) {
    if (!this.storage) { return null; }
    try {
      var raw = this.storage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  };

  Offline.prototype.set = function (key, value) {
    if (!this.storage) { return; }
    try { this.storage.setItem(key, JSON.stringify(value)); } catch (e) { /* ممتلئ */ }
  };

  /* Sign-out or another account: nothing of the center stays on the phone. */
  Offline.prototype.clear = function () {
    for (var name in KEYS) {
      if (Object.prototype.hasOwnProperty.call(KEYS, name)) {
        try { this.storage.removeItem(KEYS[name]); } catch (e) { /* ignore */ }
      }
    }
  };

  // --------------------------------------------------------------- snapshot
  Offline.prototype.snapshot = function () { return this.get(KEYS.snapshot); };

  Offline.prototype.saveSnapshot = function (body) {
    if (!body) { return null; }
    body.saved_at = this.now().toISOString();
    this.set(KEYS.snapshot, body);
    this.set(KEYS.lastSync, body.saved_at);
    return body;
  };

  Offline.prototype.lastSync = function () { return this.get(KEYS.lastSync); };

  Offline.prototype.ageHours = function () {
    var saved = this.lastSync();
    if (!saved) { return null; }
    var then = new Date(saved).getTime();
    if (isNaN(then)) { return null; }
    return Math.max(0, (this.now().getTime() - then) / 3600000);
  };

  // ------------------------------------------------------------------ cards
  function find(list, code) {
    var wanted = String(code || '').toUpperCase();
    for (var i = 0; i < (list || []).length; i++) {
      if (String(list[i].code || '').toUpperCase() === wanted) { return list[i]; }
    }
    return null;
  }

  Offline.prototype.todayKey = function () {
    var d = this.now();
    var m = d.getMonth() + 1;
    var day = d.getDate();
    return d.getFullYear() + '-' + (m < 10 ? '0' : '') + m + '-' + (day < 10 ? '0' : '') + day;
  };

  Offline.prototype.enrolledNames = function (student) {
    var snap = this.snapshot() || {};
    var names = [];
    for (var i = 0; i < (student.groups || []).length; i++) {
      var group = find(snap.groups, student.groups[i]);
      if (group) { names.push(group.name); }
    }
    return names;
  };

  /* The same answer the server gives, worked out on the phone. */
  Offline.prototype.resolve = function (raw) {
    var snap = this.snapshot();
    if (!snap) { return { status: 'no_data' }; }
    var text = String(raw || '').replace(/[^0-9A-Za-z#]/g, '');
    var parts = text.split('#');
    var studentCode = parts[0];
    var groupCode = parts.length > 1 ? parts[1] : '';
    if (!studentCode) { return { status: 'empty' }; }

    var student = find(snap.students, studentCode);
    if (!student) { return { status: 'unknown', code: studentCode }; }

    var group;
    if (groupCode) {
      group = find(snap.groups, groupCode);
      if (!group) { return { status: 'unknown_group', code: groupCode, student: student }; }
      if ((student.groups || []).indexOf(group.code) < 0) {
        return {
          status: 'not_enrolled', student: student, group: group,
          enrolled: this.enrolledNames(student)
        };
      }
    } else {
      group = find(snap.groups, (student.groups || [])[0]);
      if (!group) { return { status: 'no_group', student: student }; }
    }
    if (this.marked(student.code, group.code)) {
      return { status: 'already', student: student, group: group };
    }
    return { status: 'ok', student: student, group: group };
  };

  Offline.prototype.marked = function (studentCode, groupCode) {
    var day = this.todayKey();
    var pending = this.pending();
    var i;
    for (i = 0; i < pending.length; i++) {
      if (pending[i].student === studentCode && pending[i].group === groupCode && pending[i].date === day) {
        return true;
      }
    }
    var rows = ((this.snapshot() || {}).attendance) || [];
    for (i = 0; i < rows.length; i++) {
      if (rows[i].student === studentCode && rows[i].group === groupCode && rows[i].date === day) {
        return true;
      }
    }
    return false;
  };

  Offline.prototype.newId = function () {
    var random = '';
    for (var i = 0; i < 4; i++) { random += Math.floor(Math.random() * 0x1000000).toString(36); }
    return 'm' + this.now().getTime().toString(36) + '-' + random;
  };

  Offline.prototype.deviceId = function () {
    var id = this.get(KEYS.device);
    if (!id) {
      id = 'd' + Math.floor(Math.random() * 0x100000000).toString(36);
      this.set(KEYS.device, id);
    }
    return id;
  };

  Offline.prototype.queue = function (studentCode, groupCode, extra) {
    var pending = this.pending();
    var item = {
      client_id: this.newId(),
      student: studentCode,
      group: groupCode,
      card: studentCode + '#' + groupCode,
      date: (extra && extra.date) || this.todayKey(),
      slot: (extra && extra.slot) || 1,
      at: this.now().toISOString()
    };
    pending.push(item);
    this.set(KEYS.pending, pending);
    return item;
  };

  Offline.prototype.pending = function () { return this.get(KEYS.pending) || []; };

  Offline.prototype.pendingCount = function () {
    var items = this.pending();
    var waiting = 0;
    for (var i = 0; i < items.length; i++) { if (!items[i].rejected) { waiting++; } }
    return waiting;
  };

  Offline.prototype.reviewCount = function () {
    var items = this.pending();
    var review = 0;
    for (var i = 0; i < items.length; i++) { if (items[i].rejected) { review++; } }
    return review;
  };

  // ------------------------------------------------------------------- sync
  /* Send what the phone recorded. Answers are applied one by one:
     synced and duplicate are done, rejected stays with its reason for a human. */
  Offline.prototype.sync = function (done) {
    var self = this;
    var items = this.pending();
    var outgoing = [];
    for (var i = 0; i < items.length; i++) {
      if (!items[i].rejected) {
        outgoing.push({
          client_id: items[i].client_id,
          card: items[i].card,
          date: items[i].date,
          slot: items[i].slot,
          device: self.deviceId()
        });
      }
    }
    if (!outgoing.length) {
      done(null, { results: [], counts: { synced: 0, duplicate: 0, rejected: 0 } });
      return;
    }
    this.http('/api/manage/sync/marks/', { method: 'POST', body: { marks: outgoing } },
      function (error, status, body) {
        if (error || status !== 200 || !body || !body.results) {
          done(error || 'failed', null);
          return;
        }
        var answered = {};
        for (var a = 0; a < body.results.length; a++) {
          answered[body.results[a].client_id] = body.results[a];
        }
        var keep = [];
        for (var k = 0; k < items.length; k++) {
          var item = items[k];
          var answer = answered[item.client_id];
          if (!answer) { keep.push(item); continue; }
          if (answer.outcome === 'rejected') {
            item.rejected = answer.reason || 'rejected';
            keep.push(item);
          }
        }
        self.set(KEYS.pending, keep);
        done(null, body);
      });
  };

  if (typeof module === 'object' && module.exports) { module.exports = Offline; }
  root.Offline = Offline;
}(typeof window !== 'undefined' ? window : this));
