#!/usr/bin/env python3
"""Портфолиодағы IdeaSpell бетіне жұмыс істеп тұрған сайттың сілтемесін қосады."""
import json
import os
import shutil
import sys
import time

F = os.path.join(os.environ.get('PORTFOLIO_DIR', '/opt/portfolio'), 'data', 'resume.json')
GITHUB = {'link': 'github.com/ernatkonirat-blip/ideaspell', 'url': 'https://github.com/ernatkonirat-blip/ideaspell'}
TEXT = {
    'kk': ('• Алмасу: бір идея берсең, үш жабық картаның бірін ашып, басқа адамның идеясын аласың. Оны қабылдауға, дамытуға немесе қайтаруға болады',
           'Сайт интернетте жұмыс істеп тұр: тіркелу, идея жазу, бес тексеру, QR-мөр мен PDF куәлік, үш картадан таңдап алмасу, дамыту, нұсқалар тарихы және уақыт капсуласы.',
           '30.12.2026 — Идея алмасу мен уақыт капсуласы толық іске қосылды, сайт өз серверімде ашылды'),
    'ru': ('• Обмен: отдал идею — открываешь одну из трёх закрытых карт и получаешь чужую. Её можно принять, развить или вернуть',
           'Сайт работает в интернете: регистрация, написание идеи, пять проверок, QR-печать и PDF-сертификат, обмен через выбор из трёх карт, развитие, история версий и капсула времени.',
           '30.12.2026 — Полностью заработали обмен идеями и капсула времени, сайт запущен на моём сервере'),
    'en': ("• Exchange: give an idea, then open one of three closed cards to receive someone else's. You can accept it, develop it or return it",
           'The site is live: sign-up, writing an idea, five checks, QR seal and PDF certificate, exchange by picking one of three cards, development, version history and a time capsule.',
           '30.12.2026 — Idea exchange and the time capsule are fully working, and the site is live on my own server'),
}


def main(url):
    d = json.load(open(F, encoding='utf-8'))
    before = json.dumps(d)
    p = next(x for x in d['COMMON']['projects'] if x['id'] == 'ideaspell')
    p['link'], p['url'], p['links'] = url.split('//')[1], url, [GITHUB]
    for lang, (exchange, result, step) in TEXT.items():
        x = d['I18N'][lang]['details']['ideaspell']
        if exchange not in x['solution']:
            x['solution'] += '\n' + exchange
        x['result'] = result
        if step not in x['process']:
            x['process'].append(step)
    if json.dumps(d) == before:
        return
    history = os.path.join(os.path.dirname(F), 'history')
    os.makedirs(history, exist_ok=True)
    shutil.copy2(F, os.path.join(history, time.strftime('resume_%Y%m%d_%H%M%S_ideaspell_live.json')))
    own = os.stat(F)
    with open(F + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    shutil.copystat(F, F + '.tmp')
    os.chown(F + '.tmp', own.st_uid, own.st_gid)
    os.replace(F + '.tmp', F)
    print('Портфолиоға сайттың сілтемесі қосылды')


if __name__ == '__main__':
    main(sys.argv[1])
