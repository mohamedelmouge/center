// The phone's print flow: ask the server for a job, take the PDF, hand it to
// the printer on the local network, report back.
const fs = require('fs');
const path = require('path');
const root = '/tmp/work/new/manager-app/app/src/main/assets';
let failed = 0, passed = 0;
const check = (name, ok, extra) => { if (ok) { passed++; } else { failed++; console.log('FAIL: ' + name + (extra ? ' -> ' + extra : '')); } };

const calls = [];
global.window = global;
global.document = { getElementById: () => null, querySelector: () => null, querySelectorAll: () => [] };
global.localStorage = { _m: {}, getItem(k) { return this._m[k] || null; }, setItem(k, v) { this._m[k] = v; }, removeItem(k) { delete this._m[k]; } };
global.btoa = value => Buffer.from(value, 'binary').toString('base64');
const pdfBytes = Buffer.from('%PDF-1.4 test');
let printed = null;

global.SM = {};
new Function('window', fs.readFileSync(path.join(root, 'shared/http.js'), 'utf8')).call(global, global);
SM.state = { server: 'http://127.0.0.1:8899', token: 't' };
SM.toast = text => calls.push(['toast', text]);
SM.api = (url, options, done) => {
  calls.push(['api', url, options && options.method || 'GET']);
  if (url === '/api/manage/print/jobs/') {
    done(null, 200, { job: 7, title: 'كارت أحمد', printers: [
      { id: 1, name: 'A4', host: '192.168.1.51', port: 631, protocol: 'ipp', path: '/ipp/print', document_type: 'statement', default: false },
      { id: 2, name: 'الكاشير', host: '192.168.1.50', port: 9100, protocol: 'raw', document_type: 'card', default: true }
    ] });
    return;
  }
  if (url === '/api/manage/print/jobs/7/file/') { done(null, 200, pdfBytes.buffer.slice(pdfBytes.byteOffset, pdfBytes.byteOffset + pdfBytes.length)); return; }
  if (url === '/api/manage/print/jobs/7/result/') { calls.push(['result', options.body]); done(null, 200, {}); return; }
  done(null, 404, null);
};
new Function('window', fs.readFileSync(path.join(root, 'js/print.js'), 'utf8')).call(global, global);

check('the print function exists', typeof SM.printDocument === 'function');

// without the Android shell it says so instead of pretending
SM.printDocument('card', 1);
check('a browser is told printing is phone-only', calls.some(c => c[0] === 'toast' && String(c[1]).indexOf('الموبايل') >= 0));

// with the shell, the card goes to the printer bound to cards
calls.length = 0;
global.AndroidApp = {
  printPdf(base64, host, port, protocol, printerPath, title) {
    printed = { base64, host, port, protocol, printerPath, title };
    return 'ok';
  }
};
SM.printDocument('card', 1);
check('the job was created', calls.some(c => c[0] === 'api' && c[1] === '/api/manage/print/jobs/'));
check('the file was fetched', calls.some(c => c[0] === 'api' && c[1].indexOf('/file/') > -1));
check('the card went to the card printer', printed && printed.host === '192.168.1.50' && printed.protocol === 'raw', JSON.stringify(printed));
check('the pdf arrived as base64', printed && Buffer.from(printed.base64, 'base64').toString() === '%PDF-1.4 test');
check('the result was reported', calls.some(c => c[0] === 'result' && c[1].ok === true));

// a failure is reported as a failure
calls.length = 0;
global.AndroidApp.printPdf = () => 'الطابعة مقفولة';
SM.printDocument('card', 1);
check('a printer that refuses is reported', calls.some(c => c[0] === 'result' && c[1].ok === false && c[1].error.indexOf('مقفولة') >= 0));

console.log(passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
