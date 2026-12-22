/* الحالة المشتركة ومفاتيح التخزين — بتحمّل قبل أي شاشة. */
(function (SM) {
  'use strict';

  SM.APP_ID = (typeof APP_ID === 'string') ? APP_ID : 'manager';

  SM.KEY_SERVER = 'sm.server';
  SM.KEY_DEVICE = 'sm.device';
  SM.KEY_TOKEN = 'sm.mtoken';
  SM.KEY_USER = 'sm.muser';
  SM.KEY_MANAGER = 'sm.manager';
  SM.KEY_CENTER = 'sm.center';

  SM.state = {
    server: '',
    token: '',
    username: '',
    manager: null,
    center: null,
    options: null,
    tab: 'home',
    query: '',
    lastScan: null,
    scanQueue: [],
    bulkMode: false,
    lastScanCode: '',
    scanSubmit: null,
    online: true
  };

  SM.history = [];
  SM.groupsCache = null;
})(window.SM = window.SM || {});
