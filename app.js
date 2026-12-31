'use strict';

const APP_VERSION = '1.8.0';
const $ = (selector, parent = document) => parent.querySelector(selector);
// Share the public home page even from a private book or a reading bookmark.
const APP_URL = $('meta[property="og:url"]').content;
const paths = {
  share: '<path d="M12 15V2m-4.5 4.5L12 2l4.5 4.5M7 10H5a1.5 1.5 0 0 0-1.5 1.5V20A1.5 1.5 0 0 0 5 21.5h14a1.5 1.5 0 0 0 1.5-1.5v-8.5A1.5 1.5 0 0 0 19 10h-2"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H5a2 2 0 0 0-2 2v9a1 1 0 0 0 1 1h1"/>',
  update: '<path d="M20.5 10a8.6 8.6 0 0 0-14.9-4L3 9m0-5v5h5m-4.5 5a8.6 8.6 0 0 0 14.9 4l2.6-3m0 5v-5h-5"/>',
  book: '<path d="M12 6C9 4 6 3.5 2 4.6v14c4-1.1 7-.6 10 1.4 3-2 6-2.5 10-1.4v-14C18 3.5 15 4 12 6v14"/>',
  star: '<path d="m12 2.5 3 6.1 6.7 1-4.8 4.7 1.1 6.8-6-3.2-6 3.2 1.1-6.8-4.8-4.7L9 8.6Z"/>',
  history: '<path d="M3 4v5h5M3.6 8.8a9 9 0 1 1-.1 6.1M12 7v5l3.5 2"/>',
  gear: '<path d="m9.7 2.3-.6 2.3L7 5.8l-2.3-.6-2.2 3.7 1.7 1.7v2.8l-1.7 1.7 2.2 3.7 2.3-.6 2.1 1.2.6 2.3h4.6l.6-2.3 2.1-1.2 2.3.6 2.2-3.7-1.7-1.7v-2.8l1.7-1.7-2.2-3.7-2.3.6-2.1-1.2-.6-2.3Z"/><circle cx="12" cy="12" r="3.5"/>',
  search: '<circle cx="10.8" cy="10.8" r="7.5"/><path d="m16.5 16.5 5 5"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  back: '<path d="m15 5-7 7 7 7"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  play: '<path fill="currentColor" d="M6 4.7Q6 3 7.6 4l12 7q1.6 1 0 2l-12 7Q6 21 6 19.3Z"/>',
  pause: '<path stroke-width="4" d="M8 5v14M16 5v14"/>',
  list: '<path d="M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  minus: '<path d="M5 12h14"/>',
  plus: '<path d="M5 12h14M12 5v14"/>',
  expand: '<path d="M9 4H4v5m11-5h5v5M9 20H4v-5m11 5h5v-5"/>',
  shrink: '<path d="M4 9h5V4m6 0v5h5M9 20v-5H4m11 5v-5h5"/>',
  edit: '<path d="m16 4 4 4M3 21l5-1L21 7q1-1-1-3t-3-1L4 16Z"/>',
  scroll: '<path d="M6 4h12v13M6 4a3 3 0 0 0-3 3v3h3m0-6v14q0 3 3 3h10a2.5 2.5 0 0 0 0-5H9q2 3 0 5M10 8h4m-4 4h4"/>',
  sun: '<path d="M2 17h20M5 20h14M6 14a6 6 0 0 1 12 0M12 2v2M2 9l2 1m16 0 2-1M5 5l1.5 1.5M19 5l-1.5 1.5"/>'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round">${paths[name]}</svg>`;
document.querySelectorAll('[data-icon]').forEach(i => i.outerHTML = icon(i.dataset.icon));
const text = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const clamp = (n, min, max) => Math.min(max, Math.max(min, n));
const read = key => {
  try { return JSON.parse(localStorage.getItem('sutra.' + key)); }
  catch { return null; }
};
function save(key, value) {
  try {
    localStorage.setItem('sutra.' + key, JSON.stringify(value));
    return true;
  } catch {
    notify('無法儲存，請確認此裝置的可用空間');
    return false;
  }
}
let toastTimer;
function notify(message, duration = 2200) {
  const note = $('#notice');
  note.textContent = message;
  note.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => note.hidden = true, duration);
}

const defaults = { size: 26, speed: 10, spacing: 1.95, scheme: 'paper', font: 'serif', direction: 'horizontal', awake: true, continuous: false, zhuyin: false };
const prefs = { ...defaults, ...read('settings') };
const visits = read('history') || {};
const favorites = new Set(read('stars') || []);
let personal = read('books') || [];
const singles = window.MORE || [];
const longBooks = window.CANON_INDEX || window.CANON || [];
// Cache these scripts offline with the app, but parse them only on demand.
// Classic scripts also work in local file previews.
const pendingScripts = new Map();
function loadData(path, key) {
  if (window[key]) return Promise.resolve(window[key]);
  if (pendingScripts.has(key)) return pendingScripts.get(key);
  const request = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = path;
    script.onload = script.onerror = () => {
      pendingScripts.delete(key);
      script.remove();
      if (window[key]) resolve(window[key]);
      else reject(new Error('Cannot load ' + path));
    };
    document.head.append(script);
  });
  pendingScripts.set(key, request);
  return request;
}
async function loadCanonText() {
  if (longBooks[0]?.sections[0].paragraphs) return;
  const books = await loadData('data/canon.js', 'CANON');
  for (const book of longBooks) {
    const source = books.find(b => b.id === book.id);
    book.sections.forEach((s, i) => { s.paragraphs = source.sections[i].paragraphs; });
  }
}
let pendingOpen = 0, loadingBook = 0;
// Keep only one volume's ruby spans in the DOM. Global section numbers remain
// stable for search, the table of contents and stored progress.
for (const book of longBooks) {
  book.volumes = [];
  book.words = 0;
  book.sections.forEach((section, index) => {
    let volume = book.volumes[book.volumes.length - 1];
    if (!volume || volume.name !== section.volume) {
      volume = { name: section.volume, first: index, start: book.words, words: 0, number: book.volumes.length };
      book.volumes.push(volume);
    }
    volume.end = index + 1;
    volume.words += section.words;
    book.words += section.words;
    section.volumeIndex = volume.number;
  });
}
const builtin = [...window.FOUR, ...singles, ...longBooks];
const catalog = () => [...builtin, ...personal];
const collectionOf = b => b.custom ? '自訂經文' : b.volumes ? '長篇經典' : FOUR.includes(b) ? '四合經' : '單行經典';
const findBook = id => catalog().find(b => b.id === id);
const bodyOf = b => b.sections.flatMap(s => s.paragraphs).join('\n');
const wordCounts = new WeakMap();
function sizeOf(b) {
  if (b.words) return b.words;
  if (!wordCounts.has(b)) wordCounts.set(b, (bodyOf(b).match(/[\p{L}\p{N}]/gu) || []).length);
  return wordCounts.get(b);
}
const shortTitles = { lotus: '觀世音菩薩普門品', samantabhadra: '普賢行願品' };
const translators = { medicine: '唐・玄奘 譯', samantabhadra: '唐・般若 譯', ksitigarbha: '唐・實叉難陀 譯',
  huayan: '唐・實叉難陀 譯', golden: '北涼・曇無讖 譯' };
const nameOf = b => shortTitles[b.id] || b.title;
const preface = b => b.custom ? '自訂經文' : translators[b.id] || '姚秦・鳩摩羅什 譯';
const historyBooks = () => catalog().filter(b => visits[b.id]).sort((a,b) => visits[b.id].time - visits[a.id].time);
const modal = $('#sheet'), panel = $('#panel'), viewer = $('#viewport'), reader = $('#reader');
let tab = 'library', current = null, homeY = 0;
let vertical = false;

