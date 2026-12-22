/* updates */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };

  // ---------------------------------------------------------------- updates
  // The phone asks the server what the newest student app is, and offers it.
  // Nothing is installed by itself: the link opens in the phone's browser and
  // the student taps install. A newer version than this build shows a banner.
  function checkUpdate() {
    if (!state.server) { return; }
    api('/api/student-app/latest/', { method: 'GET' }, function (err, status, data) {
      if (err || status !== 200 || !data || !data.published) { return; }
      if (!data.version_code || Number(data.version_code) <= APP_VERSION_CODE) { return; }
      showUpdateBanner(data);
    });
  }

  function showUpdateBanner(data) {
    var shell = $('shell');
    if (!shell) { return; }
    var bar = $('update-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'update-bar';
      bar.className = 'alert warn';
      bar.style.margin = '10px 14px 0';
      bar.style.display = 'flex';
      bar.style.alignItems = 'center';
      bar.style.justifyContent = 'space-between';
      bar.style.gap = '8px';
      bar.style.flexWrap = 'wrap';
      shell.insertBefore(bar, shell.firstChild);
    }
    bar.innerHTML = '<span>فيه نسخة جديدة من التطبيق (' + esc(data.version_name || '') + ').</span>' +
      '<a class="btn small primary" href="' + esc(data.url) + '">نزّل التحديث</a>';
    bar.hidden = false;
  }

  SM.checkUpdate = checkUpdate;
  SM.showUpdateBanner = showUpdateBanner;
})(window.SM = window.SM || {});
