/* When to push the queued scans, without being asked. Pure decision, no timers. */
(function (root) {
  'use strict';
  var RETRY_MS = 20000;   // do not try again sooner than this after a failed try
  var OFFLINE_MS = 15000; // check again soon when the phone says it has no connection

  function plan(state) {
    var s = state || {};
    var pending = s.pending || 0;
    if (pending <= 0) { return { act: 'idle', delay: 0 }; }
    if (s.syncing) { return { act: 'wait', delay: 0 }; }
    if (s.online === false) { return { act: 'wait', delay: OFFLINE_MS }; }
    var now = s.now || 0;
    var last = s.lastAttemptAt || 0;
    if (last && now - last < RETRY_MS) { return { act: 'wait', delay: RETRY_MS - (now - last) }; }
    return { act: 'sync', delay: 0 };
  }

  root.AutoSync = { plan: plan, RETRY_MS: RETRY_MS, OFFLINE_MS: OFFLINE_MS };
})(typeof window !== 'undefined' ? window : globalThis);
