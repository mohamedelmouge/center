/* The server address: one built-in default, changed only by the server itself. */
(function (root) {
  'use strict';
  var DEFAULT = 'http://192.168.1.6:8000';

  function clean(value) {
    var text = String(value == null ? '' : value).trim();
    if (!text) { return ''; }
    if (!/^https?:\/\//i.test(text)) { text = 'http://' + text; }
    text = text.replace(/\/+$/, '');
    if (!/^https?:\/\/(localhost|[^\s\/:]+(\.[^\s\/:]+)+)(:\d+)?$/i.test(text)) { return ''; }
    return text;
  }

  function resolve(stored) { return clean(stored) || DEFAULT; }
  function fromSnapshot(snapshot) {
    var data = snapshot || {};
    return clean(data.server_base || data.server || '');
  }
  function fromCode(code) {
    var match = /^\s*SRV:(.+)$/i.exec(String(code == null ? '' : code));
    return match ? clean(match[1]) : '';
  }

  root.ServerAddr = { DEFAULT: DEFAULT, clean: clean, resolve: resolve, fromSnapshot: fromSnapshot, fromCode: fromCode };
})(typeof window !== 'undefined' ? window : globalThis);