function applySettings() {
  const root = document.documentElement;
  vertical = prefs.direction === 'vertical';
  reader.classList.toggle('vertical', vertical);
  viewer.setAttribute('aria-label', (vertical ? '直書經文，由右至左' : '橫書經文') +
    '，點左側減速，右側加速，每次調整 0.1 倍，點中央暫停或繼續');
  applyReadingScheme(prefs.scheme);
  root.dataset.font = prefs.font;
  root.style.setProperty('--size', prefs.size + 'px');
  root.style.setProperty('--spacing', prefs.spacing);
}
function renderHero() {
  const last = historyBooks()[0];
  const book = last || FOUR[0];
  const visit = visits[book.id];
  const section = book.sections[visit?.section || 0];
  const chapter = section?.title;
  const label = visit ? (visit.percent === 100 ? '再次讀誦' : '繼續讀誦') : '今日讀誦';
  const title = book.id === 'medicine' ? '藥師琉璃光如來<wbr><span>本願功德經</span>' : text(nameOf(book));
  return `<section class="hero">
    <div class="hero-copy">
      <div class="eyebrow">${icon(visit ? 'history' : 'sun')}${label}<i></i></div>
      <h1 class="${nameOf(book).length > 9 ? 'long' : ''}">${title}</h1>
      <p>${text(section?.volume || collectionOf(book))}${chapter ? '　·　' + text(chapter) : ''}${visit ? '　·　' + visit.percent + '%' : ''}</p>
      <button class="primary" data-start="${book.id}">${icon('play')}${visit ? label : '開始讀誦'}</button>
    </div>
  </section>`;
}
function favoriteLabel(b) {
  return (favorites.has(b.id) ? '取消收藏' : '收藏') + nameOf(b);
}
function renderCard(b) {
  const count = sizeOf(b);
  const visit = visits[b.id];
  const progress = visit?.percent || 0;
  const desc = b.volumes ? b.volumes.length + ' 卷' : count.toLocaleString('zh-TW') + ' 字';
  const info = progress === 100 ? '已讀畢' : b.volumes && visit ? b.sections[visit.section].volume
    : progress ? '已讀 ' + progress + '%' : b.volumes ? count.toLocaleString('zh-TW') + ' 字'
    : '約 ' + Math.max(1, Math.round(count / 180)) + ' 分鐘';
  return `<div class="book-card">
    <button class="open-book" data-open="${b.id}" aria-label="讀誦${text(nameOf(b))}">
      <span class="cover ${b.custom ? 'personal' : b.id}" aria-hidden="true">${b.custom ? icon('scroll') : ''}</span>
      <span class="details">
        <strong>${text(nameOf(b))}</strong>
        <span class="author">${preface(b)}</span>
        <small>${icon('book')}${desc}<i></i>${icon(visit ? 'history' : b.volumes ? 'scroll' : 'clock')}${text(info)}</small>
      </span>
    </button>
    <button class="icon star" data-star="${b.id}" aria-pressed="${favorites.has(b.id)}" aria-label="${text(favoriteLabel(b))}">${icon('star')}</button>
    ${b.custom ? `<button class="icon edit" data-edit="${b.id}" aria-label="編輯${text(b.title)}">${icon('edit')}</button>` : ''}
  </div>`;
}
function group(title, books, allowAdd = false) {
  return `<section class="books">
    <div class="group-head">
      <h2>${title}</h2><span class="count">${books.length} 部</span>
      <div class="rule"></div>
      ${allowAdd ? `<button data-action="add" class="add">${icon('plus')}新增經文</button>` : ''}
    </div>
    <div class="cards">${books.map(renderCard).join('')}</div>
  </section>`;
}
function renderFavorites() {
  const books = catalog().filter(b => favorites.has(b.id));
  const empty = `<div class="empty">${icon('star')}
    <p>點按經名旁的星號，就能在這裡找到常讀的經文。</p>
    <button class="primary" data-tab="library">回到經藏</button></div>`;
  return group('我的收藏', books) + (books.length ? '' : empty);
}
function renderHome() {
  $('#shelf').innerHTML = (tab === 'library'
    ? renderHero() + group('四合經', FOUR, true) + (singles.length ? group('單行經典', singles) : '')
      + (longBooks.length ? group('長篇經典', longBooks) : '')
      + (personal.length ? group('自訂經文', personal) : '')
    : tab === 'history' ? journal.render() : renderFavorites())
    + `<footer><button data-action="about">經文出處</button><i></i><button data-action="install">加入主畫面</button></footer>`;
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-current', b.dataset.tab === tab ? 'page' : 'false'));
}
function toggleStar(b) {
  if (favorites.has(b.id)) favorites.delete(b.id);
  else favorites.add(b.id);
  save('stars', [...favorites]);
  if (current) updateStar();
  else renderHome();
  notify(favorites.has(b.id) ? '已加入我的收藏' : '已取消收藏');
}

// Keep the paragraph fraction for older bookmarks. New bookmarks also pin
// the first readable character to the top (or right) edge across rewrapping.
let anchors = [], chapters = [], pos = 0, playing = false, frame = 0, then = 0;
let frameInterval = 1000 / 60, fractionPx = 0, press = null;
let maxScroll = 0, baseSpeed = 0, savedAt = 0, lock = null;
let readingIndex = 0, lastSnapshot = null, saveTimer, initialPage = true;
let readingVolume = null, endOffset = 0, lastPositionPaint = 0;
const progressBar = $('#progress'), percentLabel = $('#percent'), chapterLabel = $('#chapter-name');
const passage = $('#sutra');
let viewportSize = 0, noteStart = 0, noteEnd = 0, notesAt = -Infinity;
let measuredWidth = 0, measuredHeight = 0, annotatedSize = 0, resizeFrame = 0;
let textBlock = null, lineMemo = null;
// Both layouts use a positive distance from the start. RTL scrollLeft is
// negative, whereas all other reading controls work in document order.
const extent = () => vertical ? viewer.clientWidth : viewer.clientHeight;
const nativeOffset = () => vertical ? -viewer.scrollLeft : viewer.scrollTop;
const offset = () => nativeOffset() + fractionPx;
function clearFraction() {
  fractionPx = 0;
  passage.style.transform = '';
}
function scrollToOffset(value) {
  if (vertical) viewer.scrollLeft = -value;
  else viewer.scrollTop = value;
}
function seek(value) {
  clearFraction();
  scrollToOffset(value);
}
function movePlayback(next) {
  // A pan can latch the native scroll position before JS sees the touch.
  // Keep whole pixels in the scroller throughout playback. The text layer
  // supplies only the subpixel remainder and stays mounted even at zero.
  const whole = Math.round(next);
  if (whole !== Math.round(pos)) scrollToOffset(whole);
  fractionPx = next - whole;
  pos = next;
  passage.style.transform = vertical
    ? `translate3d(${fractionPx}px,0,0)`
    : `translate3d(0,${-fractionPx}px,0)`;
}
const positionOf = (el, right) => vertical
  ? (right ?? passage.getBoundingClientRect().right) - el.getBoundingClientRect().right
  : el.offsetTop;
