/* student-form */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var ensureGroups = function () { return SM.ensureGroups.apply(this, arguments); };
  var ensureOptions = function () { return SM.ensureOptions.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var goTab = function () { return SM.goTab.apply(this, arguments); };
  var openStudent = function () { return SM.openStudent.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ------------------------------------------------------------- student form
  function openStudentForm(student) {
    show(function () {
      ensureGroups(function (groups) {
        ensureOptions(function (options) { renderStudentForm(student, groups, options); });
      });
    });
  }

  function optionTags(items, selected) {
    return items.map(function (item) {
      return '<option value="' + esc(item.value) + '"' + (item.value === selected ? ' selected' : '') + '>' +
        esc(item.label) + '</option>';
    }).join('');
  }

  function schoolStageOptions(options, selected) {
    var stages = (options && options.school_stages) || [];
    var html = '<option value="">— من غير مرحلة —</option>';
    html += stages.map(function (row) {
      return '<option value="' + esc(row.value) + '"' + (row.value === selected ? ' selected' : '') + '>' +
        esc(row.label) + '</option>';
    }).join('');
    return html;
  }

  function schoolGradeOptions(options, stage, selected) {
    var grades = ((options && options.school_grades) || {})[stage] || [];
    if (!stage) { return '<option value="">اختار المرحلة الأول</option>'; }
    var html = '<option value="">— من غير سنة —</option>';
    html += grades.map(function (row) {
      return '<option value="' + esc(row.value) + '"' + (row.value === selected ? ' selected' : '') + '>' +
        esc(row.label) + '</option>';
    }).join('');
    return html;
  }

  function groupOptions(groups, selectedId) {
    var html = '<option value="">— من غير مجموعة —</option>';
    html += groups.map(function (group) {
      return '<option value="' + esc(group.id) + '"' + (String(group.id) === String(selectedId) ? ' selected' : '') + '>' +
        esc(group.name) + '</option>';
    }).join('');
    return html;
  }

  function subjectChecks(groups, value) {
    var picked = {};
    if (value && value.subjects) {
      value.subjects.forEach(function (row) { picked[String(row.id)] = true; });
    } else if (value && value.group_id) {
      picked[String(value.group_id)] = true;
    }
    if (!groups.length) { return '<div class="sub">مفيش مواد مضافة لسه</div>'; }
    return groups.map(function (group) {
      var id = 'subj-' + group.id;
      return '<label class="check" for="' + id + '" style="display:flex;align-items:center;gap:8px;padding:4px 0">' +
        '<input id="' + id + '" type="checkbox" value="' + esc(group.id) + '"' +
        (picked[String(group.id)] ? ' checked' : '') + '>' +
        '<span>' + esc(group.name) + '</span></label>';
    }).join('');
  }

  function renderStudentForm(student, groups, options) {
    var editing = !!student;
    var value = student || { name: '', code: '', group_id: '', phone: '', guardian_phone: '',
      pay_type: 'month', session_price: { value: '0' }, monthly_fee: { value: '0' }, active: true };
    var html = subHead(editing ? 'تعديل بيانات الطالب' : 'طالب جديد');

    html += '<form class="card form" id="student-form">' +
      '<label class="field"><span class="field-label">اسم الطالب</span>' +
      '<input id="f-name" type="text" value="' + esc(value.name) + '" autocomplete="off"></label>' +

      '<label class="field"><span class="field-label">الكود</span>' +
      '<input id="f-code" type="text" dir="ltr" inputmode="numeric" value="' + esc(value.code) + '" autocomplete="off">' +
      '<span class="field-hint">' + (editing ? 'تقدر تغيّره، بشرط ما يكونش مستخدم لطالب تاني.' : 'سيبه فاضي والتطبيق هياخد الكود اللي بعده.') + '</span></label>' +

      '<label class="field"><span class="field-label">المرحلة الدراسية</span>' +
      '<select id="f-school-stage">' + schoolStageOptions(options, value.school_stage) + '</select></label>' +

      '<label class="field"><span class="field-label">السنة الدراسية</span>' +
      '<select id="f-school-grade">' + schoolGradeOptions(options, value.school_stage, value.school_grade) + '</select>' +
      '<span class="field-hint">اختار المرحلة الأول، والسنة بتظهر جواها.</span></label>' +

      '<label class="field"><span class="field-label">المادة الأساسية</span>' +
      '<select id="f-group">' + groupOptions(groups, value.group_id) + '</select>' +
      '<span class="field-hint">المادة اللي الكارت القديم من غير # بيسجل فيها.</span></label>' +

      '<div class="field"><span class="field-label">المواد اللي بيحضرها</span>' +
      '<div id="f-groups">' + subjectChecks(groups, value) + '</div>' +
      '<span class="field-hint">علّم على كل مادة بيحضرها. المادة الأساسية بتتضاف لوحدها.</span></div>' +

      '<div class="form-2">' +
      '<label class="field"><span class="field-label">موبايل الطالب</span>' +
      '<input id="f-phone" type="tel" dir="ltr" value="' + esc(value.phone) + '" autocomplete="off"></label>' +
      '<label class="field"><span class="field-label">موبايل ولي الأمر</span>' +
      '<input id="f-guardian" type="tel" dir="ltr" value="' + esc(value.guardian_phone) + '" autocomplete="off"></label>' +
      '</div>' +

      '<label class="field"><span class="field-label">نوع الدفع</span>' +
      '<select id="f-pay">' + optionTags(options.pay_types || [], value.pay_type) + '</select></label>' +

      '<div class="form-2">' +
      '<label class="field"><span class="field-label">قيمة الحصة</span>' +
      '<input id="f-session" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' + esc(value.session_price && value.session_price.value) + '"></label>' +
      '<label class="field"><span class="field-label">اشتراك الشهر</span>' +
      '<input id="f-month" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' + esc(value.monthly_fee && value.monthly_fee.value) + '"></label>' +
      '</div>' +

      (editing ? '<label class="field"><span class="field-label">حالة الطالب</span>' +
        '<select id="f-active">' +
        '<option value="1"' + (value.active ? ' selected' : '') + '>نشط</option>' +
        '<option value="0"' + (value.active ? '' : ' selected') + '>موقوف</option>' +
        '</select></label>' : '') +

      (editing ? '<div class="row">' +
        '<button class="btn" type="button" id="print-card">طبع الكارت</button>' +
        '<button class="btn" type="button" id="print-statement">طبع كشف الحساب</button>' +
        '</div>' : '') +
      '<div id="form-error" class="alert bad" hidden></div>' +
      '<button class="btn primary block" type="submit" id="form-save">' + (editing ? 'حفظ التعديلات' : 'إضافة الطالب') + '</button>' +
      '</form>';

    setView(html);

    if (editing && $('print-card')) {
      $('print-card').onclick = function () { SM.printDocument('card', student.id); };
      $('print-statement').onclick = function () { SM.printDocument('statement', student.id); };
    }

    $('student-form').onsubmit = function (event) {
      event.preventDefault();
      var payload = {
        name: String($('f-name').value || '').trim(),
        code: String($('f-code').value || '').trim(),
        group_id: String($('f-group').value || ''),
        phone: String($('f-phone').value || '').trim(),
        guardian_phone: String($('f-guardian').value || '').trim(),
        pay_type: String($('f-pay').value || 'month'),
        school_stage: String(($('f-school-stage') || {}).value || ''),
        school_grade: String(($('f-school-grade') || {}).value || ''),
        session_price: String($('f-session').value || '0'),
        monthly_fee: String($('f-month').value || '0'),
        group_ids: []
      };
      var boxes = document.querySelectorAll('#f-groups input[type=checkbox]');
      for (var i = 0; i < boxes.length; i += 1) {
        if (boxes[i].checked) { payload.group_ids.push(Number(boxes[i].value)); }
      }
      if ($('f-active')) { payload.active = $('f-active').value === '1'; }
      var box = $('form-error');
      if (!payload.name) {
        box.textContent = 'اكتب اسم الطالب';
        box.hidden = false;
        return;
      }
      // A new student must say his stage and year: the class he joins has to be
      // the same stage and year. An older student keeps them optional.
      if (!editing && (!payload.school_stage || !payload.school_grade)) {
        box.textContent = 'اختار المرحلة الدراسية والسنة الدراسية الأول';
        box.hidden = false;
        return;
      }
      box.hidden = true;
      var button = $('form-save');
      button.disabled = true;
      button.textContent = 'بنحفظ...';
      var path = editing ? '/api/manage/students/' + student.id + '/' : '/api/manage/students/';
      send(path, payload, function (code, data) {
        button.disabled = false;
        button.textContent = editing ? 'حفظ التعديلات' : 'إضافة الطالب';
        if ((code === 200 || code === 201) && data && data.ok) {
          SM.groupsCache = null;
          toast(data.message || 'تم الحفظ');
          state.query = '';
          SM.history.pop();          // leave the form
          if (editing) { openStudent(student.id); }
          else { goTab('students'); }
        } else {
          box.textContent = (data && data.error) || 'تعذّر الحفظ';
          box.hidden = false;
        }
      });
    };
  }

  SM.openStudentForm = openStudentForm;
  SM.optionTags = optionTags;
  SM.schoolStageOptions = schoolStageOptions;
  SM.schoolGradeOptions = schoolGradeOptions;
  SM.groupOptions = groupOptions;
  SM.subjectChecks = subjectChecks;
  SM.renderStudentForm = renderStudentForm;
})(window.SM = window.SM || {});
