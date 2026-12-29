/* Басты беттің магиялық курсоры: түрлі-түсті із бен ұшқындар (main.html түпнұсқасынан) */
(function () {
  const canvas = document.getElementById('cursorCanvas');
  if (!canvas || !matchMedia('(hover:hover) and (pointer:fine)').matches || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const ctx = canvas.getContext('2d'), PAL = [[201,162,39],[168,85,247],[100,180,255],[255,255,255],[220,180,255]];
  const size = () => { canvas.width = innerWidth; canvas.height = innerHeight; };
  size(); addEventListener('resize', size);
  let mx = -50, my = -50, sparks = [], trail = null;
  const col = ([r, g, b], a) => `rgba(${r},${g},${b},${a})`;
  addEventListener('mousemove', e => {
    mx = e.clientX; my = e.clientY;
    if (!trail) { trail = Array.from({ length: 28 }, () => ({ x: mx, y: my })); document.body.classList.add('trail'); draw(); }
    if (Math.random() < .35) {
      const a = Math.random() * Math.PI * 2, s = .3 + Math.random() * 1.8;
      sparks.push({ x: mx, y: my, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: 1, dec: .035 + Math.random() * .04, r: .8 + Math.random() * 2, c: PAL[Math.floor(Math.random() * 5)] });
    }
  });
  function line(x1, y1, x2, y2, c, w) { ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.strokeStyle = c; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.stroke(); }
  function dot(x, y, r, c) { ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fillStyle = c; ctx.fill(); }
  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (document.body.classList.contains('trail')) {
      trail[0].x += (mx - trail[0].x) * .45; trail[0].y += (my - trail[0].y) * .45;
      for (let i = 1; i < 28; i++) {
        trail[i].x += (trail[i-1].x - trail[i].x) * .4; trail[i].y += (trail[i-1].y - trail[i].y) * .4;
        const t = 1 - i / 28; line(trail[i-1].x, trail[i-1].y, trail[i].x, trail[i].y, col(PAL[i % 5], t * .6), t * 3.5);
      }
      const now = Date.now();
      for (let i = 0; i < 6; i++) {
        const a = now * .004 + i / 6 * Math.PI * 2, len = 9 + Math.sin(now * .006 + i * 1.1) * 4, ex = mx + Math.cos(a) * len, ey = my + Math.sin(a) * len;
        line(mx, my, ex, ey, col(PAL[i % 5], .55), 1.1); dot(ex, ey, 1.4, col(PAL[i % 5], .7));
      }
      dot(mx, my, 4, '#ffd700');
    }
    sparks = sparks.filter(s => { s.x += s.vx; s.y += s.vy; s.vx *= .93; s.vy += .04; s.life -= s.dec; if (s.life > 0) dot(s.x, s.y, s.r * s.life, col(s.c, s.life)); return s.life > 0; });
    requestAnimationFrame(draw);
  }
})();