function measure() {
  clearFraction();
  cancelAnimationFrame(resizeFrame);
  resizeFrame = 0;
  measuredWidth = viewer.clientWidth;
  measuredHeight = viewer.clientHeight;
  // The size slider updates prefs before we snapshot the old layout.
  annotatedSize = reader.classList.contains('annotated') ? prefs.size : 0;
  textBlock = lineMemo = null;
  viewportSize = extent();
  maxScroll = Math.max(0, (vertical ? viewer.scrollWidth : viewer.scrollHeight) - viewportSize);
  // A one-screen text has no scroll event to distinguish opening it from finishing.
  $('#end [data-anchor]').textContent = !maxScroll && !readingVolume
    ? '讀誦完畢' : readingVolume ? '回到卷首' : '回到經首';
  notesAt = -Infinity;
  const right = vertical ? passage.getBoundingClientRect().right : 0;
  endOffset = positionOf($('#end'), right);
  // Editorial navigation labels stay out of the recited text and its annotations.
  let heading = null;
  anchors = [...viewer.querySelectorAll('[data-part]')].map((el, index) => {
    const section = Number(el.dataset.part);
    const title = el.tagName === 'H2' ? current.sections[section].title : current.navigation?.[index];
    if (title) heading = index;
    return { y: positionOf(el, right), section, node: el, title, heading };
  });
  chapters = anchors.filter(a => a.title);
  const length = endOffset - (anchors[0]?.y || 0);
  baseSpeed = Math.max(2, Math.min(100, length * 3 / Math.max(1, readingVolume?.words || sizeOf(current))));
}
// The fixed padding beside each glyph reserves the same space everywhere.
// Only paint pronunciation marks close to the reader, without changing breaks.
function showNearbyNotes(distance, advancing) {
  if (!prefs.zhuyin || current.custom) return;
  if (!advancing && Math.abs(distance - notesAt) < viewportSize / 2) return;
  // After incremental updates, the next manual seek must check both ends.
  notesAt = advancing ? -Infinity : distance;
  const margin = Math.max(viewportSize * 1.5, 600);
  // During playback, prepare the next paragraph before retiring an old one.
  // Changing both ends together can invalidate the entire visible area.
  // Refresh the full range immediately on jumps, reflow or a low buffer.
  const ahead = (anchors[noteEnd]?.y ?? Infinity) - distance - viewportSize;
  if (advancing && ahead > margin / 2) {
    if (ahead < margin) anchors[noteEnd++].node.classList.add('noted');
    else if (noteStart + 1 < noteEnd && anchors[noteStart + 1].y < distance - margin) {
      anchors[noteStart++].node.classList.remove('noted');
    }
    return;
  }
  let first = readingIndex, end = first + 1;
  while (first > 0 && anchors[first].y > distance - margin) first--;
  while (end < anchors.length && anchors[end].y < distance + viewportSize + margin) end++;
  for (let i = noteStart; i < noteEnd; i++) {
    if (i < first || i >= end) anchors[i].node.classList.remove('noted');
  }
  for (let i = first; i < end; i++) {
    if (i < noteStart || i >= noteEnd) anchors[i].node.classList.add('noted');
  }
  noteStart = first;
  noteEnd = end;
}
// A text offset survives rewrapping and switching between plain text and
// annotated spans. Index only the current paragraph, never the entire book.
function blockText(index) {
  const el = index === -1 ? passage.firstElementChild : anchors[index]?.node;
  if (!el) return null;
  if (textBlock?.el === el) return textBlock;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const runs = [], letters = [];
  let length = 0;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.length) continue;
    runs.push({node, start:length});
    // Punctuation can sit outside a vertical column's center, so its
    // coordinates are not ordered with the Han characters on that line.
    for (const match of node.data.matchAll(/[\p{L}\p{N}]/gu)) letters.push(length + match.index);
    length += node.length;
  }
  return textBlock = {el, runs, letters, length};
}
function glyphLocator(block) {
  const box = viewer.getBoundingClientRect();
  const origin = offset() + (vertical ? box.right : -box.top);
  const range = document.createRange();
  return char => {
    let lo = 0, hi = block.runs.length;
    while (lo + 1 < hi) {
      const mid = (lo + hi) >> 1;
      if (block.runs[mid].start <= char) lo = mid;
      else hi = mid;
    }
    const {node, start} = block.runs[lo];
    const at = char - start;
    range.setStart(node, at);
    range.setEnd(node, at + (node.data.codePointAt(at) > 0xffff ? 2 : 1));
    const r = range.getBoundingClientRect();
    return origin + (vertical ? -(r.left + r.right) : r.top + r.bottom) / 2;
  };
}
function visibleCharacter(y) {
  // No range measurements while the same line is moving past the edge.
  if (lineMemo && y >= lineMemo.from && y <= lineMemo.to) {
    return {...lineMemo.pin, gap:lineMemo.pin.gap + lineMemo.from - y};
  }
  if (y < 1 || y >= maxScroll - 1) return null;
  const first = y < anchors[0].y ? -1 : readingIndex;
  for (let index = first; index < anchors.length; index++) {
    const block = blockText(index);
    const letters = block.letters;
    if (!letters.length) continue;
    const locate = glyphLocator(block);
    let lo = 0, hi = letters.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (locate(letters[mid]) < y) lo = mid + 1;
      else hi = mid;
    }
    if (lo === letters.length) continue;
    const char = letters[lo];
    const center = locate(char);
    const pin = {index, char, gap:center - y};
    lineMemo = {from:y, to:center, pin};
    return pin;
  }
  return null;
}
function sizeChanged() {
  return measuredWidth !== viewer.clientWidth || measuredHeight !== viewer.clientHeight;
}
function snapshot(distance = offset()) {
  // Safari can clamp the native scroller before it emits the resize event.
  if (lastSnapshot && sizeChanged()) return lastSnapshot;
  const y = clamp(distance, 0, maxScroll);
  while (readingIndex > 0 && anchors[readingIndex].y > y + 8) readingIndex--;
  while (readingIndex + 1 < anchors.length && anchors[readingIndex + 1].y <= y + 8) readingIndex++;
  const anchor = anchors[readingIndex];
  const height = (anchors[readingIndex + 1]?.y || endOffset) - anchor.y;
  const fraction = maxScroll ? (y >= maxScroll - 1 && y > 0 ? 1 : y / maxScroll) : Number(journal.completed);
  const pct = fraction === 1 ? 100 : Math.min(99, Math.round(fraction * 100));
  const whole = readingVolume
    ? (readingVolume.start + readingVolume.words * fraction) / current.words : fraction;
  const pin = visibleCharacter(y);
  return { index: readingIndex, ratio: (y - anchor.y) / Math.max(1, height), top: y < 1 && !pin, pin,
    vertical, annotatedSize,
    percent: whole === 1 ? 100 : Math.min(99, Math.round(whole * 100)),
    volumePercent: pct, section: anchor.section, time: Date.now(), tracked: true };
}
function updatePosition(distance = offset(), advancing = false) {
  if (!current || !anchors.length) return;
  const mark = lastSnapshot = snapshot(distance);
  showNearbyNotes(distance, advancing);
  const heading = anchors[anchors[mark.index].heading]?.title || '經文目錄';
  const title = readingVolume ? readingVolume.name + ' · ' + heading : heading;
  if (chapterLabel.textContent !== title) chapterLabel.textContent = title;
  const label = mark.volumePercent + '%';
  const aria = (readingVolume ? readingVolume.name + ' ' : '') + label;
  if (percentLabel.textContent !== label) percentLabel.textContent = label;
  if (progressBar.getAttribute('aria-valuetext') !== aria) progressBar.setAttribute('aria-valuetext', aria);
  const value = maxScroll ? Math.round(distance / maxScroll * 1000) : mark.volumePercent * 10;
  if (progressBar.valueAsNumber !== value) progressBar.value = value;
  if (progressBar.dataset.painted !== progressBar.value) {
    progressBar.dataset.painted = progressBar.value;
    paintRange(progressBar);
  }
  if (mark.time - savedAt > 1800) saveProgress(mark);
  else if (!playing && !saveTimer) saveTimer = setTimeout(saveProgress, 1850);
}
function saveProgress(position) {
  clearTimeout(saveTimer);
  saveTimer = null;
  if (!current || !anchors.length) return;
  const mark = visits[current.id] = position || snapshot();
  savedAt = mark.time;
  save('history', visits);
}
function jump(y, pin = null) {
  pos = clamp(y, 0, maxScroll);
  seek(pos);
  // Keep the same character through successive rotations, even if it now
  // falls in the middle of a wider line or the viewport ends at the footer.
  const at = offset();
  pos = at;
  lineMemo = pin ? {from:at, to:at + pin.gap, pin} : null;
  updatePosition(at);
}
function finishManually() {
  if (!journal.complete()) return;
  if (!maxScroll) updatePosition();
  saveProgress(lastSnapshot);
  notify('讀誦完畢，已記錄一次');
}
// Only reader actions can finish a book. Restoring a bookmark, a search hit
// or a new layout uses jump() without recording a reading.
function manualPosition() {
  if (!current || document.hidden || modal.open || !lastSnapshot) return;
  if (lastSnapshot.percent === 100) {
    finishManually();
  } else if (journal.completed && lastSnapshot.top && !readingVolume?.number) {
    journal.begin(current);
    resumeReading();
  }
}
function manualJump(y) {
  jump(y);
  manualPosition();
}
function restore(mark) {
  const anchor = anchors[mark?.index];
  if (!anchor || mark.top) return jump(0);
  const percent = mark.volumePercent ?? mark.percent;
  if (percent === 100) return jump(maxScroll);
  let pin = mark.pin;
  const block = pin && blockText(pin.index);
  const valid = block && Number.isInteger(pin.char) && pin.char >= 0 && pin.char < block.length
    && Number.isFinite(pin.gap);
  const height = (anchors[mark.index + 1]?.y || endOffset) - anchor.y;
  let target = anchor.y + mark.ratio * height;
  if (valid) {
    const center = glyphLocator(block)(pin.char);
    // Reusing the old pixel gap can clip the syllable or expose a previous
    // line. Measure the full annotated cell, including the right-hand tone.
    if (annotatedSize && (mark.annotatedSize !== annotatedSize || mark.vertical !== vertical)) {
      const cell = block.runs.find(run => run.start === pin.char)?.node.parentElement;
      if (cell?.classList.contains('han')) {
        const box = cell.getBoundingClientRect(), view = viewer.getBoundingClientRect();
        const edge = offset() + (vertical ? view.right - box.right : box.top - view.top);
        pin = {...pin, gap:center - edge + 4};
      }
    }
    // Leave a pixel for scroll rounding when the character is exactly at the edge.
    target = center - Math.max(1, pin.gap);
  }
  // A taller viewport may expose the end. Never round a long volume back
  // to 99% or mark it as finished simply because the screen got bigger.
  jump(Math.min(target, maxScroll - 2), valid ? pin : null);
}
function reflow(mark = lastSnapshot) {
  if (!current) return;
  measure();
  restore(mark);
}
function updateStar() {
  $('#reader-star').setAttribute('aria-label', favoriteLabel(current));
  $('#reader-star').setAttribute('aria-pressed', favorites.has(current.id));
}

