/* tabs */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var api = function () { return SM.api.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var renderAttendance = function () { return SM.renderAttendance.apply(this, arguments); };
  var renderCard = function () { return SM.renderCard.apply(this, arguments); };
  var renderExams = function () { return SM.renderExams.apply(this, arguments); };
  var renderGrades = function () { return SM.renderGrades.apply(this, arguments); };
  var renderHome = function () { return SM.renderHome.apply(this, arguments); };
  var renderPayments = function () { return SM.renderPayments.apply(this, arguments); };
  var renderVideos = function () { return SM.renderVideos.apply(this, arguments); };
  var setTab = function () { return SM.setTab.apply(this, arguments); };

  // ------------------------------------------------------------------ tabs
  var TABS = {
    home: { path: '/api/home/', render: renderHome },
    videos: { path: '/api/videos/', render: renderVideos },
    attendance: { path: '/api/attendance/', render: renderAttendance },
    grades: { path: '/api/grades/', render: renderGrades },
    exam: { path: '/api/exams/', render: renderExams },
    payments: { path: '/api/payments/', render: renderPayments },
    card: { path: '/api/card/', render: renderCard }
  };

  function openTab(tab) {
    var spec = TABS[tab] || TABS.home;
    setTab(tab);
    load(spec.path, spec.render);
  }

  SM.openTab = openTab;
})(window.SM = window.SM || {});
