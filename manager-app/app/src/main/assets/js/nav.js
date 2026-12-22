/* nav */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var openNotices = function () { return SM.openNotices.apply(this, arguments); };
  var screenAttendance = function () { return SM.screenAttendance.apply(this, arguments); };
  var screenHome = function () { return SM.screenHome.apply(this, arguments); };
  var screenMoney = function () { return SM.screenMoney.apply(this, arguments); };
  var screenReports = function () { return SM.screenReports.apply(this, arguments); };
  var screenStudents = function () { return SM.screenStudents.apply(this, arguments); };
  var setTab = function () { return SM.setTab.apply(this, arguments); };

  // ------------------------------------------------------------- navigation
  function show(screen) {
    SM.history.push(screen);
    screen();
  }

  function refreshCurrent() {
    if (!SM.history.length) { return; }
    SM.history[SM.history.length - 1]();
  }

  function goBack() {
    if (SM.history.length > 1) {
      SM.history.pop();
      SM.history[SM.history.length - 1]();
      return true;
    }
    return false;
  }

  // The Android back button asks this: "back" stays in the app, "exit" closes it.
  window.appBack = function () {
    if ($('shell').hidden) { return 'exit'; }
    return goBack() ? 'back' : 'exit';
  };

  // A counter assistant: attendance and collecting only. The money and reports
  // tabs are taken off his bar, and the server refuses those pages anyway.
  function isAssistant() {
    return !!(state.manager && state.manager.assistant);
  }

  function paintRole() {
    var assistant = isAssistant();
    var buttons = document.querySelectorAll('.tab');
    for (var i = 0; i < buttons.length; i++) {
      var name = buttons[i].getAttribute('data-tab');
      var hidden = assistant && (name === 'money' || name === 'reports');
      buttons[i].hidden = hidden;
      buttons[i].style.display = hidden ? 'none' : '';
    }
    document.body.setAttribute('data-role', assistant ? 'assistant' : 'manager');
  }

  function goTab(tab) {
    if (isAssistant() && (tab === 'money' || tab === 'reports')) { tab = 'home'; }
    if (tab === 'notices') { return openNotices(); }
    setTab(tab);
    SM.history = [];
    if (tab === 'home') { show(screenHome); }
    else if (tab === 'attendance') { show(screenAttendance); }
    else if (tab === 'students') { show(screenStudents); }
    else if (tab === 'money') { show(screenMoney); }
    else { show(screenReports); }
  }

  SM.show = show;
  SM.refreshCurrent = refreshCurrent;
  SM.goBack = goBack;
  SM.isAssistant = isAssistant;
  SM.paintRole = paintRole;
  SM.goTab = goTab;
})(window.SM = window.SM || {});