// Keep annotation out of copied text, chapter labels and text search. Safari's
// native ruby layout cannot reliably position a separate tone on the right.
function rubyMarkup(ch, sound) {
  const tone = /[ˊˇˋ˙]$/.test(sound) ? sound.slice(-1) : '';
  const letters = tone ? sound.slice(0, -1) : sound;
  return `<span class="han z${letters.length}" data-zy="${letters}" data-tone="${tone}">${ch}</span>`;
}
function formatLine(line, readings, highlight) {
  const sounds = readings && (Array.isArray(readings) ? readings : readings.split(' '));
  let index = 0;
  function segment(value) {
    if (!sounds) return text(value);
    // Bind the opening and closing punctuation to the neighboring character.
    return text(value).replace(/([「『《]*)([\u3400-\u9fff\uf900-\ufaff\u{20000}-\u{323af}])([，、。！？；：」』》]*)/gu,
      (_, before, ch, after) => {
        const unit = rubyMarkup(ch, sounds[index++]);
        return before || after ? `<span class="punct">${before}${unit}${after}</span>` : unit;
      });
  }
  const start = highlight ? line.indexOf(highlight) : -1;
  if (start < 0) return segment(line);
  return segment(line.slice(0, start)) + '<mark>' + segment(highlight) + '</mark>'
    + segment(line.slice(start + highlight.length));
}
let searchHit = null;
function drawPassage() {
  const book = current;
  noteStart = noteEnd = 0;
  const indexed = window.CANON_ZY?.[book.id];
  const readings = !book.custom && (indexed || window.ZHUYIN?.[book.id]);
  const enabled = Boolean(readings && prefs.zhuyin);
  const button = $('#toggle-zhuyin');
  button.hidden = !readings;
  button.setAttribute('aria-pressed', enabled);
  button.setAttribute('aria-label', enabled ? '隱藏注音' : '顯示注音');
  reader.classList.toggle('annotated', enabled);
  let line = 0;
  function format(value, code, hit) {
    const sounds = enabled && (indexed
      ? Array.from(code, c => window.CANON_ZY.syllables[c.charCodeAt(0) - 0xe000])
      : readings[line++]);
    return formatLine(value, sounds, hit);
  }
  const first = readingVolume?.first || 0;
  const volumeTitle = readingVolume
    ? `<div>${format(readingVolume.name, indexed?.sections[first][0])}</div>` : '';
  const header = `<header><h1>${format(book.title, indexed?.title)}</h1>${volumeTitle}<div>${format(book.author, indexed?.author)}</div></header>`;
  const content = book.sections.slice(first, readingVolume?.end).map((section, localIndex) => {
    const index = first + localIndex;
    const codes = indexed?.sections[index];
    const title = section.title ? `<h2 data-part="${index}">${format(section.title, codes?.[1])}</h2>` : '';
    return title + section.paragraphs.map((p, i) => {
      const hit = index === searchHit?.section && i === searchHit.index ? searchHit.query : null;
      return `<p data-part="${index}">${format(p, codes?.[i + 2], hit)}</p>`;
    }).join('');
  }).join('');
  const list = catalog(), next = list[list.indexOf(book) + 1];
  const following = readingVolume && book.volumes[readingVolume.number + 1];
  $('#sutra').innerHTML = header + content + `
    <div id="end"><img src="assets/lotus.svg" alt="">
      <button data-anchor="0">${readingVolume ? '回到卷首' : '回到經首'}</button>
      ${following ? `<button data-part-link="${following.first}">下一卷 ${icon('arrow')}</button>`
        : next ? `<button data-open="${next.id}">下一部 ${icon('arrow')}</button>` : ''}
    </div>`;
}
async function openBook(book, auto = false, result = null, restart = false) {
  if (!book) return;
  const request = ++pendingOpen;
  const fromRoute = initialPage;
  if (book.volumes && (!book.sections[0].paragraphs || !window.CANON_ZY)) {
    loadingBook = request;
    const timer = setTimeout(() => {
      if (request === pendingOpen) notify('正在開啟經文…');
    }, 300);
    try {
      await Promise.all([loadCanonText(), loadData('data/canon-zhuyin.js', 'CANON_ZY')]);
    } catch {
      if (request === pendingOpen) {
        if (modal.open) modal.close();
        notify('無法開啟經文，請確認連線後再試。');
      }
      return;
    } finally {
      clearTimeout(timer);
      if (loadingBook === request) {
        loadingBook = 0;
        // Let a successful open set current before considering a reload.
        queueMicrotask(applyUpdateWhenSafe);
      }
    }
    if (request !== pendingOpen) return;
  }
  if (modal.open) modal.close();
  const changingBook = book !== current;
  if (!current) {
    homeY = window.scrollY;
    if (!fromRoute) history.pushState({reader:true}, '', '#read/' + book.id);
  } else {
    stop();
    if (changingBook) journal.close();
    else journal.pause();
    history.replaceState(history.state, '', '#read/' + book.id);
  }
  const saved = visits[book.id];
  const mark = restart || result || saved?.percent === 100 ? null : saved;
  current = book;
  const section = book.sections[result?.section ?? mark?.section ?? 0];
  readingVolume = book.volumes?.[section?.volumeIndex || 0] || null;
  if (changingBook || (journal.completed && !readingVolume?.number && result?.section === 0)) {
    journal.begin(book);
  }
  $('#notice').hidden = true;
  $('#home').hidden = true;
  reader.hidden = false;
  document.body.classList.add('reading');
  document.title = nameOf(book) + '｜如是我聞';
  $('.reading-title').textContent = nameOf(book);
  updateStar();
  searchHit = result;
  drawPassage();
  anchors = [];
  readingIndex = savedAt = 0;
  measure();
  const hit = result && $('#sutra mark');
  if (hit) jump(positionOf(hit) - extent() * .25);
  else if (result && result.section !== (readingVolume?.first || 0)) {
    jump(anchors.find(a => a.section === result.section)?.y || 0);
  } else restore(mark);
  paintSpeed();
  showPlay();
  viewer.focus({preventScroll:true});
  resumeReading();
  if (auto) start();
}
function leaveReader() {
  stop();
  journal.close();
  cancelAnimationFrame(resizeFrame);
  resizeFrame = 0;
  textBlock = lineMemo = null;
  current = null;
  readingVolume = null;
  lastSnapshot = null;
  anchors = [];
  chapters = [];
  $('#sutra').replaceChildren();
  document.body.classList.remove('reading');
  reader.classList.remove('focus');
  reader.hidden = true;
  $('#home').hidden = false;
  document.title = '如是我聞';
  renderHome();
  window.scrollTo(0, homeY);
  applyUpdateWhenSafe();
}
function paintRange(el) {
  el.style.setProperty('--fill', (el.value - el.min) * 100 / (el.max - el.min) + '%');
}
function paintSpeed() {
  const label = (prefs.speed / 10).toFixed(1) + '×';
  $('#speed-label').textContent = '速度 ' + label;
  $('#speed').value = prefs.speed;
  $('#speed').setAttribute('aria-valuetext', label);
  paintRange($('#speed'));
  $('[data-action=slower]').disabled = prefs.speed <= 2;
  $('[data-action=faster]').disabled = prefs.speed >= 40;
}
function setSpeed(speed) {
  prefs.speed = clamp(speed, 2, 40);
  paintSpeed();
  save('settings', prefs);
}
function showPlay() {
  $('#play').innerHTML = playing ? icon('pause') + '暫停' : icon('play') + '自動捲動';
  $('#play').setAttribute('aria-pressed', playing);
}
async function wake() {
  if (!navigator.wakeLock || !prefs.awake || !playing || lock || document.hidden) return;
  try {
    const hold = await navigator.wakeLock.request('screen');
    if (!playing || !prefs.awake || lock) return hold.release();
    lock = hold;
    hold.addEventListener('release', () => { if (hold === lock) lock = null; });
  } catch { /* The platform may deny wake locks in low power mode. */ }
}
function stop() {
  press = null;
  if (playing) {
    playing = false;
    cancelAnimationFrame(frame);
    // Never issue a scroll command while a finger or momentum owns the view.
    clearFraction();
    updatePosition();
    showPlay();
    lock?.release().catch(() => {});
    lock = null;
  }
  saveProgress();
}
function advance(now) {
  if (!playing) return;
  // Keep the touched line under the finger while distinguishing a tap
  // from a drag. Leave the playback session and wake lock intact.
  if (resizeFrame || press) {
    then = now;
    frame = requestAnimationFrame(advance);
    return;
  }
  // Read the previous frame's layout before changing the transform. Keep
  // progress, character tracking and note preparation off the hot path.
  if (now - lastPositionPaint >= 100) {
    lastPositionPaint = now;
    updatePosition(pos, true);
  }
  // Average normal frame times, including slower displays. Ignore long
  // stalls rather than catching up all the missed distance in one frame.
  const elapsed = now - then;
  then = now;
  if (elapsed > 0 && pos < maxScroll) {
    if (elapsed < 64) frameInterval += (Math.min(elapsed, frameInterval * 2) - frameInterval) * .25;
    movePlayback(Math.min(maxScroll, pos + frameInterval * baseSpeed * prefs.speed / 10000));
  }
  if (pos < maxScroll) {
    frame = requestAnimationFrame(advance);
    return;
  }
  stop();
  const following = readingVolume && current.volumes[readingVolume.number + 1];
  if (following) {
    openBook(current, true, {section: following.first});
    return;
  }
  journal.complete();
  const list = catalog(), next = list[list.indexOf(current) + 1];
  if (prefs.continuous && next && collectionOf(current) === collectionOf(next)) {
    openBook(next, true, null, true);
  } else {
    if (reader.classList.contains('focus')) toggleFocus();
    notify('本篇讀誦完畢');
  }
}
function start() {
  if (!current || playing) return;
  if (maxScroll < 1) return notify(journal.completed ? '本次已記錄' : '讀完請點經末的「讀誦完畢」');
  if (offset() >= maxScroll - 1) manualJump(0);
  pos = Math.max(0, offset());
  press = null;
  playing = true;
  showPlay();
  wake();
  frameInterval = 1000 / 60;
  then = performance.now();
  frame = requestAnimationFrame(advance);
}
function toggleFocus() {
  const mark = snapshot();
  const previousHeight = extent();
  const active = reader.classList.toggle('focus');
  // Keeping the scroll range unchanged avoids skipping the final lines.
  viewer.style.setProperty('--extra-space', Math.max(0, extent() - previousHeight) + 'px');
  reflow(mark);
  if (active) notify('左側減速・中央暫停或繼續・右側加速');
}
viewer.addEventListener('scroll', () => {
  if (resizeFrame || sizeChanged()) return;
  const previous = lastSnapshot;
  if (playing) {
    // A native swipe may start before the matching pointercancel arrives.
    if (Math.abs(nativeOffset() - pos) <= 1) return;
    stop();
  } else updatePosition();
  if (previous && (previous.percent !== lastSnapshot.percent || previous.top !== lastSnapshot.top)) {
    manualPosition();
  }
}, {passive:true});
viewer.addEventListener('wheel', event => {
  if (event.ctrlKey) return;
  if (playing) stop();
  if (vertical && !event.shiftKey && Math.abs(event.deltaY) > Math.abs(event.deltaX)) {
    event.preventDefault();
    const unit = event.deltaMode === 1 ? prefs.size : event.deltaMode === 2 ? extent() : 1;
    seek(offset() + event.deltaY * unit);
  }
}, {passive:false});
function speedStepAt(clientX) {
  // Keep the physical left/right zones even when the text flows right to left.
  const bounds = viewer.getBoundingClientRect();
  const x = (clientX - bounds.left) / bounds.width;
  return x < 1 / 3 ? -1 : x >= 2 / 3 ? 1 : 0;
}
function matchesPress(e) {
  return press && press.id === e.pointerId && press.type === e.pointerType && e.timeStamp >= press.time;
}
function cancelReadingTap() {
  if (!press) return;
  press = null;
  if (playing) stop();
}
// Pause only for an actual drag or a centre tap. A speed tap must leave
// the running animation and screen wake lock intact.
viewer.addEventListener('pointerdown', e => {
  if (!e.isPrimary || e.button !== 0) return cancelReadingTap();
  if (e.target.closest('button')) {
    press = null;
    if (playing) stop();
    return;
  }
  press = { id: e.pointerId, type: e.pointerType, x: e.clientX, y: e.clientY, time: e.timeStamp,
    step: speedStepAt(e.clientX), book: current, volume: readingVolume, playing };
});
// A second mouse press can select a word before pointerup. Suppress only
// multi-click selection in the speed zones, keeping drag and long press.
viewer.addEventListener('mousedown', e => {
  if (e.button === 0 && e.detail > 1 && !e.target.closest('button') && speedStepAt(e.clientX)) {
    e.preventDefault();
  }
});
viewer.addEventListener('pointermove', e => {
  if (matchesPress(e) && Math.hypot(e.clientX - press.x, e.clientY - press.y) >= 10) {
    cancelReadingTap();
  }
}, {passive:true});
viewer.addEventListener('pointercancel', e => {
  if (matchesPress(e)) cancelReadingTap();
});
viewer.addEventListener('pointerleave', e => {
  // Touch has implicit capture. A leave from a previous tap must not
  // cancel the next one, even if the browser has reused its pointer ID.
  if (e.pointerType !== 'touch' && matchesPress(e)) cancelReadingTap();
});
viewer.addEventListener('contextmenu', cancelReadingTap);
viewer.addEventListener('pointerup', e => {
  if (!matchesPress(e)) return;
  const tap = press;
  // A pre-existing selection can survive until after a short touch ends.
  // Count each side tap once here, independently of selection and click.
  if (Math.hypot(e.clientX - tap.x, e.clientY - tap.y) >= 10 || e.timeStamp - tap.time >= 500 ||
      e.target.closest('button') || (!tap.step && window.getSelection()?.toString())) return cancelReadingTap();
  press = null;
  if (!current || modal.open || document.hidden || tap.book !== current ||
      tap.volume !== readingVolume || tap.playing !== playing) return;

  const step = tap.step;
  const focus = reader.classList.contains('focus');
  if (step) {
    const previous = prefs.speed;
    setSpeed(previous + step);
    if (prefs.speed === previous) notify('已達' + (step < 0 ? '最低' : '最高') + $('#speed-label').textContent, 1100);
    else if (focus) notify($('#speed-label').textContent, 950);
  } else {
    actions.play();
    if (focus && playing !== tap.playing) notify(playing ? $('#speed-label').textContent : '已暫停', 950);
  }
});
$('#progress').oninput = e => manualJump(maxScroll * e.target.value / 1000);
$('#speed').oninput = e => setSpeed(+e.target.value);
function queueResize() {
  if (!current || resizeFrame || !sizeChanged()) return;
  resizeFrame = requestAnimationFrame(() => {
    resizeFrame = 0;
    if (!current || !viewer.clientWidth || !viewer.clientHeight) return;
    reflow();
    if (playing) then = performance.now();
  });
}
window.addEventListener('resize', queueResize);
window.addEventListener('orientationchange', queueResize);
// The safe-area insets and controls can settle after the window resize.
new ResizeObserver(queueResize).observe(viewer);
document.fonts.ready.then(() => reflow());
// Manual reading counts too. Stopping the scroller alone doesn't end a visit.
function resumeReading() {
  if (current && !modal.open && !document.hidden) journal.resume(readingVolume);
}
function hideReading() {
  journal.pause();
  stop();
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) hideReading();
  else {
    resumeReading();
    if (!current && tab === 'history') renderHome();
  }
});
window.addEventListener('pagehide', hideReading);
window.addEventListener('pageshow', resumeReading);
modal.addEventListener('close', resumeReading);

