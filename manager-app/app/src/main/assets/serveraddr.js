/* The server address: none is built in. A fresh install asks for one and the
   app keeps it; the server can move it later through its own settings. */
(function (root) {
  'use strict';
  var DEFAULT = '';

  function clean(value) {
    var text = String(value == null ? '' : value).trim();
    if (!text) { return ''; }
    if (!/^https?:\/\//i.test(text)) { text = 'http://' + text; }
    text = text.replace(/\/+$/, '');
    if (!/^https?:\/\/(localhost|[^\s\/:]+(\.[^\s\/:]+)+)(:\d+)?$/i.test(text)) { return ''; }
    return text;
  }

  function resolve(stored) { return clean(stored); }

  // Any of the app's doors answers this with its own name, so the app can tell
  // a center's server from a web page on the same network.
  function looksLikeServer(body) {
    var apps = { manager: 1, student: 1, teacher: 1 };
    return !!(body && body.api === 1 && apps[String(body.app || '')]);
  }
  function fromSnapshot(snapshot) {
    var data = snapshot || {};
    return clean(data.server_base || data.server || '');
  }
  function fromCode(code) {
    var match = /^\s*SRV:(.+)$/i.exec(String(code == null ? '' : code));
    return match ? clean(match[1]) : '';
  }

  root.ServerAddr = {
    DEFAULT: DEFAULT, clean: clean, resolve: resolve, fromSnapshot: fromSnapshot,
    fromCode: fromCode, looksLikeServer: looksLikeServer
  };
})(typeof window !== 'undefined' ? window : globalThis);
