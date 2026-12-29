/* events */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_MANAGER = SM.KEY_MANAGER;
  var KEY_SERVER = SM.KEY_SERVER;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var KEY_USER = SM.KEY_USER;
  var offline = SM.offline;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var armAutoSync = function () { return SM.armAutoSync.apply(this, arguments); };
  var checkUpdate = function () { return SM.checkUpdate.apply(this, arguments); };
  var closestAttr = function () { return SM.closestAttr.apply(this, arguments); };
  var collectMonth = function () { return SM.collectMonth.apply(this, arguments); };
  var deleteAttendance = function () { return SM.deleteAttendance.apply(this, arguments); };
  var doShift = function () { return SM.doShift.apply(this, arguments); };
  var enrollStudent = function () { return SM.enrollStudent.apply(this, arguments); };
  var ensureOptions = function () { return SM.ensureOptions.apply(this, arguments); };
  var fetchJSON = function () { return SM.fetchJSON.apply(this, arguments); };
  var goBack = function () { return SM.goBack.apply(this, arguments); };
  var goTab = function () { return SM.goTab.apply(this, arguments); };
  var markAttendance = function () { return SM.markAttendance.apply(this, arguments); };
  var nativeScan = function () { return SM.nativeScan.apply(this, arguments); };
  var openAssistant = function () { return SM.openAssistant.apply(this, arguments); };
  var openEnroll = function () { return SM.openEnroll.apply(this, arguments); };
  var openGroup = function () { return SM.openGroup.apply(this, arguments); };
  var openPaymentForm = function () { return SM.openPaymentForm.apply(this, arguments); };
  var openScanPay = function () { return SM.openScanPay.apply(this, arguments); };
  var openStudent = function () { return SM.openStudent.apply(this, arguments); };
  var openStudentForm = function () { return SM.openStudentForm.apply(this, arguments); };
  var paintServerShown = function () { return SM.paintServerShown.apply(this, arguments); };
  var paintSync = function () { return SM.paintSync.apply(this, arguments); };
  var refreshSnapshot = function () { return SM.refreshSnapshot.apply(this, arguments); };
  var runSync = function () { return SM.runSync.apply(this, arguments); };
  var screenAssistants = function () { return SM.screenAssistants.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ------------------------------------------------------------------ events
  function signOut() {
    if (offline) { offline.clear(); }
    var token = state.token;
    state.token = '';
    store(KEY_TOKEN, null);
    if (token) { api('/api/manage/logout/', { method: 'POST', body: {} }, function () { }); }
    state.options = null;
    SM.groupsCache = null;
    state.query = '';
    state.lastScan = null;
    showLogin();
  }

  function wire() {
    $('login-form').onsubmit = function (event) {
      event.preventDefault();
      var server = ServerAddr.resolve(state.server);
      var username = String($('username').value || '').trim();
      var password = String($('password').value || '');
      var box = $('login-error');
      var button = $('login-btn');

      function fail(message) {
        box.textContent = message;
        box.hidden = false;
        button.disabled = false;
        button.textContent = 'دخول';
      }

      if (!server) { fail('عنوان السيرفر مش مضبوط. امسح كود السيرفر من إعدادات السنتر.'); return; }
      if (!username || !password) { fail('اكتب اسم المستخدم وكلمة السر'); return; }

      state.server = server;
      store(KEY_SERVER, server);
      box.hidden = true;
      button.disabled = true;
      button.textContent = 'بنحاول...';

      api('/api/manage/login/', { method: 'POST', body: { username: username, password: password } },
        function (err, status, data) {
          if (err) { fail('مش قادر أوصل للسيرفر. اتأكد من العنوان والواي فاي.'); return; }
          if (status === 200 && data && data.token) {
            state.token = data.token;
            state.username = username;
            store(KEY_TOKEN, data.token);
            store(KEY_USER, username);
            state.manager = data.manager || null;
            state.center = data.center || null;
            store(KEY_MANAGER, JSON.stringify(state.manager || {}));
            store(KEY_CENTER, JSON.stringify(state.center || {}));
            state.options = null;
            SM.groupsCache = null;
            state.query = '';
            state.lastScan = null;
            button.disabled = false;
            button.textContent = 'دخول';
            $('password').value = '';
            if (offline) { offline.clear(); }
            showShell();
            goTab('home');
            checkUpdate();
            ensureOptions(function () { });
            refreshSnapshot();
            return;
          }
          fail((data && data.error) || ('مش قادر أدخل (' + status + ')'));
        });
    };

    $('logout-btn').onclick = signOut;

    var moreBtn = $('more-btn');
    if (moreBtn) { moreBtn.onclick = function () { show(SM.screenMore); }; }

    var scanServer = $('scan-server-btn');
    if (scanServer) {
      scanServer.onclick = function () {
        state.scanTarget = 'server';
        try { nativeScan().scan(); } catch (e) { toast('الكاميرا مش متاحة على الجهاز'); }
      };
    }

    var pill = $('sync-pill');
    if (pill) {
      pill.onclick = function () {
        toast('بزامن...');
        runSync(function (error) {
          if (error) { toast('مش قادر أوصل للسيرفر'); return; }
          refreshSnapshot(function () { toast('تمت المزامنة'); });
        });
      };
    }

    window.addEventListener('online', function () {
      state.online = true;
      armAutoSync();
    });
    window.addEventListener('offline', function () { state.online = false; paintSync(); });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) { armAutoSync(); }
    });
    setInterval(function () { armAutoSync(); }, 60000);

    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].onclick = function () { goTab(this.getAttribute('data-tab')); };
    }

    $('view').addEventListener('click', function (event) {
      var node = closestAttr(event.target, 'data-act');
      if (!node) { return; }
      var act = node.getAttribute('data-act');
      var id = node.getAttribute('data-id');
      var groupId = node.getAttribute('data-group');

      if (act === 'back') { goBack(); return; }
      if (act === 'group') { openGroup(id); return; }
      if (act === 'student') { openStudent(id); return; }
      if (act === 'mark') { markAttendance(groupId, id, node.getAttribute('data-status'), node); return; }
      if (act === 'del-att') { deleteAttendance(groupId, id, node); return; }
      if (act === 'collect') { collectMonth(id, node.getAttribute('data-group'), node); return; }
      if (act === 'new-student') { openStudentForm(null); return; }
      if (act === 'edit-student') {
        fetchJSON('/api/manage/students/' + id + '/', function (data) { openStudentForm(data.student); });
        return;
      }
      if (act === 'pay-add') {
        fetchJSON('/api/manage/students/' + id + '/', function (data) { openPaymentForm(data.student); });
        return;
      }
      if (act === 'pay-scan') { openScanPay(); return; }
      if (act === 'enroll-open') { openEnroll(node.getAttribute('data-group') || state.sheetGroup); return; }
      if (act === 'enroll') { enrollStudent(node.getAttribute('data-group'), id); return; }
      if (act === 'shift-in') { doShift('checkin'); return; }
      if (act === 'shift-out') { doShift('checkout'); return; }
      if (act === 'assistants') { show(screenAssistants); return; }
      if (act === 'more-devices') { show(SM.screenDevices); return; }
      if (act === 'more-announcements') { show(SM.screenAnnouncements); return; }
      if (act === 'more-parents') { show(SM.screenParents); return; }
      if (act === 'more-settings') { show(SM.screenSettings); return; }
      if (act === 'more-publishing') { show(SM.screenPublishing); return; }
      if (act === 'device-approve') { SM.approveDevice(id); return; }
      if (act === 'device-revoke') { SM.revokeDevice(id); return; }
      if (act === 'device-update') { SM.askUpdate(id); return; }
      if (act === 'ann-new') { SM.openAnnouncementForm(null); return; }
      if (act === 'ann-edit') { SM.openAnnouncementEdit(id); return; }
      if (act === 'ann-save') { SM.saveAnnouncement(id); return; }
      if (act === 'ann-stop') { SM.stopAnnouncement(id); return; }
      if (act === 'ann-readers') { SM.openReaders(id); return; }
      if (act === 'parent-new-account') { SM.openAccountForm(); return; }
      if (act === 'parent-new-link') { SM.openLinkForm(); return; }
      if (act === 'parent-save-account') { SM.saveAccount(); return; }
      if (act === 'parent-save-link') { SM.saveLink(); return; }
      if (act === 'parent-unlink') { SM.unlinkParent(id); return; }
      if (act === 'settings-save') { SM.saveSettings(); return; }
      if (act === 'stage-add') { SM.addStage(); return; }
      if (act === 'stage-delete') { SM.deleteStage(id); return; }
      if (act === 'assistant') { openAssistant(id); return; }
    });
  }

  // Answer from the native card scanner (MainActivity -> window.onNativeScan).
  window.onNativeScan = function (result) {
    if (!result) { return; }
    if (result.error === 'permission') {
      toast('التطبيق محتاج إذن الكاميرا. اسمح بالكاميرا من إعدادات الموبايل وجرّب تاني.');
      return;
    }
    if (result.error) { toast('الكاميرا مش متاحة على الجهاز، اكتب الكود بإيدك'); return; }
    if (result.cancelled || !result.code) { return; }
    if (state.scanTarget === 'server') {
      state.scanTarget = '';
      var address = ServerAddr.fromCode(result.code);
      if (!address) { toast('الكود ده مش كود سيرفر'); return; }
      // A scanned code is checked the same way a typed one is: it is only kept
      // when a center's server answers there.
      SM.saveServer(address, function (saved) {
        if ($('server-input')) { $('server-input').value = saved; }
        paintServerShown();
        toast('عنوان السيرفر اتحفظ: ' + saved);
        if (state.afterServerSave) { state.afterServerSave(saved); }
      });
      return;
    }
    var input = $('scan-code') || $('pay-code');
    if (!input || !state.scanSubmit) { return; }   // not on a screen that takes a card
    input.value = String(result.code);
    state.scanSubmit();
  };

  SM.signOut = signOut;
  SM.wire = wire;
})(window.SM = window.SM || {});
