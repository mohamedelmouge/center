/* الحالة المشتركة ومفاتيح التخزين — بتحمّل قبل أي شاشة. */
(function (SM) {
  'use strict';

  SM.APP_ID = (typeof APP_ID === 'string') ? APP_ID : 'student';

  SM.KEY_SERVER = 'sm.server';
  SM.KEY_TOKEN = 'sm.token';
  SM.KEY_STUDENT = 'sm.student';
  SM.KEY_CENTER = 'sm.center';

  SM.state = {
    server: '', token: '', code: '', student: null, center: null, tab: 'home',
    role: 'student', teacher: null, teacherLogin: false
  };

})(window.SM = window.SM || {});
