/* Notifications: numbered messages, and only the new ones are fetched. */
(function (root) {
  'use strict';
  var KEY = 'center_notices_v1';
  var store = root.localStorage;

  function blank() { return { items: [], last: 0, readUpTo: 0, pending: [] }; }

  function load() {
    try {
      var raw = store.getItem(KEY);
      if (!raw) { return blank(); }
      var value = JSON.parse(raw) || {};
      return {
        items: value.items || [],
        last: value.last || 0,
        readUpTo: value.readUpTo || 0,
        pending: value.pending || []
      };
    } catch (e) { return blank(); }
  }

  function save(state) {
    try { store.setItem(KEY, JSON.stringify(state)); } catch (e) {}
    return state;
  }

  function clear() { try { store.removeItem(KEY); } catch (e) {} return blank(); }

  /* Everything after the highest number this phone holds. */
  function query(state) { return '/api/manage/notices/?after=' + (state.last || 0); }

  /* Merge what came back into what the phone already had. Newer numbers win. */
  function merge(state, payload) {
    var base = state || blank();
    var data = payload || {};
    var seen = {};
    var items = [];
    (base.items || []).forEach(function (item) {
      if (!item || seen[item.seq]) { return; }
      seen[item.seq] = 1;
      items.push(item);
    });
    (data.items || []).forEach(function (item) {
      if (!item || !item.seq) { return; }
      if (seen[item.seq]) { return; }
      seen[item.seq] = 1;
      items.push({
        seq: item.seq,
        kind: item.kind || '',
        title: item.title || '',
        body: item.body || '',
        at: item.at || '',
        isNew: item.new !== false
      });
    });
    items.sort(function (a, b) { return b.seq - a.seq; });
    return {
      items: items,
      last: Math.max(base.last || 0, data.last || 0),
      readUpTo: Math.max(base.readUpTo || 0, data.read_up_to || 0),
      pending: base.pending || []
    };
  }

  function unread(state) {
    var top = (state && state.readUpTo) || 0;
    var count = 0;
    ((state && state.items) || []).forEach(function (item) { if (item.seq > top) { count += 1; } });
    return count;
  }

  function newest(state) {
    var top = 0;
    ((state && state.items) || []).forEach(function (item) { if (item.seq > top) { top = item.seq; } });
    return top;
  }

  /* Read everything shown. The server is told the same number. */
  function markAllRead(state) {
    var base = state || blank();
    return {
      items: base.items || [],
      last: base.last || 0,
      readUpTo: Math.max(newest(base), base.readUpTo || 0),
      pending: base.pending || []
    };
  }

  /* Something that happened on this phone while it had no server. */
  function queueOffline(state, note) {
    var base = state || blank();
    var pending = (base.pending || []).slice();
    pending.unshift({ title: note.title || '', body: note.body || '', at: note.at || '' });
    return { items: base.items || [], last: base.last || 0, readUpTo: base.readUpTo || 0, pending: pending };
  }

  /* Anything the phone saw but the server has not confirmed yet. */
  function unconfirmed(state) {
    return ((state && state.pending) || []).map(function (note) {
      return { title: note.title, body: note.body, at: note.at, unconfirmed: true };
    });
  }

  function settle(state, settled) {
    var base = state || blank();
    return { items: base.items || [], last: base.last || 0, readUpTo: base.readUpTo || 0, pending: settled || [] };
  }

  root.Notices = {
    KEY: KEY, blank: blank, load: load, save: save, clear: clear, query: query,
    merge: merge, unread: unread, newest: newest, markAllRead: markAllRead,
    queueOffline: queueOffline, unconfirmed: unconfirmed, settle: settle
  };
})(typeof window !== 'undefined' ? window : globalThis);
