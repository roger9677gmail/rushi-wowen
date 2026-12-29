'use strict';

// Reading sessions are separate from scroll bookmarks. Only read or rewrite
// the month being viewed or recorded, never the full history on a scroll.
const journal = (() => {
  const pad = n => String(n).padStart(2, '0');
  const dateKey = date => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  const monthKey = day => 'journal.' + day.slice(0, 7);
  const weekdays = '日一二三四五六';
  function clock(time, seconds = false) {
    const date = new Date(time);
    return pad(date.getHours()) + ':' + pad(date.getMinutes()) + (seconds ? ':' + pad(date.getSeconds()) : '');
  }
  function records(day) {
    const entries = read(monthKey(day));
    return Array.isArray(entries) ? entries : [];
  }
  function storeEntry(entry) {
    const entries = records(entry.day);
    const index = entries.findIndex(item => item.id === entry.id);
    if (index < 0) entries.push(entry);
    else entries[index] = entry;
    return save(monthKey(entry.day), entries);
  }

  // Before v1.4.0 a bookmark held only the last saved instant for each book.
  // Keep it independent of future progress, without inventing a start/end range.
  function backfill(visits) {
    if (!Object.keys(visits).length || read('historyBackfilled')) return;
    const months = new Map(), changed = new Set();
    function entriesFor(day) {
      const key = monthKey(day);
      if (!months.has(key)) months.set(key, records(day));
      return months.get(key);
    }
    for (const [id, mark] of Object.entries(visits)) {
      // An unfinished bookmark must never turn into a reading on reload.
      if (mark?.percent !== 100 || mark.tracked) continue;
      const book = findBook(id);
      const time = mark?.time;
      if (!book || !Number.isFinite(time) || time <= 0) continue;
      const date = new Date(time);
      if (isNaN(date.getTime())) continue;
      const day = dateKey(date);
      const entries = entriesFor(day);
      if (entries.some(item => item.book === id && item.day === day)) continue;
      // The device may have changed time zones since the last session.
      // Its actual time range can then be stored under a neighbouring date.
      const nearby = new Set([-1, 0, 1].map(offset =>
        entriesFor(dateKey(new Date(date.getFullYear(), date.getMonth(), date.getDate() + offset)))));
      if ([...nearby].some(rows => rows.some(item => item.book === id &&
        (item.start === time || (item.start <= time && time <= item.end))))) continue;
      entries.push({
        id: 'legacy-' + id, legacy: true, day, book: id, title: nameOf(book),
        volume: book.sections[mark.section]?.volume || '',
        start: time, startClock: clock(time), ms: null
      });
      changed.add(monthKey(day));
    }
    // On a failed write the next launch can retry without duplicating saved rows.
    for (const key of changed) {
      if (!save(key, months.get(key))) return;
    }
    save('historyBackfilled', true);
  }

  // A book can take multiple visits or days. Only a completed reading belongs
  // in the monthly journal. Save one independent draft per unfinished book.
  const draftKey = id => 'unfinished.' + id;
  let draft = null, since = null, timer = null, completed = false;
  function discard(id) {
    try { localStorage.removeItem('sutra.' + draftKey(id)); }
    catch { /* Storage may be disabled. */ }
  }
  function begin(book) {
    if (draft) return;
    completed = false;
    draft = read(draftKey(book.id)) || { book: book.id, volume: '', ms: 0 };
    draft.title = nameOf(book);
  }
  function checkpoint() {
    if (since === null) return;
    const now = Date.now();
    draft.ms += Math.max(0, now - since);
    since = now;
    save(draftKey(draft.book), draft);
  }
  function resume(volume) {
    if (!draft || since !== null) return;
    since = Date.now();
    if (!draft.id) {
      draft.id = since.toString(36) + '-' + Math.random().toString(36).slice(2);
      draft.start = since;
      draft.startDay = dateKey(new Date(since));
      draft.startClock = clock(since, true);
    }
    if (volume && !draft.volume.split('、').includes(volume.name)) {
      draft.volume += (draft.volume ? '、' : '') + volume.name;
    }
    timer = setInterval(checkpoint, 30000);
  }
  function pause() {
    clearInterval(timer);
    checkpoint();
    since = null;
  }
  function close() {
    pause();
    draft = null;
    completed = false;
  }
  function complete() {
    if (!draft || since === null) return false;
    const end = Date.now();
    const entry = {
      ...draft, completed: true, day: dateKey(new Date(end)), end, endClock: clock(end, true),
      ms: draft.ms + Math.max(0, end - since)
    };
    if (!storeEntry(entry)) return false;
    clearInterval(timer);
    since = draft = null;
    completed = true;
    discard(entry.book);
    return true;
  }

  function duration(ms) {
    if (ms == null) return '時長未知';
    const minutes = Math.floor(ms / 60000);
    if (!minutes) return (ms ? Math.max(1, Math.floor(ms / 1000)) + ' 秒' : '0 分鐘');
    if (minutes < 60) return minutes + ' 分鐘';
    const rest = minutes % 60;
    return Math.floor(minutes / 60) + ' 小時' + (rest ? ' ' + rest + ' 分' : '');
  }
  function totals(list) {
    const unknown = list.filter(item => item.ms == null).length;
    const ms = list.reduce((total, item) => total + (item.ms ?? 0), 0);
    const mixed = unknown > 0 && unknown < list.length;
    const value = unknown && unknown === list.length ? null : ms;
    return { unknown, mixed, ms: value, label: (mixed ? '已知 ' : '') + duration(value) };
  }
  function summarize(list) {
    const days = new Map(), books = new Map();
    for (const item of list) {
      if (!days.has(item.day)) days.set(item.day, []);
      days.get(item.day).push(item);
      if (!books.has(item.book)) books.set(item.book, []);
      books.get(item.book).push(item);
    }
    const byBook = [...books.values()].map(items => ({
      title: items[0].title, count: items.length, ...totals(items)
    }));
    return { days, books: byBook.sort((a, b) => (b.ms ?? 0) - (a.ms ?? 0)) };
  }
  function summary(list, days, books) {
    const { ms, mixed, unknown } = totals(list);
    const stats = [
      ['讀誦天數', days.size + ' 天'], ['讀誦次數', list.length + ' 次'],
      ['經典', books.length + ' 部'], [mixed ? '已知時長' : '總時長', ms == null ? '未知' : duration(ms)]
    ];
    const note = unknown ? `<p class="journal-legacy">含舊版補登 ${unknown} 次，時長未知。</p>` : '';
    return `<dl class="journal-summary" aria-label="月統計">${stats.map(([label, value]) =>
      `<div><dt>${label}</dt><dd>${value.replace(/\d+/g, '<b>$&</b>')}</dd></div>`).join('')}</dl>${note}`;
  }

  let selected = null;
  function today() { selected = null; }
  function calendar(year, month, days, chosen, now) {
    const first = new Date(year, month - 1, 1).getDay();
    const last = new Date(year, month, 0).getDate();
    let cells = [...weekdays].map(name => `<span>${name}</span>`).join('');
    for (let i = 1; i <= last; i++) {
      const key = chosen.slice(0, 8) + pad(i);
      const count = days.get(key)?.length || 0;
      cells += `<button data-day="${key}" aria-pressed="${chosen === key}" ${key === now ? 'aria-current="date"' : ''}
        aria-label="${month} 月 ${i} 日，${count ? count + ' 次讀誦' : '無紀錄'}"
        ${i === 1 ? 'style="grid-column:' + (first + 1) + '"' : ''} ${key > now ? 'disabled' : ''}>
        <span>${i}${count ? '<i></i>' : ''}</span></button>`;
    }
    return `<div class="journal-grid">${cells}</div>`;
  }
  function timeLabel(item) {
    const start = item.startClock || clock(item.start, true);
    if (item.legacy) return '舊版補登 · ' + start.slice(0, 5);
    const end = item.endClock || clock(item.end, true);
    const length = start.slice(0, 5) === end.slice(0, 5) ? 8 : 5;
    const date = item.startDay && item.startDay !== item.day ? item.startDay.replaceAll('-', '/') + ' ' : '';
    return date + start.slice(0, length) + ' – ' + end.slice(0, length);
  }
  function timeline(day, list, now) {
    const [year, month, date] = day.split('-').map(Number);
    const weekday = weekdays[new Date(year, month - 1, date).getDay()];
    const title = `${month} 月 ${date} 日 <small>週${weekday}</small>`;
    const detail = list.length ? `<span>${list.length} 次 · ${totals(list).label}</span>` : '';
    const rows = list.map(item => {
      const book = findBook(item.book);
      const cover = book && !book.custom ? book.id : 'personal';
      return `<li class="journal-entry">
        <span class="cover ${cover}" aria-hidden="true">${cover === 'personal' ? icon('scroll') : ''}</span>
        <div><strong>${text(item.title)}</strong>${item.volume ? `<small>${text(item.volume)}</small>` : ''}
          <div class="journal-time">${icon('clock')}${text(timeLabel(item))}<span>${duration(item.ms)}</span></div>
        </div>
      </li>`;
    }).join('');
    const empty = `<div class="journal-empty">${icon('book')}
      <p>${day === now ? '今天還沒有讀誦紀錄' : '這天沒有讀誦紀錄'}</p>
      ${day === now ? '<button class="add" data-tab="library">前往經藏' + icon('arrow') + '</button>' : ''}
    </div>`;
    return `<section class="journal-daily" aria-label="每日明細" aria-live="polite">
      <div class="journal-heading"><h2>${title}</h2>${detail}</div>
      ${rows ? '<ol>' + rows + '</ol>' : empty}
    </section>`;
  }
  function breakdown(month, books) {
    const rows = books.map(book => `<li class="journal-book">
      <strong>${text(book.title)}</strong><span>${book.count} 次 · ${book.label}</span>
      ${book.ms > 0 ? `<div><i style="width:${100 * book.ms / books[0].ms}%"></i></div>` : ''}
    </li>`).join('');
    return `<section class="journal-breakdown">
      <div class="journal-heading"><h2>${month} 月統計</h2>${icon('scroll')}</div>
      ${rows ? '<ul>' + rows + '</ul>' : '<p>開始讀誦後，這裡會列出每部經的次數和時長。</p>'}
    </section>`;
  }

  function render() {
    const now = dateKey(new Date());
    const chosen = selected || now;
    const [year, month] = chosen.split('-').map(Number);
    const list = records(chosen).sort((a, b) => (a.end ?? a.start) - (b.end ?? b.start));
    const { days, books } = summarize(list);
    return `<section class="journal" aria-label="讀誦紀錄">
      <div class="journal-calendar">
        <div class="journal-heading">
          <button class="icon" data-month="-1" aria-label="上個月">${icon('back')}</button>
          <h2 aria-live="polite">${year} 年 ${month} 月</h2>
          <button class="icon" data-month="1" aria-label="下個月" ${monthKey(chosen) >= monthKey(now) ? 'disabled' : ''}>${icon('right')}</button>
          <button data-today>今天</button>
        </div>
        ${summary(list, days, books)}
        ${calendar(year, month, days, chosen, now)}
      </div>
      <div class="journal-detail">
        ${timeline(chosen, days.get(chosen) || [], now)}
        ${breakdown(month, books)}
      </div>
      <p class="journal-note">讀到整部經的末尾才記一次。分次續讀會累計時長，計入讀完當天。紀錄只保存在這台裝置。</p>
    </section>`;
  }
  function select(button) {
    const { day, month } = button.dataset;
    let focus = '[data-today]';
    if (month) {
      const now = dateKey(new Date());
      const [y, m] = (selected || now).split('-').map(Number);
      const first = dateKey(new Date(y, m - 1 + Number(month), 1));
      const last = records(first).reduce((day, item) => item.day > day ? item.day : day, first);
      selected = monthKey(first) === monthKey(now) ? null : last;
      focus = `[data-month="${month}"]:enabled`;
    } else {
      selected = day || null;
      if (day) focus = '[data-day][aria-pressed=true]';
    }
    const focused = button === document.activeElement;
    $('.journal').outerHTML = render();
    if (focused) ($(focus) || $('[data-today]')).focus({preventScroll:true});
  }
  return { backfill, begin, resume, pause, close, complete, discard, render, select, today,
    get completed() { return completed; } };
})();
