/* util */
(function (SM) {
  'use strict';

  // ------------------------------------------------------------------ utils
  function $(id) { return document.getElementById(id); }

  // The Android shell exposes AndroidApp.scan(); a plain browser has no camera button.
  function nativeScan() {
    return (window.AndroidApp && typeof window.AndroidApp.scan === 'function') ? window.AndroidApp : null;
  }

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function store(key, value) {
    try {
      if (value === null) { window.localStorage.removeItem(key); }
      else { window.localStorage.setItem(key, value); }
    } catch (e) { /* storage blocked: the session still works */ }
  }

  function read(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  SM.$ = $;
  SM.nativeScan = nativeScan;
  SM.esc = esc;
  SM.store = store;
  SM.read = read;
})(window.SM = window.SM || {});
