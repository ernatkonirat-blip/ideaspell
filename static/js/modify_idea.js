/* Идеяны дамыту: өзгерген сөздер бірден бөлек түспен көрінеді, сөзге ✦ комментарий қалдыруға болады */
(function () {
  const form = document.getElementById('mf'), area = form.elements.content, preview = document.getElementById('preview');
  const original = tokens(JSON.parse(document.getElementById('original').textContent));
  let notes = [];   // {word: сөздің реті, text, label}

  function tokens(text) { return text.replace(/\r\n/g, '\n').trim().match(/\S+|\n/g) || []; }

  // Ең ұзын ортақ тізбек (LCS)
  function diff(a, b) {
    let start = 0, ea = a.length, eb = b.length;
    while (start < ea && start < eb && a[start] === b[start]) start++;
    while (ea > start && eb > start && a[ea - 1] === b[eb - 1]) { ea--; eb--; }
    const n = ea - start, m = eb - start, t = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
      t[i][j] = a[start + i] === b[start + j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
    const out = b.slice(0, start).map((w, i) => ['same', w, i]);
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && a[start + i] === b[start + j]) { out.push(['same', b[start + j], start + j]); i++; j++; }
      else if (i < n && (j >= m || t[i + 1][j] >= t[i][j + 1])) out.push(['del', a[start + i++], null]);
      else { out.push(['add', b[start + j], start + j]); j++; }
    }
    for (let k = eb; k < b.length; k++) out.push(['same', b[k], k]);
    return out;
  }

  function render() {
    const words = tokens(area.value);
    notes = notes.filter(n => words[n.word] === n.label);
    preview.replaceChildren();
    let inNote = false;
    diff(original, words).forEach(([op, word, i]) => {
      if (word === '\n') { if (op !== 'del') { inNote = false; preview.append(document.createElement('br')); } return; }
      if (op !== 'del') { inNote = inNote || word.startsWith('//'); if (inNote) op = 'note'; }
      const el = document.createElement('span');
      el.textContent = word;
      if (op !== 'same') el.className = 'w-' + op;
      if (i !== null) el.dataset.i = i;
      if (notes.some(n => n.word === i)) el.classList.add('w-mark');
      preview.append(el, ' ');
    });
    document.getElementById('notes').replaceChildren(...notes.map(n => {
      const li = document.createElement('li'), b = document.createElement('b');
      b.textContent = n.label; li.append(b, ' — ' + n.text); return li;
    }));
    document.getElementById('cc').textContent = notes.length;
    form.elements.comments_json.value = JSON.stringify(notes.map(({ word, text }) => ({ word, text })));
  }

  const dlg = document.getElementById('noteDlg'), noteText = document.getElementById('noteText');
  let current = null;
  preview.addEventListener('click', e => {
    const el = e.target.closest('[data-i]');
    if (!el) return;
    current = { word: +el.dataset.i, label: el.textContent };
    document.getElementById('noteWord').textContent = '✦ ' + el.textContent;
    noteText.value = (notes.find(n => n.word === current.word) || { text: '' }).text;
    noting(false); dlg.returnValue = ''; dlg.showModal();
  });
  dlg.addEventListener('close', () => {
    if (dlg.returnValue !== 'ok') return;
    notes = notes.filter(n => n.word !== current.word);
    if (noteText.value.trim()) notes.push({ ...current, text: noteText.value.trim() });
    render();
  });

  // SPELL NOTE: сөз таңдау режимі
  const noteBtn = document.getElementById('note-btn');
  function noting(on) { document.body.classList.toggle('noting', on); noteBtn.setAttribute('aria-pressed', on); if (on) preview.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
  noteBtn.addEventListener('click', () => noting(!document.body.classList.contains('noting')));

  // Файлды сүйреп әкелу
  const drop = document.getElementById('fdr'), file = document.getElementById('fin'), hint = document.getElementById('fht'), empty = hint.textContent;
  file.addEventListener('change', () => { hint.textContent = file.files.length ? file.files[0].name : empty; });
  ['dragover', 'dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => {
    e.preventDefault(); drop.classList.toggle('over', ev === 'dragover');
    if (ev === 'drop' && e.dataTransfer.files.length) { file.files = e.dataTransfer.files; file.dispatchEvent(new Event('change')); }
  }));

  // Жасырын заклинание
  const spellBtn = document.getElementById('spell-btn');
  spellBtn.addEventListener('click', () => {
    const on = form.elements.is_anonymous.value !== '1';
    form.elements.is_anonymous.value = on ? '1' : '0';
    spellBtn.classList.toggle('on', on); spellBtn.setAttribute('aria-pressed', on);
    document.body.classList.toggle('spelled', on);
    document.getElementById('anon-badge').hidden = !on;
    const who = document.getElementById('who'); who.textContent = on ? who.dataset.anon : who.dataset.name;
    if (!on) return;
    const rain = document.getElementById('rune-rain'), signs = 'ᚠᚢᚦᚨᚱᚲ✦◈✧';
    for (let i = 0; i < 40; i++) {
      const s = document.createElement('span');
      s.textContent = signs[i % signs.length];
      s.style.left = Math.random() * 100 + '%'; s.style.animationDelay = Math.random() * .8 + 's';
      s.addEventListener('animationend', () => s.remove());
      rain.append(s);
    }
  });

  area.addEventListener('input', render);
  render();
})();
