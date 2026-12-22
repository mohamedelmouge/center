/* Live preview: the swatches and the sample screen follow the picker.
   The saved colours are still checked on the server; this only shows them. */
(function () {
  'use strict';
  var root = document.documentElement;
  var frame = document.getElementById('preview-frame');
  if (!frame) { return; }

  function mix(a, b, weight) {
    var pa = hex(a), pb = hex(b);
    return '#' + pa.map(function (value, i) {
      return Math.round(value * weight + pb[i] * (1 - weight)).toString(16).padStart(2, '0');
    }).join('');
  }
  function hex(value) {
    var text = String(value || '').replace('#', '');
    if (text.length === 3) { text = text[0] + text[0] + text[1] + text[1] + text[2] + text[2]; }
    return [0, 2, 4].map(function (i) { return parseInt(text.slice(i, i + 2), 16) || 0; });
  }
  function luminance(value) {
    return hex(value).map(function (part) {
      var c = part / 255;
      return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    }).reduce(function (sum, c, i) { return sum + c * [0.2126, 0.7152, 0.0722][i]; }, 0);
  }
  function contrast(a, b) {
    var la = luminance(a), lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }

  function paint() {
    var primary = document.querySelector('[data-role="primary"]').value;
    var accent = document.querySelector('[data-role="accent"]').value;
    var surface = document.querySelector('[data-role="surface"]').value;
    var background = document.querySelector('[data-role="background"]').value;
    root.style.setProperty('--accent', primary);
    root.style.setProperty('--accent-weak', mix(primary, surface, 0.10));
    root.style.setProperty('--accent-2', accent);
    root.style.setProperty('--surface', surface);
    root.style.setProperty('--bg', background);
    root.style.setProperty('--surface-2', mix(surface, background, 0.45));
    var note = document.getElementById('contrast-note');
    var weak = contrast('#1b2430', surface) < 4.5 || contrast('#1b2430', background) < 4.5
      || contrast(primary, surface) < 3 || contrast(primary, background) < 3;
    note.textContent = weak
      ? 'التركيبة دي مش مقروءة: البرنامج هيرفضها. جرّب لون أغمق أو خلفية أفتح.'
      : 'التركيبة دي مقروءة.';
    note.className = 'field-hint' + (weak ? ' warn' : '');
  }

  document.querySelectorAll('.color-row input[type="color"]').forEach(function (input) {
    input.addEventListener('input', paint);
  });
  document.querySelectorAll('.palette-option input[type="radio"]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      var option = radio.closest('.palette-option');
      var swatches = option.querySelectorAll('.palette-swatch i');
      if (!swatches.length) { return; }
      var roles = ['primary', 'accent', 'background'];
      swatches.forEach(function (swatch, index) {
        var input = document.querySelector('[data-role="' + roles[index] + '"]');
        if (input && swatch.style.background) { input.value = rgbToHex(swatch.style.background); }
      });
      if (radio.value === 'custom') { return; }
      var surfaceInput = document.querySelector('[data-role="surface"]');
      if (surfaceInput && !surfaceInput.value) { surfaceInput.value = '#ffffff'; }
      paint();
    });
  });
  function rgbToHex(value) {
    var match = String(value).match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    if (!match) { return value; }
    return '#' + [1, 2, 3].map(function (i) {
      return Number(match[i]).toString(16).padStart(2, '0');
    }).join('');
  }
  paint();
})();
