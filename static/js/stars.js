/* Жұлдызды аспан фоны: <canvas id="starCanvas"> */
(function () {
  const canvas = document.getElementById('starCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let stars = [];
  function init() {
    canvas.width = innerWidth; canvas.height = innerHeight;
    stars = Array.from({ length: 150 }, () => ({
      x: Math.random() * canvas.width, y: Math.random() * canvas.height, r: Math.random() * 1.1 + 0.2,
      speed: 0.002 + Math.random() * 0.006, phase: Math.random() * Math.PI * 2
    }));
  }
  function draw(t = 0) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    stars.forEach(s => {
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(235,210,150,${0.1 + 0.55 * (0.5 + 0.5 * Math.sin(t * s.speed + s.phase))})`;
      ctx.fill();
    });
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) requestAnimationFrame(draw);
  }
  init(); draw();
  addEventListener('resize', init);
})();
