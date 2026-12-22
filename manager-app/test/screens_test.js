// Every manager screen file loads, in the order index.html loads them, and the
// shell comes up. The check itself is shared with the student app.
const harness = require('../../shared/web/tests/screens_harness');
harness.report(harness.run({
  appDir: __dirname,
  assets: 'app/src/main/assets',
  screens: ['start', 'showLogin', 'showShell', 'show', 'goTab', 'setTab', 'setView', 'goBack',
    'screenHome', 'screenStudents', 'screenMoney', 'screenReports', 'screenAttendance', 'openGroup',
    'openStudentForm', 'openPaymentForm', 'openNotices', 'renderNotices', 'noticeBadge', 'wire',
    'signOut', 'esc', 'api', 'paintSync', 'runSync', 'scanResultHTML', 'screenAssistants',
    'openAssistant', 'renderGroupSheet'],
  globals: ['Offline', 'Notices', 'ServerAddr', 'AutoSync']
}));
