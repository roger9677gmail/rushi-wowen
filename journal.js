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
    save(monthKey(entry.day), entries);
  }

  let entry = null, since = null, timer = null, reading = null;
  function checkpoint() {
    const now = Date.now();
    // Split on local midnight, including changes of month, year or DST.
    while (since !== null && since < now) {
      const date = new Date(since);
      const day = dateKey(date);
      const midnight = new Date(date.getFullYear(), date.getMonth(), date.getDate() + 1).getTime();
      const end = Math.min(now, midnight);
      if (!entry || entry.day !== day) {
        entry = {
          id: since.toString(36) + '-' + Math.random().toString(36).slice(2),
          day, book: reading.book, title: reading.title, volume: '', start: since,
          startClock: clock(since, true), ms: 0
        };
      }
      if (reading.volume && !entry.volume.split('、').includes(reading.volume)) {
        entry.volume += (entry.volume ? '、' : '') + reading.volume;
      }
      entry.end = end;
      // Keep the local time that was on the device, even when later viewed abroad.
      entry.endClock = end === midnight ? '24:00:00' : clock(end, true);
      entry.ms += end - since;
      storeEntry(entry);
      since = end;
    }
  }
  function resume(book, volume) {
    if (since !== null) return;
    reading = { book: book.id, title: nameOf(book), volume: volume?.name || '' };
    since = Date.now();
    timer = setInterval(checkpoint, 30000);
  }
  function pause() {
    clearInterval(timer);
    checkpoint();
    since = null;
  }
  function finish() {
    pause();
    entry = reading = null;
  }

  const sum = list => list.reduce((total, item) => total + item.ms, 0);
  function duration(ms) {
    const minutes = Math.floor(ms / 60000);
    if (!minutes) return (ms ? Math.max(1, Math.floor(ms / 1000)) + ' 秒' : '0 分鐘');
    if (minutes < 60) return minutes + ' 分鐘';
    const rest = minutes % 60;
    return Math.floor(minutes / 60) + ' 小時' + (rest ? ' ' + rest + ' 分' : '');
  }
  function summarize(list) {
    const days = new Map(), books = new Map();
    for (const item of list) {
      if (!days.has(item.day)) days.set(item.day, []);
      days.get(item.day).push(item);
      if (!books.has(item.book)) books.set(item.book, { title: item.title, ms: 0, count: 0 });
      const book = books.get(item.book);
      book.count++;
      book.ms += item.ms;
    }
    return { days, books: [...books.values()].sort((a, b) => b.ms - a.ms) };
  }
  function summary(list, days, books) {
    const stats = [
      ['讀誦天數', days.size + ' 天'], ['讀誦次數', list.length + ' 次'],
      ['經典', books.length + ' 部'], ['總時長', duration(sum(list))]
    ];
    return `<dl class="journal-summary" aria-label="月統計">${stats.map(([label, value]) =>
      `<div><dt>${label}</dt><dd>${value.replace(/\d+/g, '<b>$&</b>')}</dd></div>`).join('')}</dl>`;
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
  function timeline(day, list, now) {
    const [year, month, date] = day.split('-').map(Number);
    const weekday = weekdays[new Date(year, month - 1, date).getDay()];
    const title = `${month} 月 ${date} 日 <small>週${weekday}</small>`;
    const totals = list.length ? `<span>${list.length} 次 · ${duration(sum(list))}</span>` : '';
    const rows = list.map(item => {
      const book = findBook(item.book);
      const cover = book && !book.custom ? book.id : 'personal';
      const start = item.startClock || clock(item.start, true);
      const end = item.endClock || clock(item.end, true);
      const length = start.slice(0, 5) === end.slice(0, 5) ? 8 : 5;
      const time = start.slice(0, length) + ' – ' + end.slice(0, length);
      return `<li class="journal-entry">
        <span class="cover ${cover}" aria-hidden="true">${cover === 'personal' ? icon('scroll') : ''}</span>
        <div><strong>${text(item.title)}</strong>${item.volume ? `<small>${text(item.volume)}</small>` : ''}
          <div class="journal-time">${icon('clock')}${text(time)}<span>${duration(item.ms)}</span></div>
        </div>
      </li>`;
    }).join('');
    const empty = `<div class="journal-empty">${icon('book')}
      <p>${day === now ? '今天還沒有讀誦紀錄' : '這天沒有讀誦紀錄'}</p>
      ${day === now ? '<button class="add" data-tab="library">前往經藏' + icon('arrow') + '</button>' : ''}
    </div>`;
    return `<section class="journal-daily" aria-label="每日明細" aria-live="polite">
      <div class="journal-heading"><h2>${title}</h2>${totals}</div>
      ${rows ? '<ol>' + rows + '</ol>' : empty}
    </section>`;
  }
  function breakdown(month, books) {
    const rows = books.map(book => `<li class="journal-book">
      <strong>${text(book.title)}</strong><span>${book.count} 次 · ${duration(book.ms)}</span>
      <div><i style="width:${100 * book.ms / books[0].ms}%"></i></div>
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
    const list = records(chosen).sort((a, b) => a.start - b.start);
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
      <p class="journal-note">以經文在前景顯示的時間計算，查看選單時暫停。紀錄只保存在這台裝置。</p>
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
  return { clock, resume, pause, finish, render, select, today };
})();
