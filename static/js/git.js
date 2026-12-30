/* Идеяның Git беті: граф, коммиттер тізімі, «кім жазды» және коммит терезесі */
document.addEventListener('DOMContentLoaded', function () {
  var L = document.querySelector('script[data-revert]').dataset, $ = function (i) { return document.getElementById(i); };
  var D = JSON.parse($('git-data').textContent), C = D.commits, by = {}, esc = Diff.esc, NS = 'http://www.w3.org/2000/svg';
  var CW = 256, STEP = 318, LANE = 182, CH = 142;
  C.forEach(function (c) { by[c.id] = c; });
  var plan = IdeaPath.layout(D), lane = plan.lane, used = plan.used, low = plan.low, high = plan.high, cols = plan.cols;
  C.forEach(function (c) { c.x = 40 + c.i * STEP; c.y = 60 + (lane[c.branch] - low) * LANE; });
  var width = 80 + cols * STEP + CW, height = 120 + (high - low) * LANE + CH;

  /* ── Граф ── */
  var world = $('world'), svg = $('lines'), box = $('graph'), edges = [], view = { x: 0, y: 0, k: 1 }, drawn = false;
  function path(a, b) {
    var x1 = a.x + CW, y1 = a.y + CH / 2, x2 = b.x, y2 = b.y + CH / 2, d = Math.max(40, Math.abs(x2 - x1) / 2);
    return 'M' + x1 + ' ' + y1 + ' C' + (x1 + d) + ' ' + y1 + ' ' + (x2 - d) + ' ' + y2 + ' ' + x2 + ' ' + y2;
  }
  function line(cls, attrs) { var e = document.createElementNS(NS, 'path'); for (var k in attrs) e.setAttribute(k, attrs[k]); e.setAttribute('class', cls); e.setAttribute('fill', 'none'); svg.appendChild(e); return e; }
  function route() { edges.forEach(function (e) { var d = path(e.a, e.b); e.wide.setAttribute('d', d); e.main.setAttribute('d', d); if (e.move) e.move.setAttribute('path', d); }); }
  function apply() { world.style.transform = 'translate(' + view.x + 'px,' + view.y + 'px) scale(' + view.k + ')'; }
  function fit() {
    var w = box.clientWidth, h = box.clientHeight;
    view.k = Math.max(.78, Math.min(1, (w - 30) / width, (h - 70) / height));
    view.x = width * view.k > w ? w - width * view.k - 10 : (w - width * view.k) / 2;   // сыймаса, соңғы коммит көрініп тұрады
    view.y = Math.max(46, (h - height * view.k) / 2 + 14); apply();
  }
  function tagOf(c) {
    if (c.id === D.head) return '<span class="tag">HEAD</span>';
    var b = D.branches.find(function (b) { return b.head === c.id && c.branch === b.id; });
    return b ? '<span class="tag o">' + esc(b.name) + '</span>' : '';
  }
  function draw() {
    drawn = true;
    C.forEach(function (c) {
      [[c.parent, c.color], [c.merge, c.merge && by[c.merge] ? by[c.merge].color : 0]].forEach(function (p) {
        if (!by[p[0]]) return;
        var e = { a: by[p[0]], b: c };
        e.wide = line('b' + p[1], { stroke: 'rgba(var(--k),.16)', 'stroke-width': 11, 'stroke-linecap': 'round' });
        e.main = line('b' + p[1], { stroke: 'rgb(var(--k))', 'stroke-width': 2.4, 'stroke-linecap': 'round', pathLength: 1 });
        if (!Fx.calm) {
          e.main.setAttribute('stroke-dasharray', '1');
          e.main.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], { duration: 520, delay: 120 + c.i * 110, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' });
          var dot = document.createElementNS(NS, 'circle'); dot.setAttribute('r', 3.6); dot.setAttribute('class', 'b' + p[1]); dot.setAttribute('fill', 'rgb(var(--k))');
          dot.innerHTML = '<animateMotion dur="' + (2.4 + (c.i % 4) * .4) + 's" repeatCount="indefinite" begin="1.2s"/><animate attributeName="opacity" values="0;1;1;0" dur="' + (2.4 + (c.i % 4) * .4) + 's" repeatCount="indefinite" begin="1.2s"/>';
          dot.setAttribute('opacity', 0); svg.appendChild(dot); e.move = dot.firstChild;
        }
        edges.push(e);
      });
    });
    C.forEach(function (c) {
      var el = document.createElement('button'); el.type = 'button'; el.className = 'cc b' + c.color;
      el.style.left = c.x + 'px'; el.style.top = c.y + 'px';
      el.innerHTML = '<span class="t"><span class="sha">' + c.sha.slice(0, 7) + '</span>' + tagOf(c) + '</span><span class="m">' + esc(c.message) + '</span><span class="f"><span class="ava">' + esc(c.letter) + '</span><span>' + esc(c.author) + '</span>' + (c.file ? c.picture ? '<img class="th" src="' + esc(c.file) + '" alt="">' : '<svg class="th" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21 11-9 9a6 6 0 0 1-8.500-8.500l8.600-8.600a4 4 0 0 1 5.700 5.700l-8.600 8.500a2 2 0 0 1-2.800-2.800l8-8"/></svg>' : '') + '<span class="plus">+' + c.added + '</span><span class="minus">−' + c.removed + '</span></span>';
      world.appendChild(el); c.el = el;
      if (!Fx.calm) el.animate([{ opacity: 0, transform: 'translateX(-26px) scale(.94)' }, { opacity: 1, transform: 'none' }], { duration: 480, delay: c.i * 110, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' });
      grab(el, function () { return { x: c.x, y: c.y }; }, function (s, dx, dy) { c.x = s.x + dx / view.k; c.y = s.y + dy / view.k; el.style.left = c.x + 'px'; el.style.top = c.y + 'px'; route(); }, function () { open(c); });
    });
    route(); fit();
    var fresh = D.new && C.find(function (c) { return c.sha.slice(0, 7) === D.new; });
    if (fresh) setTimeout(function () { fresh.el.classList.add('fresh'); var r = fresh.el.getBoundingClientRect(); Fx.burst(r.left + r.width / 2, r.top + r.height / 2, 70); }, fresh.i * 110 + 550);
  }
  function grab(el, start, move, click) {
    el.addEventListener('pointerdown', function (e) {
      if (e.button) return; e.stopPropagation();
      var s = start(), x = e.clientX, y = e.clientY, far = false; el.setPointerCapture(e.pointerId);
      function mv(q) { if (far || Math.hypot(q.clientX - x, q.clientY - y) > 5) { far = true; move(s, q.clientX - x, q.clientY - y); } }
      function up() { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up); el.dataset.far = far ? 1 : ''; box.classList.remove('drag'); }
      el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
    });
    if (click) el.addEventListener('click', function () { if (!el.dataset.far) click(); el.dataset.far = ''; });
  }
  grab(box, function () { box.classList.add('drag'); return { x: view.x, y: view.y }; }, function (s, dx, dy) { view.x = s.x + dx; view.y = s.y + dy; apply(); });
  function zoom(f, px, py) { var k = Math.max(.35, Math.min(1.8, view.k * f)); view.x = px - (px - view.x) * k / view.k; view.y = py - (py - view.y) * k / view.k; view.k = k; apply(); }
  box.addEventListener('wheel', function (e) { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); var r = box.getBoundingClientRect(); zoom(e.deltaY < 0 ? 1.12 : .89, e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  document.querySelectorAll('.zoom button').forEach(function (b) { b.addEventListener('pointerdown', function (e) { e.stopPropagation(); }); b.onclick = function () { if (+b.dataset.z) zoom(+b.dataset.z, box.clientWidth / 2, box.clientHeight / 2); else fit(); }; });

  /* ── Тізім: сол жағында тармақ сызықтары ── */
  function gutter() {
    var log = $('log'), old = log.querySelector('svg'); if (old) old.remove();
    var order = [0].concat(used.filter(function (l) { return l; })).filter(function (l, i, a) { return a.indexOf(l) === i; }), gap = innerWidth < 700 ? 13 : 20;
    log.style.setProperty('--g', 22 + (order.length - 1) * gap + 16 + 'px');
    var s = document.createElementNS(NS, 'svg'), top = log.getBoundingClientRect().top, html = '', pos = {};
    log.querySelectorAll('li').forEach(function (li) { var r = li.querySelector('.lr').getBoundingClientRect(), c = by[li.dataset.id]; pos[c.id] = { x: 12 + order.indexOf(lane[c.branch]) * gap, y: r.top - top + r.height / 2 }; });
    C.forEach(function (c) { [[c.parent, c.color], [c.merge, by[c.merge] ? by[c.merge].color : 0]].forEach(function (p) {
      var a = pos[p[0]], b = pos[c.id]; if (!a) return;
      var up = p[0] === c.merge, bend = up ? b.y + 34 : a.y - 34, x = up ? a.x : b.x;
      html += '<path class="b' + p[1] + '" fill="none" stroke="rgb(var(--k))" stroke-width="2" d="' + (a.x === b.x ? 'M' + a.x + ' ' + a.y + 'V' + b.y : up ? 'M' + a.x + ' ' + a.y + 'V' + bend + 'C' + a.x + ' ' + (b.y + 10) + ' ' + b.x + ' ' + (b.y + 24) + ' ' + b.x + ' ' + b.y : 'M' + a.x + ' ' + a.y + 'C' + a.x + ' ' + (a.y - 24) + ' ' + x + ' ' + (a.y - 10) + ' ' + x + ' ' + bend + 'V' + b.y) + '"/>';
    }); });
    C.forEach(function (c) { var p = pos[c.id]; html += '<circle class="b' + c.color + '" cx="' + p.x + '" cy="' + p.y + '" r="' + (c.id === D.head ? 7 : 5) + '" fill="' + (c.merge ? '#071028' : 'rgb(var(--k))') + '" stroke="rgb(var(--k))" stroke-width="2.4"/>'; });
    s.innerHTML = html; log.appendChild(s);
  }
  $('log').addEventListener('click', function (e) { var li = e.target.closest('li'); if (li) open(by[li.dataset.id]); });

  /* ── Кім жазды ── */
  var bl = $('bl');
  bl.addEventListener('click', function (e) { if (e.target.dataset.id) open(by[e.target.dataset.id]); });
  document.querySelectorAll('.ppl button').forEach(function (b) { b.onclick = function () {
    var same = bl.dataset.who === b.dataset.who; bl.dataset.who = same ? '' : b.dataset.who; bl.classList.toggle('pick', !same);
    bl.querySelectorAll('span').forEach(function (s) { s.classList.toggle('on', s.dataset.who === b.dataset.who); });
  }; });

  function file(c) {
    var clip = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>';
    return '<a class="file' + (c.picture ? ' big' : '') + '" href="' + esc(c.file) + '" target="_blank" rel="noopener">' + (c.picture ? '<img src="' + esc(c.file) + '" alt="">' : clip) + '<span>' + esc(c.file_name) + '</span></a>';
  }

  /* ── Коммит терезесі ── */
  var dlg = $('dlg');
  function open(c) {
    var full = false, p = by[c.parent];
    dlg.className = 'b' + c.color; $('d-m').textContent = c.message;
    $('d-i').innerHTML = '<span class="ava">' + esc(c.letter) + '</span><span>' + esc(c.author) + '</span><span>' + c.date + '</span><span class="sha" title="' + c.sha + '">' + c.sha.slice(0, 7) + '</span><span><span class="plus">+' + c.added + '</span> <span class="minus">−' + c.removed + '</span></span>';
    [c.parent, c.merge].forEach(function (id) { if (!by[id]) return; var b = document.createElement('button'); b.type = 'button'; b.textContent = L.parent + ' ' + by[id].sha.slice(0, 7); b.onclick = function () { open(by[id]); }; $('d-i').appendChild(b); });
    function body() { $('d-d').innerHTML = full || !p ? esc(c.content) : Diff.html(p.content, c.content); }
    body();
    $('d-n').innerHTML = c.notes.map(function (n) { return '<div class="note"><q>' + esc(n.quote) + '</q>' + esc(n.text) + '</div>'; }).join('') + (c.file ? '<div class="files">' + file(c) + '</div>' : '');
    var acts = $('d-b'); acts.innerHTML = '';
    function add(cls, text, fn) { var b = document.createElement('button'); b.type = 'button'; b.className = cls; b.textContent = text; b.onclick = function () { fn(b); }; acts.appendChild(b); }
    // Кез келген коммиттен өзгертуге болады: өз тармағыңның ұшы болса — сол жалғасады, әйтпесе жаңа тармақ ашылады
    if (D.can_fork) {
      var tip = D.own && D.branches.some(function (b) { return b.id === D.own && b.head === c.id; }), main = D.can_revert && c.id === D.head;
      add('btn-gold', tip || main ? L.go : L.fork, function () { location.href = D.modify_url + (tip ? '?branch=' + D.own : main ? '' : '?fork=1&base=' + c.id); });
    }
    if (p) add('btn-line', L.full, function (b) { full = !full; b.textContent = full ? L.diff : L.full; body(); });
    if (D.can_revert && c.id !== D.head && c.content !== by[D.head].content) add('btn-line', L.revert, function () { if (!confirm(L.sure)) return; var f = $('rv'); f.action = D.revert_url.replace('00000000-0000-0000-0000-000000000000', c.id); f.submit(); });
    if (!dlg.open) dlg.showModal(); dlg.scrollTop = 0;
  }
  dlg.querySelector('.x').onclick = function () { dlg.close(); };
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });

  /* ── Қойындылар ── */
  function tab(n) {
    document.querySelectorAll('.tabs button').forEach(function (b) { b.setAttribute('aria-selected', b.dataset.p === n); });
    ['graph', 'log', 'blame'].forEach(function (p) { $('p-' + p).hidden = p !== n; });
    try { history.replaceState(null, '', '#' + n); } catch (e) { }
    if (n === 'graph') { if (!drawn) draw(); } else if (n === 'log') gutter();
  }
  document.querySelectorAll('.tabs button').forEach(function (b) { b.onclick = function () { tab(b.dataset.p); }; });
  var first = location.hash.slice(1);
  document.fonts.ready.then(function () { tab(['graph', 'log', 'blame'].indexOf(first) > -1 ? first : innerWidth < 700 ? 'log' : 'graph'); });
  addEventListener('resize', function () { if (!$('p-graph').hidden) fit(); if (!$('p-log').hidden) gutter(); });
});
