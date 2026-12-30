#!/usr/bin/env bash
# End-to-end check of the management API against the running server.
set -uo pipefail
BASE=http://127.0.0.1:8000
PASS=0; FAIL=0

say() { printf '\n== %s\n' "$*"; }
ok() { PASS=$((PASS+1)); printf 'ok   %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf 'FAIL %s\n' "$*"; }

check() { # check <description> <actual> <expected>
  if [ "$2" = "$3" ]; then ok "$1 ($2)"; else bad "$1 — got [$2] want [$3]"; fi
}

say "no token is refused"
code=$(curl -s -o /dev/null -w '%{http_code}' $BASE/api/manage/home/)
check "GET /api/manage/home/ without a token" "$code" "401"

say "manager signs in"
LOGIN=$(curl -s -X POST $BASE/api/manage/login/ -H 'Content-Type: application/json' \
  -d '{"username":"manager","password":"Manager!2026"}')
TOKEN=$(printf '%s' "$LOGIN" | jq -r .token)
check "token issued" "$([ ${#TOKEN} -gt 20 ] && echo yes || echo no)" "yes"
check "manager name" "$(printf '%s' "$LOGIN" | jq -r .manager.name)" "خالد الموجي"
auth() { printf 'Authorization: Bearer %s' "$TOKEN"; }

say "dashboard"
DASH=$(curl -s $BASE/api/manage/home/ -H "$(auth)")
printf '%s' "$DASH" | jq -c '{month: .month.label, revenue: .revenue.label, expenses: .expenses.label, net: .net.label, counts}'
check "students counted" "$(printf '%s' "$DASH" | jq -r .counts.students)" "14"
check "today's groups listed" "$(printf '%s' "$DASH" | jq -r '.groups | length > 0')" "true"

say "groups"
GLIST=$(curl -s $BASE/api/manage/groups/ -H "$(auth)")
GID=$(printf '%s' "$GLIST" | jq -r '.groups[0].id')
check "group count" "$(printf '%s' "$GLIST" | jq -r '.groups | length')" "4"
SHEET=$(curl -s $BASE/api/manage/groups/$GID/ -H "$(auth)")
printf '%s' "$SHEET" | jq -c '{group: .group.name, stats, first_row: (.rows[0] | {name, code, status, paid, remaining})}'

say "scan a card"
SID_UNMARKED=$(printf '%s' "$SHEET" | jq -r '[.rows[] | select(.status == "")][0].id')
SCODE_UNMARKED=$(printf '%s' "$SHEET" | jq -r '[.rows[] | select(.status == "")][0].code')
if [ "$SID_UNMARKED" != "null" ] && [ -n "$SCODE_UNMARKED" ]; then
  SCAN=$(curl -s -X POST $BASE/api/manage/attendance/scan/ -H "$(auth)" -H 'Content-Type: application/json' \
    -d "{\"code\":\"$SCODE_UNMARKED\"}")
  check "scan status" "$(printf '%s' "$SCAN" | jq -r .status)" "ok"
  check "scan names the student" "$(printf '%s' "$SCAN" | jq -r '.student.code')" "$SCODE_UNMARKED"
  AGAIN=$(curl -s -X POST $BASE/api/manage/attendance/scan/ -H "$(auth)" -H 'Content-Type: application/json' \
    -d "{\"code\":\"$SCODE_UNMARKED\"}")
  check "second scan says already" "$(printf '%s' "$AGAIN" | jq -r .status)" "already"
else
  echo "   (no unmarked student in this group, skipping scan)"
fi

say "mark a student by roster"
# Pick a student who still has no record for today, so the mark is a real write.
SHEET2=$(curl -s $BASE/api/manage/groups/$GID/ -H "$(auth)")
SID_OPEN=$(printf '%s' "$SHEET2" | jq -r '[.rows[] | select(.status == "")][0].id')
MARK=$(curl -s -X POST $BASE/api/manage/groups/$GID/mark/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d "{\"student_id\":$SID_OPEN,\"status\":\"makeup\"}")
check "makeup recorded on a fresh student" "$(printf '%s' "$MARK" | jq -r '.row.status')" "makeup"
check "mark reports the group stats" "$(printf '%s' "$MARK" | jq -r '.stats.total > 0')" "true"
# Marking the same student again must not write a second record.
REPEAT=$(curl -s -X POST $BASE/api/manage/groups/$GID/mark/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d "{\"student_id\":$SID_OPEN,\"status\":\"present\"}")
check "a repeat mark does not create a second record" "$(printf '%s' "$REPEAT" | jq -r '.created')" "false"
check "the existing record is left as it was" "$(printf '%s' "$REPEAT" | jq -r '.row.status')" "makeup"
BAD=$(curl -s -o /dev/null -w '%{http_code}' -X POST $BASE/api/manage/groups/$GID/mark/ -H "$(auth)" \
  -H 'Content-Type: application/json' -d '{"student_id":999999}')
check "an unknown student is refused" "$BAD" "404"

say "students: search, create, edit"
SEARCH=$(curl -s "$BASE/api/manage/students/?q=1003" -H "$(auth)")
check "search by code finds one" "$(printf '%s' "$SEARCH" | jq -r '.rows | length')" "1"
NEW=$(curl -s -X POST $BASE/api/manage/students/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d '{"name":"طالب اختبار E2E","group_id":'"$GID"',"pay_type":"month","monthly_fee":"350"}')
NEWID=$(printf '%s' "$NEW" | jq -r .student.id)
check "created student" "$(printf '%s' "$NEW" | jq -r '.student.name')" "طالب اختبار E2E"
check "auto code assigned" "$(printf '%s' "$NEW" | jq -r '.student.code')" "1015"
EDIT=$(curl -s -X POST $BASE/api/manage/students/$NEWID/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d '{"name":"طالب اختبار E2E (معدّل)","phone":"01000000999"}')
check "edited student" "$(printf '%s' "$EDIT" | jq -r '.student.name')" "طالب اختبار E2E (معدّل)"
DUP=$(curl -s -o /dev/null -w '%{http_code}' -X POST $BASE/api/manage/students/ -H "$(auth)" \
  -H 'Content-Type: application/json' -d '{"name":"مكرر","code":"1001"}')
check "duplicate code refused" "$DUP" "400"

say "payments"
BEFORE=$(curl -s $BASE/api/manage/payments/ -H "$(auth)")
printf '%s' "$BEFORE" | jq -c '{month: .month.label, collected: .collected.label, expenses: .expenses.label, net: .net.label, unpaid: .unpaid_count}'
PAYID=$(printf '%s' "$BEFORE" | jq -r '.unpaid[0].id')
PAYNAME=$(printf '%s' "$BEFORE" | jq -r '.unpaid[0].name')
COLLECT=$(curl -s -X POST $BASE/api/manage/payments/collect/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d "{\"student_id\":$PAYID}")
check "collected for $PAYNAME" "$(printf '%s' "$COLLECT" | jq -r '.student.paid')" "true"
AFTER=$(curl -s $BASE/api/manage/payments/ -H "$(auth)")
check "unpaid count dropped by one" "$(printf '%s' "$AFTER" | jq -r .unpaid_count)" \
  "$(( $(printf '%s' "$BEFORE" | jq -r .unpaid_count) - 1 ))"
ADD=$(curl -s -X POST $BASE/api/manage/payments/add/ -H "$(auth)" -H 'Content-Type: application/json' \
  -d "{\"student_id\":$NEWID,\"amount\":\"120\",\"kind\":\"other\",\"note\":\"كتاب E2E\"}")
check "manual payment recorded" "$(printf '%s' "$ADD" | jq -r '.payment.amount.value')" "120.00"

say "reports"
REPORTS=$(curl -s $BASE/api/manage/reports/ -H "$(auth)")
printf '%s' "$REPORTS" | jq -c '{month: .month.label, revenue: .revenue.total.label, expenses: .expenses.total.label, net: .net.label, rate: .attendance_rate, groups: (.groups|length), teachers: (.teachers|length)}'

say "a student token cannot use the management API"
SLOGIN=$(curl -s -X POST $BASE/api/login/ -H 'Content-Type: application/json' \
  -d "{\"code\":\"1001\",\"password\":\"${DEMO_PASSWORD:?set DEMO_PASSWORD to the demo student password shown on the accounts screen}\"}")
STOKEN=$(printf '%s' "$SLOGIN" | jq -r .token)
check "student signed in to their own app" "$([ ${#STOKEN} -gt 20 ] && echo yes || echo no)" "yes"
SCODE=$(curl -s -o /dev/null -w '%{http_code}' $BASE/api/manage/home/ -H "Authorization: Bearer $STOKEN")
check "student token on /api/manage/home/" "$SCODE" "403"
SCODE2=$(curl -s -o /dev/null -w '%{http_code}' -X POST $BASE/api/manage/students/ \
  -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' -d '{"name":"تسلل"}')
check "student token cannot create a student" "$SCODE2" "403"
check "no student was created by the student token" \
  "$(curl -s "$BASE/api/manage/students/?q=تسلل" -H "$(auth)" | jq -r '.rows | length')" "0"

say "the student app still works after the shared-code refactor"
STUDENT_HOME=$(curl -s $BASE/api/home/ -H "Authorization: Bearer $STOKEN")
check "student home still answers" "$(printf '%s' "$STUDENT_HOME" | jq -r '.center.name')" "أكاديمية النيل التعليمية"

printf '\n----\n%d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
