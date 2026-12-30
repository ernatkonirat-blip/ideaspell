/* Заклинание салу: карта үстінде сиқыр шеңбері сызылады, сосын әр заклинание өз күшін көрсетеді */
window.Spells = (function () {
  var RGB = { anonymous: '192,146,255', boomerang: '255,176,96', shield: '126,232,224' };
  var RUNES = '\u16A0\u16A2\u16A6\u16A8\u16B1\u16B2\u16B7\u16B9\u16BA\u16BE\u16C1\u16C3\u16C7\u16C8\u16C9\u16CA\u16CF\u16D2\u16D6\u16D7\u16DA\u16DE'.split('');
  function clamp(v) { return Math.max(0, Math.min(1, v)); }
  function out(v) { return 1 - Math.pow(1 - clamp(v), 3); }
  function rnd(a, b) { return a + Math.random() * (b - a); }

  /* type — заклинание, target — карта, word — аты жасырылатын адамның ник-аты */
  function cast(type, target, word) {
    return new Promise(function (done) {
      if (Fx.calm) return done();
      var c = document.createElement('canvas'), x = c.getContext('2d'), q = Math.min(devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
      c.width = W * q; c.height = H * q; c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:9300;pointer-events:none'; document.body.appendChild(c);
      var b = target.getBoundingClientRect(), X = b.left + b.width / 2, Y = Math.max(120, Math.min(H - 120, b.top + b.height / 2)), R = Math.min(b.width * .62, H * .4, W * .46), rgb = RGB[type], T = 2600, t0 = performance.now(), hit = false;
      var smoke = Array.from({ length: 70 }, function () { return { a: rnd(0, 6.28), d: rnd(.2, 1), r: rnd(18, 60), s: rnd(-.5, .5), w: rnd(0, .3) }; });
      // Қалқан торы: алтыбұрыштар ортадан шетіне қарай ашылады
      var hex = [], s = R / 5.2;
      for (var j = -7; j <= 7; j++) for (var i = -7; i <= 7; i++) { var hx = (i + (j & 1) / 2) * s * 1.74, hy = j * s * 1.5, hd = Math.hypot(hx, hy); if (hd < R * .97) hex.push({ x: hx, y: hy, d: hd / R }); }
      function col(a) { return 'rgba(' + rgb + ',' + clamp(a) + ')'; }
      function ring(r, p, w, a) { x.lineWidth = w; x.strokeStyle = col(a); x.beginPath(); x.arc(0, 0, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * p); x.stroke(); }
      function poly(n, r, rot, p, a) { x.lineWidth = 1.6; x.strokeStyle = col(a); x.beginPath(); for (var k = 0; k <= n * p; k++) { var g = rot + k * Math.PI * 2 / n; x[k ? 'lineTo' : 'moveTo'](Math.cos(g) * r, Math.sin(g) * r); } x.stroke(); }
      function orbit(p) { var g = -Math.PI * .75 + p * Math.PI * 2; return { x: X + Math.cos(g) * W * .4 - Math.cos(-Math.PI * .75) * W * .4 * (1 - Math.sin(p * Math.PI)), y: Y + Math.sin(g) * H * .34 + H * .24 * (1 - Math.sin(p * Math.PI)) }; }
      requestAnimationFrame(function step(now) {
        var t = (now - t0) / T, fade = 1 - clamp((t - .82) / .18), p = out(t / .34), spin = (now - t0) / 1000;
        x.setTransform(q, 0, 0, q, 0, 0); x.clearRect(0, 0, W, H); x.globalCompositeOperation = 'lighter';
        var g = x.createRadialGradient(X, Y, 0, X, Y, R * 1.7); g.addColorStop(0, col(.3 * p * fade)); g.addColorStop(1, col(0)); x.fillStyle = g; x.fillRect(X - R * 2, Y - R * 2, R * 4, R * 4);
        x.save(); x.translate(X, Y); x.scale(.92 + .08 * p, .92 + .08 * p);
        ring(R, p, 2.4, .95 * fade); ring(R * .86, out(t / .42), 1.2, .7 * fade); ring(R * .56, out((t - .06) / .4), 1.2, .6 * fade);
        x.save(); x.rotate(spin * .5); poly(4, R * .86, 0, out((t - .08) / .4), .6 * fade); poly(4, R * .86, Math.PI / 4, out((t - .14) / .4), .6 * fade); x.restore();
        x.save(); x.rotate(-spin * .34); x.fillStyle = col(.95 * fade); x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = Math.round(R * .085) + 'px serif';
        for (var k = 0; k < 22; k++) { x.save(); x.rotate(k * Math.PI / 11); x.globalAlpha = clamp(p * 24 - k); x.fillText(RUNES[k], 0, -R * .93); x.restore(); } x.restore();
        if (type === 'shield') hex.forEach(function (h) {
          var o = out((t - .3 - h.d * .22) / .16), glow = Math.max(0, 1 - Math.abs(t - .42 - h.d * .22) / .09); if (!o) return;
          x.beginPath(); for (var k = 0; k < 6; k++) { var a = Math.PI / 6 + k * Math.PI / 3; x[k ? 'lineTo' : 'moveTo'](h.x + Math.cos(a) * s * .93 * o, h.y + Math.sin(a) * s * .93 * o); } x.closePath();
          x.fillStyle = col((.1 + .5 * glow) * fade); x.fill(); x.lineWidth = 1.2; x.strokeStyle = col((.5 + .5 * glow) * fade); x.stroke();
        });
        x.restore();
        if (type === 'anonymous') {
          x.globalCompositeOperation = 'source-over';
          smoke.forEach(function (m) { var o = out((t - .24 - m.w) / .3) * fade, d = R * (.25 + m.d * .85) * (1.35 - .35 * o), a = m.a + spin * m.s, px = X + Math.cos(a) * d, py = Y + Math.sin(a) * d * .9, sg = x.createRadialGradient(px, py, 0, px, py, m.r * 1.6); sg.addColorStop(0, 'rgba(70,34,130,' + .34 * o + ')'); sg.addColorStop(1, 'rgba(30,10,70,0)'); x.fillStyle = sg; x.fillRect(px - m.r * 2, py - m.r * 2, m.r * 4, m.r * 4); });
          // Ат әріп-әріп болып түтінге айналады
          x.font = '600 ' + Math.min(44, R * .22) + 'px Cinzel, serif'; x.textAlign = 'left'; x.textBaseline = 'middle';
          var name = String(word || ''), wx = X - x.measureText(name).width / 2;
          name.split('').forEach(function (ch, k) { var w = x.measureText(ch).width, o = clamp((t - .36 - k * .02) / .26), up = out(o); x.globalAlpha = clamp(t / .14) * (1 - o); x.fillStyle = '#f0dcff'; x.filter = o ? 'blur(' + o * 7 + 'px)' : 'none'; x.fillText(ch, wx + Math.sin(k * 2.1) * 34 * up, Y - 70 * up); wx += w; });
          x.filter = 'none'; x.globalAlpha = 1;
        }
        if (type === 'boomerang' && t > .28) {
          x.globalCompositeOperation = 'lighter';
          var f = clamp((t - .28) / .52), e = f < .5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2;
          for (var k = 26; k >= 0; k--) {
            var z = Math.max(0, e - k * .009), o = orbit(z), al = k ? .13 * (1 - k / 26) : 1;
            x.save(); x.translate(o.x, o.y); x.rotate(spin * 13 - k * .3); x.globalAlpha = al * fade; x.strokeStyle = k ? col(1) : '#fff0d8'; x.lineWidth = k ? 12 : 9; x.lineCap = 'round'; x.lineJoin = 'round';
            x.beginPath(); x.moveTo(-34, 22); x.quadraticCurveTo(-24, -26, 0, -28); x.quadraticCurveTo(24, -26, 34, 22); x.stroke(); x.restore();
          }
        }
        if (!hit && t > .8) { hit = true; Fx.burst(X, Y, 80); }
        if (t < 1) return requestAnimationFrame(step);
        c.remove(); done();
      });
    });
  }
  return { cast: cast };
})();