// Dialogs are native so that keyboard focus and VoiceOver stay in the sheet.
function sheet(title, markup) {
  journal.pause();
  if (playing) stop();
  $('#modal-title').textContent = title;
  panel.innerHTML = markup;
  if (!modal.open) modal.showModal();
  panel.scrollTop = 0;
}
modal.addEventListener('click', e => {
  if (e.target === modal) {
    const box = modal.getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom) modal.close();
  }
});
function settings() {
  function choices(key, list) {
    return '<div class="choices">' + list.map(([value,title]) => `<button data-key="${key}" data-value="${value}" aria-pressed="${prefs[key] === value}">${title}</button>`).join('') + '</div>';
  }
  function check(key, label) {
    return `<label class="check">${label}<input type="checkbox" data-check="${key}" ${prefs[key] ? 'checked' : ''}></label>`;
  }
  sheet('閱讀設定', `
    <div class="app-update">
      <span id="app-version">目前版本 v${APP_VERSION}</span>
      ${canUpdate ? `<span class="auto-update">${icon('update')}自動更新</span>` : ''}
      <p id="update-status" role="status" aria-live="polite"></p>
    </div>
    <h3>書寫方向</h3>${choices('direction', [['horizontal','橫書'], ['vertical','直書（右起）']])}
    <div class="sample">${sampleText()}</div>
    ${check('zhuyin','顯示注音（內建經文）')}
    <label class="size-label">字級<input id="size" type="range" min="18" max="48" step="1" value="${prefs.size}"><output>${prefs.size}</output></label>
    <h3>字體</h3>${choices('font', [['serif','明體'], ['sans','黑體'], ['kai','楷體']])}
    <h3>行距</h3>${choices('spacing', [[1.6,'緊密'], [1.95,'標準'], [2.35,'寬鬆']])}
    <h3>閱讀配色</h3>${choices('scheme', [['paper','宣紙'],['white','白瓷'],['night','夜間']])}
    ${check('continuous','自動接續同一經集的下一部')}
    ${check('awake','自動捲動時保持螢幕常亮')}
    <p class="hint">${'wakeLock' in navigator ? '裝置進入低耗電模式時，螢幕仍可能自動鎖定。' : '目前瀏覽器不支援保持螢幕常亮。'}</p>
    <button class="row-link" data-action="install">加入 iPhone 主畫面${icon('right')}</button>
    <button class="row-link" data-action="share">分享給親友${icon('right')}</button>
    <button class="row-link" data-action="about">經文出處與版本${icon('right')}</button>
    <button class="full primary" data-action="close">完成</button>`);
  paintUpdate();
  const size = $('#size');
  paintRange(size);
  size.oninput = () => {
    $('.size-label output').textContent = size.value;
    $('.sample', panel).style.fontSize = size.value + 'px';
    paintRange(size);
  };
  size.onchange = () => {
    prefs.size = +size.value;
    changePrefs();
  };
  panel.querySelectorAll('[data-check]').forEach(el => el.onchange = () => {
    prefs[el.dataset.check] = el.checked;
    changePrefs(el.dataset.check === 'zhuyin');
  });
}
function sampleText() {
  if (vertical) return `<span class="sample-vertical"><span>${formatLine('如是', prefs.zhuyin && 'ㄖㄨˊ ㄕˋ')}</span><span>${formatLine('我聞', prefs.zhuyin && 'ㄨㄛˇ ㄨㄣˊ')}</span></span>`;
  return formatLine('如是我聞', prefs.zhuyin && 'ㄖㄨˊ ㄕˋ ㄨㄛˇ ㄨㄣˊ');
}
function changePrefs(layout = true) {
  const mark = current && layout ? snapshot() : null;
  applySettings();
  save('settings', prefs);
  if (modal.open && $('.sample', panel)) $('.sample', panel).innerHTML = sampleText();
  if (current && !current.custom && reader.classList.contains('annotated') !== prefs.zhuyin) drawPassage();
  if (layout) reflow(mark);
}
function volumeContents() {
  const volumes = current.volumes;
  const n = readingVolume.number;
  const step = (volume, label) => `<button ${volume ? 'data-part-link="' + volume.first + '"' : 'disabled'}>${label}</button>`;
  const options = volumes.map(v =>
    `<option value="${v.first}" ${v === readingVolume ? 'selected' : ''}>${text(v.name)} ／ ${volumes.length} 卷</option>`
  ).join('');
  const links = current.sections.map((s, i) => {
    const heading = volumes[s.volumeIndex].first === i ? `<h3 class="volume">${text(s.volume)}</h3>` : '';
    const active = lastSnapshot.section === i;
    return heading + `<button class="row-link ${active ? 'active' : ''}" data-part-link="${i}"
      ${active ? 'aria-current="location"' : ''}>${text(s.title)}${icon('right')}</button>`;
  }).join('');
  sheet('經文目錄', `<div class="volume-nav">
    ${step(volumes[n-1], '上一卷')}
    <select id="volume-select" aria-label="跳至卷次">${options}</select>
    ${step(volumes[n+1], '下一卷')}
  </div><button class="row-link" data-part-link="0">${icon('book')}回到經首</button>${links}`);
  $('#volume-select').onchange = e => openBook(current, false, { section: Number(e.target.value) });
  if (n || lastSnapshot.section) $('.active', panel)?.scrollIntoView({block:'center'});
}
function contents() {
  if (readingVolume) return volumeContents();
  const many = chapters.length > 1;
  const items = many ? chapters : anchors.filter(a => a.node.tagName === 'P');
  const selected = many ? anchors[anchors[readingIndex].heading] : anchors[readingIndex];
  sheet('經文目錄', `<button class="row-link" data-anchor="0">${icon('book')}回到經首</button>` +
    items.map((anchor, i) => {
      const title = anchor.title || anchor.node.textContent;
      const volume = current.sections[anchor.section].volume;
      const startVolume = volume && (!i || current.sections[items[i - 1].section].volume !== volume);
      return (startVolume ? `<h3 class="volume">${text(volume)}</h3>` : '') +
        `<button class="row-link ${selected === anchor ? 'active' : ''}" data-anchor="${anchor.y}">
        ${text(many || title.length <= 16 ? title : title.slice(0,16) + '…')}${icon('right')}</button>`;
    }).join(''));
  $('.active', panel)?.scrollIntoView({block:'center'});
}
function about() {
  sheet('經文出處與版本', `<div class="prose">
    <p>選篇及卷次參照和裕文化<a href="https://iherlu.art/?product=c098" target="_blank" rel="noopener">《四合經》</a>、<a href="https://iherlu.art/?product=c321" target="_blank" rel="noopener">《普賢行願品》</a>與<a href="https://iherlu.art/?product=c021" target="_blank" rel="noopener">《地藏菩薩本願經》</a>。經文採中文維基文庫公開古譯本，未附紙本儀軌及附錄，分段、標點與用字可能有別。</p>
    <p>長篇經典收錄鳩摩羅什譯《妙法蓮華經》七卷、實叉難陀譯《大方廣佛華嚴經》八十卷及曇無讖譯《金光明經》四卷。詳見<a href="https://github.com/roger9677gmail/rushi-wowen/blob/main/data/FAHUA-GOLDEN-SOURCES.md" target="_blank" rel="noopener">法華經與金光明經校訂說明</a>、<a href="https://github.com/roger9677gmail/rushi-wowen/blob/main/data/HUAYAN-SOURCES.md" target="_blank" rel="noopener">華嚴經校訂說明</a>。</p>
    <p>注音參考<a href="https://a1.wisdomchild.art/books/wzbo/" target="_blank" rel="noopener">和裕公開試閱</a>的右側直排與可見字音，其他段落依國語及佛經讀誦資料整理。未能逐字核對全書，佛名、咒語及多音字可能因版本或傳承而異。</p>
    <p>以下連結可查看經文底本與貢獻者。</p>
    ${builtin.map(b => `<a class="row-link" target="_blank" rel="noopener" href="${b.url}">${text(b.title)}${icon('arrow')}</a>`).join('')}
    <p>經文經分段、移除註記與少數校字，依 <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hant" target="_blank" rel="noopener">CC BY-SA 4.0</a> 分享。整理及校訂說明見<a href="https://github.com/roger9677gmail/rushi-wowen/blob/main/data/FOUR-SOURCES.md" target="_blank" rel="noopener">《四合經》</a>及<a href="https://github.com/roger9677gmail/rushi-wowen/blob/main/data/MORE-SOURCES.md" target="_blank" rel="noopener">單行經典</a>。</p>
    <p>本機字型為 Noto Serif TC、Noto Serif CJK TC 及花園明朝子集，依 SIL OFL 1.1 授權。讀誦時間以每分鐘 180 字估算。</p>
    <p>你的收藏、進度和新增經文只儲存在目前的裝置與瀏覽器。清除網站資料後無法復原。</p>
  </div>`);
}
function share() {
  const canShare = typeof navigator.share === 'function';
  sheet('分享給親友', `
    <section class="share-card">
      <div class="share-banner">
        <h2><img src="assets/lotus.svg" alt="" width="34" height="34">如是我聞</h2>
        <p>注音・自動捲動・離線讀誦</p>
      </div>
      <img id="share-qr" width="196" height="196" src="assets/iphone.png" alt="如是我聞首頁 QR Code">
      <p>用手機相機掃描，即可開始讀誦</p>
    </section>
    <div class="share-actions">
      <button id="share-send" class="primary" ${canShare ? '' : 'hidden'}>${icon('share')}分享連結</button>
      <button id="share-copy" class="${canShare ? 'secondary' : 'primary'}">${icon('copy')}複製網址</button>
    </div>
    <p id="share-status" role="status"></p>
    <input id="share-url" type="text" aria-label="如是我聞首頁網址" value="${APP_URL}" readonly hidden>
    <p class="hint share-hint">用 iPhone 的 Safari 開啟連結，點「分享」再選「加入主畫面」。</p>`);
  const status = $('#share-status'), url = $('#share-url');
  $('#share-send').onclick = async () => {
    status.textContent = '';
    try {
      await navigator.share({
        title: '如是我聞',
        text: '和你分享《如是我聞》，可以顯示注音、自動捲動，也能離線讀誦佛經。',
        url: APP_URL
      });
    } catch (error) {
      if (error.name !== 'AbortError') status.textContent = '無法開啟分享選單，請改用「複製網址」。';
    }
  };
  $('#share-copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(APP_URL);
      url.hidden = true;
      status.textContent = '已複製網址，可以貼到 LINE 或訊息。';
    } catch {
      status.textContent = '請長按下方網址，選擇「複製」。';
      url.hidden = false;
      url.focus();
      url.select();
    }
  };
}
function install() {
  const standalone = navigator.standalone || matchMedia('(display-mode: standalone)').matches;
  sheet('加入 iPhone 主畫面', `<div class="prose">
    ${standalone ? '<p>目前正以主畫面 App 開啟。</p>' : `
    <a class="qr" href="${APP_URL}"><img width="180" height="180" src="assets/iphone.png" alt="如是我聞安裝網址 QR Code">使用 iPhone 相機掃描開啟</a>
    <ol>
      <li>用 iPhone 的 Safari 開啟此網站。</li>
      <li>點「分享」，再選「加入主畫面」。若沒看到，請展開「檢視更多內容」。</li>
      <li>若有「打開為網頁 App」選項，請開啟後點「加入」。</li>
      <li>第一次從主畫面開啟時請保持連線，等候下方顯示已可離線閱讀。</li>
    </ol>`}
    <p id="offline-status">正在確認離線狀態…</p>
    <a class="row-link" href="https://support.apple.com/zh-tw/guide/iphone/iphea86e5236/ios" target="_blank" rel="noopener">Apple 操作說明${icon('arrow')}</a>
  </div>`);
  const status = $('#offline-status');
  status.textContent = '請在連線時透過 HTTPS 網址開啟，準備離線經文。';
  if (location.protocol !== 'file:' && 'serviceWorker' in navigator) {
    navigator.serviceWorker.ready.then(() => status.textContent = '經文已儲存，可離線閱讀。');
  }
}
function search() {
  sheet('搜尋經文', '<input type="search" id="query" placeholder="輸入經名或經文片段" aria-label="搜尋經名或內文" maxlength="100"><div id="results"></div>');
  const input = $('#query');
  const aliases = { diamond:'金剛經', medicine:'藥師經', amitabha:'彌陀經', lotus:'普門品',
    samantabhadra:'十大願王 普賢十願', ksitigarbha:'地藏經 地藏本願經',
    fahua:'法華經 妙法蓮華經 大乘妙法蓮華經', huayan:'華嚴經 八十華嚴', golden:'金光明經' };
  let searching = false;
  input.oninput = () => {
    const q = input.value.trim();
    const results = [];
    const books = catalog();
    if (q && longBooks.length && !longBooks[0].sections[0].paragraphs) {
      if (!searching) {
        searching = true;
        loadCanonText().then(() => {
          searching = false;
          if (modal.open && input.isConnected) input.oninput();
        }).catch(() => {
          searching = false;
          if (modal.open && input.isConnected && $('#search-status'))
            $('#search-status').textContent = '長篇經典全文尚未載入，請確認連線後重試。';
        });
      }
    }
    for (const b of books) {
      if (!q || b.title.includes(q) || aliases[b.id]?.includes(q))
        results.push(`<button class="row-link" data-open="${b.id}">${text(b.title)}${icon('right')}</button>`);
    }
    if (q) {
      for (const b of books) b.sections.forEach((s, section) => {
        if (s.title?.includes(q) || s.volume === q) {
          results.push(`<button class="row-link result" data-section="${section}" data-open="${b.id}">${text(nameOf(b))} ${text(s.volume || '')}<small>${text(s.title)}</small></button>`);
        }
      });
      const limit = results.length + 80;
      outer: for (const b of books) {
        for (const [section, s] of b.sections.entries()) {
          if (!s.paragraphs) continue;
          for (const [index, p] of s.paragraphs.entries()) {
            const at = p.indexOf(q);
            if (at < 0) continue;
            const clip = (at > 12 ? '…' : '') + text(p.slice(Math.max(0,at-12), at)) +
              '<mark>' + text(q) + '</mark>' + text(p.slice(at+q.length, at+q.length+18)) + (p.length > at+q.length+18 ? '…' : '');
            results.push(`<button class="row-link result" data-section="${section}" data-match="${index}" data-open="${b.id}">${text(nameOf(b))} ${text(s.volume || '')}<small>${clip}</small></button>`);
            if (results.length >= limit) break outer;
          }
        }
      }
    }
    if (q && searching) results.push('<p class="hint" id="search-status">正在搜尋長篇經典…</p>');
    $('#results').innerHTML = results.join('') || '<p class="hint">找不到相符的經文，請試試更短的字詞。</p>';
  };
  input.oninput();
  input.focus();
}
function editBook(b) {
  sheet(b ? '編輯經文' : '新增經文', `<form id="editor">
    <label>經名<input type="text" required maxlength="64" placeholder="輸入經名" value="${text(b?.title || '')}"></label>
    <label>經文<textarea rows="8" required maxlength="200000" placeholder="貼上經文，或匯入 UTF-8 純文字檔">${b ? text(bodyOf(b)) : ''}</textarea></label>
    <label class="upload">匯入 .txt 檔案<input type="file" accept=".txt,text/plain"></label>
    <p class="hint">經文只保存在這部裝置，請另外保留原稿。</p>
    <p class="error" role="alert"></p>
    <button type="submit" class="primary full">儲存經文</button>
    ${b ? '<button class="remove" type="button">刪除此篇經文</button>' : ''}
  </form>`);
  const title = $('input[type=text]', panel), body = $('textarea', panel), error = $('.error', panel);
  $('input[type=file]', panel).onchange = async e => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 800000) { error.textContent = '請選擇小於 800 KB 的文字檔。'; return; }
    try {
      const raw = await file.text();
      if (raw.includes('\ufffd') || raw.includes('\0')) throw new Error();
      body.value = raw;
      if (!title.value) title.value = file.name.replace(/\.txt$/i,'').slice(0,64);
      error.textContent = '';
    } catch { error.textContent = '讀取失敗，請確認是 UTF-8 純文字檔。'; }
  };
  $('#editor').onsubmit = e => {
    e.preventDefault();
    const name = title.value.trim(), value = body.value.trim();
    if (!name || !value || value.length > 200000) {
      error.textContent = '請填寫經名與內文，每篇最多 20 萬字。';
      return;
    }
    const id = b?.id || 'local-' + Date.now();
    const book = {title:name, id, author:'自訂經文', custom:true,
      sections:[{title:'', paragraphs:value.split(/\r?\n/).map(s => s.trim()).filter(Boolean)}]};
    const list = b ? personal.map(x => x.id === id ? book : x) : [...personal,book];
    if (!save('books',list)) { error.textContent = '裝置空間不足，尚未儲存。'; return; }
    personal = list;
    if (b && bodyOf(b) !== bodyOf(book)) {
      journal.discard(id);
      delete visits[id];
      save('history', visits);
    }
    modal.close();
    renderHome();
    $(`[data-open="${id}"]`)?.scrollIntoView({block:'nearest'});
    notify('已儲存經文');
  };
  if (b) $('.remove').onclick = () => {
    if (!confirm('確定要刪除《' + b.title + '》及其讀誦進度嗎？過去的讀誦紀錄仍會保留經名和時間。')) return;
    const list = personal.filter(x => x.id !== b.id);
    if (!save('books', list)) return;
    personal = list;
    favorites.delete(b.id);
    journal.discard(b.id);
    delete visits[b.id];
    save('history', visits);
    save('stars', [...favorites]);
    modal.close();
    renderHome();
  };
}

