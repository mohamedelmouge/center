// Every student screen file loads, in the order index.html loads them, and the
// shell comes up. The check itself is shared with the manager app.
const harness = require('../../shared/web/tests/screens_harness');
harness.report(harness.run({
  appDir: __dirname,
  assets: 'assets',
  screens: ['boot', 'doLogin', 'signOut', 'showLogin', 'showShell', 'setTab', 'openTab', 'renderHome',
    'renderAttendance', 'renderGrades', 'renderPayments', 'renderCard', 'renderVideos', 'renderExams', 'openExam', 'submitExam', 'examMove', 'bindGo',
    'esc', 'api', 'checkUpdate', 'showUpdateBanner',
    'openCenters', 'closeCenters', 'renderCenters', 'pickCenter',
    'teacherMode', 'doTeacherLogin', 'openTeacher', 'renderTeacher', 'changePassword', 'signOutTeacher',
    'showServerSetup', 'wireServerSetup'],
  globals: ['Offline']
}));
