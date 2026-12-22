/* util */
(function (SM) {
  'use strict';

  // ------------------------------------------------------------------ utils
  function $(id) { return document.getElementById(id); }

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function store(key, value) {
    try {
      if (value === null) { window.localStorage.removeItem(key); }
      else { window.localStorage.setItem(key, value); }
    } catch (e) { /* storage blocked: the app still works for this session */ }
  }

  function read(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  function money(value) { return value && value.label ? value.label : '—'; }

  // Arabic counts: 1 / 2 / 3-10 / 11+ each take a different form.
  function count(count, one, two, few, many) {
    var n = Number(count) || 0;
    if (n === 1) { return one; }
    if (n === 2) { return two; }
    if (n >= 3 && n <= 10) { return n + ' ' + few; }
    return n + ' ' + many;
  }

  // "15.00" -> "15", "15.50" -> "15.5"
  function score(value) {
    return String(value === null || value === undefined ? '' : value).replace(/\.0+$/, '');
  }

  function toast(text) {
    var box = $('toast');
    box.textContent = text;
    box.hidden = false;
    window.clearTimeout(toast._timer);
    toast._timer = window.setTimeout(function () { box.hidden = true; }, 3200);
  }

  // The student number is the identity in this app: no name is shown anywhere.
  function studentLabel(student) {
    var code = String((student && student.code) || '').trim();
    return code ? 'طالب رقم ' + code : 'طالب';
  }

  SM.$ = $;
  SM.esc = esc;
  SM.store = store;
  SM.read = read;
  SM.money = money;
  SM.count = count;
  SM.score = score;
  SM.toast = toast;
  SM.studentLabel = studentLabel;
})(window.SM = window.SM || {});
