(function () {
  var stage = document.getElementById('id_school_stage');
  var grade = document.getElementById('id_school_grade');
  if (!stage || !grade) { return; }
  function sync() {
    var wanted = stage.options[stage.selectedIndex] ? stage.options[stage.selectedIndex].text : '';
    var groups = grade.getElementsByTagName('optgroup');
    for (var i = 0; i < groups.length; i++) {
      var on = !wanted || groups[i].label === wanted;
      groups[i].style.display = on ? '' : 'none';
      groups[i].disabled = !on;
      if (!on) {
        var options = groups[i].getElementsByTagName('option');
        for (var j = 0; j < options.length; j++) { options[j].selected = false; }
      }
    }
  }
  stage.addEventListener('change', sync);
  sync();
})();
