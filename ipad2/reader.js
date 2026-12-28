/* ES5. One volume and a small window of rows are resident at a time. */
(function (win, doc) {
  'use strict';
  var stage, sheet, lines, syllables, options, callbacks;
  var rows, total, pitch, gutter, across, viewport, travel, rate;
  var edgePadding = 10;
  var visible, strips, stripRows, painted, cursor, playing, frame, then, lastProgress;
  var transform = 'transform' in doc.documentElement.style ? 'transform' : 'webkitTransform';
  var drag, resizeTimer, resizeFrame, lastTouch, pivot;
  var han = /[\u3400-\u9fff\uf900-\ufaff]|[\ud840-\ud88b][\udc00-\udfff]/;
  var opening = /[「『《]/;
  var closing = /[，。！？、：；」』》．…—]/;

  function clamp(n, low, high) { return Math.min(high, Math.max(n, low)); }
  function emit(name, a, b, c) {
    if (callbacks && callbacks[name]) callbacks[name](a, b, c);
  }
  function glyph(text, i) {
    var n = text.charCodeAt(i);
    return text.substr(i, n >= 0xd800 && n <= 0xdbff ? 2 : 1);
  }
  function font(kind) {
    return Math.round(options.size * (kind === 'title' ? 1.12 :
      kind === 'author' || kind === 'volume' ? .82 : 1));
  }
  function advance(isHan) {
    if (options.vertical) return isHan ? 1.21 : 1;
    return isHan && options.zhuyin ? 1.8 : 1.12;
  }

  // Keep offsets in UTF-16 code units, independent of the chosen font and direction.
  // Each row points to a slice of the source text and its two-byte syllable codes.
  function wrapLine(line) {
    var source = lines[line], text = source[0], size = font(source[2]);
    var limit = (across - gutter * 2) / size;
    var i = 0, start = 0, code = 0, firstCode = 0, width = 0;
    var before, beforeCode, token, ch;
    function finish(end) {
      rows.push({ line: line, start: start, end: end, code: firstCode,
        offset: total + start, width: width * size, size: size });
    }
    while (i < text.length) {
      // A quote cannot be left alone at a line end or punctuation at a line start.
      before = i;
      beforeCode = code;
      token = 0;
      while (opening.test(text.charAt(i))) {
        token += advance(false);
        i++;
      }
      if (i < text.length) {
        ch = glyph(text, i);
        if (han.test(ch)) {
          code += 2;
          token += advance(true);
        } else token += advance(false);
        i += ch.length;
      }
      while (closing.test(text.charAt(i))) {
        token += advance(false);
        i++;
      }
      if (width && width + token > limit) {
        finish(before);
        start = before;
        firstCode = beforeCode;
        width = 0;
      }
      width += token;
    }
    if (width) finish(i);
    total += text.length;
  }

  function escapeText(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
  }
  function markup(row) {
    var source = lines[row.line], text = source[0], code = row.code;
    var i = row.start, parts = [], ch, type, attrs, sound, tone;
    while (i < row.end) {
      ch = glyph(text, i);
      i += ch.length;
      attrs = '';
      if (han.test(ch)) {
        type = 'lr-han';
        if (options.zhuyin) {
          sound = syllables[parseInt(source[1].substr(code, 2), 36)];
          code += 2;
          if (sound) {
            tone = /[ˊˇˋ˙]$/.test(sound) ? sound.slice(-1) : '';
            if (tone) {
              sound = sound.slice(0, -1);
              attrs = ' data-tone="' + tone + '"';
            }
            type += ' lr-z' + sound.length;
            attrs += ' data-zy="' + escapeText(sound).split('').join('&#10;') + '"';
          }
        }
      } else {
        type = 'lr-mark' + (/[，。、．]/.test(ch) ? ' lr-dot' :
          /[「」『』《》…—：]/.test(ch) ? ' lr-turn' : '');
      }
      parts.push('<span class="lr-cell ' + type + '"' + attrs + '>' + escapeText(ch) + '</span>');
    }
    return parts.join('');
  }

  function place(node, index, first) {
    var row = rows[index], size = row.size;
    var pad = lines[row.line][2] === 'p' ? gutter : Math.round((across - row.width) / 2);
    var ink = options.vertical && options.zhuyin ? size * 1.65 : size;
    var distance = (index - first) * pitch + Math.round((pitch - ink) / 2) + edgePadding;
    if (options.vertical) {
      node.style.right = distance + 'px';
      node.style.top = pad + 'px';
    } else {
      node.style.top = distance + 'px';
      node.style.left = pad + 'px';
    }
  }
  // Lay out a few rows once, off screen. Repositioning every visible glyph
  // while resetting a parent transform can flash an old frame on WebKit.
  function makeStrip(start) {
    var end = Math.min(rows.length, start + stripRows);
    var box = doc.createElement('div'), i, node;
    box.className = 'lr-strip';
    box.style[options.vertical ? 'width' : 'height'] = (end - start) * pitch + 'px';
    for (i = start; i < end; i++) {
      node = doc.createElement('div');
      node.className = 'lr-row lr-' + lines[rows[i].line][2];
      node.style.fontSize = rows[i].size + 'px';
      node.innerHTML = markup(rows[i]);
      place(node, i, start);
      box.appendChild(node);
      visible[i] = node;
    }
    return { node: box, start: start, end: end, origin: start * pitch };
  }
  function prepare(first) {
    var lo = Math.floor(Math.max(0, first - 2) / stripRows) * stripRows;
    var hi = Math.min(rows.length, first + Math.ceil(viewport / pitch) + 3);
    var i, j, strip, next;
    for (i = strips.length - 1; i >= 0; i--) {
      strip = strips[i];
      if (strip.start >= lo && strip.start < hi) continue;
      for (j = strip.start; j < strip.end; j++) delete visible[j];
      sheet.removeChild(strip.node);
      strips.splice(i, 1);
    }
    // Insert in reading order even after a backward drag or a long seek.
    for (i = lo, j = 0; i < hi; i += stripRows, j++) {
      next = strips[j];
      if (next && next.start === i) continue;
      strip = makeStrip(i);
      strips.splice(j, 0, strip);
      sheet.insertBefore(strip.node, next ? next.node : null);
    }
  }
  function paint() {
    var px = Math.round(cursor * travel / rows.length);
    if (painted === px) return;
    var first = Math.floor(px / pitch), i, strip, shift;
    if (painted < 0 || Math.floor(painted / pitch) !== first) prepare(first);
    painted = px;
    // All strips share a single integer displacement. Their text and local
    // layout stay fixed for the entire time they are visible.
    for (i = 0; i < strips.length; i++) {
      strip = strips[i];
      shift = px - strip.origin;
      strip.node.style[transform] = options.vertical ? 'translate3d(' + shift + 'px,0,0)' :
        'translate3d(0,' + (-shift) + 'px,0)';
    }
  }

  // The last lines must stay on screen at 100%, so paint() spreads a volume
  // over less than rows.length * pitch. Read the actual leading row instead
  // of inferring it from the percentage or the logical progress cursor.
  function bookmark() {
    if (!rows || !rows.length || cursor <= 0) return null;
    if (pivot && painted === pivot.px) return pivot.mark;
    var bounds = stage.getBoundingClientRect(), range = doc.createRange();
    var i = Math.max(0, Math.floor(painted / pitch) - 1);
    var cell, box, edge, offset, before;
    for (; i < rows.length && visible[i]; i++) {
      cell = visible[i].querySelector('.lr-han');
      if (!cell) continue;
      // Measure the Han text itself, excluding the extra width for Zhuyin.
      range.selectNodeContents(cell);
      box = range.getBoundingClientRect();
      edge = options.vertical ? bounds.right - (box.left + box.right) / 2 :
        (box.top + box.bottom) / 2 - bounds.top;
      if (edge < 0) continue;
      offset = rows[i].offset;
      for (before = cell.previousSibling; before; before = before.previousSibling) {
        offset += before.textContent.length;
      }
      // While this line is still visible, rotating again must not choose an
      // earlier character just because more text fits on the wider line.
      if (pivot && i === pivot.row) offset = pivot.mark.offset;
      return { offset: offset, phase: painted / pitch - i, size: options.size };
    }
    return null;
  }

  // Keep the progress slider and saved offset unchanged by rewrapping.
  // Only progress is interpolated. Touch and playback still move uniformly.
  function logicalCursor() {
    if (!pivot || cursor >= rows.length) return cursor;
    if (cursor < pivot.at) return cursor * pivot.logical / pivot.at;
    return pivot.logical + (cursor - pivot.at) *
      (rows.length - pivot.logical) / (rows.length - pivot.at);
  }
  function position() {
    if (!rows || !rows.length) return 0;
    var value = logicalCursor();
    if (value >= rows.length) return total;
    var i = Math.floor(value), row = rows[i];
    return row.offset + Math.floor((value - i) * (row.end - row.start) + .000001);
  }
  function report() {
    lastProgress = Date.now();
    emit('progress', position(), total, rows[Math.min(rows.length - 1, Math.floor(logicalCursor()))].line);
  }
  function move(value, force) {
    cursor = clamp(value, 0, rows.length);
    paint();
    if (force || Date.now() - lastProgress >= 200) report();
  }
  function rowAt(offset) {
    var lo = 0, hi = rows.length, mid;
    while (hi - lo > 1) {
      mid = Math.floor((hi + lo) / 2);
      if (rows[mid].offset > offset) hi = mid;
      else lo = mid;
    }
    return lo;
  }
  function seek(offset, mark) {
    if (!rows || !rows.length) return;
    offset = clamp(Math.round(Number(offset) || 0), 0, total);
    var i = rowAt(offset), row = rows[i];
    var value = i + (offset - row.offset) / (row.end - row.start);
    pivot = null;
    if (mark && offset > 0 && travel > 2 && mark.offset >= 0 && mark.offset < total &&
        typeof mark.phase === 'number' && isFinite(mark.phase)) {
      var first = rowAt(mark.offset);
      // A partially scrolled column can put its notes beyond the right edge
      // when its pitch changes. Center the bookmarked column in the first
      // full slot, keeping the exact character for the next rewrap or reopen.
      if (options.vertical && options.zhuyin && mark.size !== options.size) {
        mark = { offset: mark.offset, phase: edgePadding / pitch, size: options.size };
      }
      // At 100% the enlarged text may no longer fit on one screen. Keep
      // the last row visible even if the previous first row cannot fit.
      var minimum = offset === total ?
        Math.max(1, (rows.length - Math.floor(viewport / pitch)) * pitch + edgePadding) : 1;
      var limit = offset === total ? travel : Math.floor(travel) - 1;
      var px = clamp(Math.round((first + mark.phase) * pitch), minimum, limit);
      pivot = { mark: mark, row: first, px: Math.round(px), at: px * rows.length / travel, logical: value };
      value = pivot.at;
    }
    move(value, true);
  }
  function layout(offset, mark) {
    var vertical = options.vertical, i, words = 0;
    drag = null;
    then = 0;
    across = vertical ? stage.clientHeight : stage.clientWidth;
    viewport = vertical ? stage.clientWidth : stage.clientHeight;
    gutter = Math.round(Math.min(across * .055, 46));
    pitch = Math.round(options.size * (vertical && options.zhuyin ? 2.05 : 1.78));
    rows = [];
    total = 0;
    for (i = 0; i < lines.length; i++) {
      wrapLine(i);
      words += lines[i][1].length / 2;
    }
    // End with the last row still in view. Reading speed is 180 Han/min at 1x.
    travel = Math.max(0, (rows.length - 1) * pitch - Math.min(pitch * 2, viewport * .25));
    rate = rows.length * 3 / Math.max(1, words);
    visible = {};
    // Keep the backing layers small on the original iPad 2, at all sizes.
    stripRows = clamp(Math.round(200 / pitch), 2, 6);
    strips = [];
    painted = -1;
    sheet.className = 'lr-sheet' + (vertical ? ' lr-vertical' : '') + (options.zhuyin ? ' lr-notes' : '');
    sheet.innerHTML = '';
    seek(offset, mark);
  }
  function configure(prefs, initialOffset, initialMark) {
    if (!stage) return;
    var old = options;
    var next = {
      size: clamp(Number(prefs.size) || 32, 18, 48),
      vertical: !!prefs.vertical,
      zhuyin: !!prefs.zhuyin,
      speed: clamp(Number(prefs.speed) || 1, .2, 4)
    };
    var changed = !old || old.size !== next.size || old.vertical !== next.vertical ||
      old.zhuyin !== next.zhuyin;
    var mark = old && changed ? bookmark() : initialMark;
    options = next;
    if (changed) layout(old ? position() : initialOffset, mark);
  }
  function resize() {
    if (resizeFrame) win.cancelAnimationFrame(resizeFrame);
    resizeFrame = 0;
    if (!stage || !stage.clientWidth || !stage.clientHeight) return;
    if (stage.clientWidth !== (options.vertical ? viewport : across) ||
        stage.clientHeight !== (options.vertical ? across : viewport)) layout(position(), bookmark());
  }
  function queueResize() {
    drag = null;
    if (!resizeFrame) resizeFrame = win.requestAnimationFrame(resize);
    // On iOS 9, orientationchange can precede the final Safari dimensions.
    win.clearTimeout(resizeTimer);
    resizeTimer = win.setTimeout(resize, 250);
  }
  function pause() {
    if (!playing) return;
    playing = false;
    win.cancelAnimationFrame(frame);
    report();
    emit('playing', false);
  }
  function tick(now) {
    if (!playing) return;
    // A long main-thread stall should not become a large catch-up jump.
    var dt = then && !resizeFrame ? clamp(now - then, 0, 40) : 0;
    then = now;
    move(cursor + dt * rate * options.speed / 1000);
    if (!playing) return;
    if (cursor >= rows.length) {
      pause();
      emit('end');
    } else frame = win.requestAnimationFrame(tick);
  }
  function play() {
    if (playing || !rows || !rows.length) return;
    if (position() === total) seek(0);
    playing = true;
    then = 0;
    frame = win.requestAnimationFrame(tick);
    emit('playing', true);
  }
  function nudge(px) {
    pause();
    move(cursor + px * rows.length / Math.max(1, travel), true);
  }
  function startTouch(e) {
    if (e.touches.length !== 1) { drag = null; return; }
    var p = e.touches[0];
    drag = { x: p.clientX, y: p.clientY, cursor: cursor, moved: false };
  }
  function moveTouch(e) {
    if (!drag || e.touches.length !== 1) return;
    var p = e.touches[0], dx = p.clientX - drag.x, dy = p.clientY - drag.y;
    if (e.cancelable) e.preventDefault();
    if (!drag.moved && Math.abs(dx) + Math.abs(dy) <= 5) return;
    if (!drag.moved) { drag.moved = true; pause(); }
    move(drag.cursor + (options.vertical ? dx : -dy) * rows.length / Math.max(1, travel));
  }
  function endTouch(e) {
    lastTouch = Date.now();
    if (!drag) return;
    var moved = drag.moved;
    drag = null;
    if (e.cancelable) e.preventDefault();
    if (moved) report();
    else if (e.type !== 'touchcancel') emit('tap');
  }
  function click() {
    if (Date.now() - lastTouch > 700) emit('tap');
  }
  function wheel(e) {
    e.preventDefault();
    var delta = options.vertical && Math.abs(e.deltaX) > Math.abs(e.deltaY) ? -e.deltaX : e.deltaY;
    nudge(delta * (e.deltaMode === 1 ? pitch : e.deltaMode === 2 ? viewport : 1));
  }
  function key(e) {
    if (e.metaKey || e.altKey || e.ctrlKey) return;
    switch (e.keyCode) {
      case 32: case 13: emit('tap'); break;
      case 37: nudge(options.vertical ? pitch : -pitch); break;
      case 39: nudge(options.vertical ? -pitch : pitch); break;
      case 38: nudge(-pitch); break;
      case 40: nudge(pitch); break;
      case 33: nudge(-viewport * .85); break;
      case 34: nudge(viewport * .85); break;
      case 36: pause(); seek(0); break;
      case 35: pause(); seek(total); break;
      default: return;
    }
    e.preventDefault();
  }
  function listen(method) {
    stage[method]('touchstart', startTouch, false);
    stage[method]('touchmove', moveTouch, false);
    stage[method]('touchend', endTouch, false);
    stage[method]('touchcancel', endTouch, false);
    stage[method]('click', click, false);
    stage[method]('wheel', wheel, false);
    stage[method]('keydown', key, false);
    win[method]('resize', queueResize, false);
    win[method]('orientationchange', queueResize, false);
  }
  function destroy() {
    if (!stage) return;
    pause();
    win.clearTimeout(resizeTimer);
    if (resizeFrame) win.cancelAnimationFrame(resizeFrame);
    resizeFrame = 0;
    pivot = null;
    listen('removeEventListener');
    stage.innerHTML = '';
    stage = sheet = rows = strips = visible = lines = syllables = drag = options = callbacks = null;
  }
  function mount(volume, table, prefs, offset, events, mark) {
    destroy();
    stage = doc.getElementById('stage');
    stage.setAttribute('tabindex', '0');
    sheet = doc.createElement('div');
    stage.appendChild(sheet);
    lines = volume;
    syllables = table;
    callbacks = events;
    lastTouch = 0;
    listen('addEventListener');
    configure(prefs, offset, mark);
  }
  win.LiteReader = { mount: mount, configure: configure, resize: resize,
    seek: seek, position: position, bookmark: bookmark, play: play, pause: pause, destroy: destroy };
}(window, document));
