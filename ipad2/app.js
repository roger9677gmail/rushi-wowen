/* iPad 2 / iOS 9: keep all code loaded by the page ES5-compatible. */
(function (win, doc, reader) {
  'use strict';
  function el(id) { return doc.getElementById(id); }
  function show(id, visible) {
    el(id).classList[visible ? 'remove' : 'add']('hide');
  }
  function escape(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function icon(path, size) {
    return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7">' + path + '</svg>';
  }
  var gear = icon('<path d="M10 2h4l.65 2.8 2.2 1.3 2.7-.85 2 3.5-2.05 2V13l2.05 2.25-2 3.5-2.7-.85-2.2 1.3L14 22h-4l-.65-2.8-2.2-1.3-2.7.85-2-3.5L4.5 13v-2.25l-2.05-2 2-3.5 2.7.85 2.2-1.3Z"/><circle cx="12" cy="12" r="3.25"/>', 24);
  var playIcon = icon('<path d="M6 3 20 12 6 21Z" fill="currentColor"/>', 17);
  var pauseIcon = icon('<path d="M8 5v14M16 5v14" stroke-width="4"/>', 17);
  var gears = doc.querySelectorAll('.gear');
  gears[0].innerHTML = gears[1].innerHTML = gear;
  doc.querySelector('.focus-toggle').innerHTML = icon('<path d="M9 4H4v5M15 4h5v5M9 20H4v-5m11 5h5v-5"/>', 25);

  var key = 'sutra.ipad2.1', saved = {}, saveTimer, toastTimer, writeError = false;
  var data, current, vn, sectionLine, length, playing = false, requestId = 0, previousButton;
  try { saved = JSON.parse(win.localStorage.getItem(key)) || {}; } catch (ignore) {}
  var visits = saved.visits || {}, prefs = saved.prefs ||
    { size: 32, vertical: false, speed: 1, zhuyin: false, continuous: true };
  saved.prefs = prefs;
  saved.visits = visits;
  function notice(message) {
    el('notice').textContent = message;
    show('notice', true);
    win.clearTimeout(toastTimer);
    toastTimer = win.setTimeout(function () { show('notice', false); }, 3600);
  }
  function save() {
    win.clearTimeout(saveTimer);
    saveTimer = 0;
    if (current) {
      visits[current.id].offset = reader.position();
      if (!playing) visits[current.id].mark = reader.bookmark();
    }
    try { win.localStorage.setItem(key, JSON.stringify(saved)); }
    catch (ignore) {
      if (!writeError) notice('無法儲存進度，請確認未使用私密瀏覽及裝置空間足夠。');
      writeError = true;
    }
  }
  function later() { if (!saveTimer) saveTimer = win.setTimeout(save, 1800); }
  function getJSON(path, done, failed) {
    var xhr = new XMLHttpRequest(), finished = false;
    function error() {
      if (finished) return;
      finished = true;
      failed();
    }
    xhr.open('GET', path, true);
    xhr.timeout = 25000;
    xhr.onload = function () {
      var parsed;
      if (xhr.status !== 200) return error();
      try { parsed = JSON.parse(xhr.responseText); } catch (ignore) { return error(); }
      finished = true;
      done(parsed);
    };
    xhr.onerror = xhr.onabort = xhr.ontimeout = error;
    xhr.send();
  }
  function selectBook(id) {
    for (var i = 0; i < data.books.length; i++) {
      if (data.books[i].id === id) return data.books[i];
    }
    return data.books[0];
  }
  function locationText(book, visit) {
    var name = book.volumes[visit.volume].name;
    return (name ? name + '　' : '') + visit.percent + '%';
  }
  function library() {
    var last = selectBook(saved.last), mark = visits[last.id];
    var seals = ['金剛經','藥師經','彌陀經','普門品','行願品','地藏經','法華經','華嚴經','金光明'];
    var group = '', html = '';
    el('place').textContent = mark ? '上次讀誦　' + locationText(last, mark) : '四合經　·　第一部';
    el('last').textContent = last.shortTitle;
    el('start').innerHTML = playIcon + (mark && !mark.finished ? '繼續讀誦' : '開始讀誦');
    el('start').disabled = false;
    data.books.forEach(function (b, index) {
      if (b.group !== group) {
        html += (group ? '</div></section>' : '') + '<section class="group"><h2>' + b.group + '</h2><div class="grid">';
        group = b.group;
      }
      var v = visits[b.id], subtitle = b.volumes.length === 1 ?
        ({medicine: '玄奘譯', samantabhadra: '般若譯'}[b.id] || '鳩摩羅什譯') : '全 ' + b.volumes.length + ' 卷';
      html += '<div class="item"><button class="book" data-action="open" data-id="' + b.id + '">' +
        '<span class="spine s' + index + '" aria-hidden="true"><i>' + seals[index] + '</i></span>' +
        '<strong>' + escape(b.shortTitle).replace('本願功德經', '<span>本願功德經</span>') + '</strong>' +
        (v ? '<small class="active">' + (v.finished ? '已讀完' : '續讀　' + locationText(b, v)) :
          '<small>' + escape(subtitle)) + '</small></button></div>';
    });
    el('books').innerHTML = html + '</div></section>';
  }
  function boot() {
    getJSON('data/index.json', function (index) {
      data = index;
      library();
    }, function () {
      el('last').textContent = '尚未取得經藏';
      el('start').disabled = false;
      el('start').textContent = '重新載入';
      el('place').textContent = '請連線後再試';
    });
  }
  function chapterAt(volume, line) {
    var list = volume.chapters;
    for (var i = list.length - 1; i >= 0; i--) if (list[i].line <= line) return list[i];
    return null;
  }
  function progress(offset, total, line) {
    var volume = current.volumes[vn], part = chapterAt(volume, line);
    var pct = offset === total ? 100 : Math.min(99, Math.round(100 * offset / total));
    length = total;
    sectionLine = line;
    var title = part ? part.title : (volume.name || '本卷進度');
    if (el('chapter').textContent !== title) el('chapter').textContent = title;
    var step = Math.round(1000 * offset / total);
    if (Number(el('progress').value) !== step) el('progress').value = step;
    if (el('percent').textContent !== pct + '%') el('percent').textContent = pct + '%';
    visits[current.id] = { volume: vn, offset: offset, percent: pct,
      finished: pct === 100 && vn + 1 === current.volumes.length };
    later();
  }
  function changePlay(value) {
    playing = value;
    el('play').setAttribute('aria-pressed', value ? 'true' : 'false');
    el('play').innerHTML = value ? pauseIcon + '暫停' : playIcon + '自動捲動';
    if (!playing) save();
  }
  function toggle() {
    if (playing) reader.pause();
    else if (reader.position() === length && vn + 1 < current.volumes.length) next();
    else reader.play();
  }
  function next() { open(current, vn + 1, 0, true); }
  function end() {
    if (vn + 1 < current.volumes.length && prefs.continuous) next();
    else notice(vn + 1 < current.volumes.length ? '本卷圓滿。點自動捲動可讀下一卷。' : '讀誦圓滿');
  }
  function open(book, index, offset, start, line, mark) {
    var id = ++requestId, volume = book.volumes[index];
    if (current) reader.pause();
    getJSON(volume.file, function (rows) {
      if (id !== requestId) return;
      if (rows.length !== volume.lines) return failed();
      if (line) {
        offset = 0;
        for (var j = 0; j < line; j++) offset += rows[j][0].length;
      }
      if (current) { save(); reader.destroy(); }
      current = book;
      vn = index;
      saved.last = book.id;
      el('title').textContent = current.shortTitle + (volume.name ? '　' + volume.name : '');
      show('home', false);
      show('reading', true);
      reader.mount(rows, data.syllables, prefs, offset, { progress: progress,
        playing: changePlay, end: end, tap: toggle }, mark);
      save();
      changePlay(false);
      if (start && !doc.hidden && el('shade').classList.contains('hide')) reader.play();
    }, failed);
    function failed() {
      if (id === requestId) notice('無法開啟這一卷，請連線後到設定檢查離線儲存。');
    }
  }
  function resume(book, play) {
    var v = visits[book.id];
    if (!v || v.finished) v = {volume: 0, offset: 0};
    if (play && v.percent === 100 && v.volume + 1 < book.volumes.length) {
      v = {volume: v.volume + 1, offset: 0};
    }
    open(book, v.volume, v.offset, play, 0, v.mark);
  }
  function home() {
    requestId++;
    reader.pause();
    save();
    reader.destroy();
    current = null;
    el('reading').classList.remove('focus');
    show('reading', false);
    library();
    show('home', true);
  }
  function sync() {
    el('notes').setAttribute('aria-pressed', prefs.zhuyin ? 'true' : 'false');
    doc.querySelector('[data-action=horizontal]').className = prefs.vertical ? '' : 'on';
    doc.querySelector('[data-action=vertical]').className = prefs.vertical ? 'on' : '';
    el('phonetic').checked = prefs.zhuyin;
    el('continuous').checked = prefs.continuous;
    el('size').value = prefs.size;
    el('scale').textContent = prefs.size;
    el('speed').value = Math.round(prefs.speed * 10);
    el('rate').textContent = prefs.speed.toFixed(1) + ' 倍速';
    el('progress').dir = prefs.vertical ? 'rtl' : 'ltr';
    if (current) reader.configure(prefs);
    later();
  }
  function speed(tenths) {
    prefs.speed = Math.max(2, Math.min(40, tenths)) / 10;
    sync();
  }
  function chapters() {
    var index = Number(el('volume').value), volume = current.volumes[index];
    var selected = index === vn && chapterAt(volume, sectionLine);
    function item(title, line, active) {
      return '<button data-action="jump" data-line="' + line + '"' +
        (active ? ' class="on"' : '') + '>' + escape(title) + '</button>';
    }
    var html = item(volume.name ? '從' + volume.name + '開始' : '從頭開始', 0, !selected && index === vn);
    volume.chapters.forEach(function (c) { html += item(c.title, c.line, c === selected); });
    el('chapters').innerHTML = html;
  }
  function dialog(name) {
    requestId++;
    if (current) reader.pause();
    previousButton = doc.activeElement;
    var toc = name === 'contents';
    el('sheet-title').textContent = toc ? '經文目錄' : '閱讀設定';
    if (toc) {
      var select = el('volume');
      select.options.length = 0;
      current.volumes.forEach(function (volume, i) {
        select.add(new Option(volume.name || current.shortTitle, String(i)));
      });
      select.value = String(vn);
      show('volbar', current.volumes.length > 1);
      chapters();
    }
    show('contents', toc);
    show('settings', !toc);
    show('shade', true);
    el(name).scrollTop = 0;
    doc.querySelector('[data-action=close]').focus();
  }
  function close() {
    show('shade', false);
    if (previousButton && previousButton.focus) previousButton.focus();
    save();
  }
  function background() {
    if (current) reader.pause();
    save();
  }
  doc.addEventListener('click', function (event) {
    var node = event.target;
    if (node === el('shade')) return close();
    while (node && node !== doc && !(node.getAttribute && node.getAttribute('data-action'))) node = node.parentNode;
    if (!node || node === doc || node.disabled) return;
    var action = node.getAttribute('data-action');
    switch (action) {
      case 'resume': if (data) resume(selectBook(saved.last), true); else boot(); break;
      case 'open': resume(selectBook(node.getAttribute('data-id')), false); break;
      case 'home': home(); break;
      case 'notes': prefs.zhuyin = !prefs.zhuyin; sync(); break;
      case 'settings': case 'contents': dialog(action); break;
      case 'horizontal': case 'vertical': prefs.vertical = action === 'vertical'; sync(); break;
      case 'jump':
        close();
        open(current, Number(el('volume').value), 0, false, Number(node.getAttribute('data-line')));
        break;
      case 'close': close(); break;
      case 'play': toggle(); break;
      case 'slower': speed(Math.round(prefs.speed * 10) - 1); break;
      case 'faster': speed(Math.round(prefs.speed * 10) + 1); break;
      case 'focus': el('reading').classList.toggle('focus'); reader.resize(); break;
    }
  }, false);
  el('size').oninput = function () { el('scale').textContent = this.value; };
  el('size').onchange = function () { prefs.size = Number(this.value); sync(); };
  el('phonetic').onchange = function () { prefs.zhuyin = this.checked; sync(); };
  el('continuous').onchange = function () { prefs.continuous = this.checked; sync(); };
  el('volume').onchange = chapters;
  el('speed').oninput = el('speed').onchange = function () { speed(Number(this.value)); };
  el('progress').oninput = el('progress').onchange = function () {
    var value = Number(this.value);
    reader.pause();
    reader.seek(length * value / 1000);
  };
  doc.addEventListener('keydown', function (event) {
    if (event.keyCode === 27 && !el('shade').classList.contains('hide')) close();
  }, false);
  doc.addEventListener('visibilitychange', function () { if (doc.hidden) background(); }, false);
  win.addEventListener('pagehide', background, false);
  win.addEventListener('beforeunload', background, false);
  sync();
  boot();
}(window, document, window.LiteReader));
