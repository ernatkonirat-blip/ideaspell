/* Идеяның жолы: коммиттер мен тармақтардың орны және олардың шағын, тірі суреті (фильм мен куәлікте) */
window.IdeaPath = (function () {
  var NS = 'http://www.w3.org/2000/svg';
  function layout(D) {
    var C = D.commits, by = {}, lane = { '': 0 }, busy = [];
    C.forEach(function (c) { by[c.id] = c; });
    // Баған — тарихтағы тереңдік: қатар жүрген тармақтар бірінің астында бірі тұрады
    C.forEach(function (c) { c.i = Math.max(by[c.parent] ? by[c.parent].i + 1 : 0, by[c.merge] ? by[c.merge].i + 1 : 0); });
    // Әр тармаққа бос жол табылады: 0 — негізгі, сосын төмен, жоғары, төмен…
    D.branches.forEach(function (b) {
      var own = C.filter(function (c) { return c.branch === b.id; }); if (!own.length) return;
      var from = by[own[0].parent] ? by[own[0].parent].i : 0, to = own[own.length - 1].i + .5;
      C.forEach(function (c) { if (c.merge && by[c.merge] && by[c.merge].branch === b.id) to = Math.max(to, c.i); });
      for (var n = 1; ; n++) {
        var l = n % 2 ? (n + 1) / 2 : -n / 2;
        if (!busy.some(function (x) { return x.l === l && x.from < to && from < x.to; })) { busy.push({ l: l, from: from, to: to }); lane[b.id] = l; break; }
      }
    });
    var used = Object.keys(lane).map(function (k) { return lane[k]; });
    return { by: by, lane: lane, used: used, low: Math.min.apply(0, used), high: Math.max.apply(0, used), cols: Math.max.apply(0, C.map(function (c) { return c.i; })) };
  }

  /* host ішіне сызады. Қайтарады: show(c, ms) — бір коммитті өсіру, look(c, ms) — соған қарау, fit(ms) — бәрін сыйдыру */
  function mini(host, D) {
    var P = layout(D), S = 118, H = 58, R = 11, svg = el('svg', {}), world = el('g', {}), lines = el('g', {}), dots = el('g', {}), nodes = {};
    function el(t, a) { var e = document.createElementNS(NS, t); for (var k in a) e.setAttribute(k, a[k]); return e; }
    svg.setAttribute('aria-hidden', 'true'); svg.style.cssText = 'display:block;width:100%;height:100%;overflow:visible';
    world.append(lines, dots); svg.append(world); host.append(svg);
    D.commits.forEach(function (c) {
      c.px = c.i * S; c.py = P.lane[c.branch] * H;
      var n = nodes[c.id] = { edges: [] };
      [[c.parent, c.color], [c.merge, P.by[c.merge] ? P.by[c.merge].color : 0]].forEach(function (p) {
        var a = P.by[p[0]]; if (!a) return;
        var d = 'M' + a.px + ' ' + a.py + 'C' + (a.px + S * .55) + ' ' + a.py + ' ' + (c.px - S * .55) + ' ' + c.py + ' ' + c.px + ' ' + c.py;
        var wide = el('path', { d: d, 'class': 'b' + p[1], stroke: 'rgba(var(--k),.18)', 'stroke-width': 9, fill: 'none', 'stroke-linecap': 'round', pathLength: 1, 'stroke-dasharray': '1 1' });
        var main = el('path', { d: d, 'class': 'b' + p[1], stroke: 'rgb(var(--k))', 'stroke-width': 2.6, fill: 'none', 'stroke-linecap': 'round', pathLength: 1, 'stroke-dasharray': '1 1' });
        lines.append(wide, main); n.edges.push(wide, main);
      });
      var g = el('g', { 'class': 'b' + c.color, transform: 'translate(' + c.px + ' ' + c.py + ')' }), r = c.kind === 'merge' || c.id === D.head ? R + 4 : R;
      g.innerHTML = '<g class="ip-n"><circle r="' + (r + 8) + '" fill="rgba(var(--k),.16)"/><circle r="' + r + '" fill="#0b0a22" stroke="rgb(var(--k))" stroke-width="2.6"/>' +
        (c.kind === 'merge' ? '<circle r="5" fill="rgb(var(--k))"/>' : '<text text-anchor="middle" y="4.5" style="font:600 13px Cinzel,serif" fill="rgb(var(--k))"></text>') + '</g>';
      if (c.kind !== 'merge') g.querySelector('text').textContent = c.letter;
      dots.append(g); n.g = g.firstChild; n.g.style.transformBox = 'fill-box'; n.g.style.transformOrigin = 'center';
    });
    function put(x, y, k, ms) { world.style.transition = ms && !Fx.calm ? 'transform ' + ms + 'ms cubic-bezier(.77,0,.175,1)' : 'none'; world.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + k + ')'; }
    var api = {
      plan: P,
      hide: function () { for (var k in nodes) { nodes[k].g.style.opacity = 0; nodes[k].edges.forEach(function (e) { e.style.strokeDashoffset = 1; }); } },
      show: function (c, ms) {
        var n = nodes[c.id], t = Fx.calm ? 0 : ms;
        n.edges.forEach(function (e) { e.style.strokeDashoffset = 0; if (t) e.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], { duration: t, easing: 'cubic-bezier(.77,0,.175,1)' }); });
        n.g.style.opacity = 1;
        if (t) n.g.animate([{ opacity: 0, transform: 'scale(.6)' }, { opacity: 1, transform: 'scale(1.35)', offset: .6 }, { opacity: 1, transform: 'none' }], { duration: 520, delay: n.edges.length ? t * .8 : 0, easing: 'cubic-bezier(.23,1,.32,1)', fill: 'backwards' });
      },
      look: function (c, ms) { var w = host.clientWidth, h = host.clientHeight, k = Math.min(1.15, h / ((P.high - P.low) * H + 74)); put(w * .56 - c.px * k, h / 2 - (P.low + P.high) / 2 * H * k, k, ms); },
      fit: function (ms) { var w = host.clientWidth, h = host.clientHeight, W = P.cols * S, k = Math.min(1.25, (w - 56) / (W || 1), h / ((P.high - P.low) * H + 74)); put((w - W * k) / 2, h / 2 - (P.low + P.high) / 2 * H * k, k, ms); },
      spot: function (c) { var r = nodes[c.id].g.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }
    };
    return api;
  }
  return { layout: layout, mini: mini };
})();