// A previous page may still be open after a newer worker has taken control.
// Compare the running page with the activated worker, not just 'updatefound'.
const canUpdate = location.protocol !== 'file:' && 'serviceWorker' in navigator;
let updateMessage = '', downloaded = '', failedVersion = '';
let updateBusy = false, retryOnReconnect = false, reloading = false;
function paintUpdate(message = updateMessage) {
  updateMessage = message;
  const status = $('#update-status');
  if (status) status.textContent = message;
}
async function checkRegistration() {
  let reg = await navigator.serviceWorker.getRegistration();
  if (reg?.scope !== new URL('./', location.href).href) {
    reg = await navigator.serviceWorker.register('./sw.js', { updateViaCache: 'none' });
  } else if (!reg.installing && !reg.waiting) {
    await reg.update();
  }
  return reg.installing || reg.waiting || reg.active;
}
function waitForActivation(worker) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(false), 60000);
    function finish(ok) {
      clearTimeout(timer);
      worker.removeEventListener('statechange', onChange);
      if (ok) resolve();
      else reject(new Error('Install failed'));
    }
    function onChange() {
      if (worker.state === 'activated') finish(true);
      else if (worker.state === 'redundant') finish(false);
    }
    worker.addEventListener('statechange', onChange);
    onChange();
  });
}
function workerVersion(worker) {
  return new Promise((resolve, reject) => {
    const channel = new MessageChannel();
    const timer = setTimeout(() => {
      channel.port1.close();
      reject(new Error('Version request timed out'));
    }, 5000);
    channel.port1.onmessage = event => {
      clearTimeout(timer);
      channel.port1.close();
      resolve(event.data.version);
    };
    worker.postMessage({ type: 'APP_VERSION' }, [channel.port2]);
  });
}
function applyUpdateWhenSafe() {
  if (!downloaded || reloading || document.hidden || current || loadingBook || modal.open) return;
  reloading = true;
  try {
    sessionStorage.setItem('sutra.upgrade', JSON.stringify({ version: downloaded, tab, y: scrollY }));
  } catch { /* The reload also works without session storage. */ }
  location.reload();
}
async function detectUpdate() {
  const worker = navigator.serviceWorker.controller;
  if (!worker || worker.scriptURL !== new URL('./sw.js', location.href).href) return;
  if (worker.state !== 'activated') await waitForActivation(worker);
  const version = await workerVersion(worker);
  if (worker !== navigator.serviceWorker.controller || !version || version === failedVersion ||
      version.localeCompare(APP_VERSION, 'en', {numeric:true}) <= 0) return;
  downloaded = version;
  paintUpdate('新版 v' + version + ' 已下載，回到經藏後會自動套用。');
  applyUpdateWhenSafe();
}
async function checkUpdates(event) {
  if (document.hidden || reloading) return;
  if (updateBusy) {
    // A failed check can still be unwinding when the connection returns.
    if (event?.type === 'online') retryOnReconnect = true;
    return;
  }
  updateBusy = true;
  let timer;
  try {
    // A different tab may have installed the update while this one was asleep.
    const controller = navigator.serviceWorker.controller;
    await detectUpdate();
    if (downloaded) return applyUpdateWhenSafe();
    if (!navigator.onLine) return paintUpdate('目前離線，恢復連線後會自動更新。');
    paintUpdate('正在檢查新版本…');
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error('Update check timed out')), 30000);
    });
    const worker = await Promise.race([checkRegistration(), timeout]);
    if (!worker) throw new Error('No service worker');
    if (worker.state !== 'activated') {
      paintUpdate('正在下載程式與離線經文…');
      await waitForActivation(worker);
    }
    if (controller !== navigator.serviceWorker.controller) await detectUpdate();
    if (!downloaded) paintUpdate(failedVersion ? '下次開啟時會再嘗試套用新版。' : '');
  } catch {
    if (!downloaded) paintUpdate(navigator.serviceWorker.controller ?
      '更新未完成，稍後會自動重試。' : '離線經文尚未儲存，稍後會自動重試。');
  } finally {
    clearTimeout(timer);
    updateBusy = false;
    if (retryOnReconnect) {
      retryOnReconnect = false;
      checkUpdates();
    }
  }
}
function restoreAfterUpdate() {
  try {
    const previous = JSON.parse(sessionStorage.getItem('sutra.upgrade'));
    if (!previous) return;
    sessionStorage.removeItem('sutra.upgrade');
    tab = previous.tab;
    renderHome();
    if (current) homeY = previous.y;
    else window.scrollTo(0, previous.y);
    // If a stale response survived the reload, never loop on the same release.
    if (previous.version === APP_VERSION) notify('已更新至 v' + APP_VERSION);
    else failedVersion = previous.version;
  } catch { /* Storage may be unavailable in private browsing. */ }
}

