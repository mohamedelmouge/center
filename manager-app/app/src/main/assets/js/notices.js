/* notices */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var offline = SM.offline;

  // دوال شاشات تانية
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var setTab = function () { return SM.setTab.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };

  // -------------------------------------------------------------------------
  // notifications: numbered, inbox style, only what is new
  // -------------------------------------------------------------------------
  function noticeBadge(count) {
    var tab = document.querySelector('.tab[data-tab="notices"]');
    if (!tab) { return; }
    if (count > 0) { tab.setAttribute('data-badge', count > 9 ? '9+' : String(count)); }
    else { tab.removeAttribute('data-badge'); }
  }

  function renderNotices(feed, offline) {
    var items = feed.items || [];
    var waiting = Notices.unconfirmed(feed);
    var badge = Notices.unread(feed);
    var html = '<div class="card"><div class="card-head"><h2>الإشعارات</h2>' +
      '<span class="muted small">' + (badge ? badge + ' جديد' : 'مفيش جديد') + '</span></div>';
    if (offline) {
      html += '<div class="card-body small muted">مش متصل — دي آخر إشعارات وصلت للموبايل. أي حاجة لسه ما اتأكدتش من السيرفر معلّمة «لسه ما اتأكدش».</div>';
    }
    if (waiting.length) {
      html += '<div class="notice-list">';
      waiting.forEach(function (note) {
        html += '<div class="notice pending"><div class="n-title">' + esc(note.title) + '</div>' +
          '<div class="n-body">' + esc(note.body || '') + '</div>' +
          '<div class="n-meta">لسه ما اتأكدش · ' + esc(String(note.at || '').slice(0, 16).replace('T', ' ')) + '</div></div>';
      });
      html += '</div>';
    }
    if (!items.length && !waiting.length) {
      html += '<div class="empty">مفيش إشعارات لسه</div>';
    } else if (items.length) {
      html += '<div class="notice-list">';
      items.forEach(function (item) {
        var isNew = item.seq > (feed.readUpTo || 0);
        html += '<div class="notice' + (isNew ? ' unread' : '') + '">' +
          '<div class="n-title">' + esc(item.title) + '</div>' +
          '<div class="n-body">' + esc(item.body || '') + '</div>' +
          '<div class="n-meta">#' + item.seq + ' · ' + esc(String(item.at || '').slice(0, 16).replace('T', ' ')) + '</div>' +
          '</div>';
      });
      html += '</div>';
    }
    html += '</div>';
    setView(html);
    noticeBadge(badge);
  }

  function openNotices() {
    setTab('notices');
    var feed = Notices.load();
    renderNotices(feed, false);
    api(Notices.query(feed), {}, function (err, status, data) {
      if (err || status !== 200 || !data || !data.items) {
        var cached = Notices.load();
        renderNotices(cached, true);
        noticeBadge(Notices.unread(cached));
        return;
      }
      var merged = Notices.save(Notices.merge(Notices.load(), data));
      renderNotices(merged, false);
      if (Notices.unread(merged) > 0) {
        var upTo = Notices.newest(merged);
        api('/api/manage/notices/read/', { method: 'POST', body: { up_to: upTo } }, function (e2, s2, d2) {
          if (e2 || s2 !== 200 || !d2) { return; }
          var read = Notices.load();
          read.readUpTo = Math.max(read.readUpTo || 0, d2.read_up_to || 0);
          Notices.save(read);
          noticeBadge(Notices.unread(read));
        });
      }
    });
  }

  SM.noticeBadge = noticeBadge;
  SM.renderNotices = renderNotices;
  SM.openNotices = openNotices;
})(window.SM = window.SM || {});
