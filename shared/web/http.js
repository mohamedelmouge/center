/* http */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };

  // ------------------------------------------------------------------ http
  function normalizeServer(raw) {
    var value = String(raw || '').trim().replace(/\/+$/, '');
    if (!value) { return ''; }
    if (!/^https?:\/\//i.test(value)) { value = 'http://' + value; }
    if (!/^https?:\/\/[^\s\/]+/i.test(value)) { return ''; }
    return value;
  }

  function api(path, options, done) {
    var xhr = new XMLHttpRequest();
    var opts = options || {};
    try {
      xhr.open(opts.method || 'GET', state.server + path, true);
    } catch (e) {
      done('network', 0, null);
      return;
    }
    xhr.timeout = 20000;
    if (state.token) { xhr.setRequestHeader('Authorization', 'Bearer ' + state.token); }
    // The server refuses any phone it has not approved, so every call says
    // which phone it comes from.
    if (SM.deviceKey) { xhr.setRequestHeader('X-Device-Id', SM.deviceKey()); }
    if (opts.body) { xhr.setRequestHeader('Content-Type', 'application/json'); }
    xhr.onload = function () {
      var data = null;
      try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }
      done(null, xhr.status, data);
    };
    xhr.onerror = function () { done('network', 0, null); };
    xhr.ontimeout = function () { done('timeout', 0, null); };
    try {
      xhr.send(opts.body ? JSON.stringify(opts.body) : null);
    } catch (e) {
      done('network', 0, null);
    }
  }

  SM.normalizeServer = normalizeServer;
  SM.api = api;
})(window.SM = window.SM || {});
