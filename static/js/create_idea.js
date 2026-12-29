/* IdeaSpell — «ИДЕЯНЫ ЖАЗ» беті (30.05.2026 нұсқасының логикасы).
   ТЕКСЕРУ → 5 тексеру бірінен соң бірі. Қате болса: жоғарыда қызыл чип қалады, терезе шықпайды.
   Бәрі өтсе: терезе → ЖІБЕРУ → карта айналады → ассоциация → АЯҚТАУ → QR. */
(function () {
  const L = t => (window.IS_LANG && window.IS_LANG[t]) || t, $ = id => document.getElementById(id);
  const icon = (n, s = 18) => `<svg class="ico" width="${s}" height="${s}" aria-hidden="true"><use href="${window.IS_ICONS}#${n}"></use></svg>`;
  const make = (css, text) => { const e = document.createElement('div'); e.style.cssText = css; if (text !== undefined) e.textContent = text; return e; };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const form = $('ideaForm'), title = $('t-inp'), content = $('c-inp'), TARGET = 50;
  const RED = '#ff5a5a', GREEN = '#50dc78', GOLD = '#f4cf67';

  document.head.insertAdjacentHTML('beforeend', `<style>
  .chip{position:fixed;top:14px;left:50%;transform:translateX(-50%);z-index:9000;display:flex;flex-direction:column;align-items:center;gap:8px;max-width:min(640px,94vw);padding:12px 34px;border:1px solid rgba(212,175,55,.55);border-left-width:4px;border-radius:16px;background:linear-gradient(135deg,rgba(8,4,20,.98),rgba(12,6,28,.98));box-shadow:0 4px 30px rgba(0,0,0,.9),0 0 40px rgba(212,175,55,.18);transition:opacity .35s,border-color .3s,box-shadow .3s;animation:chipIn .35s}
  @keyframes chipIn{from{opacity:0}}
  .chip b{font:700 clamp(.82rem,2.4vw,1.1rem) 'Cinzel',serif;letter-spacing:.16em;text-align:center;overflow-wrap:anywhere;background:linear-gradient(90deg,#b8941f,#f4cf67,#ffe066,#f4cf67,#b8941f);background-size:300% auto;-webkit-background-clip:text;background-clip:text;color:transparent;animation:chipShine 2.5s linear infinite}
  @keyframes chipShine{from{background-position:200% center}to{background-position:-200% center}}
  .chip .row{gap:8px;justify-content:center}.chip .num{font:700 1.8rem/1 'Cinzel',serif;color:#d4af37}.chip .bar{width:150px;height:4px;border-radius:3px;background:rgba(255,255,255,.1);overflow:hidden}.chip .bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#b8941f,#f4cf67)}
  .chip .badge{padding:3px 12px;border-radius:12px;border:1px solid currentColor;font:700 .7rem 'Cinzel',serif;letter-spacing:.1em;color:${GREEN};animation:badgeIn .3s cubic-bezier(.34,1.56,.64,1)}.chip .badge.bad{color:${RED}}@keyframes badgeIn{from{transform:scale(0)}}
  .chip.err{border-color:rgba(255,80,80,.8);box-shadow:0 4px 30px rgba(0,0,0,.9),0 0 34px rgba(255,80,80,.4);animation:chipShake .45s}.chip.err b{background:none;color:${RED};animation:none}.chip.err .num{color:${RED}}.chip.err .bar i{background:${RED}}.chip.ok{border-color:rgba(80,220,120,.7)}
  @keyframes chipShake{25%{transform:translateX(calc(-50% - 6px))}75%{transform:translateX(calc(-50% + 6px))}}
  .scan{position:absolute;z-index:3;overflow:hidden;pointer-events:none;white-space:pre-wrap;overflow-wrap:break-word;color:rgba(212,175,55,.25)}
  .scan span{transition:color .2s,text-shadow .2s}.scan .bad{color:${RED}!important;text-shadow:0 0 10px rgba(255,80,80,.9);background:rgba(255,60,60,.16)}
  .laser{position:absolute;left:0;right:0;height:3px;z-index:4;background:linear-gradient(90deg,transparent,rgba(96,180,255,.8) 35%,#dff0ff 50%,rgba(96,180,255,.8) 65%,transparent);box-shadow:0 0 16px 5px rgba(96,180,255,.5)}
  #check-modal{position:fixed;inset:0;z-index:9500;display:grid;place-items:center;background:rgba(2,0,10,.8)}
  #check-modal>div{width:430px;max-width:92vw;border:1px solid rgba(212,175,55,.35);border-radius:22px;overflow:hidden;background:linear-gradient(160deg,#0e0920,#080418 60%,#0b0620);box-shadow:0 0 100px rgba(212,175,55,.14),0 40px 100px rgba(0,0,0,.9);animation:badgeIn .45s cubic-bezier(.34,1.3,.64,1)}
  #check-modal header{padding:1.8rem 2rem 1.4rem;text-align:center;border-bottom:1px solid rgba(212,175,55,.14);font:700 1.05rem 'Cinzel',serif;letter-spacing:4px;color:${GOLD}}#check-modal header small{display:block;font-size:.68rem;letter-spacing:6px;opacity:.7;margin-bottom:.6rem}
  #check-modal .r{display:flex;align-items:center;gap:1rem;padding:.8rem 2rem;border-bottom:1px solid rgba(212,175,55,.08);color:rgba(230,195,95,.95);font:500 .86rem 'Montserrat',sans-serif;opacity:0;animation:rowIn .4s forwards}@keyframes rowIn{from{opacity:0;transform:translateX(-14px)}to{opacity:1}}
  #check-modal .r i{display:grid;place-items:center;width:32px;height:32px;border:1.5px solid rgba(212,175,55,.7);border-radius:50%;font-style:normal}#check-modal .r em{margin-left:auto;font:700 .7rem 'Montserrat';letter-spacing:1px}#check-modal footer{padding:1.5rem;text-align:center}
  #success{position:fixed;inset:0;z-index:9600;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1.3rem;padding:1rem;text-align:center;background:rgba(2,0,8,.97)}#success canvas{position:absolute;inset:0;pointer-events:none}#success>*:not(canvas){position:relative}#success img{width:190px;height:190px;padding:8px;border:1px solid rgba(212,175,55,.5);border-radius:12px;background:#0a0618}
  </style>`);

  /* ── Қауырсын курсор және ізі ── */
  document.body.classList.add('feather');
  if (matchMedia('(hover:hover) and (pointer:fine)').matches && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    let last = 0;
    addEventListener('mousemove', e => {
      if (e.timeStamp - last < 28) return;
      last = e.timeStamp;
      const t = document.createElement('div');
      t.className = 'cursor-trail'; t.style.left = e.clientX + 'px'; t.style.top = e.clientY + 'px';
      t.addEventListener('animationend', () => t.remove()); document.body.append(t);
    });
  }

  /* ── Чип және мәтін үстіндегі қабат ── */
  function clearMarks() {
    document.querySelectorAll('.chip,.scan,.laser').forEach(e => e.remove());
    [title, content].forEach(e => e.classList.remove('bad-field', 'good-field'));
    content.style.color = ''; content.style.textShadow = '';
  }
  function chip(text) {
    document.querySelectorAll('.chip').forEach(e => e.remove());
    const c = document.createElement('div'); c.className = 'chip'; c.setAttribute('role', 'status');
    c.innerHTML = '<b></b><div class="row"></div>'; c.firstChild.textContent = text; document.body.append(c);
    return { el: c, row: c.lastChild, text: t => { c.firstChild.textContent = t; },
             badge(t, ok) { const b = document.createElement('span'); b.className = 'badge' + (ok ? '' : ' bad'); b.textContent = t; c.lastChild.append(b); },
             fail(t) { if (t) this.text(t); c.classList.add('err'); }, ok(t) { if (t) this.text(t); c.classList.add('ok'); } };
  }
  function overlay(bad) {
    document.querySelectorAll('.scan').forEach(e => e.remove());
    const s = getComputedStyle(content), o = document.createElement('div'), inner = document.createElement('div');
    o.className = 'scan';
    o.style.cssText = `top:${content.offsetTop}px;left:${content.offsetLeft}px;width:${content.clientWidth}px;height:${content.clientHeight}px;padding:${s.padding};font:${s.font};line-height:${s.lineHeight}`;
    inner.style.transform = `translateY(${-content.scrollTop}px)`;
    [...content.value].forEach((ch, i) => { const sp = document.createElement('span'); sp.textContent = ch; if (bad && bad.has(i)) sp.dataset.bad = 1; inner.append(sp); });
    o.append(inner); content.style.color = 'transparent'; content.style.textShadow = 'none'; content.parentElement.append(o);
    return { el: o, spans: [...inner.children] };
  }
  // Лазер жоғарыдан төмен өтіп, өткен жерді жарқыратады
  async function sweep(layer, color) {
    const line = document.createElement('div'), h = layer.el.clientHeight, top0 = layer.el.getBoundingClientRect().top, frames = 45;
    line.className = 'laser'; layer.el.append(line);
    const pos = layer.spans.map(s => s.getBoundingClientRect().bottom - top0); let i = 0;
    for (let f = 0; f <= frames; f++) {
      const y = h * f / frames; line.style.top = y + 'px';
      while (i < pos.length && pos[i] <= y + 8) { const s = layer.spans[i++]; if (s.dataset.bad) s.className = 'bad'; else s.style.color = color; }
      await wait(24);
    }
    layer.spans.forEach(s => { if (s.dataset.bad) s.className = 'bad'; }); line.remove();
  }
  const positions = regex => { const set = new Set(), found = []; const chars = [...content.value]; const text = chars.map(c => c.length > 1 ? '□' : c).join('');
    for (const m of text.matchAll(regex)) { found.push(m[0]); for (let i = m.index; i < m.index + m[0].length; i++) set.add(i); } return { set, found: [...new Set(found)] }; };

  /* ── 5 тексеру. Әрқайсысы true/false қайтарады ── */
  const checks = [
    { label: 'Барлық өрістер толтырылған', async run() {
      const c = chip(L('БАРЛЫҚ ӨРІСТЕР ТЕКСЕРІЛУДЕ')); let ok = true;
      for (const [el, name] of [[title, 'ТАҚЫРЫП'], [content, 'МАЗМҰН']]) {
        await wait(350); const full = !!el.value.trim(); ok = ok && full;
        el.classList.add(full ? 'good-field' : 'bad-field'); c.badge((full ? '✓ ' : '✗ ') + L(name), full);
      }
      await wait(500);
      if (!ok) { c.fail(L('БОС ӨРІСТІ ТОЛТЫРЫҢЫЗ!')); (title.value.trim() ? content : title).focus({ preventScroll: true }); return false; }
      title.classList.remove('good-field'); content.classList.remove('good-field'); return true;
    } },
    { label: 'Кемінде 50 таңба', async run() {
      const n = content.value.trim().length, ok = n >= TARGET, c = chip(L('СИМВОЛДАР САНЫ ТЕКСЕРІЛУДЕ')), o = overlay();
      c.row.innerHTML = `<span class="num"></span><span class="bar"><i></i></span>`;
      const num = c.row.firstChild, bar = c.row.querySelector('i'), steps = Math.min(n, 60);
      for (let i = 1; i <= steps; i++) {
        const k = Math.round(n * i / steps); num.textContent = `${k} / ${TARGET}`; bar.style.width = Math.min(100, k / TARGET * 100) + '%';
        o.spans.slice(Math.round(o.spans.length * (i - 1) / steps), Math.round(o.spans.length * i / steps)).forEach(s => { s.style.color = '#60b4ff'; s.style.textShadow = '0 0 8px rgba(96,180,255,.8)'; });
        await wait(24);
      }
      o.spans.forEach(s => { s.style.color = ok ? GREEN : RED; s.style.textShadow = ''; });
      if (!ok) { c.fail(L('ТАҢБАЛАР ТЫМ АЗ!')); return false; }
      num.style.color = GREEN; c.ok(); await wait(500); return true;
    } },
    { label: 'Артық таңбалар жоқ', async run() {
      const bad = positions(/[!@#$%^&*()+=_-]{2,}/g), c = chip(L('АРТЫҚ ТАҢБАЛАР ТЕКСЕРІЛУДЕ')), o = overlay(bad.set);
      await sweep(o, 'rgba(240,220,160,.94)');
      if (bad.found.length) { c.fail(`${L('ҚАТЕ СИМВОЛ')}: ${bad.found.slice(0, 4).join(' ')} — ${L('ӨШІРУ КЕРЕК')}!`); return false; }
      c.ok(L('Артық таңбалар жоқ')); await wait(450); return true;
    } },
    { label: 'Мәтін бір тілде жазылған', async run() {
      const t = title.value + ' ' + content.value, kaz = /[әіңғүұқөһ]/i.test(t), cyr = /[\u0400-\u04FF]/.test(t), lat = /[a-z]{3,}/i.test(t), mixed = cyr && lat;
      const c = chip(L('ТІЛ ТЕКСЕРІЛУДЕ')), o = overlay(mixed ? positions(/[a-z]{3,}/gi).set : null);
      for (const [on, name] of [[kaz, 'ҚАЗАҚША'], [cyr && !kaz, 'ОРЫСША'], [lat, 'АҒЫЛШЫНША'], [!cyr && !lat, 'БЕЛГІСІЗ']]) if (on) { await wait(320); c.badge(L(name), !mixed); }
      o.spans.forEach(s => { if (s.dataset.bad) s.className = 'bad'; else s.style.color = mixed ? 'rgba(240,220,160,.6)' : '#8fd0ff'; });
      await wait(550);
      if (mixed) { c.fail(L('МӘТІН АРАЛАС ТІЛДЕ ЖАЗЫЛҒАН!')); return false; }
      c.ok(L('ТІЛ ДҰРЫС АНЫҚТАЛДЫ')); await wait(450); return true;
    } },
    { label: 'Сөздер дұрыс жазылған', async run() {
      const bad = positions(/([a-z\u0400-\u04FF])\1{3,}/gi), c = chip(L('СӨЗДЕР ТЕКСЕРІЛУДЕ')), o = overlay(bad.set);
      await sweep(o, GREEN);
      if (bad.found.length) { c.fail(`${L('ҚАЙТАЛАНҒАН ӘРІП')}: ${bad.found.slice(0, 3).map(w => w.slice(0, 8)).join(', ')}`); return false; }
      c.ok(L('Сөздер дұрыс жазылған')); await wait(450); return true;
    } }
  ];
  let running = false;
  async function runCheck() {
    if (running) return;
    running = true; $('checkBtn').disabled = true; clearMarks();
    scrollTo({ top: 0, behavior: 'smooth' });
    title.readOnly = content.readOnly = true; let ok = true;
    for (const check of checks) { if (!(await check.run())) { ok = false; break; } }
    title.readOnly = content.readOnly = false; running = false; $('checkBtn').disabled = false;
    if (ok) { clearMarks(); showModal(); }
  }
  // Қате белгісі пайдаланушы мәтінді түзете бастағанша тұрады
  [title, content].forEach(e => ['pointerdown', 'input'].forEach(ev => e.addEventListener(ev, () => { if (!running) clearMarks(); })));

  function showModal() {
    const m = document.createElement('div'); m.id = 'check-modal'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true');
    m.innerHTML = `<div><header><small>✦ IDEASPELL ✦</small>${L('ТЕКСЕРУДЕН ӨТТІ')}</header>${checks.map((c, i) => `<div class="r" style="animation-delay:${.15 + i * .16}s"><i>✦</i>${L(c.label)}<em>${L('ӨТТІ')}</em></div>`).join('')}<footer><button type="button" class="gbtn">✦ ${L('ЖІБЕРУ')} ✦</button></footer></div>`;
    const btn = m.querySelector('button'); btn.onclick = () => { m.remove(); flip(); };
    document.body.append(m); btn.focus({ preventScroll: true });
  }

  /* ── Заклинание ── */
  const setSpells = open => $('spOverlay').classList.toggle('open', open);
  $('zaklBtn').onclick = () => { setSpells(true); $('spAnon').focus(); };
  $('spClose').onclick = () => setSpells(false);
  $('spOverlay').onclick = e => { if (e.target.id === 'spOverlay') setSpells(false); };
  addEventListener('keydown', e => { if (e.key === 'Escape') setSpells(false); });
  const plain = content.placeholder;
  $('spAnon').onclick = () => {
    const on = $('h-spell').value !== 'anonymous'; $('h-spell').value = on ? 'anonymous' : '';
    $('spAnon').classList.toggle('sel', on); $('zaklBtn').classList.toggle('on', on);
    $('spell-bg-overlay').classList.toggle('active', on); $('fog').classList.toggle('active', on);
    $('cardScene').classList.toggle('zone-shadow-active', on); content.classList.toggle('sp-shadow', on);
    content.placeholder = on ? L('Тұлғаңыз көлеңкеге сіңді…') : plain; setSpells(false);
  };

  /* ── Карта айналады: ассоциация салу ── */
  function flip() {
    $('cardFlipper').classList.add('flipped'); $('cardFront').inert = true; $('cardBack').inert = false;
    $('hd-title').textContent = L('ИДЕЯ АССОЦИАЦИЯСЫН САЛ'); $('hd-sub').textContent = L('ИДЕЯНЫ СУРЕТПЕН БАЙЛА');
    ['checkBtn', 'zaklBtn'].forEach(i => { $(i).hidden = true; }); ['brushBtn', 'finishBtn', 'emoBtn'].forEach(i => { $(i).hidden = false; });
  }
  function unflip() {
    $('cardFlipper').classList.remove('flipped'); $('cardFront').inert = false; $('cardBack').inert = true;
    $('hd-title').textContent = L('ИДЕЯНЫ ЖАЗ'); $('hd-sub').textContent = L('ЖАҢА ИДЕЯ ТІРКЕУ');
    ['checkBtn', 'zaklBtn'].forEach(i => { $(i).hidden = false; }); ['brushBtn', 'finishBtn', 'emoBtn', 'emoPanel', 'brushPanel'].forEach(i => { $(i).hidden = true; });
  }
  const svg = $('drawSvg'); let path = null, color = GOLD, width = 4;
  const point = e => { const r = svg.getBoundingClientRect(); return Math.round(e.clientX - r.left) + ' ' + Math.round(e.clientY - r.top); };
  svg.addEventListener('pointerdown', e => {
    e.preventDefault(); svg.setPointerCapture(e.pointerId); const p = point(e);
    path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    for (const [k, v] of Object.entries({ fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', d: `M ${p} L ${p}` })) path.setAttribute(k, v);
    svg.append(path);
  });
  svg.addEventListener('pointermove', e => { if (path) path.setAttribute('d', path.getAttribute('d') + ' L ' + point(e)); });
  ['pointerup', 'pointercancel'].forEach(ev => svg.addEventListener(ev, () => { path = null; }));

  const LAYOUT = [[[50,50]], [[32,45],[68,55]], [[50,28],[28,66],[72,66]], [[30,30],[70,30],[27,70],[73,70]], [[50,20],[20,45],[80,45],[30,76],[70,76]]], SIZES = [180, 130, 110, 90, 80];
  let emos = [];
  function drawEmos() {
    const scale = Math.min(1, $('emoCenter').clientWidth / 700);
    $('emoCenter').replaceChildren(...emos.map((e, i) => { const [x, y] = LAYOUT[emos.length - 1][i], s = document.createElement('span'); s.textContent = e; s.style.left = x + '%'; s.style.top = y + '%'; s.style.fontSize = Math.round(SIZES[emos.length - 1] * scale) + 'px'; return s; }));
    document.querySelectorAll('#emoPanel button[data-e]').forEach(b => b.classList.toggle('on', emos.includes(b.dataset.e)));
  }
  '⭐ ✨ 🔥 ⚡ 🌙 ☀️ 🌊 💎 🔮 ⚜️ 🌸 🦋 🌺 ⛰️ 🧿 🔱 🌀 🌿 🦅 ❤️ 💜 🌹 💡 🎯'.split(' ').forEach(e => {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = e; b.dataset.e = e;
    b.onclick = () => { emos = emos.includes(e) ? emos.filter(x => x !== e) : emos.length < 5 ? [...emos, e] : emos; drawEmos(); }; $('emoPanel').append(b);
  });
  const wipe = document.createElement('button'); wipe.type = 'button'; wipe.className = 'wide'; wipe.textContent = '✕ ' + L('ТАЗАЛАУ'); wipe.onclick = () => { emos = []; drawEmos(); }; $('emoPanel').append(wipe);

  $('brushPanel').innerHTML = `<div>${L('ҚАЛЫҢДЫҚ')}</div><input type="range" min="1" max="20" value="4" aria-label="${L('ҚАЛЫҢДЫҚ')}"><div>${L('ТҮСІ')}</div><div class="dots"></div><button type="button" class="btn">✕ ${L('ТАЗАЛАУ')}</button>`;
  $('brushPanel').querySelector('input').oninput = e => { width = +e.target.value; };
  $('brushPanel').querySelector('.btn').onclick = () => svg.replaceChildren();
  [GOLD, '#ffffff', '#ff4444', '#44ff88', '#4488ff', '#ff44ff', '#000000'].forEach((c, i) => {
    const b = document.createElement('button'); b.type = 'button'; b.style.background = c; b.setAttribute('aria-label', c); if (!i) b.className = 'on';
    b.onclick = () => { color = c; $('brushPanel').querySelectorAll('.dots button').forEach(x => x.classList.toggle('on', x === b)); }; $('brushPanel').querySelector('.dots').append(b);
  });
  const toggle = (a, b) => { $(a).hidden = !$(a).hidden; $(b).hidden = true; };
  $('emoBtn').onclick = () => toggle('emoPanel', 'brushPanel'); $('brushBtn').onclick = () => toggle('brushPanel', 'emoPanel');

  /* ── АЯҚТАУ: сақтау және QR ── */
  function saveDrawing() {
    const w = Math.round(svg.clientWidth || svg.getBoundingClientRect().width), h = Math.round(svg.clientHeight || svg.getBoundingClientRect().height);
    $('h-draw').value = JSON.stringify({ w, h,
      paths: [...svg.querySelectorAll('path')].map(p => ({ d: p.getAttribute('d'), c: p.getAttribute('stroke'), w: p.getAttribute('stroke-width') })),
      emoji: [...$('emoCenter').children].map(s => ({ t: s.textContent, x: parseFloat(s.style.left) * w / 100, y: parseFloat(s.style.top) * h / 100, s: parseInt(s.style.fontSize, 10) })) });
  }
  let sending = false;
  $('finishBtn').onclick = async () => {
    if (sending) return;
    sending = true; saveDrawing();
    const data = await fetch(location.href, { method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'XMLHttpRequest' } })
      .then(r => r.json()).catch(() => ({ errors: [L('Байланыс қатесі. Қайта көріңіз')] }));
    sending = false;
    if (data.status !== 'ok') { unflip(); scrollTo({ top: 0, behavior: 'smooth' }); chip('').fail((data.errors || []).join(' · ')); return; }
    const s = document.createElement('div'); s.id = 'success';
    s.innerHTML = `<canvas></canvas><small style="letter-spacing:6px;color:#d4af37">✦ IDEASPELL ✦</small><h1 class="hd-title">${L('ИДЕЯ ПЛАТФОРМАҒА ЕНДІ!')}</h1><img alt="QR"><div style="color:#d4af37"></div><div class="row mid"><button type="button" class="gbtn" id="goExchange">✦ ${L('ИДЕЯ АЛМАСУ')}</button><a class="btn" id="qrDl">${icon('download', 16)} QR</a></div>`;
    s.querySelector('img').src = data.qr; s.querySelector('img + div').textContent = [data.serial, data.date, data.author].join(' · ');
    s.querySelector('#qrDl').href = data.qr; s.querySelector('#qrDl').download = `ideaspell-${data.serial}.png`;
    s.querySelector('#goExchange').onclick = () => { location.href = data.redirect_url; };
    document.body.append(s); s.querySelector('#goExchange').focus();
    startFireworks(s.querySelector('canvas'));
  };
  $('checkBtn').onclick = runCheck;
  form.addEventListener('submit', e => { e.preventDefault(); if (!$('checkBtn').hidden) runCheck(); });
  const count = () => { $('ctr').textContent = content.value.length + ' / 5000'; };
  content.addEventListener('input', count); count();
})();
