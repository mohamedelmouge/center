// The sitting screen: the countdown, the autosave, and the hand-in.
const fs = require('fs');
const path = require('path');

let passed = 0;
const failures = [];
function check(name, ok, extra) {
  if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); }
}

const assets = path.join(__dirname, '..', 'assets');

// A page with just enough in it: the view container, the clock and the answer box.
function makePage() {
  const nodes = {};
  const radios = [];
  return {
    nodes,
    radios,
    document: {
      getElementById: id => nodes[id] || null,
      querySelectorAll: selector => (selector.indexOf('exam-choice') > -1 ? radios : []),
      createElement: () => ({ style: {}, appendChild() {} }),
      body: { appendChild() {} },
      addEventListener() {}
    }
  };
}

function load(page, calls) {
  const window = { localStorage: { getItem: () => null, setItem() {}, removeItem() {} } };
  window.window = window;
  window.SM = {
    state: {},
    read: () => null,
    store() {},
    $: id => page.nodes[id] || null,
    esc: value => String(value === null || value === undefined ? '' : value),
    count: n => String(n),
    score: value => String(value === null || value === undefined ? '' : value),
    empty: text => text,
    setView(html) { window.__view = html; },
    toast(text) { window.__toast = text; },
    api(url, options, done) { calls.push({ url, body: options && options.body }); window.__lastDone = done; }
  };
  global.window = window;
  global.document = page.document;
  global.setInterval = fn => { window.__tick = fn; return 1; };
  global.clearInterval = () => { window.__tick = null; };
  new Function('window', 'document', 'setInterval', 'clearInterval',
    fs.readFileSync(path.join(assets, 'js', 'exam.js'), 'utf8'))(
    window, page.document, global.setInterval, global.clearInterval);
  return window;
}

// ------------------------------------------------------------------ the list
{
  const page = makePage();
  const calls = [];
  const window = load(page, calls);
  window.SM.renderExams({ rows: [
    { id: 1, title: 'امتحان الوحدة', questions: 2, total: '3.00', state: 'new', open: true },
    { id: 2, title: 'امتحان قديم', questions: 5, total: '10.00', state: 'graded', score: '7.00', open: false },
  ] });
  check('the list paints both exams', /امتحان الوحدة/.test(window.__view) && /امتحان قديم/.test(window.__view));
  check('a finished exam shows its mark', /7\.00/.test(window.__view));
  check('a new exam offers to start', /data-act="exam-open"/.test(window.__view));
}

// --------------------------------------------------------------- the sitting
{
  const page = makePage();
  const calls = [];
  const window = load(page, calls);
  window.SM.state.server = 'http://x';
  window.SM.state.token = 't';
  window.SM.openExam(7);
  check('starting asks the server', calls[0].url === '/api/exams/7/start/');
  window.__lastDone(null, 200, {
    attempt: 1, status: 'open', seconds_left: 125,
    questions: [
      { id: 11, text: 'سؤال أول', kind: 'mcq', choices: ['3', '4'], points: '2', given: '' },
      { id: 12, text: 'سؤال تاني', kind: 'short', points: '1', given: '' }
    ]
  });
  check('the first question is painted', /سؤال أول/.test(window.__view));
  check('the countdown shows the server time', /2:05/.test(window.__view), window.__view.slice(0, 120));
  check('the progress names the question', /سؤال 1 من 2/.test(window.__view));

  // a choice saves at once
  window.SM.state.exam.questions[0].given = '';
  const radio = { value: '4', set onchange(fn) { this._fn = fn; } };
  page.radios.push(radio);
  // re-paint so bindAnswer sees the fake radio
  window.SM.examMove(0);
  page.radios.push(radio);
  window.SM.examMove(0);
  if (radio._fn) { radio._fn(); }
  const save = calls.filter(call => /\/answer\/$/.test(call.url))[0];
  check('choosing an answer saves it', !!save && save.body.given === '4' && save.body.question === 11);

  // the clock ticks down from the server's number
  window.__tick();
  check('the clock counts down', window.SM.state.exam.secondsLeft === 124, String(window.SM.state.exam.secondsLeft));
}

// ------------------------------------------------------------------ hand-in
{
  const page = makePage();
  const calls = [];
  const window = load(page, calls);
  window.SM.state.exam = { id: 9, questions: [], index: 0, secondsLeft: 3, status: 'open' };
  window.SM.submitExam(true);
  check('handing in posts the submit', calls[0].url === '/api/exams/9/submit/');
  window.__lastDone(null, 200, { submitted: true, status: 'graded', score: '2.00', total: '3.00', waiting: 1 });
  check('the mark comes back to the student', /2\.00/.test(window.__view) && /3\.00/.test(window.__view));
  check('an unmarked short answer is named', /مستنية تصحيح/.test(window.__view));
}

if (failures.length) {
  failures.forEach(f => console.log('FAIL: ' + f));
  console.log(passed + ' passed, ' + failures.length + ' failed');
  process.exit(1);
}
console.log(passed + ' passed, 0 failed');
