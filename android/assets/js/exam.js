/* exam */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var score = function () { return SM.score.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  var LABELS = { new: 'لسه مابدأش', open: 'شغّال', submitted: 'اتسلّم', graded: 'اتصحح' };
  var TONES = { new: 'neutral', open: 'warn', submitted: 'neutral', graded: 'ok' };
  var KINDS = { mcq: 'اختيار من متعدد', true_false: 'صح أو خطأ', short: 'إجابة قصيرة' };

  // ------------------------------------------------------------------ list
  function examRow(item) {
    var action = item.state === 'new'
      ? '<button class="btn small primary" type="button" data-act="exam-open" data-id="' + esc(item.id) + '">ابدأ</button>'
      : item.state === 'open'
        ? '<button class="btn small primary" type="button" data-act="exam-open" data-id="' + esc(item.id) + '">كمّل</button>'
        : '<span class="badge ok">' + esc(score(item.score)) + '</span>';
    return '<div class="row"><div class="main">' +
      '<div class="title">' + esc(item.title) + '</div>' +
      '<div class="sub">' + esc(item.questions) + ' سؤال • ' + esc(item.total) + ' درجة' +
      (item.duration_minutes ? ' • ' + esc(item.duration_minutes) + ' دقيقة' : '') + '</div>' +
      '<div class="meta" style="display:flex;gap:5px;margin-top:4px">' +
      '<span class="badge ' + (TONES[item.state] || 'neutral') + '">' + esc(LABELS[item.state] || item.state) + '</span>' +
      (item.open ? '' : '<span class="badge neutral">مقفول</span>') + '</div></div>' +
      '<div class="side">' + action + '</div></div>';
  }

  function renderExams(data) {
    var rows = data.rows || [];
    var head = '<div class="card" style="padding:10px 12px"><div class="chips" style="margin:0">' +
      '<span class="chip accent">' + esc(count(rows.length, 'امتحان واحد', 'امتحانين', 'امتحانات', 'امتحان')) + '</span></div>' +
      '<p class="small muted" style="margin:8px 0 0">الوقت بيتحسب على السيرفر. لو قفلت التطبيق وفتحته تاني، إجاباتك اللي اتحفظت بترجع زي ما هي.</p></div>';
    setView(head + '<div class="card"><div class="rows">' +
      (rows.length ? rows.map(examRow).join('') : empty('مفيش امتحانات ليك دلوقتي')) + '</div></div>');
  }

  // --------------------------------------------------------------- the sitting
  function openExam(id) {
    setView('<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>');
    api('/api/exams/' + id + '/start/', { method: 'POST', body: {} }, function (err, status, data) {
      if (err) { toast('مش قادر أوصل للسيرفر'); return; }
      if (status !== 200 || !data) { toast((data && data.error) || 'الامتحان مش متاح دلوقتي'); return; }
      state.exam = {
        id: Number(id),
        questions: data.questions || [],
        index: firstUnanswered(data.questions || []),
        secondsLeft: data.seconds_left || 0,
        status: data.status
      };
      if (state.exam.status !== 'open') { showResult(data); return; }
      paintQuestion();
      startClock();
    });
  }

  function firstUnanswered(questions) {
    for (var i = 0; i < questions.length; i++) {
      if (!questions[i].given) { return i; }
    }
    return 0;
  }

  function clockText(seconds) {
    var left = Math.max(0, Number(seconds) || 0);
    var minutes = Math.floor(left / 60);
    var rest = left % 60;
    return minutes + ':' + (rest < 10 ? '0' : '') + rest;
  }

  function startClock() {
    stopClock();
    state.examTimer = setInterval(function () {
      if (!state.exam) { return stopClock(); }
      state.exam.secondsLeft = Math.max(0, state.exam.secondsLeft - 1);
      var box = $('exam-clock');
      if (box) { box.textContent = clockText(state.exam.secondsLeft); }
      if (state.exam.secondsLeft === 0) { stopClock(); submitExam(true); }
    }, 1000);
  }

  function stopClock() {
    if (state.examTimer) { clearInterval(state.examTimer); state.examTimer = null; }
  }

  function answerInput(question) {
    var given = question.given || '';
    if (question.kind === 'short') {
      return '<textarea id="exam-answer" rows="3" maxlength="400" placeholder="اكتب إجابتك">' + esc(given) + '</textarea>';
    }
    var choices = question.kind === 'true_false' ? ['صح', 'غلط'] : (question.choices || []);
    return '<div class="choices">' + choices.map(function (choice) {
      var checked = String(given) === String(choice) ? ' checked' : '';
      return '<label class="choice"><input type="radio" name="exam-choice" value="' + esc(choice) + '"' + checked + '>' +
        '<span>' + esc(choice) + '</span></label>';
    }).join('') + '</div>';
  }

  function paintQuestion() {
    var exam = state.exam;
    var question = exam.questions[exam.index];
    if (!question) { return; }
    var saved = exam.questions.filter(function (row) { return !!row.given; }).length;
    var html = '<div class="card" style="padding:10px 12px;position:sticky;top:0;z-index:2">' +
      '<div class="chips" style="margin:0">' +
      '<span class="chip accent">سؤال ' + esc(exam.index + 1) + ' من ' + esc(exam.questions.length) + '</span>' +
      '<span class="chip">محفوظ ' + esc(saved) + '</span>' +
      '<span class="chip" id="exam-clock" dir="ltr">' + esc(clockText(exam.secondsLeft)) + '</span></div></div>';
    html += '<div class="card"><div class="stack">' +
      '<div class="small muted">' + esc(KINDS[question.kind] || '') + ' • ' + esc(question.points) + ' درجة</div>' +
      '<div class="title" style="font-size:15px;line-height:1.7">' + esc(question.text) + '</div>' +
      answerInput(question) +
      '<div class="pill-row">' +
      '<button class="btn small" type="button" data-act="exam-prev"' + (exam.index === 0 ? ' disabled' : '') + '>السابق</button>' +
      '<button class="btn small" type="button" data-act="exam-next"' + (exam.index >= exam.questions.length - 1 ? ' disabled' : '') + '>التالي</button>' +
      '<button class="btn small primary" type="button" data-act="exam-submit">سلّم</button>' +
      '</div></div></div>';
    setView(html);
    bindAnswer();
  }

  // Every change saves at once; the server answers with the time it has left,
  // which is the clock this screen counts down from.
  function bindAnswer() {
    var exam = state.exam;
    var question = exam.questions[exam.index];
    if (!question) { return; }
    var save = function (value) {
      api('/api/exams/' + exam.id + '/answer/', {
        method: 'POST', body: { question: question.id, given: value }
      }, function (err, status, data) {
        if (err) { toast('مش قادر أحفظ. جرّب تاني.'); return; }
        if (status !== 200 || !data) { toast((data && data.error) || 'الإجابة ماحفظتش'); return; }
        question.given = value;
        if (typeof data.seconds_left === 'number') { exam.secondsLeft = data.seconds_left; }
        var saved = exam.questions.filter(function (row) { return !!row.given; }).length;
        var chip = document.querySelectorAll('#view .chip')[1];
        if (chip) { chip.textContent = 'محفوظ ' + saved; }
      });
    };
    var radios = document.querySelectorAll('#view input[name="exam-choice"]');
    for (var i = 0; i < radios.length; i++) {
      radios[i].onchange = function () { save(this.value); };
    }
    var box = $('exam-answer');
    if (box) {
      var timer = null;
      box.oninput = function () {
        var value = box.value;
        if (timer) { clearTimeout(timer); }
        timer = setTimeout(function () { save(value); }, 700);
      };
    }
  }

  function move(delta) {
    var exam = state.exam;
    if (!exam) { return; }
    var next = exam.index + delta;
    if (next < 0 || next >= exam.questions.length) { return; }
    exam.index = next;
    paintQuestion();
  }

  function submitExam(auto) {
    var exam = state.exam;
    if (!exam) { return; }
    if (!auto && !window.confirm('تسليم الامتحان خلاص؟ مش هتقدر تعدّل بعد كده.')) { return; }
    stopClock();
    api('/api/exams/' + exam.id + '/submit/', { method: 'POST', body: {} }, function (err, status, data) {
      if (err) { toast('مش قادر أسلّم. جرّب تاني.'); return; }
      if (status !== 200 || !data) { toast((data && data.error) || 'التسليم ماحصلش'); return; }
      showResult(data);
    });
  }

  function showResult(data) {
    stopClock();
    var score = data.score === null || data.score === undefined ? '—' : data.score;
    var total = data.total === null || data.total === undefined ? '—' : data.total;
    var waiting = data.waiting || 0;
    var html = '<div class="card"><div class="stack" style="text-align:center">' +
      '<div class="stat"><div class="label">درجتك</div><div class="value">' + esc(score) + ' / ' + esc(total) + '</div>' +
      (waiting ? '<div class="hint">' + esc(waiting) + ' إجابة قصيرة مستنية تصحيح المدرس</div>' : '') +
      (data.late ? '<div class="hint">اتسلّم بعد الوقت</div>' : '') + '</div>' +
      '<button class="btn primary" type="button" data-act="exam-done">رجوع للامتحانات</button>' +
      '</div></div>';
    state.exam = null;
    setView(html);
  }

  SM.renderExams = renderExams;
  SM.openExam = openExam;
  SM.submitExam = submitExam;
  SM.examMove = move;
})(window.SM = window.SM || {});
