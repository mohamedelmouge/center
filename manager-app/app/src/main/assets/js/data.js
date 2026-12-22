/* data */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_MANAGER = SM.KEY_MANAGER;
  var state = SM.state;

  // دوال شاشات تانية
  var api = function () { return SM.api.apply(this, arguments); };
  var errorBox = function () { return SM.errorBox.apply(this, arguments); };
  var goTab = function () { return SM.goTab.apply(this, arguments); };
  var loading = function () { return SM.loading.apply(this, arguments); };
  var networkError = function () { return SM.networkError.apply(this, arguments); };
  var paintTopbar = function () { return SM.paintTopbar.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var sessionEnded = function () { return SM.sessionEnded.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ------------------------------------------------------------- data loads
  function load(path, render) {
    loading();
    api(path, { method: 'GET' }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status === 403) {
        var code = (data && data.code) || '';
        if (code === 'assistant_forbidden' || code === 'assistant_scope') {
          toast((data && data.error) || 'الحساب ده مش مسموح له بالحاجة دي.');
          goTab('home');
          return;
        }
        sessionEnded((data && data.error) || 'الحساب ده مش حساب إدارة.');
        return;
      }
      if (status !== 200 || !data) {
        errorBox('حصلت مشكلة', (data && data.error) || 'السيرفر رد بشكل غير متوقع (' + status + ').',
          function () { refreshCurrent(); });
        return;
      }
      if (data.center) { state.center = data.center; store(KEY_CENTER, JSON.stringify(data.center)); paintTopbar(); }
      if (data.manager) { state.manager = data.manager; store(KEY_MANAGER, JSON.stringify(data.manager)); paintTopbar(); }
      render(data);
    });
  }

  // A load that does not paint the screen (used to fill the forms).
  function fetchJSON(path, cb) {
    api(path, { method: 'GET' }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status !== 200 || !data) { toast((data && data.error) || 'تعذّر تحميل البيانات'); return; }
      cb(data);
    });
  }

  function send(path, body, done) {
    api(path, { method: 'POST', body: body || {} }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status === 403) { sessionEnded((data && data.error) || 'الحساب ده مش حساب إدارة.'); return; }
      done(status, data);
    });
  }

  function ensureOptions(cb) {
    if (state.options) { cb(state.options); return; }
    fetchJSON('/api/manage/me/', function (data) {
      state.options = data.options || { pay_types: [], payment_kinds: [] };
      if (data.manager) { state.manager = data.manager; store(KEY_MANAGER, JSON.stringify(data.manager)); paintTopbar(); }
      cb(state.options);
    });
  }

  function ensureGroups(cb) {
    if (SM.groupsCache) { cb(SM.groupsCache); return; }
    fetchJSON('/api/manage/groups/', function (data) {
      SM.groupsCache = data.groups || [];
      cb(SM.groupsCache);
    });
  }

  SM.load = load;
  SM.fetchJSON = fetchJSON;
  SM.send = send;
  SM.ensureOptions = ensureOptions;
  SM.ensureGroups = ensureGroups;
})(window.SM = window.SM || {});
