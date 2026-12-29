/* Кіру беті: форма ауыстыру және көтерілетін ұшқындар */
document.querySelectorAll('[data-show]').forEach(b => b.addEventListener('click', () => {
  for (const id of ['loginForm', 'registerForm']) document.getElementById(id).hidden = id !== b.dataset.show;
}));
(function () {
  const canvas = document.getElementById('canvas'), ctx = canvas.getContext('2d');
  const size = () => { canvas.width = innerWidth; canvas.height = innerHeight; };
  size(); addEventListener('resize', size);
  const reset = (p, y) => Object.assign(p, { x: Math.random() * canvas.width, y, size: Math.random() * 3 + 1, sy: -(Math.random() * 1.2 + .5), sx: (Math.random() - .5) * .6, o: Math.random() * .8 + .2, hue: 35 + Math.random() * 20 });
  const list = Array.from({ length: 120 }, () => reset({}, Math.random() * canvas.height));
  (function animate() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    list.forEach(p => {
      p.y += p.sy; p.x += p.sx; p.o -= .002;
      if (p.y < -20 || p.o <= 0) reset(p, canvas.height + 20);
      ctx.beginPath(); ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2); ctx.fillStyle = `hsla(${p.hue},100%,55%,${p.o})`; ctx.fill();
    });
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) requestAnimationFrame(animate);
  })();
})();
