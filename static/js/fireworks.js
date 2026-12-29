/* Салют: startFireworks(canvas) — receive_idea бетінің түпнұсқа коды */
function startFireworks(canvas) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const ctx = canvas.getContext('2d');
  let w, h;
  const resize = () => { w = canvas.width = innerWidth; h = canvas.height = innerHeight; };
  resize(); addEventListener('resize', resize);
  const fireworks = [], particles = [];

  class Particle {
    constructor(x, y, angle, speed, hue) {
      Object.assign(this, { x, y, vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed, alpha: 1 });
      this.decay = 0.015 + Math.random() * 0.01;
      this.hue = hue + Math.random() * 20 - 10;
    }
    update() {
      this.vx *= 0.98; this.vy = this.vy * 0.98 + 0.08;
      this.x += this.vx; this.y += this.vy; this.alpha -= this.decay;
      return this.alpha > 0;
    }
    draw() { dot(this.x, this.y, 2, `hsla(${this.hue},100%,60%,${this.alpha})`); }
  }
  class Firework {
    constructor(x, targetY) {
      Object.assign(this, { x, y: h, targetY, speed: 4 + Math.random() * 2, hue: Math.random() * 60 + 30 });
    }
    update() {
      this.y -= this.speed;
      if (this.y > this.targetY) return true;
      const count = 80 + Math.random() * 40;
      for (let i = 0; i < count; i++) {
        particles.push(new Particle(this.x, this.y, Math.PI * 2 * i / count, 2 + Math.random() * 4, this.hue));
      }
      return false;
    }
    draw() { dot(this.x, this.y, 3, `hsl(${this.hue},100%,60%)`); }
  }
  function dot(x, y, r, color) {
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
  }
  const launch = () => { if (!document.hidden) fireworks.push(new Firework(Math.random() * w, h * 0.2 + Math.random() * h * 0.3)); };
  function step(list) {
    for (let i = list.length - 1; i >= 0; i--) list[i].update() ? list[i].draw() : list.splice(i, 1);
  }
  (function animate() {
    ctx.clearRect(0, 0, w, h);
    step(fireworks); step(particles);
    requestAnimationFrame(animate);
  })();
  for (let i = 0; i < 8; i++) setTimeout(launch, i * 300);
  setInterval(launch, 2000);
}
