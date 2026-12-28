/* Safari 9 stores the start page and all named resources in Application Cache.
   Recent browsers instead install the worker scoped to this directory. */
(function (win, doc) {
  'use strict';
  var label = doc.getElementById('status'), detail = doc.getElementById('detail');
  var button = doc.getElementById('update'), nav = win.navigator;
  var cache, ready = false, manual = false;
  var done = '九部經文共 99 卷及注音都已儲存，可離線閱讀。';
  var failed = '離線儲存尚未完成。請保持連線，確認裝置有可用空間，再試一次。';
  function paint(text, info, busy, apply) {
    label.textContent = text;
    label.parentNode.className = ready ? 'status ready' : 'status';
    detail.textContent = info;
    button.disabled = busy;
    button.textContent = apply ? '套用更新' : busy ? '處理中…' : ready ? '檢查更新' : '重試下載';
  }
  function success() {
    ready = true;
    paint('可離線閱讀', (manual ? '已是最新版本。' : '') + done, false);
    manual = false;
  }
  function error() {
    paint(ready ? '可離線閱讀' : '尚未離線', ready ?
      (manual ? '未能檢查更新，請連線後再試。' : '') + done : failed, false);
    manual = false;
  }
  function available() {
    ready = true;
    paint('可套用更新', '已下載新版。套用時會重新開啟，保留本機進度與設定。', false, true);
  }
  function download(event) {
    var pct = event && event.total ? ' ' + Math.floor(100 * event.loaded / event.total) + '%' : '';
    paint(ready ? '更新中' : '儲存中' + pct, (ready ? '正在下載更新。' : '正在儲存九部經文與注音。') +
      '請保持連線，完成前不要關閉。' + pct, true);
  }
  function reload() {
    win.location.reload();
  }
  function legacy() {
    ready = cache.status === cache.IDLE || cache.status === cache.UPDATEREADY;
    cache.addEventListener('cached', success, false);
    cache.addEventListener('noupdate', success, false);
    cache.addEventListener('downloading', download, false);
    cache.addEventListener('progress', download, false);
    cache.addEventListener('updateready', available, false);
    cache.addEventListener('error', function () {
      if (cache.status === cache.IDLE) ready = true;
      error();
    }, false);
    cache.addEventListener('obsolete', function () { ready = false; error(); }, false);
    button.onclick = function () {
      if (cache.status === cache.UPDATEREADY) {
        try { cache.swapCache(); } catch (ignore) {}
        reload();
      } else if (cache.status === cache.UNCACHED || cache.status === cache.OBSOLETE) reload();
      else {
        manual = true;
        paint('檢查中', '正在檢查更新，請稍候。', true);
        try { cache.update(); } catch (ignore) { error(); }
      }
    };
    if (cache.status === cache.UPDATEREADY) available();
    else if (ready) success();
    else download();
    // On fast failures (including private browsing) the event can precede this script.
    win.setTimeout(function () {
      if (cache.status === cache.UNCACHED || cache.status === cache.OBSOLETE) error();
      else if (cache.status === cache.IDLE && !ready) success();
    }, 2500);
  }
  function worker() {
    var store = nav.serviceWorker, registration;
    function apply() {
      var waiting = registration && registration.waiting;
      if (!waiting) return reload();
      paint('更新中', '正在套用更新。', true);
      store.addEventListener('controllerchange', reload, false);
      waiting.postMessage('apply');
    }
    function check() {
      if (!registration) return reload();
      if (registration.waiting) return apply();
      manual = true;
      paint('檢查中', '正在檢查更新，請稍候。', true);
      registration.update().then(function () {
        if (registration.waiting) available();
        else if (!registration.installing) {
          if (registration.active) success();
          else error();
        }
      }, error);
    }
    function watch(sw) {
      if (!sw) return;
      download();
      sw.addEventListener('statechange', function () {
        if (sw.state === 'activated') success();
        if (sw.state === 'installed' && registration.active) available();
        if (sw.state === 'redundant') error();
      }, false);
    }
    button.onclick = check;
    download();
    store.register('sw.js', { scope: './' }).then(function (reg) {
      registration = reg;
      ready = !!reg.active;
      reg.addEventListener('updatefound', function () { watch(reg.installing); }, false);
      if (reg.waiting && reg.active) available();
      else if (reg.installing) watch(reg.installing);
      else if (reg.active) success();
      else if (reg.waiting) watch(reg.waiting);
      else error();
    }, error);
  }
  try { cache = win.applicationCache; } catch (ignore) {}
  if (cache && (!nav.serviceWorker || cache.status !== cache.UNCACHED)) legacy();
  else if (nav.serviceWorker) worker();
  else {
    paint('僅限連線', '這個瀏覽器無法安裝離線經文。請以 Safari 開啟，並關閉私密瀏覽。', false);
    button.style.display = 'none';
  }
}(window, document));
