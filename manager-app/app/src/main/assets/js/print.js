/* الطبع من الموبايل.
   السيرفر بيرسم الصفحة (PDF) بس، والموبايل هو اللي بيبعتها للطابعة لأن الطابعة
   على شبكة السنتر مش على الإنترنت. لو الجهاز مش أندرويد، بنقول للمستخدم كده
   بدل ما نوعد بحاجة مش هتحصل. */
(function (SM) {
  'use strict';

  var state = SM.state;

  function nativePrinter() {
    return (window.AndroidApp && typeof window.AndroidApp.printPdf === 'function') ? window.AndroidApp : null;
  }

  function choosePrinter(printers) {
    if (!printers || !printers.length) { return null; }
    var wanted = state.printKind || '';
    for (var i = 0; i < printers.length; i++) {
      if (wanted && printers[i].document_type === wanted) { return printers[i]; }
    }
    for (var j = 0; j < printers.length; j++) {
      if (printers[j]['default']) { return printers[j]; }
    }
    return printers[0];
  }

  function base64(buffer) {
    var bytes = new Uint8Array(buffer);
    var text = '';
    for (var i = 0; i < bytes.length; i += 0x8000) {
      text += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return window.btoa(text);
  }

  function printDocument(kind, id, onDone) {
    var done = onDone || function () {};
    var bridge = nativePrinter();
    if (!bridge) {
      SM.toast('الطبع من الموبايل بس: التطبيق بيبعت الملف للطابعة على نفس الشبكة.');
      done(false);
      return;
    }
    SM.api('/api/manage/print/jobs/', { method: 'POST', body: { kind: kind, id: id } }, function (err, status, data) {
      if (err || status !== 200 || !data || !data.job) {
        SM.toast('مش قادر أجهز المستند للطبع');
        done(false);
        return;
      }
      var printer = choosePrinter(data.printers);
      if (!printer) {
        SM.toast('مفيش طابعة متظبطة. ضيفها من الإعدادات على المتصفح.');
        done(false);
        return;
      }
      SM.api('/api/manage/print/jobs/' + data.job + '/file/', { binary: true }, function (fileError, fileStatus, buffer) {
        if (fileError || fileStatus !== 200 || !buffer) {
          SM.toast('مش قادر أنزّل المستند');
          done(false);
          return;
        }
        var answer;
        try {
          answer = bridge.printPdf(base64(buffer), printer.host, printer.port, printer.protocol,
            printer.path || '/ipp/print', data.title || '');
        } catch (problem) {
          answer = 'الطبع فشل: ' + problem.message;
        }
        var ok = answer === 'ok';
        SM.api('/api/manage/print/jobs/' + data.job + '/result/', {
          method: 'POST', body: { ok: ok, error: ok ? '' : String(answer || '') }
        }, function () {
          SM.toast(ok ? 'اتبعتت للطابعة' : ('الطبع فشل: ' + answer));
          done(ok);
        });
      });
    });
  }

  SM.printDocument = printDocument;
})(window.SM = window.SM || {});
