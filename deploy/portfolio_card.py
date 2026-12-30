#!/usr/bin/env python3
"""Портфолиодағы IdeaSpell бетін жаңартады: видео, суреттер, схема, үш тілдегі мәтін, сілтемелер және статус.

deploy/portfolio ішіндегі нәрсе өзгергенде ғана жұмыс істейді: кейін админкадан түзеткен мәтінің сақталады.
"""
import hashlib
import json
import os
import shutil
import sys
import time

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'portfolio')
ROOT = os.environ.get('PORTFOLIO_DIR', '/opt/portfolio')
F = os.path.join(ROOT, 'data', 'resume.json')
OUT = os.path.join(ROOT, 'data', 'media', 'projects', 'ideaspell')
GITHUB = {'link': 'github.com/ernatkonirat-blip/ideaspell', 'url': 'https://github.com/ernatkonirat-blip/ideaspell'}


def digest(*names):
    h = hashlib.sha256()
    for name in names:
        with open(os.path.join(HERE, name), 'rb') as f:
            h.update(f.read())
    return h.hexdigest()[:10]


def main(url):
    with open(F, encoding='utf-8') as f:
        d = json.load(f)
    with open(os.path.join(HERE, 'content.json'), encoding='utf-8') as f:
        new = json.load(f)
    p = next(x for x in d['COMMON']['projects'] if x['id'] == 'ideaspell')
    for lang in new['text']:
        d['I18N'][lang]['details']['ideaspell']['process']      # құрылымы басқа болса, ештеңе өзгермей тоқтайды

    files = [g['file'] for g in new['gallery']] + ['video.mp4', 'poster.jpg']
    build, mark = digest('content.json', *files) + url, os.path.join(OUT, '.build')
    if os.path.exists(mark) and open(mark, encoding='utf-8').read() == build:
        return
    own = os.stat(F)
    history = os.path.join(os.path.dirname(F), 'history')
    os.makedirs(history, exist_ok=True)
    shutil.copy2(F, os.path.join(history, time.strftime('resume_%Y%m%d_%H%M%S_ideaspell.json')))

    def give(path):
        try:
            os.chown(path, own.st_uid, own.st_gid)
        except OSError:
            pass

    def put(name):
        # Аты мазмұнынан шығады: браузер ескі суретті көрсетіп қалмайды
        title = f'{digest(name)}_{name}'
        shutil.copyfile(os.path.join(HERE, name), os.path.join(OUT, title))
        os.chmod(os.path.join(OUT, title), 0o644)
        give(os.path.join(OUT, title))
        return '/media/projects/ideaspell/' + title

    os.makedirs(OUT, exist_ok=True)
    p['gallery'] = [{'src': put(g['file']), 'kind': g['kind'], 'cap': g['cap']} for g in new['gallery']]
    p['video'], p['poster'] = put('video.mp4'), put('poster.jpg')
    p['link'], p['url'], p['links'] = url.split('//')[1], url, [GITHUB]
    p['st'], p['stack'], p['tech'] = new['status'], new['stack'], new['tech']
    for lang, t in new['text'].items():
        d['I18N'][lang]['projects']['ideaspell'] = ['IdeaSpell', t['short']]
        x = d['I18N'][lang]['details']['ideaspell']
        x['solution'], x['result'] = t['solution'], t['result']
        x['process'] += [s for s in t['steps'] if s not in x['process']]

    with open(F + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    shutil.copystat(F, F + '.tmp')
    give(F + '.tmp')
    os.replace(F + '.tmp', F)
    with open(mark, 'w', encoding='utf-8') as f:
        f.write(build)
    print('Портфолиодағы IdeaSpell беті жаңарды: жаңа видео, %d сурет, статусы «завершён»' % len(p['gallery']))


if __name__ == '__main__':
    main(sys.argv[1])
