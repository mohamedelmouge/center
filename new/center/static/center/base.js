(function () {
  var scan = document.getElementById('scan-input');
  if (scan) { scan.focus(); scan.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); scan.form.submit(); } }); }
  var toasts = document.querySelectorAll('#toast-root .toast');
  if (toasts.length) { setTimeout(function () { toasts.forEach(function (t) { t.style.opacity = '0'; t.style.transition = 'opacity .4s'; }); }, 6000); }
})();
