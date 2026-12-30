/* Екі мәтіннің сөз деңгейіндегі айырмасы: өшірілгені <del>, қосылғаны <ins>, ауыстырылғаны <ins class="mod"> */
window.Diff = (function () {
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function words(a, b) {
    a = a.match(/\S+|\n|[^\S\n]+/g) || []; b = b.match(/\S+|\n|[^\S\n]+/g) || [];
    var out = [], tail = [], i, j;
    while (a.length && b.length && a[0] === b[0]) { out.push(['=', a.shift()]); b.shift(); }
    while (a.length && b.length && a[a.length - 1] === b[b.length - 1]) { tail.unshift(['=', a.pop()]); b.pop(); }
    var m = a.length, n = b.length, w = n + 1, dp = new Uint16Array((m + 1) * w);
    for (i = m - 1; i >= 0; i--) for (j = n - 1; j >= 0; j--) dp[i * w + j] = a[i] === b[j] ? dp[(i + 1) * w + j + 1] + 1 : Math.max(dp[(i + 1) * w + j], dp[i * w + j + 1]);
    i = j = 0;
    while (i < m || j < n) {
      if (i < m && j < n && a[i] === b[j]) { out.push(['=', a[i]]); i++; j++; }
      else if (j < n && (i === m || dp[i * w + j + 1] > dp[(i + 1) * w + j])) out.push(['+', b[j++]]);
      else out.push(['-', a[i++]]);
    }
    return out.concat(tail);
  }
  function html(a, b) {
    var d = words(a || '', b || ''), res = '', del = '', ins = '';
    function flush() {
      if (del.trim()) res += '<del>' + esc(del.trimEnd()) + '</del>' + (ins.trim() ? ' ' : /\s$/.test(del) ? ' ' : '');
      if (ins) { var lead = ins.match(/^\s*/)[0], end = ins.trim() ? ins.match(/\s*$/)[0] : ''; res += lead + (ins.trim() ? '<ins' + (del.trim() ? ' class="mod"' : '') + '>' + esc(ins.trim()) + '</ins>' : '') + end; }
      del = ins = '';
    }
    d.forEach(function (x, k) {
      // Екі өзгерістің арасындағы жалғыз бос орын бөлек тұрмайды
      if (x[0] === '=' && x[1] === ' ' && (del || ins) && d[k + 1] && d[k + 1][0] !== '=') { del += ' '; ins += ' '; return; }
      if (x[0] === '=') { flush(); res += esc(x[1]); } else if (x[0] === '-') del += x[1]; else ins += x[1];
    });
    flush();
    return res;
  }
  return { html: html, esc: esc };
})();
