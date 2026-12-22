(function () {
            function refresh() {
              var rows = document.querySelectorAll('.lesson-row');
              var n = 0;
              for (var i = 0; i < rows.length; i++) {
                var day = rows[i].querySelector('select');
                var time = rows[i].querySelector('input[name$="-time"]');
                var del = rows[i].querySelector('input[name$="-DELETE"]');
                if (del && del.checked) { continue; }
                if (day && day.value && time && time.value) { n++; }
              }
              var box = document.getElementById('lesson-count');
              if (box) { box.textContent = 'عدد الحصص: ' + n; }
            }
            document.addEventListener('change', refresh);
            document.addEventListener('input', refresh);
            refresh();
          })();
