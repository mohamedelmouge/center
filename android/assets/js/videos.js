/* videos */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var bindGo = function () { return SM.bindGo.apply(this, arguments); };
  var demoBanner = function () { return SM.demoBanner.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };

  // ---------------------------------------------------------------- videos
  // The list is the center's own: he adds a YouTube link in the web portal and
  // it is here the next time the app opens. The video plays in the phone's own
  // YouTube app or browser - nothing is downloaded and nothing is installed.
  function videoCard(item) {
    return '<a class="card" style="display:block;text-decoration:none;color:inherit" href="' + esc(item.url) + '">' +
      (item.thumb
        ? '<img src="' + esc(item.thumb) + '" alt="" style="width:100%;border-radius:10px;display:block" ' +
          'onerror="this.style.display=&quot;none&quot;">'
        : '') +
      '<div style="padding:10px 2px 2px">' +
      '<div style="font-weight:600;font-size:14px">' + esc(item.title) + '</div>' +
      (item.note ? '<div class="sub">' + esc(item.note) + '</div>' : '') +
      '<div class="sub">' + esc((item.date || {}).label || '') + ' • اضغط عشان يفتح في يوتيوب</div>' +
      '</div></a>';
  }

  function renderVideos(data) {
    var rows = data.videos || [];
    $('view').innerHTML = demoBanner(data) +
      '<div class="section"><div class="section-head"><h2>فيديوهات السنتر</h2>' +
      '<button class="btn small" type="button" data-go="home">رجوع</button></div>' +
      '<div class="section-body tight"><div class="rows">' +
      (rows.length ? rows.map(videoCard).join('') : empty('مفيش فيديوهات لسه')) +
      '</div></div></div>';
    bindGo();
  }

  SM.videoCard = videoCard;
  SM.renderVideos = renderVideos;
})(window.SM = window.SM || {});
