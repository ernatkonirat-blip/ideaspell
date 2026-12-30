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
  var GOLD = glow('255,214,110'), LILAC = glow('190,150,255'), WHITE = glow('235,230,255'), FIRE = glow('255,120,30'), FLAKE = flake();
  // Күл қиқымы: қараған қағаз, бір шеті әлі қызарып тұр
  function flake() {
    var c = document.createElement('canvas'), x = c.getContext('2d'), g = x.createLinearGradient(0, 32, 0, 0);
    c.width = c.height = 32;
    g.addColorStop(0, '#ff8a2a'); g.addColorStop(.22, '#6b3a2c'); g.addColorStop(.5, '#4d4653'); g.addColorStop(1, '#7d7484');
    x.fillStyle = g; x.beginPath();
    [[4, 13], [11, 4], [19, 7], [28, 3], [27, 15], [30, 24], [19, 22], [13, 29], [8, 22]].forEach(function (p) { x.lineTo(p[0], p[1]); });
    x.fill();
    return c;
  }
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
        tx.globalAlpha = Math.min(1, k * 1.6) * (b.ash ? .85 : 1);
        if (!b.ash) { tx.drawImage(b.g, b.x - r, b.y - r, r * 2, r * 2); return true; }
        // Күл айналып, аударылып, жан-жаққа тербеліп ұшады
        var a = b.life * b.spin + b.max * 9, cs = Math.cos(a), sn = Math.sin(a), flat = Math.sin(a * 1.7), q = dpr();
        b.x += Math.sin(a * .9) * 26 * dt;
        tx.setTransform(cs * q, sn * q, -sn * flat * q, cs * flat * q, b.x * q, b.y * q);
        tx.drawImage(b.g, -r, -r, r * 2, r * 2); tx.setTransform(q, 0, 0, q, 0, 0);
        return true;
      });
      if (bits.length) requestAnimationFrame(step); else { top.remove(); top = null; }
    });
  }
  function bit(x, y, a, v, o) {
    var life = o.life || rnd(.7, 1.5);
    return { x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: o.r || rnd(3, 8), g: o.g, life: life, max: life, wait: o.wait || 0, drag: o.drag == null ? 1.8 : o.drag, grav: o.grav == null ? 120 : o.grav, ash: o.ash, spin: rnd(-3, 3) };
  }
  function burst(x, y, n, wait) {
    var gs = [GOLD, GOLD, LILAC, WHITE];
    spray(Array.from({ length: n || 60 }, function () { return bit(x, y, rnd(0, 6.283), rnd(60, 420), { g: gs[Math.floor(Math.random() * 4)], wait: wait || 0 }); }));
  }
  function fireworks() {
    [[.24, .3, .15], [.76, .26, .45], [.5, .16, .8], [.14, .5, 1.15], [.86, .5, 1.4]].forEach(function (p) { burst(innerWidth * p[0], innerHeight * p[1], 55, p[2]); });
  }

  /* Қайталанатын жұмсақ шу, N×N: оттың шеті мен жалынның тілдері осыдан шығады */
  var N = 256;
  function noise(cells) {
    var out = new Float32Array(N * N), amp = .55, sum = 0;
    cells.forEach(function (c) {
      var v = Array.from({ length: c * c }, Math.random);
      for (var j = 0; j < N; j++) for (var i = 0; i < N; i++) {
        var u = i / N * c, q = j / N * c, a = Math.floor(u), b = Math.floor(q), a1 = (a + 1) % c, b1 = (b + 1) % c * c;
        u -= a; q -= b; u = u * u * (3 - 2 * u); q = q * q * (3 - 2 * q); b *= c;
        out[j * N + i] += amp * ((v[b + a] * (1 - u) + v[b + a1] * u) * (1 - q) + (v[b1 + a] * (1 - u) + v[b1 + a1] * u) * q);
      }
      sum += amp; amp *= .55;
    });
    return out.map(function (v) { return v / sum; });
  }

  /* Canvas-тағы картаны төменнен жоғары қарай өртейді. Қағаз қараяды, шеті қызарады, жалын картадан асып ирелеңдейді */
  function burn(card, ms) {
    return new Promise(function (done) {
      if (calm) { card.style.opacity = 0; return done(); }
      var box = card.getBoundingClientRect(), w = card.width, h = card.height, x = card.getContext('2d'), src = document.createElement('canvas');
      src.width = w; src.height = h; src.getContext('2d').drawImage(card, 0, 0); x.resetTransform();
      // gw×gh — карта торы, FW×FH — жалын торы: жан-жағынан артық жері бар
      var gw = Math.min(240, Math.round(box.width * .55)), gh = Math.round(gw * h / w), cell = box.width / gw;
      var side = Math.round(gw * .14), over = Math.round(gh * .2), under = 6, FW = gw + side * 2, FH = gh + over + under;
      function layer(a, b) { var c = document.createElement('canvas'); c.width = a; c.height = b; var q = c.getContext('2d'); return { c: c, x: q, i: q.createImageData(a, b) }; }
      var mask = layer(gw, gh), soot = layer(gw, gh), fire = layer(FW, FH), paper = noise([7, 15, 38]), tongue = noise([12, 26]), f = new Float32Array(FW * FH);
      for (var j = 0; j < FH; j++) for (var i = 0; i < FW; i++)
        f[j * FW + i] = (1 - (j - over) / gh) * .72 + paper[(j % N) * N + i % N] * .46 - .02;
      fire.c.style.cssText = 'position:fixed;pointer-events:none;z-index:9400;mix-blend-mode:screen;left:' + (box.left - side * cell) + 'px;top:' + (box.top - over * cell) + 'px;width:' + FW * cell + 'px;height:' + FH * cell + 'px';
      document.body.appendChild(fire.c);
      var t0 = performance.now(), prev = t0, y0 = scrollY, F = fire.i.data, M = mask.i.data, S = soot.i.data;
      requestAnimationFrame(function step(now) {
        var t = (now - t0) / 1000, k = Math.min(1, t * 1000 / ms), line = .02 + k * 1.09, lit = Math.min(1, k * 9), front = [];
        for (var j = 0, p = 0; j < FH; j++) {
          var y = j - over, sway = Math.sin(t * 5 + j * .09) * 3 + Math.sin(t * 8.3 + j * .21) * 1.6;
          for (var i = 0; i < FW; i++, p++) {
            var d = f[p] - line, o = p * 4, X = i - side, on = X >= 0 && X < gw && y >= 0 && y < gh, heat = 0;
            if (d > -.05 && d < .26) {
              // Екі қабат шу әр жылдамдықпен жоғары ағады: жалын бір орында тұрмайды
              var n = tongue[(((j * .5 + t * 62) | 0) % N) * N + (((i * 1.3 + sway + N) | 0) % N)] * .62 + tongue[((j + t * 150 | 0) % N) * N + (((i * 2.4 + sway + 90) | 0) % N)] * .38;
              heat = d < 0 ? 1 + d / .03 - (on ? 0 : 1) : Math.max((1 - d / .26) * 1.3 + (n - .5) * 3 - .62, .42 - d * 4.6);
              // Картадан тыс жерде қағаз жоқ: жалын тек жиегінен сәл асады, үстінен тіл болып созылады
              if (!on) heat = y >= gh ? 0 : heat - Math.pow(Math.max(-X, X - gw, 0) / side, .7) * 1.5 - Math.max(0, -y) / over * 1.2;
              if (on) { var rim = 1 - Math.abs(d - .008) / .022; if (rim > 0) heat = Math.max(heat, rim * (.62 + n * .6)); }
              heat = Math.max(0, Math.min(1.15, heat * lit));
              if (on && d > 0 && d < .02 && Math.random() < .012) front.push(p);
            }
            F[o] = 255 * Math.min(1, heat * 2.1); F[o + 1] = 255 * Math.max(0, Math.min(1, heat * 1.35 - .3)); F[o + 2] = 255 * Math.max(0, heat * 1.7 - 1.15); F[o + 3] = 255 * Math.min(1, heat * 1.5);
            if (on) {
              var c = (y * gw + X) * 4;
              M[c + 3] = 255 * Math.max(0, Math.min(1, d / .012));
              var s = Math.max(0, Math.min(1, 1 - (d - .02) / .13));
              S[c] = 34 * (1 - s); S[c + 1] = 10 * (1 - s); S[c + 3] = 238 * s * s * (3 - 2 * s);
            }
          }
        }
        fire.c.style.transform = 'translateY(' + (y0 - scrollY) + 'px)';
        fire.x.putImageData(fire.i, 0, 0); mask.x.putImageData(mask.i, 0, 0); soot.x.putImageData(soot.i, 0, 0);
        x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, w, h); x.drawImage(src, 0, 0);
        x.globalCompositeOperation = 'source-atop'; x.drawImage(soot.c, 0, 0, w, h);
        x.globalCompositeOperation = 'destination-in'; x.drawImage(mask.c, 0, 0, w, h);
        if (now - prev > 34 && front.length) {
          prev = now;
          var r = fire.c.getBoundingClientRect();
          spray(Array.from({ length: 7 }, function (_, n) {
            var p = front[Math.floor(Math.random() * front.length)], ash = n < 3, size = box.width / 400;
            return bit(r.left + p % FW * cell, r.top + Math.floor(p / FW) * cell, rnd(-2.4, -.7), rnd(30, ash ? 90 : 190), { g: ash ? FLAKE : n < 5 ? FIRE : GOLD, ash: ash, r: (ash ? rnd(2, 8.5) : rnd(2, 6)) * size, grav: ash ? -26 : -90, drag: ash ? .5 : .8, life: ash ? rnd(1.6, 3.2) : rnd(.7, 1.9) });
          }));
        }
        if (k < 1) return requestAnimationFrame(step);
        fire.c.remove(); card.style.opacity = 0; done();
      });
    });
  }

  /* QR-мөр. Модульдер жан-жақтан ұшып келіп, орнына қонады, соңында мөр басылады */
  function palette(el) { return getComputedStyle(el).getPropertyValue('--k').trim() || '244,207,103'; }
  function plate(x, s, k) {
    var c = k.split(',').map(function (v) { return Math.round(+v + (255 - v) * .45); });
    x.fillStyle = 'rgb(' + c + ')'; x.beginPath(); x.roundRect(0, 0, s, s, s * .04); x.fill();
  }
  function modules(x, s, rows) {
    var n = rows.length, m = s / (n + 4);
    x.fillStyle = '#12061f';
    rows.forEach(function (r, j) { for (var i = 0; i < n; i++) if (r[i] === '1') x.fillRect(Math.floor((i + 2) * m), Math.floor((j + 2) * m), Math.ceil(m), Math.ceil(m)); });
  }
  var ids = 0;
  function ring(el, text) {
    var id = 'ring' + (++ids), t = '';
    for (var a = 0; a < 72; a++) t += '<path d="M150 ' + (a % 6 ? 6 : 1) + 'V11" transform="rotate(' + a * 5 + ' 150 150)" stroke="rgba(var(--k),' + (a % 6 ? .45 : .95) + ')"/>';
    el.innerHTML = '<svg viewBox="0 0 300 300" aria-hidden="true"><defs><path id="' + id + '" d="M150 150m-126 0a126 126 0 1 1 252 0a126 126 0 1 1 -252 0"/></defs><g class="r2">' + t + '</g><circle cx="150" cy="150" r="139"/><circle cx="150" cy="150" r="120" stroke-dasharray="2 6"/><g class="r1"><text><textPath href="#' + id + '" textLength="780"></textPath></text></g></svg><canvas role="img" aria-label="QR"></canvas>';
    el.querySelector('textPath').textContent = text;
  }
  function seal(el, s, delay) {
    var rows = s.matrix.split('/'), n = rows.length, one = 'IDEASPELL \u2726 ' + s.number + ' \u2726 ' + s.date + ' \u2726 ';
    el.classList.remove('wait'); el.classList.add('k-' + s.kind);
    if (!el.querySelector('canvas')) ring(el, '');
    el.querySelector('textPath').textContent = one + one;
    var c = el.querySelector('canvas'), x = c.getContext('2d'), S = c.width = c.height = (n + 4) * 12, k = palette(el);
    function finish() { x.globalAlpha = 1; x.clearRect(0, 0, S, S); plate(x, S, k); modules(x, S, rows); }
    if (calm) { finish(); return Promise.resolve(); }
    var m = 12, bits = [];
    rows.forEach(function (r, j) { for (var i = 0; i < n; i++) if (r[i] === '1') {
      var a = rnd(0, 6.283), d = rnd(.45, .95) * S, far = Math.hypot(i - n / 2, j - n / 2) / n;
      bits.push({ x: (i + 2) * m, y: (j + 2) * m, fx: S / 2 + Math.cos(a) * d, fy: S / 2 + Math.sin(a) * d, w: far * .55 + rnd(0, .16) });
    } });
    return new Promise(function (done) {
      var t0 = performance.now() + (delay || 0);
      requestAnimationFrame(function step(now) {
        var t = Math.max(0, (now - t0) / 1500), p = Math.max(0, Math.min(1, (t - .72) / .28));
        x.clearRect(0, 0, S, S);
        x.globalAlpha = p; plate(x, S, k);
        bits.forEach(function (b) {
          var q = Math.max(0, Math.min(1, (t - b.w * .6) / .5)), e = 1 - Math.pow(1 - q, 3);
          if (!q) return;
          var w = m * (1.5 - .5 * e), X = b.fx + (b.x - b.fx) * e, Y = b.fy + (b.y - b.fy) * e;
          x.globalAlpha = Math.min(1, q * 2); x.fillStyle = 'rgb(' + k + ')'; x.fillRect(X, Y, w, w);
          if (p) { x.globalAlpha = p; x.fillStyle = '#12061f'; x.fillRect(X, Y, w, w); }
        });
        if (t < 1) return requestAnimationFrame(step);
        finish(); el.classList.add('done');
        var box = el.getBoundingClientRect(); burst(box.left + box.width / 2, box.top + box.height / 2, 54);
        done();
      });
    });
  }
  /* Жүктеп алатын мөр: атауы, нөмірі және QR бір суретте */
  function sealFile(s, title) {
    var c = document.createElement('canvas'), x = c.getContext('2d'), k = palette(document.querySelector('.seal')), rows = s.matrix.split('/'), g, line = '', y = 150;
    c.width = 900; c.height = 1200;
    g = x.createRadialGradient(450, 640, 60, 450, 640, 800); g.addColorStop(0, '#2a1650'); g.addColorStop(1, '#070312');
    x.fillStyle = g; x.fillRect(0, 0, 900, 1200);
    x.strokeStyle = 'rgb(' + k + ')'; x.lineWidth = 3; x.strokeRect(36, 36, 828, 1128); x.lineWidth = 1; x.strokeRect(50, 50, 800, 1100);
    x.textAlign = 'center'; x.fillStyle = 'rgb(' + k + ')'; x.font = '600 46px Cinzel, serif';
    title.split(/\s+/).forEach(function (w) { if (line && x.measureText(line + w).width > 700 && y < 260) { x.fillText(line.trim(), 450, y); y += 58; line = ''; } line += w + ' '; });
    while (x.measureText(line).width > 720) line = line.slice(0, -4) + '\u2026';
    x.fillText(line.trim(), 450, y);
    x.save(); x.translate(180, 340); plate(x, 540, k); modules(x, 540, rows); x.restore();
    x.fillStyle = 'rgb(' + k + ')'; x.font = '600 40px Cinzel, serif'; x.fillText(s.number + '  \u2726  ' + s.date, 450, 975);
    x.font = '600 30px Cinzel, serif'; x.fillText('IDEASPELL', 450, 1060); x.font = '26px "Crimson Text", serif'; x.fillText(location.host, 450, 1102);
    var a = document.createElement('a'); a.href = c.toDataURL('image/png'); a.download = 'ideaspell-' + s.number + '.png'; a.click();
  }
  /* Сөздер бірінен соң бірі сиядай сіңіп шығады */
  function ink(el, delay) {
    if (calm) return;
    var parts = el.textContent.split(/(\s+)/), n = parts.length / 2, gap = Math.min(55, 1300 / n);
    el.textContent = '';
    parts.forEach(function (w, i) {
      if (!w.trim()) { el.appendChild(document.createTextNode(w)); return; }
      var s = document.createElement('span'); s.textContent = w; s.style.display = 'inline-block'; s.style.maxWidth = '100%'; el.appendChild(s);
      s.animate([{ opacity: 0, filter: 'blur(7px)', transform: 'translateY(7px)' }, { opacity: 1, filter: 'blur(0)', transform: 'none' }], { duration: 520, delay: delay + i / 2 * gap, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sky); else sky();
  // Қосылған суретті басса, сол беттің үстінде толық ашылады
  addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('.file'), im = a && a.querySelector('img'); if (!im || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    var d = document.createElement('dialog'), big = new Image(); big.src = im.src; big.alt = a.textContent.trim();
    d.className = 'zoomed'; d.appendChild(big); document.body.appendChild(d); d.showModal(); d.onclick = function () { d.close(); }; d.onclose = function () { d.remove(); };
  });
  // Бір форма екі рет жіберілмейді: екінші сұраныс «табылмады» бетіне апарып тастайтын
  var sent = new Set();
  addEventListener('pageshow', function () { sent.clear(); });
  addEventListener('submit', function (e) { if (e.defaultPrevented) return; if (sent.has(e.target)) e.preventDefault(); else sent.add(e.target); });
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.toasts li').forEach(function (li) {
      li.querySelector('button').onclick = function () { li.remove(); };
      if (!li.classList.contains('error')) setTimeout(function () { li.style.opacity = 0; setTimeout(function () { li.remove(); }, 400); }, 5000);
    });
  });
  return { seal: seal, ring: ring, sealFile: sealFile, ink: ink, burst: burst, fireworks: fireworks, burn: burn, calm: calm };
})();
