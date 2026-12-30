/* IdeaSpell эффектілері: жұлдызды фон, ұшқындар, сбитоктың өртенуі, отшашу */
window.Fx = (function () {
  var calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  var cv, cx, W, H, stars = [], motes = [], bits = [], last = 0, running = false;

  // Жарқыл бір рет салынады, сосын сурет ретінде қолданылады: shadowBlur-дан әлдеқайда жеңіл
  function glow(rgb) {
    var c = document.createElement('canvas'), x = c.getContext('2d'), g;
    c.width = c.height = 32;
    g = x.createRadialGradient(16, 16, 0, 16, 16, 16);
    g.addColorStop(0, 'rgba(' + rgb + ',1)'); g.addColorStop(.25, 'rgba(' + rgb + ',.55)'); g.addColorStop(1, 'rgba(' + rgb + ',0)');
    x.fillStyle = g; x.fillRect(0, 0, 32, 32);
    return c;
  }
  var GOLD = glow('255,214,110'), LILAC = glow('190,150,255'), WHITE = glow('235,230,255'), FIRE = glow('255,120,30'), ASH = glow('150,140,150');
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function dpr() { return Math.min(devicePixelRatio || 1, 2); }

  function size() {
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr(); cv.height = H * dpr();
    var n = Math.min(190, W * H / 7000);
    stars = Array.from({ length: n }, function () { return { x: Math.random() * W, y: Math.random() * H, r: rnd(.8, 2.6), s: rnd(.4, 1.5), p: rnd(0, 6.3), g: Math.random() < .7 ? WHITE : GOLD }; });
    motes = Array.from({ length: n / 6 }, function () { return { x: Math.random() * W, y: Math.random() * H, r: rnd(2, 5), v: rnd(6, 20), d: rnd(4, 16), p: rnd(0, 6.3), g: Math.random() < .6 ? GOLD : LILAC }; });
  }
  function dot(g, x, y, r, a) { if (a > 0) { cx.globalAlpha = Math.min(1, a); cx.drawImage(g, x - r, y - r, r * 2, r * 2); } }
  function draw(now) {
    var dt = Math.min(.05, (now - last) / 1000), t = now / 1000;
    last = now;
    cx.setTransform(dpr(), 0, 0, dpr(), 0, 0);
    cx.clearRect(0, 0, W, H);
    cx.globalCompositeOperation = 'lighter';
    stars.forEach(function (s) { dot(s.g, s.x, s.y, s.r, .25 + .55 * (.5 + .5 * Math.sin(t * s.s + s.p))); });
    motes.forEach(function (m) {
      m.y -= m.v * dt; if (m.y < -8) { m.y = H + 8; m.x = Math.random() * W; }
      dot(m.g, m.x + Math.sin(t * .4 + m.p) * m.d, m.y, m.r, .4);
    });
  }
  function loop(now) { if (!running) return; draw(now); requestAnimationFrame(loop); }
  function start() { if (!running && !calm) { running = true; last = performance.now(); requestAnimationFrame(loop); } }

  function sky() {
    cv = document.getElementById('fx');
    if (!cv) return;
    cx = cv.getContext('2d'); size(); draw(0); start();
    var wait; addEventListener('resize', function () { clearTimeout(wait); wait = setTimeout(function () { size(); if (calm) draw(0); }, 150); });
    document.addEventListener('visibilitychange', function () { if (document.hidden) running = false; else start(); });
  }

  /* Алдыңғы қабат: отшашу мен ұшқындар. Бөлшек қалмаса, canvas жойылады */
  var top, tx, tl;
  function spray(list) {
    if (calm) return;
    bits = bits.concat(list);
    if (top) return;
    top = document.createElement('canvas'); tx = top.getContext('2d');
    top.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9500';
    top.width = innerWidth * dpr(); top.height = innerHeight * dpr();
    document.body.appendChild(top); tl = performance.now();
    requestAnimationFrame(function step(now) {
      var dt = Math.min(.05, (now - tl) / 1000); tl = now;
      tx.setTransform(dpr(), 0, 0, dpr(), 0, 0); tx.clearRect(0, 0, innerWidth, innerHeight);
      bits = bits.filter(function (b) {
        if ((b.wait -= dt) > 0) return true;
        b.life -= dt; if (b.life <= 0) return false;
        b.vx *= 1 - b.drag * dt; b.vy = b.vy * (1 - b.drag * dt) + b.grav * dt;
        b.x += b.vx * dt; b.y += b.vy * dt;
        var k = b.life / b.max, r = b.r * (b.ash ? 1 : .4 + .6 * k);
        tx.globalCompositeOperation = b.ash ? 'source-over' : 'lighter';
        tx.globalAlpha = Math.min(1, k * 1.6) * (b.ash ? .5 : 1);
        tx.drawImage(b.g, b.x - r, b.y - r, r * 2, r * 2);
        return true;
      });
      if (bits.length) requestAnimationFrame(step); else { top.remove(); top = null; }
    });
  }
  function bit(x, y, a, v, o) {
    var life = o.life || rnd(.7, 1.5);
    return { x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: o.r || rnd(3, 8), g: o.g, life: life, max: life, wait: o.wait || 0, drag: o.drag == null ? 1.8 : o.drag, grav: o.grav == null ? 120 : o.grav, ash: o.ash };
  }
  function burst(x, y, n, wait) {
    var gs = [GOLD, GOLD, LILAC, WHITE];
    spray(Array.from({ length: n || 60 }, function () { return bit(x, y, rnd(0, 6.283), rnd(60, 420), { g: gs[Math.floor(Math.random() * 4)], wait: wait || 0 }); }));
  }
  function fireworks() {
    [[.24, .3, .15], [.76, .26, .45], [.5, .16, .8], [.14, .5, 1.15], [.86, .5, 1.4]].forEach(function (p) { burst(innerWidth * p[0], innerHeight * p[1], 55, p[2]); });
  }

  /* Canvas-тағы сбитокты төменнен жоғары қарай өртейді */
  function burn(card, ms) {
    return new Promise(function (done) {
      if (calm) { card.style.opacity = 0; return done(); }
      var w = card.width, h = card.height, x = card.getContext('2d'), src = document.createElement('canvas');
      src.width = w; src.height = h; src.getContext('2d').drawImage(card, 0, 0);
      var gw = 110, gh = Math.round(gw * h / w), mask = document.createElement('canvas'), edge = document.createElement('canvas');
      mask.width = edge.width = gw; mask.height = edge.height = gh;
      var mx = mask.getContext('2d'), ex = edge.getContext('2d'), mi = mx.createImageData(gw, gh), ei = ex.createImageData(gw, gh);
      // Бірнеше деңгейлі шу: оттың шеті тегіс емес, тілденіп шығады
      var f = new Float32Array(gw * gh), seeds = [7, 15, 34].map(function (n) { return { n: n, v: Array.from({ length: (n + 2) * (n * 2 + 4) }, Math.random) }; });
      for (var j = 0; j < gh; j++) for (var i = 0; i < gw; i++) {
        var v = 0, amp = .55;
        seeds.forEach(function (s) {
          var u = i / gw * s.n, q = j / gw * s.n, a = Math.floor(u), b = Math.floor(q), fu = u - a, fq = q - b, R = s.n + 2;
          fu = fu * fu * (3 - 2 * fu); fq = fq * fq * (3 - 2 * fq);
          v += amp * ((s.v[b * R + a] * (1 - fu) + s.v[b * R + a + 1] * fu) * (1 - fq) + (s.v[(b + 1) * R + a] * (1 - fu) + s.v[(b + 1) * R + a + 1] * fu) * fq);
          amp *= .55;
        });
        f[j * gw + i] = (1 - j / gh) * .72 + v * .42;
      }
      var t0 = performance.now(), prev = t0;
      requestAnimationFrame(function step(now) {
        var k = Math.min(1, (now - t0) / ms), line = -.08 + k * 1.3, box = card.getBoundingClientRect(), front = [];
        for (var p = 0; p < f.length; p++) {
          var d = f[p] - line, o = p * 4;
          mi.data[o + 3] = Math.max(0, Math.min(1, d / .025)) * 255;
          var e = Math.max(0, 1 - Math.abs(d - .02) / .075), dark = Math.max(0, 1 - Math.abs(d - .1) / .1);
          ei.data[o] = 255 * e; ei.data[o + 1] = (60 + 170 * e * e) * e; ei.data[o + 2] = 50 * e * e * e;
          ei.data[o + 3] = Math.max(e, dark * .75) * 255;
          if (e > .8 && Math.random() < .02) front.push(p);
        }
        mx.putImageData(mi, 0, 0); ex.putImageData(ei, 0, 0);
        x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, w, h); x.drawImage(src, 0, 0);
        x.drawImage(edge, 0, 0, w, h);
        x.globalCompositeOperation = 'destination-in'; x.drawImage(mask, 0, 0, w, h);
        if (now - prev > 30) {
          prev = now;
          spray(front.slice(0, 9).map(function (p, n) {
            var px = box.left + (p % gw) / gw * box.width, py = box.top + Math.floor(p / gw) / gh * box.height, ash = n % 3 === 0;
            return bit(px, py, rnd(-2.3, -.8), rnd(20, 110), { g: ash ? ASH : FIRE, ash: ash, r: ash ? rnd(1.5, 4) : rnd(3, 9), grav: ash ? -14 : -60, drag: .7, life: rnd(.8, 2) });
          }));
        }
        if (k < 1) requestAnimationFrame(step); else { card.style.opacity = 0; done(); }
      });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sky); else sky();
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.toasts li').forEach(function (li) {
      li.querySelector('button').onclick = function () { li.remove(); };
      if (!li.classList.contains('error')) setTimeout(function () { li.style.opacity = 0; setTimeout(function () { li.remove(); }, 400); }, 5000);
    });
  });
  return { burst: burst, fireworks: fireworks, burn: burn, calm: calm };
})();
