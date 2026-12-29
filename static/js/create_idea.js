/* IdeaSpell — идея жазу беті: 5 тексеру анимациясы, картаның айналуы, сурет салу, QR мөр.
   Негізі: docs/originals/spellcheck_v68.js (18.05.2026). */
var L = function(text) { return (window.IS_LANG && window.IS_LANG[text]) || text; };
var ICON = function(name, size) {
    return '<svg class="ico" width="' + (size || 18) + '" height="' + (size || 18) + '" aria-hidden="true"><use href="' + window.IS_ICONS + '#' + name + '"></use></svg>';
};

document.addEventListener('DOMContentLoaded', function() {
    // ── Cursor ────────────────────────────────────────────────────────────────
    var cursor = document.querySelector('.feather-cursor');
    if (cursor) {
        document.addEventListener('mousemove', function(e) {
            cursor.style.left = e.clientX + 'px';
            cursor.style.top  = e.clientY + 'px';
        });
        var checkBtn = document.querySelector('.check-btn');
        if (checkBtn) {
            checkBtn.addEventListener('mouseenter', function() {
                cursor.style.transform = 'translate(-10px,-5px) scale(1.3)';
            });
            checkBtn.addEventListener('mouseleave', function() {
                cursor.style.transform = 'translate(-10px,-5px) scale(1)';
            });
        }
    }

    // ── Inject global styles ──────────────────────────────────────────────────
    var styleEl = document.createElement('style');
    styleEl.textContent = [
        '@keyframes idCounterIn{from{opacity:0;transform:translateY(-18px) scale(0.85)}to{opacity:1;transform:translateY(0) scale(1)}}',
        '@keyframes idCounterOut{from{opacity:1;transform:scale(1)}to{opacity:0;transform:scale(0.7)}}',
        '@keyframes idGlowPulse{0%,100%{text-shadow:0 0 10px rgba(100,180,255,0.7),0 0 30px rgba(100,180,255,0.3)}50%{text-shadow:0 0 25px rgba(100,180,255,1),0 0 60px rgba(100,180,255,0.6),0 0 100px rgba(100,180,255,0.3)}}',
        '@keyframes idGlowGreen{0%,100%{text-shadow:0 0 15px rgba(80,220,120,0.8),0 0 40px rgba(80,220,120,0.4)}50%{text-shadow:0 0 35px rgba(80,220,120,1),0 0 80px rgba(80,220,120,0.5)}}',
        '@keyframes idTitleFlicker{0%,100%{opacity:1}45%{opacity:0.7}55%{opacity:1}80%{opacity:0.85}}',
        '@keyframes idBarFill{from{width:0%}to{width:var(--bar-w)}}',
        '@keyframes idCharIn{0%{opacity:0;color:#60b4ff;text-shadow:0 0 12px rgba(96,180,255,1)}60%{opacity:1;color:#60b4ff;text-shadow:0 0 8px rgba(96,180,255,0.8)}100%{opacity:1;color:#d4af37;text-shadow:0 0 6px rgba(212,175,55,0.5)}}',
        '@keyframes idCharFade{from{opacity:0.4}to{opacity:1}}',
        '@keyframes idScanLine{0%{top:-6px;opacity:0}5%{opacity:1}95%{opacity:1}100%{top:calc(100% + 6px);opacity:0}}',
        '@keyframes idModalIn{from{opacity:0;transform:translate(-50%,-50%) scale(0.88)}to{opacity:1;transform:translate(-50%,-50%) scale(1)}}',
        '@keyframes idRowIn{from{opacity:0;transform:translateX(-14px)}to{opacity:1;transform:translateX(0)}}',
        '@keyframes idSpinDot{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}',
        '@keyframes idSuccessPop{0%{transform:scale(0);opacity:0}65%{transform:scale(1.12)}100%{transform:scale(1);opacity:1}}',
        '@keyframes idShimmer{0%{background-position:-200% center}100%{background-position:200% center}}',
        '@keyframes idStarFloat{0%,100%{transform:translateY(0) rotate(0deg);opacity:.5}50%{transform:translateY(-7px) rotate(180deg);opacity:1}}',
        '@keyframes idFirework{0%{transform:translate(0,0) scale(1);opacity:1}100%{transform:translate(var(--fx),var(--fy)) scale(0);opacity:0}}',
        '@keyframes idHeroIn{from{opacity:0;transform:translateY(30px)}to{opacity:1;transform:translateY(0)}}',
        '@keyframes idHeroPulse{0%,100%{opacity:.9}50%{opacity:1}}',
        '#id-char-overlay{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none;font-family:inherit;white-space:pre-wrap;word-break:break-word;overflow:hidden;box-sizing:border-box;color:transparent;}',
        '#id-count-banner{position:absolute;left:0;right:0;top:-72px;display:flex;flex-direction:column;align-items:center;gap:4px;pointer-events:none;z-index:100;}',
        '#id-count-banner .id-label{font-family:"Cinzel",serif;font-size:.6rem;letter-spacing:.45em;color:rgba(212,175,55,.55);text-transform:uppercase;}',
        '#id-count-banner .id-counter{font-family:"Cinzel",serif;font-size:2.2rem;font-weight:700;letter-spacing:.15em;line-height:1;animation:idGlowPulse 1.4s ease-in-out infinite;}',
        '#id-count-banner .id-bar-wrap{width:120px;height:2px;background:rgba(255,255,255,.08);border-radius:2px;overflow:hidden;}',
        '#id-count-banner .id-bar{height:100%;border-radius:2px;background:linear-gradient(90deg,#3a8fff,#60b4ff,#a0d4ff);box-shadow:0 0 8px rgba(96,180,255,.8);transition:width .3s ease;}',
        '#id-scan-wrap{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none;overflow:hidden;border-radius:4px;}',
        '#id-scan-line{position:absolute;left:0;width:100%;height:3px;background:linear-gradient(90deg,transparent 0%,rgba(96,180,255,.0) 15%,rgba(96,180,255,.8) 40%,rgba(160,212,255,1) 50%,rgba(96,180,255,.8) 60%,rgba(96,180,255,.0) 85%,transparent 100%);box-shadow:0 0 12px 4px rgba(96,180,255,.5);animation:idScanLine var(--dur,1.8s) linear forwards;}'
    ].join('\n');
    document.head.appendChild(styleEl);

    // ── Form submit ───────────────────────────────────────────────────────────
    var form = document.getElementById('ideaForm');
    if (!form) return;

    form.addEventListener('submit', function(e) {
        e.preventDefault();
        var titleEl   = document.querySelector('.title-input');
        var contentEl = document.querySelector('.magic-textarea');
        var title   = titleEl   ? titleEl.value.trim()   : '';
        var content = contentEl ? contentEl.value.trim() : '';
        var fullText = title + ' ' + content;

        var checks = [
            {
                label: L('Барлық өрістер толтырылған'),
                anim:  'fields',
                test:  function() { return title.length > 0 && content.length > 0; }
            },
            {
                label: L('Кемінде 20 символ'),
                anim:  'counter',
                test:  function() { return fullText.replace(/\s/g,'').length >= 20; }
            },
            {
                label: L('Артық символдар жоқ'),
                anim:  'laser',
                test:  function() { return !/(\!{3,}|\?{3,}|\.{5,}|-{3,})/.test(fullText); }
            },
            {
                label: L('Бір тілде жазылған'),
                anim:  'lang',
                test:  function() {
                    var k = /[\u04D9\u04A3\u0493\u04AF\u04B1\u049B\u04E9\u04BB]/i.test(fullText);
                    var r = /[ёъэ]/i.test(fullText);
                    return !(k && r);
                }
            },
            {
                label: L('Сөздер дұрыс жазылған'),
                anim:  'words',
                test:  function() {
                    var w = fullText.split(/\s+/).filter(function(x){ return x.length > 0; });
                    if (!w.length) return false;
                    return !/([A-Za-z\u0400-\u04FF])\1{3,}/i.test(fullText) &&
                        w.filter(function(x){ return x.length < 2; }).length / w.length <= 0.5;
                }
            }
        ];

        runSequence(checks, titleEl, contentEl, form);
    });

    // ─────────────────────────────────────────────────────────────────────────
    // SEQUENCE RUNNER — runs each check animation one by one, then modal
    // ─────────────────────────────────────────────────────────────────────────
    function runSequence(checks, titleEl, contentEl, form) {
        var idx = 0;
        var results = [];

        function next() {
            if (idx >= checks.length) {
                // All done — show modal
                showCheckModal(checks, results, form);
                return;
            }
            var check = checks[idx];
            var passed = check.test();
            results.push(passed);

            runAnim(check.anim, check, passed, titleEl, contentEl, function() {
                idx++;
                setTimeout(next, 300);
            });
        }
        next();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIMATION DISPATCHER
    // ─────────────────────────────────────────────────────────────────────────
    function runAnim(type, check, passed, titleEl, contentEl, done) {
        switch (type) {
            case 'fields':   animFields(titleEl, contentEl, passed, done);  break;
            case 'counter':  animCounter(contentEl, passed, done);          break;
            case 'laser':    animLaser(contentEl, passed, done);             break;
            case 'lang':     animLang(contentEl, passed, done);              break;
            case 'words':    animWords(contentEl, passed, done);             break;
            default:         setTimeout(done, 400);
        }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIM 1: Fields flash green/red
    // ─────────────────────────────────────────────────────────────────────────
    function animFields(titleEl, contentEl, passed, done) {
        var color = passed ? 'rgba(80,220,120,0.7)' : 'rgba(255,90,90,0.7)';
        var shadow = passed
            ? '0 0 20px rgba(80,220,120,0.6), 0 0 6px rgba(80,220,120,0.8)'
            : '0 0 20px rgba(255,90,90,0.6), 0 0 6px rgba(255,90,90,0.8)';
        var count = 0;
        var els = [titleEl, contentEl].filter(Boolean);
        function flash() {
            if (count >= 3) {
                els.forEach(function(el) {
                    el.style.borderColor = '';
                    el.style.boxShadow   = '';
                    el.style.transition  = '';
                });
                done();
                return;
            }
            var on = count % 2 === 0;
            els.forEach(function(el) {
                el.style.transition  = 'border-color 0.15s, box-shadow 0.15s';
                el.style.borderColor = on ? color : '';
                el.style.boxShadow   = on ? shadow : '';
            });
            count++;
            setTimeout(flash, 200);
        }
        flash();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIM 2: СИМВОЛДАР САНЫ ТЕКСЕРІЛУДЕ — full animated counter + char overlay
    // ─────────────────────────────────────────────────────────────────────────
    function animCounter(contentEl, passed, done) {
        if (!contentEl) { setTimeout(done, 400); return; }

        var text      = contentEl.value;
        var charCount = text.replace(/\s/g, '').length;
        var TARGET    = 20;
        var wrapper   = contentEl.parentElement || contentEl.closest('.form-group') || document.querySelector('.magic-frame');
        if (!wrapper) { setTimeout(done, 400); return; }

        // Make wrapper relative
        var wrapPos = getComputedStyle(wrapper).position;
        if (wrapPos === 'static') wrapper.style.position = 'relative';

        // ── Banner (top counter UI) ───────────────────────────────────────────
        var banner = document.getElementById('id-count-banner');
        if (banner) banner.remove();
        banner = document.createElement('div');
        banner.id = 'id-count-banner';
        banner.innerHTML =
            '<div class="id-label">✦ ' + L('СИМВОЛДАР САНЫ ТЕКСЕРІЛУДЕ') + ' ✦</div>' +
            '<div class="id-counter" id="id-cnt-num" style="color:#60b4ff;">0 / ' + TARGET + '</div>' +
            '<div class="id-bar-wrap"><div class="id-bar" id="id-cnt-bar" style="width:0%"></div></div>';
        wrapper.appendChild(banner);

        // Animate in
        banner.style.animation = 'idCounterIn 0.45s cubic-bezier(0.34,1.56,0.64,1) forwards';

        // ── Char overlay ──────────────────────────────────────────────────────
        var overlay = document.getElementById('id-char-overlay');
        if (overlay) overlay.remove();
        overlay = document.createElement('div');
        overlay.id = 'id-char-overlay';

        // Match textarea styles exactly
        var cs = getComputedStyle(contentEl);
        overlay.style.cssText = [
            'position:absolute',
            'top:' + contentEl.offsetTop + 'px',
            'left:' + contentEl.offsetLeft + 'px',
            'width:' + contentEl.offsetWidth + 'px',
            'height:' + contentEl.offsetHeight + 'px',
            'font-size:' + cs.fontSize,
            'font-family:' + cs.fontFamily,
            'line-height:' + cs.lineHeight,
            'padding:' + cs.padding,
            'letter-spacing:' + cs.letterSpacing,
            'word-spacing:' + cs.wordSpacing,
            'white-space:pre-wrap',
            'word-break:break-word',
            'overflow:hidden',
            'box-sizing:border-box',
            'pointer-events:none',
            'z-index:50'
        ].join(';');
        wrapper.appendChild(overlay);

        // Build spans for each character
        var chars = text.split('');
        var spans = [];
        chars.forEach(function(ch) {
            var span = document.createElement('span');
            span.textContent = ch;
            span.style.color = 'rgba(212,175,55,0.18)'; // dim default
            span.style.transition = 'color 0.3s, text-shadow 0.3s';
            overlay.appendChild(span);
            spans.push(span);
        });

        // Hide actual textarea text temporarily
        contentEl.style.color = 'transparent';
        contentEl.style.caretColor = '#d4af37';

        // ── Step through non-space chars ──────────────────────────────────────
        var cntEl  = document.getElementById('id-cnt-num');
        var barEl  = document.getElementById('id-cnt-bar');
        var nonSpaceIndices = [];
        chars.forEach(function(ch, i) {
            if (ch.trim() !== '') nonSpaceIndices.push(i);
        });

        var step = 0;
        var STEP_MS = Math.max(30, Math.min(120, Math.floor(1600 / Math.max(charCount, 1))));
        var STRIDE = Math.max(1, Math.ceil(nonSpaceIndices.length / 60)); // ұзын мәтін де ~2 секундта саналады
        var scanWrap = null;

        // Scan line inside overlay
        scanWrap = document.createElement('div');
        scanWrap.id = 'id-scan-wrap';
        scanWrap.style.top    = contentEl.offsetTop + 'px';
        scanWrap.style.left   = contentEl.offsetLeft + 'px';
        scanWrap.style.width  = contentEl.offsetWidth + 'px';
        scanWrap.style.height = contentEl.offsetHeight + 'px';
        scanWrap.style.position = 'absolute';
        var scanLine = document.createElement('div');
        scanLine.id = 'id-scan-line';
        var dur = Math.max(0.8, Math.min(3.0, nonSpaceIndices.length / STRIDE * STEP_MS / 1000));
        scanLine.style.setProperty('--dur', dur + 's');
        scanWrap.appendChild(scanLine);
        wrapper.appendChild(scanWrap);

        function tick() {
            if (step >= nonSpaceIndices.length) {
                // Done counting — show final state
                var finalColor = passed ? '#50dc78' : '#ff5a5a';
                var finalShadow = passed
                    ? '0 0 10px rgba(80,220,120,0.9)'
                    : '0 0 10px rgba(255,90,90,0.9)';
                if (cntEl) {
                    cntEl.textContent = charCount + ' / ' + TARGET;
                    cntEl.style.color      = finalColor;
                    cntEl.style.textShadow = finalShadow;
                    cntEl.style.animation  = passed ? 'idGlowGreen 1s ease-in-out 2' : 'none';
                }
                if (barEl) {
                    var pct = Math.min(100, Math.round(charCount / TARGET * 100));
                    barEl.style.width = pct + '%';
                    if (passed) barEl.style.background = 'linear-gradient(90deg,#2db55d,#50dc78,#a0ffbe)';
                    else barEl.style.background = 'linear-gradient(90deg,#c02020,#ff5a5a,#ff9090)';
                }
                // Light up all spans with final color
                spans.forEach(function(sp) {
                    if (sp.textContent.trim() !== '') {
                        sp.style.color      = passed ? 'rgba(80,220,120,0.85)' : 'rgba(255,90,90,0.75)';
                        sp.style.textShadow = passed ? '0 0 6px rgba(80,220,120,0.5)' : '0 0 6px rgba(255,90,90,0.4)';
                    } else {
                        sp.style.color = 'rgba(212,175,55,0.15)';
                    }
                });

                setTimeout(function() {
                    // Fade out everything
                    banner.style.animation = 'idCounterOut 0.35s ease forwards';
                    overlay.style.transition = 'opacity 0.4s';
                    if (scanWrap) scanWrap.style.transition = 'opacity 0.4s';
                    setTimeout(function() {
                        overlay.style.opacity = '0';
                        if (scanWrap) scanWrap.style.opacity = '0';
                    }, 50);
                    setTimeout(function() {
                        contentEl.style.color = '';
                        contentEl.style.caretColor = '';
                        if (overlay.parentNode)  overlay.remove();
                        if (scanWrap && scanWrap.parentNode) scanWrap.remove();
                        if (banner.parentNode)   banner.remove();
                        if (wrapPos === 'static') wrapper.style.position = '';
                        done();
                    }, 500);
                }, 700);
                return;
            }

            var idx = nonSpaceIndices[step];
            var counted = step + 1;

            // Light up this span
            spans[idx].style.color      = '#60b4ff';
            spans[idx].style.textShadow = '0 0 14px rgba(96,180,255,1), 0 0 4px rgba(255,255,255,0.8)';
            spans[idx].style.animation  = 'idCharIn 0.4s ease forwards';

            // Update counter
            if (cntEl) cntEl.textContent = counted + ' / ' + TARGET;
            if (barEl) {
                var pct = Math.min(100, Math.round(counted / TARGET * 100));
                barEl.style.width = pct + '%';
            }

            // Dim previous
            if (step > 0) {
                var prevIdx = nonSpaceIndices[step - STRIDE];
                setTimeout(function(pi) {
                    if (spans[pi]) {
                        spans[pi].style.color      = 'rgba(212,175,55,0.7)';
                        spans[pi].style.textShadow = '0 0 4px rgba(212,175,55,0.3)';
                        spans[pi].style.animation  = '';
                    }
                }, 200, prevIdx);
            }

            // 20-symbol milestone
            if (counted >= TARGET) {
                if (cntEl) {
                    cntEl.style.color     = '#50dc78';
                    cntEl.style.animation = 'idGlowGreen 0.6s ease-in-out 1';
                }
            }

            step += STRIDE;
            setTimeout(tick, STEP_MS);
        }

        // Small delay so banner animates in first
        setTimeout(tick, 350);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIM 3: Laser scans — bad symbols go red
    // ─────────────────────────────────────────────────────────────────────────
    function animLaser(contentEl, passed, done) {
        if (!contentEl) { setTimeout(done, 400); return; }
        var text    = contentEl.value;
        var badRegex = /(\!{3,}|\?{3,}|\.{5,}|-{3,})/g;
        var badRanges = [];
        var m;
        while ((m = badRegex.exec(text)) !== null) {
            badRanges.push({ start: m.index, end: m.index + m[0].length });
        }

        var wrapper = contentEl.parentElement || document.querySelector('.magic-frame');
        if (!wrapper) { setTimeout(done, 400); return; }
        var wrapPos = getComputedStyle(wrapper).position;
        if (wrapPos === 'static') wrapper.style.position = 'relative';

        // Scan line
        var scanWrap = document.createElement('div');
        scanWrap.style.cssText = 'position:absolute;top:' + contentEl.offsetTop + 'px;left:' + contentEl.offsetLeft + 'px;width:' + contentEl.offsetWidth + 'px;height:' + contentEl.offsetHeight + 'px;pointer-events:none;overflow:hidden;border-radius:4px;z-index:60;';
        var scanLine = document.createElement('div');
        scanLine.id = 'id-scan-line';
        var dur2 = 1.4;
        scanLine.style.setProperty('--dur', dur2 + 's');
        scanLine.style.background = 'linear-gradient(90deg,transparent 0%,rgba(212,175,55,0) 10%,rgba(212,175,55,0.7) 40%,rgba(255,240,150,1) 50%,rgba(212,175,55,0.7) 60%,rgba(212,175,55,0) 90%,transparent 100%)';
        scanLine.style.boxShadow  = '0 0 12px 4px rgba(212,175,55,0.5)';
        scanWrap.appendChild(scanLine);
        wrapper.appendChild(scanWrap);

        // After laser passes, highlight bad chars
        setTimeout(function() {
            if (!passed && badRanges.length) {
                // Flash textarea red
                contentEl.style.transition  = 'box-shadow 0.2s, border-color 0.2s';
                contentEl.style.borderColor = 'rgba(255,80,80,0.8)';
                contentEl.style.boxShadow   = '0 0 18px rgba(255,80,80,0.6)';
            } else if (passed) {
                contentEl.style.transition  = 'box-shadow 0.2s, border-color 0.2s';
                contentEl.style.borderColor = 'rgba(80,220,120,0.7)';
                contentEl.style.boxShadow   = '0 0 18px rgba(80,220,120,0.5)';
            }
            setTimeout(function() {
                contentEl.style.borderColor = '';
                contentEl.style.boxShadow   = '';
                if (scanWrap.parentNode) scanWrap.remove();
                if (wrapPos === 'static') wrapper.style.position = '';
                done();
            }, 700);
        }, dur2 * 1000 + 100);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIM 4: Language flags
    // ─────────────────────────────────────────────────────────────────────────
    function animLang(contentEl, passed, done) {
        if (!contentEl) { setTimeout(done, 400); return; }
        var text  = contentEl.value + (document.querySelector('.title-input') ? document.querySelector('.title-input').value : '');
        var hasKaz = /[\u04D9\u04A3\u0493\u04AF\u04B1\u049B\u04E9\u04BB]/i.test(text);
        var hasRus = /[ёъэ]/i.test(text);

        var wrapper = contentEl.parentElement || document.querySelector('.magic-frame');
        if (!wrapper) { setTimeout(done, 400); return; }
        var wrapPos = getComputedStyle(wrapper).position;
        if (wrapPos === 'static') wrapper.style.position = 'relative';

        var langBadge = document.createElement('div');
        langBadge.style.cssText = 'position:absolute;top:-50px;left:50%;transform:translateX(-50%);display:flex;gap:10px;align-items:center;z-index:80;animation:idCounterIn 0.4s cubic-bezier(0.34,1.56,0.64,1) forwards;';

        var langs = [];
        if (hasKaz) langs.push({ label: L('ҚАЗАҚША'), ok: !hasRus });
        else langs.push({ label: L('ҚАЗАҚША'), ok: null });
        if (hasRus) langs.push({ label: L('ОРЫСША'), ok: !hasKaz });
        else langs.push({ label: L('ОРЫСША'), ok: null });

        langs.forEach(function(lng) {
            var badge = document.createElement('div');
            var color = lng.ok === true ? 'rgba(80,220,120,0.85)' :
                        lng.ok === false ? 'rgba(255,90,90,0.85)' : 'rgba(212,175,55,0.4)';
            var border = lng.ok === true ? 'rgba(80,220,120,0.6)' :
                         lng.ok === false ? 'rgba(255,90,90,0.6)' : 'rgba(212,175,55,0.25)';
            badge.style.cssText = 'padding:5px 12px;border-radius:20px;border:1px solid ' + border + ';font-family:Montserrat,sans-serif;font-size:0.68rem;letter-spacing:2px;color:' + color + ';background:rgba(6,3,15,0.9);';
            badge.textContent = lng.label;
            langBadge.appendChild(badge);
        });

        // Mixed badge
        if (!passed) {
            var mixBadge = document.createElement('div');
            mixBadge.style.cssText = 'padding:5px 12px;border-radius:20px;border:1px solid rgba(255,90,90,0.6);font-family:Montserrat,sans-serif;font-size:0.68rem;letter-spacing:2px;color:rgba(255,90,90,0.9);background:rgba(6,3,15,0.9);';
            mixBadge.textContent = L('АРАЛАС');
            langBadge.appendChild(mixBadge);
        }

        wrapper.appendChild(langBadge);

        setTimeout(function() {
            langBadge.style.animation = 'idCounterOut 0.35s ease forwards';
            setTimeout(function() {
                if (langBadge.parentNode) langBadge.remove();
                if (wrapPos === 'static') wrapper.style.position = '';
                done();
            }, 400);
        }, 1200);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // ANIM 5: Words badge
    // ─────────────────────────────────────────────────────────────────────────
    function animWords(contentEl, passed, done) {
        if (!contentEl) { setTimeout(done, 400); return; }
        var fullText = contentEl.value + ' ' + (document.querySelector('.title-input') ? document.querySelector('.title-input').value : '');
        var words = fullText.split(/\s+/).filter(function(w){ return w.length > 0; });
        var short = words.filter(function(w){ return w.length < 2; }).length;

        var wrapper = contentEl.parentElement || document.querySelector('.magic-frame');
        if (!wrapper) { setTimeout(done, 400); return; }
        var wrapPos = getComputedStyle(wrapper).position;
        if (wrapPos === 'static') wrapper.style.position = 'relative';

        var badge = document.createElement('div');
        var color = passed ? 'rgba(80,220,120,0.9)' : 'rgba(255,90,90,0.9)';
        var bc    = passed ? 'rgba(80,220,120,0.5)' : 'rgba(255,90,90,0.5)';
        badge.style.cssText = 'position:absolute;top:-50px;left:50%;transform:translateX(-50%);padding:6px 18px;border-radius:20px;border:1px solid ' + bc + ';font-family:Montserrat,sans-serif;font-size:0.7rem;letter-spacing:2px;color:' + color + ';background:rgba(6,3,15,0.9);white-space:nowrap;z-index:80;animation:idCounterIn 0.4s cubic-bezier(0.34,1.56,0.64,1) forwards;';
        badge.textContent = (passed ? '✓ ' : '✗ ') + words.length + ' ' + L('СӨЗ');
        wrapper.appendChild(badge);

        setTimeout(function() {
            badge.style.animation = 'idCounterOut 0.35s ease forwards';
            setTimeout(function() {
                if (badge.parentNode) badge.remove();
                if (wrapPos === 'static') wrapper.style.position = '';
                done();
            }, 400);
        }, 1100);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // CHECK MODAL
    // ─────────────────────────────────────────────────────────────────────────
    function showCheckModal(checks, results, form) {
        var existing = document.getElementById('id-check-modal');
        if (existing) existing.remove();

        var styleId = document.getElementById('id-modal-css');
        if (!styleId) {
            var ms = document.createElement('style');
            ms.id  = 'id-modal-css';
            ms.textContent = [
                '#id-check-modal{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);background:linear-gradient(160deg,#0e0920 0%,#080418 60%,#0b0620 100%);border:1px solid rgba(212,175,55,.3);border-radius:22px;padding:0;z-index:20000;font-family:Montserrat,sans-serif;width:430px;max-width:92vw;overflow:hidden;box-shadow:0 0 100px rgba(212,175,55,.12),0 40px 100px rgba(0,0,0,.9),inset 0 1px 0 rgba(212,175,55,.2);animation:idModalIn 0.45s cubic-bezier(0.34,1.4,0.64,1) forwards;}',
                '.id-row{display:flex;align-items:center;gap:1rem;padding:.9rem 2rem;border-bottom:1px solid rgba(212,175,55,.07);opacity:0;transition:all .5s ease;position:relative;}',
                '.id-icon{width:34px;height:34px;border-radius:50%;border:1.5px solid rgba(212,175,55,.2);display:flex;align-items:center;justify-content:center;font-size:.85rem;flex-shrink:0;transition:all .4s ease;color:rgba(212,175,55,.25);background:rgba(212,175,55,.03);}',
                '.id-lbl{color:rgba(212,175,55,.3);font-size:.78rem;letter-spacing:1.5px;flex:1;transition:all .4s ease;font-weight:500;}',
                '.id-status{font-size:.6rem;letter-spacing:2px;color:rgba(212,175,55,.2);transition:all .4s ease;min-width:44px;text-align:right;}'
            ].join('');
            document.head.appendChild(ms);
        }

        var allPassed = results.every(function(r){ return r; });

        var stars = '';
        for (var si = 0; si < 6; si++) {
            stars += '<div style="position:absolute;color:rgba(212,175,55,.4);font-size:' + (8 + si % 3 * 4) + 'px;top:' + (10 + si * 14) + '%;' + (si % 2 === 0 ? 'left:5%' : 'right:5%') + ';animation:idStarFloat ' + (2 + si * 0.4) + 's ease-in-out infinite ' + (si * 0.3) + 's;">✦</div>';
        }

        var rowsHTML = checks.map(function(c, i) {
            return '<div class="id-row" id="idrow-' + i + '">' +
                '<div class="id-icon" id="idicon-' + i + '"></div>' +
                '<span class="id-lbl" id="idlbl-' + i + '">' + c.label + '</span>' +
                '<div class="id-status" id="idst-' + i + '"></div>' +
            '</div>';
        }).join('');

        var modal = document.createElement('div');
        modal.id  = 'id-check-modal';
        modal.innerHTML =
            '<div style="position:relative;padding:2rem 2rem 1.8rem;text-align:center;border-bottom:1px solid rgba(212,175,55,.1);overflow:hidden;">' +
                '<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% -20%,rgba(212,175,55,.08) 0%,transparent 70%);pointer-events:none;"></div>' +
                stars +
                '<div style="position:absolute;top:0;left:10%;right:10%;height:1px;background:linear-gradient(90deg,transparent,rgba(212,175,55,.5),transparent);"></div>' +
                '<div style="font-family:Cinzel,serif;color:rgba(212,175,55,.45);font-size:.62rem;letter-spacing:6px;margin-bottom:.6rem;">✦ IDEASPELL ✦</div>' +
                '<div id="id-modal-title" style="font-family:Cinzel,serif;color:#d4af37;font-size:1.1rem;letter-spacing:5px;text-shadow:0 0 25px rgba(212,175,55,.4);font-weight:700;">' + L('ТЕКСЕРІЛУДЕ') + '</div>' +
                '<div style="margin-top:1.2rem;height:2px;background:rgba(212,175,55,.08);border-radius:2px;overflow:hidden;">' +
                    '<div id="id-prog-bar" style="height:100%;width:0%;background:linear-gradient(90deg,#b8941f,#d4af37,#f4cf67,#d4af37);background-size:200% auto;transition:width .5s ease;box-shadow:0 0 15px rgba(212,175,55,.7);border-radius:2px;animation:idShimmer 2s linear infinite;"></div>' +
                '</div>' +
            '</div>' +
            '<div>' + rowsHTML + '</div>' +
            '<div id="id-modal-result" style="padding:1.8rem 2rem 2.2rem;text-align:center;min-height:85px;display:flex;align-items:center;justify-content:center;"></div>';

        document.body.appendChild(modal);

        // Reveal rows one by one with results (already computed)
        var delay = 200;
        checks.forEach(function(check, i) {
            setTimeout(function() {
                var row    = document.getElementById('idrow-'  + i);
                var icon   = document.getElementById('idicon-' + i);
                var lbl    = document.getElementById('idlbl-'  + i);
                var status = document.getElementById('idst-'   + i);
                var bar    = document.getElementById('id-prog-bar');
                var passed = results[i];

                // Spin then reveal
                row.style.opacity    = '1';
                row.style.background = 'rgba(212,175,55,.03)';
                icon.style.borderColor = 'rgba(212,175,55,.5)';
                icon.style.color       = '#d4af37';
                icon.innerHTML = '<div style="width:12px;height:12px;border:2px solid rgba(212,175,55,.8);border-top-color:transparent;border-radius:50%;animation:idSpinDot .7s linear infinite;"></div>';
                lbl.style.color = 'rgba(212,175,55,.55)';
                status.innerHTML = '<span style="opacity:.4;">···</span>';

                setTimeout(function() {
                    bar.style.width = ((i + 1) / checks.length * 100) + '%';
                    if (passed) {
                        icon.style.background   = 'rgba(212,175,55,.1)';
                        icon.style.borderColor  = 'rgba(212,175,55,.7)';
                        icon.style.color        = '#f4cf67';
                        icon.style.boxShadow    = '0 0 15px rgba(212,175,55,.35)';
                        icon.innerHTML          = '<span style="font-size:1rem;">✦</span>';
                        lbl.style.color         = 'rgba(212,175,55,.9)';
                        row.style.background    = 'rgba(212,175,55,.04)';
                        status.innerHTML        = '<span style="color:#d4af37;letter-spacing:2px;font-size:.58rem;">' + L('ӨТТІ') + '</span>';
                    } else {
                        icon.style.background   = 'rgba(180,50,50,.12)';
                        icon.style.borderColor  = 'rgba(220,80,80,.6)';
                        icon.style.color        = '#ff8a80';
                        icon.style.boxShadow    = '0 0 12px rgba(255,100,100,.25)';
                        icon.innerHTML          = '<span style="font-size:1rem;">✗</span>';
                        lbl.style.color         = 'rgba(255,138,128,.85)';
                        row.style.background    = 'rgba(180,50,50,.05)';
                        status.innerHTML        = '<span style="color:#ff6b6b;letter-spacing:2px;font-size:.58rem;">' + L('ҚАТЕ') + '</span>';
                    }

                    if (i === checks.length - 1) {
                        setTimeout(function() {
                            var titleEl  = document.getElementById('id-modal-title');
                            var resultEl = document.getElementById('id-modal-result');
                            if (allPassed) {
                                titleEl.innerHTML = '✦ &nbsp;' + L('ТЕКСЕРУДЕН ӨТТІ') + '&nbsp; ✦';
                                titleEl.style.background = 'linear-gradient(135deg,#b8941f,#f4cf67,#d4af37)';
                                titleEl.style.webkitBackgroundClip = 'text';
                                titleEl.style.webkitTextFillColor  = 'transparent';
                                titleEl.style.backgroundClip       = 'text';
                                titleEl.style.fontSize = '1rem';
                                bar.style.background   = 'linear-gradient(90deg,#b8941f,#d4af37,#f4cf67)';
                                resultEl.innerHTML     =
                                    '<button id="id-send-btn" style="padding:.9rem 3.5rem;background:linear-gradient(135deg,#c9a227,#d4af37,#f4cf67,#d4af37);background-size:200% auto;border:none;border-radius:30px;color:#0a0618;font-family:Montserrat,sans-serif;font-weight:800;cursor:pointer;letter-spacing:4px;font-size:.78rem;box-shadow:0 8px 30px rgba(212,175,55,.45);opacity:0;animation:idSuccessPop .6s cubic-bezier(0.34,1.56,0.64,1) .2s forwards;transition:all .3s ease;">✦ &nbsp; ' + L('ЖАЛҒАСТЫРУ') + ' &nbsp; ✦</button>';
                                var sendBtn = document.getElementById('id-send-btn');
                                sendBtn.addEventListener('mouseenter', function() {
                                    this.style.backgroundPosition = 'right center';
                                    this.style.transform  = 'translateY(-2px)';
                                    this.style.boxShadow  = '0 12px 40px rgba(212,175,55,.6)';
                                });
                                sendBtn.addEventListener('mouseleave', function() {
                                    this.style.backgroundPosition = 'left center';
                                    this.style.transform = 'translateY(0)';
                                    this.style.boxShadow = '0 8px 30px rgba(212,175,55,.45)';
                                });
                                sendBtn.addEventListener('click', function() {
                                    modal.remove();
                                    showCardFlip(form);
                                });
                            } else {
                                titleEl.textContent = L('ҚАТЕЛЕР ТАБЫЛДЫ');
                                titleEl.style.color      = 'rgba(255,138,128,.9)';
                                titleEl.style.textShadow = '0 0 20px rgba(255,100,100,.4)';
                                bar.style.background     = 'linear-gradient(90deg,rgba(180,50,50,.8),rgba(220,80,80,.9))';
                                resultEl.innerHTML       =
                                    '<button id="id-close-btn" style="padding:.9rem 3rem;background:transparent;border:1px solid rgba(212,175,55,.4);border-radius:30px;color:#d4af37;font-family:Montserrat,sans-serif;font-weight:700;cursor:pointer;letter-spacing:4px;font-size:.78rem;opacity:0;animation:idSuccessPop .5s ease .2s forwards;transition:all .3s ease;">' + L('ЖАБУ') + '</button>';
                                var closeBtn = document.getElementById('id-close-btn');
                                closeBtn.addEventListener('mouseenter', function() {
                                    this.style.background   = 'rgba(212,175,55,.1)';
                                    this.style.borderColor  = 'rgba(212,175,55,.7)';
                                });
                                closeBtn.addEventListener('mouseleave', function() {
                                    this.style.background  = 'transparent';
                                    this.style.borderColor = 'rgba(212,175,55,.4)';
                                });
                                closeBtn.addEventListener('click', function() {
                                    modal.remove();
                                });
                            }
                        }, 500);
                    }
                }, 420);
            }, delay);
            delay += 580;
        });
    }

    // ─────────────────────────────────────────────────────────────────────────
    // CARD FLIP — scroll_bg.png → card_back_bg.jpg
    // ─────────────────────────────────────────────────────────────────────────
    // (showCardFlip, showAssocScreen, showSuccessScreen remain from v67 flow)
    // Attach if elements exist
    var continueBtn = document.getElementById('continue-btn');
    if (continueBtn) {
        continueBtn.addEventListener('click', function() {
            showCardFlip(document.getElementById('ideaForm'));
        });
    }

    // Суретті формамен бірге жіберу: координаттар, түс, қалыңдық, эмодзи
    function saveDrawing(frm, svgEl) {
        var field = frm.querySelector('[name=drawing]');
        if (!field || !svgEl) return;
        var box = svgEl.getBoundingClientRect();
        field.value = JSON.stringify({
            w: Math.round(box.width), h: Math.round(box.height),
            paths: Array.prototype.map.call(svgEl.querySelectorAll('path'), function(p) {
                return { d: p.getAttribute('d').replace(/\d+\.\d+/g, function(n) { return Math.round(n); }),
                         c: p.getAttribute('stroke'), w: p.getAttribute('stroke-width') };
            }),
            emoji: Array.prototype.map.call(document.querySelectorAll('.assoc-emoji'), function(e) {
                var b = e.getBoundingClientRect();
                return { t: e.textContent, x: Math.round(b.left + b.width / 2 - box.left),
                         y: Math.round(b.top + b.height / 2 - box.top), s: parseInt(e.style.fontSize, 10) };
            })
        });
    }

    function showCardFlip(frm) {
        var frame = document.querySelector('.ornate-frame');
        if (!frame) return;
        document.body.classList.add('drawing-step');
        frame.scrollIntoView({ block: 'center', behavior: 'instant' });
        frame.style.transition       = 'transform 1.2s cubic-bezier(0.4,0,0.2,1)';
        frame.style.transformStyle   = 'preserve-3d';
        frame.style.transform        = 'rotateY(180deg)';

        var backFace = document.querySelector('.card-back-face');
        if (backFace) {
            setTimeout(function() {
                backFace.style.display = 'flex';
                showAssocScreen(frm);
            }, 650);
        }
    }

    function showAssocScreen(frm) {
        // SVG drawing canvas
        var frame = document.querySelector('.ornate-frame');
        if (!frame) return;
        var r = frame.getBoundingClientRect();

        var existSvg = document.getElementById('assoc-svg');
        if (existSvg) existSvg.remove();

        var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.id = 'assoc-svg';
        svg.style.cssText = 'position:fixed;left:' + (r.left + 30) + 'px;top:' + (r.top + 30) + 'px;width:' + (r.width - 60) + 'px;height:' + (r.height - 60) + 'px;z-index:900;cursor:crosshair;touch-action:none;';
        svg.setAttribute('xmlns','http://www.w3.org/2000/svg');
        document.body.appendChild(svg);

        var drawing = false;
        var currentPath = null;
        var points = [];
        var brushColor = '#f4cf67';
        var brushSize  = 3;

        svg.addEventListener('pointerdown', function(e) {
            drawing = true;
            var rc = svg.getBoundingClientRect();
            var x  = e.clientX - rc.left;
            var y  = e.clientY - rc.top;
            currentPath = document.createElementNS('http://www.w3.org/2000/svg','path');
            currentPath.setAttribute('fill','none');
            currentPath.setAttribute('stroke', brushColor);
            currentPath.setAttribute('stroke-width', brushSize);
            currentPath.setAttribute('stroke-linecap','round');
            currentPath.setAttribute('stroke-linejoin','round');
            currentPath.setAttribute('d','M ' + x + ' ' + y);
            points = [{x:x,y:y}];
            svg.appendChild(currentPath);
        });
        svg.addEventListener('pointermove', function(e) {
            if (!drawing || !currentPath) return;
            var rc = svg.getBoundingClientRect();
            var x  = e.clientX - rc.left;
            var y  = e.clientY - rc.top;
            points.push({x:x,y:y});
            var d = points.map(function(p,i){ return (i?'L ':'M ') + p.x + ' ' + p.y; }).join(' ');
            currentPath.setAttribute('d', d);
        });
        svg.addEventListener('pointerup',    function(){ drawing = false; currentPath = null; });
        svg.addEventListener('mouseleave', function(){ drawing = false; currentPath = null; });

        // Controls
        var existCtrl = document.getElementById('assoc-controls');
        if (existCtrl) existCtrl.remove();
        var ctrl = document.createElement('div');
        ctrl.id = 'assoc-controls';
        ctrl.style.cssText = 'position:fixed;left:' + r.left + 'px;top:' + (r.bottom + 10) + 'px;width:' + r.width + 'px;display:flex;align-items:center;justify-content:center;gap:14px;z-index:902;';

        // Brush button
        var brushBtn = document.createElement('button');
        brushBtn.style.cssText = 'width:40px;height:40px;border-radius:50%;background:rgba(10,5,25,0.9);border:1.5px solid rgba(212,175,55,0.5);color:#d4af37;font-size:1.1rem;cursor:pointer;display:flex;align-items:center;justify-content:center;';
        brushBtn.innerHTML = ICON('brush');

        // Finish btn
        var finishBtn = document.createElement('button');
        finishBtn.id = 'finish-assoc';
        finishBtn.style.cssText = 'padding:0.6rem 1.8rem;background:linear-gradient(135deg,#c9a227,#d4af37,#f4cf67);border:none;border-radius:20px;color:#0a0618;font-family:Montserrat,sans-serif;font-weight:800;cursor:pointer;letter-spacing:3px;font-size:0.75rem;box-shadow:0 6px 20px rgba(212,175,55,0.4);';
        finishBtn.textContent = '✦ ' + L('АЯҚТАУ') + ' ✦';

        // Emoji btn
        var emojiBtn = document.createElement('button');
        emojiBtn.style.cssText = 'width:40px;height:40px;border-radius:50%;background:rgba(10,5,25,0.9);border:1.5px solid rgba(212,175,55,0.5);color:#d4af37;font-size:1.2rem;cursor:pointer;display:flex;align-items:center;justify-content:center;';
        emojiBtn.innerHTML = ICON('smile', 20);

        ctrl.appendChild(brushBtn);
        ctrl.appendChild(finishBtn);
        ctrl.appendChild(emojiBtn);
        document.body.appendChild(ctrl);

        // Brush popup
        brushBtn.addEventListener('click', function(e) {
            var popup = document.getElementById('brush-popup');
            if (popup) { popup.remove(); return; }
            popup = document.createElement('div');
            popup.id = 'brush-popup';
            var btnR = brushBtn.getBoundingClientRect();
            popup.style.cssText = 'position:fixed;left:' + (btnR.left - 10) + 'px;bottom:' + (window.innerHeight - btnR.top + 10) + 'px;background:rgba(8,4,20,0.97);border:1px solid rgba(212,175,55,0.4);border-radius:14px;padding:12px 16px;z-index:903;display:flex;flex-direction:column;gap:10px;min-width:180px;';
            popup.innerHTML =
                '<div style="color:rgba(212,175,55,0.6);font-size:0.6rem;letter-spacing:3px;font-family:Cinzel,serif;text-align:center;">' + L('ҚАЛЫҢДЫҚ') + '</div>' +
                '<div style="display:flex;align-items:center;gap:8px;"><input id="bsize" type="range" min="1" max="20" value="3" style="flex:1;accent-color:#d4af37;"><span id="bsize-val" style="color:#d4af37;font-size:0.8rem;min-width:20px;">3</span></div>' +
                '<div style="color:rgba(212,175,55,0.6);font-size:0.6rem;letter-spacing:3px;font-family:Cinzel,serif;text-align:center;">' + L('ТҮСІ') + '</div>' +
                '<div id="color-row" style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center;"></div>' +
                '<button id="clear-canvas" style="margin-top:4px;padding:5px 12px;background:transparent;border:1px solid rgba(212,175,55,0.3);border-radius:20px;color:rgba(212,175,55,0.7);font-size:0.65rem;letter-spacing:2px;cursor:pointer;">' + L('ТАЗАЛАУ') + '</button>';
            document.body.appendChild(popup);

            document.getElementById('bsize').addEventListener('input', function() {
                brushSize = parseInt(this.value);
                document.getElementById('bsize-val').textContent = this.value;
            });

            var colors = ['#f4cf67','#ffffff','#ff5a5a','#50dc78','#60b4ff','#c060ff','#ff9030'];
            var colorRow = document.getElementById('color-row');
            colors.forEach(function(cl) {
                var dot = document.createElement('div');
                dot.style.cssText = 'width:22px;height:22px;border-radius:50%;background:' + cl + ';cursor:pointer;border:2px solid transparent;transition:all .2s;';
                dot.addEventListener('click', function() {
                    brushColor = cl;
                    colorRow.querySelectorAll('div').forEach(function(d){ d.style.borderColor='transparent'; });
                    dot.style.borderColor = 'rgba(255,255,255,0.8)';
                    dot.style.transform   = 'scale(1.2)';
                });
                colorRow.appendChild(dot);
            });

            document.getElementById('clear-canvas').addEventListener('click', function() {
                while (svg.firstChild) svg.removeChild(svg.firstChild);
                document.querySelectorAll('.assoc-emoji').forEach(function(e) { e.remove(); });
                var ep = document.getElementById('brush-popup');
                if (ep) ep.remove();
            });

            setTimeout(function() {
                document.addEventListener('click', function outsideClick(ev) {
                    var pp = document.getElementById('brush-popup');
                    if (pp && !pp.contains(ev.target) && ev.target !== brushBtn) {
                        pp.remove();
                        document.removeEventListener('click', outsideClick);
                    }
                });
            }, 50);
        });

        // Finish
        finishBtn.addEventListener('click', function() {
            var svgEl   = document.getElementById('assoc-svg');
            var ctrlEl  = document.getElementById('assoc-controls');
            saveDrawing(frm, svgEl);
            document.querySelectorAll('.assoc-emoji').forEach(function(e) { e.remove(); });
            if (svgEl)  svgEl.style.display  = 'none';
            if (ctrlEl) ctrlEl.style.display = 'none';
            showSuccessScreen(frm);
        });

        // Emoji
        var emojiList = ['🌟','✨','💫','🔥','⚡','🌙','☀️','🌊','🎯','💎','🧿','⚜️','🔱','🌀','🎭','🦋','🌺','🏔️','🌌','🎆','💡','🗝️','📜','🔮','⚗️','🌿','🦅','🐉','🌹','💜'];
        var emojiCount = 0;
        emojiBtn.addEventListener('click', function() {
            var popup = document.getElementById('emoji-popup');
            if (popup) { popup.remove(); return; }
            popup = document.createElement('div');
            popup.id = 'emoji-popup';
            var btnR = emojiBtn.getBoundingClientRect();
            popup.style.cssText = 'position:fixed;left:' + (btnR.left - 10) + 'px;bottom:' + (window.innerHeight - btnR.top + 10) + 'px;background:rgba(8,4,20,0.97);border:1px solid rgba(212,175,55,0.4);border-radius:14px;padding:10px;z-index:903;display:grid;grid-template-columns:repeat(6,1fr);gap:6px;max-width:220px;';
            emojiList.forEach(function(em) {
                var cell = document.createElement('div');
                cell.style.cssText = 'font-size:1.4rem;cursor:pointer;text-align:center;padding:3px;border-radius:6px;transition:background .2s;';
                cell.textContent = em;
                cell.addEventListener('mouseenter', function(){ this.style.background='rgba(212,175,55,0.15)'; });
                cell.addEventListener('mouseleave', function(){ this.style.background=''; });
                cell.addEventListener('click', function() {
                    placeEmoji(em, emojiCount);
                    emojiCount++;
                    popup.remove();
                });
                popup.appendChild(cell);
            });
            document.body.appendChild(popup);
            setTimeout(function() {
                document.addEventListener('click', function outsideEC(ev) {
                    var pp = document.getElementById('emoji-popup');
                    if (pp && !pp.contains(ev.target) && ev.target !== emojiBtn) {
                        pp.remove();
                        document.removeEventListener('click', outsideEC);
                    }
                });
            }, 50);
        });

        function placeEmoji(em, idx) {
            var svgR  = svg.getBoundingClientRect();
            var cx, cy;
            if (idx === 0) {
                cx = svgR.left + svgR.width  / 2;
                cy = svgR.top  + svgR.height / 2;
            } else {
                cx = svgR.left + 40 + Math.random() * (svgR.width  - 80);
                cy = svgR.top  + 40 + Math.random() * (svgR.height - 80);
            }
            var span = document.createElement('div');
            span.className = 'assoc-emoji';
            span.textContent = em;
            var size = idx === 0 ? 120 : 80;
            span.style.cssText = 'position:fixed;left:' + cx + 'px;top:' + cy + 'px;font-size:' + size + 'px;line-height:1;transform:translate(-50%,-50%);cursor:grab;z-index:901;user-select:none;touch-action:none;filter:drop-shadow(0 0 12px rgba(212,175,55,0.5));';
            document.body.appendChild(span);

            // Drag
            span.addEventListener('pointerdown', function(de) {
                var ox = de.clientX - span.getBoundingClientRect().left - span.offsetWidth  / 2;
                var oy = de.clientY - span.getBoundingClientRect().top  - span.offsetHeight / 2;
                function move(me) {
                    span.style.left = (me.clientX - ox) + 'px';
                    span.style.top  = (me.clientY - oy) + 'px';
                }
                function up() {
                    document.removeEventListener('pointermove', move);
                    document.removeEventListener('pointerup',   up);
                }
                document.addEventListener('pointermove', move);
                document.addEventListener('pointerup',   up);
                de.preventDefault();
            });
        }

        // Reposition on scroll
        function repositionSVG() {
            var fr = document.querySelector('.ornate-frame');
            if (!fr) return;
            var rr = fr.getBoundingClientRect();
            svg.style.left   = (rr.left + 30) + 'px';
            svg.style.top    = (rr.top  + 30) + 'px';
            svg.style.width  = (rr.width  - 60) + 'px';
            svg.style.height = (rr.height - 60) + 'px';
            ctrl.style.left  = rr.left + 'px';
            ctrl.style.top   = (rr.bottom + 10) + 'px';
            ctrl.style.width = rr.width + 'px';
        }
        window.addEventListener('scroll', repositionSVG);
    }

    function showSuccessScreen(frm) {
        // Fireworks overlay
        var fw = document.createElement('div');
        fw.id = 'success-screen';
        fw.style.cssText = 'position:fixed;inset:0;background:rgba(2,0,8,0.96);z-index:30000;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;animation:idCounterIn 0.5s ease forwards;';

        // Particles
        for (var pi = 0; pi < 40; pi++) {
            var p = document.createElement('div');
            var hue = Math.random() > 0.5 ? (40 + Math.random() * 20) : (0 + Math.random() * 360);
            p.style.cssText = 'position:absolute;width:' + (3+Math.random()*5) + 'px;height:' + (3+Math.random()*5) + 'px;border-radius:50%;background:hsl(' + hue + ',100%,60%);left:' + (10+Math.random()*80) + '%;top:' + (10+Math.random()*80) + '%;--fx:' + ((-50+Math.random()*100)*2) + 'px;--fy:' + ((-50+Math.random()*100)*2) + 'px;animation:idFirework ' + (0.8+Math.random()*1.5) + 's ease-out ' + (Math.random()*1.5) + 's forwards;opacity:0;';
            fw.appendChild(p);
        }

        fw.innerHTML +=
            '<div style="position:relative;z-index:2;text-align:center;display:flex;flex-direction:column;align-items:center;gap:1.5rem;animation:idHeroIn 0.7s ease 0.3s both;">' +
                '<div style="font-family:Cinzel,serif;color:#d4af37;font-size:.7rem;letter-spacing:.5em;opacity:.6;">✦ IDEASPELL ✦</div>' +
                '<div style="font-family:Cinzel,serif;color:#f4cf67;font-size:1.5rem;letter-spacing:.2em;text-shadow:0 0 40px rgba(212,175,55,.6);animation:idHeroPulse 2s ease-in-out infinite;">' + L('ИДЕЯ ПЛАТФОРМАҒА ЕНДІ!') + '</div>' +
                '<div id="qr-box" style="width:160px;height:160px;background:rgba(255,255,255,0.04);border:1px solid rgba(212,175,55,0.3);border-radius:12px;display:flex;align-items:center;justify-content:center;position:relative;">' +
                    '<img id="qr-img" style="width:140px;height:140px;border-radius:8px;" alt="QR"/>' +
                '</div>' +
                '<div id="seal-info" style="color:#d4af37;font-size:.8rem;letter-spacing:1px;min-height:1.2em;"></div>' +
                '<div style="display:flex;gap:1rem;flex-wrap:wrap;justify-content:center;">' +
                    '<button id="idea-share-btn" style="padding:.75rem 1.8rem;background:linear-gradient(135deg,#c9a227,#d4af37,#f4cf67);border:none;border-radius:25px;color:#0a0618;font-family:Montserrat,sans-serif;font-weight:800;cursor:pointer;letter-spacing:3px;font-size:.72rem;">✦ ' + L('ИДЕЯ АЛМАСУ') + '</button>' +
                    '<button id="qr-dl-btn" style="padding:.75rem 1.4rem;background:transparent;border:1px solid rgba(212,175,55,.4);border-radius:25px;color:#d4af37;font-family:Montserrat,sans-serif;font-weight:600;cursor:pointer;letter-spacing:2px;font-size:.7rem;">' + ICON('download', 14) + ' QR</button>' +
                '</div>' +
            '</div>';

        document.body.appendChild(fw);

        // AJAX save
        var formData = new FormData(frm);
        fetch(window.location.href, { method:'POST', body:formData, headers:{'X-Requested-With':'XMLHttpRequest'} })
            .then(function(r){ return r.json(); })
            .then(function(data) {
                if (data.status !== 'ok') { showSaveError(fw, data.errors); return; }
                document.getElementById('qr-img').src = data.qr;
                document.getElementById('seal-info').textContent = [data.serial, data.date, data.author].join(' · ');
                document.getElementById('idea-share-btn').addEventListener('click', function() {
                    window.location.href = data.redirect_url;
                });
                document.getElementById('qr-dl-btn').addEventListener('click', function() {
                    var a = document.createElement('a');
                    a.href = data.qr;
                    a.download = 'ideaspell-' + data.serial + '.png';
                    a.click();
                });
            })
            .catch(function() { showSaveError(fw, [L('Байланыс қатесі. Қайта көріңіз')]); });
    }

    // Сервер қабылдамаса: себебін көрсетіп, мәтінді жоғалтпай формаға қайтару
    function showSaveError(screen, errors) {
        screen.remove();
        document.body.classList.remove('drawing-step');
        var frame = document.querySelector('.ornate-frame');
        frame.style.transform = '';
        document.querySelector('.card-back-face').style.display = 'none';
        var box = document.getElementById('form-errors');
        box.innerHTML = '';
        (errors || []).forEach(function(text) {
            var row = document.createElement('div');
            row.textContent = text;
            box.appendChild(row);
        });
        box.hidden = false;
        box.scrollIntoView({ block: 'center' });
    }

}); // DOMContentLoaded