const actions = {
  search, settings, contents, install, share, about,
  zhuyin: () => {
    prefs.zhuyin = !prefs.zhuyin;
    changePrefs();
  },
  add: () => editBook(),
  close: () => modal.close(),
  favorite: () => toggleStar(current),
  play: () => playing ? stop() : start(),
  focus: toggleFocus,
  faster: () => setSpeed(prefs.speed + 1),
  slower: () => setSpeed(prefs.speed - 1),
  back: () => {
    if (history.state?.reader) history.back();
    else {
      history.replaceState(null, '', location.pathname + location.search);
      leaveReader();
    }
  }
};
document.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (!button) return;
  pendingOpen++;
  const d = button.dataset;
  if (d.tab) {
    tab = d.tab;
    if (tab === 'history') journal.today();
    renderHome();
    window.scrollTo(0,0);
  } else if (d.day || d.month || d.today != null) {
    journal.select(button);
  } else if (d.open) {
    const result = d.section == null ? null : { section: Number(d.section),
      index: Number(d.match), query: $('#query').value.trim() };
    openBook(findBook(d.open), false, result);
  } else if (d.start) openBook(findBook(d.start), true);
  else if (d.star) toggleStar(findBook(d.star));
  else if (d.edit) editBook(findBook(d.edit));
  else if (d.partLink != null) openBook(current, false, { section: Number(d.partLink) });
  else if (d.anchor != null) {
    modal.close();
    if (!maxScroll && !readingVolume && button.closest('#end')) {
      if (journal.completed) notify('本次已記錄');
      else finishManually();
    } else if (d.anchor === '0') manualJump(0);
    else jump(Number(d.anchor));
  } else if (d.key) {
    prefs[d.key] = d.key === 'spacing' ? Number(d.value) : d.value;
    button.parentElement.querySelectorAll('button').forEach(el => el.setAttribute('aria-pressed', el === button));
    changePrefs(d.key !== 'scheme');
  } else if (d.action) actions[d.action]?.();
});
document.addEventListener('keydown', e => {
  if (modal.open || !current) return;
  if (e.key === 'Escape') {
    if (reader.classList.contains('focus')) toggleFocus();
    else actions.back();
  }
  if (e.code === 'Space' && e.target.tagName !== 'BUTTON') {
    e.preventDefault();
    actions.play();
  }
  if (e.key === '+' || e.key === '=') actions.faster();
  if (e.key === '-') actions.slower();
  if (e.target.tagName !== 'INPUT' && ['ArrowDown','ArrowUp','ArrowRight','ArrowLeft','PageUp','PageDown','Home','End'].includes(e.key)) {
    stop();
    if (vertical) {
      e.preventDefault();
      const step = prefs.size * prefs.spacing;
      const delta = {ArrowLeft:step, ArrowDown:step, ArrowRight:-step, ArrowUp:-step,
        PageDown:extent() - step, PageUp:step - extent(), Home:-maxScroll, End:maxScroll};
      manualJump(offset() + delta[e.key]);
    }
  }
});

function route() {
  pendingOpen++;
  if (modal.open) modal.close();
  const b = findBook(location.hash.replace('#read/', ''));
  if (b && !current) {
    initialPage = true;
    openBook(b);
    initialPage = false;
  } else if (!b && current) leaveReader();
}
// Import the previous bookmarks before a direct reader link can replace one.
journal.backfill(visits);
applySettings();
renderHome();
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
window.addEventListener('popstate', route);
route();
initialPage = false;
restoreAfterUpdate();
if (canUpdate) {
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    detectUpdate().catch(() => { /* Recheck on the next foreground event. */ });
  });
  modal.addEventListener('close', applyUpdateWhenSafe);
  window.addEventListener('online', checkUpdates);
  window.addEventListener('offline', () => {
    if (!downloaded) paintUpdate('目前離線，恢復連線後會自動更新。');
  });
  document.addEventListener('visibilitychange', checkUpdates);
  window.addEventListener('pageshow', event => { if (event.persisted) checkUpdates(); });
  setInterval(checkUpdates, 60 * 60 * 1000);
  checkUpdates();
}
