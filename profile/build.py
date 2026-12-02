"""Personalize the upstream renderer without changing its animation timelines."""
from html import escape
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import tempfile
import textwrap
import xml.etree.ElementTree as ET

import live_data


def short(value, limit=90):
    return textwrap.shorten(' '.join(str(value).split()), width=limit, placeholder='…')


def personalize(renderer, profile, stats, projects, links):
    renderer.LIVE_PROFILE, renderer.LIVE_STATS = profile, stats
    renderer.NAME = profile.get('name') or renderer.CFG.get('fallback_name') or profile['login']
    bio = profile.get('bio') or renderer.CFG.get('fallback_bio') or 'Building and learning on GitHub.'
    # A GitHub bio replaces the fallback typing text as soon as the user sets it.
    renderer.ROLES = (textwrap.wrap(' '.join(bio.split()), width=36) if profile.get('bio') else renderer.CFG['roles'])[:4]
    while len(renderer.ROLES) < 4:
        renderer.ROLES.append(renderer.CFG['roles'][len(renderer.ROLES) % len(renderer.CFG['roles'])])
    renderer.HEADER_CHIPS = [
        ('pin', short(profile.get('location') or '@'+profile['login'], 55)),
        ('cap', 'On GitHub since '+profile['created_at'][:4]),
        ('bolt', short(profile.get('blog') or f"{profile['public_repos']} public repositories · always building", 55)),
    ]
    highlight = renderer.CFG.get('about_highlight', {})
    if highlight:
        working_on = f"{highlight['title']}: {highlight['summary']}"
    else:
        names = [p.get('portfolio_feature', {}).get('title') or p['name'].replace('-', ' ').replace('_', ' ') for p in projects[:2]]
        working_on = 'Building '+', '.join(names)+'.' if names else 'Exploring the next idea.'
    portfolio_url = renderer.CFG.get('portfolio_url') or profile.get('blog') or profile['html_url']
    renderer.ABOUT_MESSAGES = [
        ('in', 'Hey! Quick intro?'), ('out', short(f"Hi, I’m {renderer.NAME} — @{profile['login']}.", 95)),
        ('in', 'What do you build?'), ('out', short(bio, 95)),
        ('in', 'What are you working on?'),
        ('out', short(working_on, 120)),
        ('in', 'Where can I find you?'), ('out', 'Explore my portfolio: '+portfolio_url),
    ]
    renderer.REPOS = []
    for i, project in enumerate(projects):
        feature = renderer.CFG.get('project_features', {}).get(project['name'], {})
        portfolio = project.get('portfolio_feature')
        if portfolio:
            slugs = {'Flutter': 'flutter', 'Dart': 'dart', 'Firebase': 'firebase', 'Firestore': 'firebase',
                     'Python': 'python', 'FastAPI': 'fastapi', 'Django': 'django', 'PostgreSQL': 'postgresql',
                     'React': 'react', 'Next.js': 'nextdotjs', 'TypeScript': 'typescript', 'Docker': 'docker',
                     'Git': 'git', 'Linux': 'linux', 'JavaScript': 'javascript', 'Gemini': 'googlegemini'}
            icons = list(dict.fromkeys(slugs[t] for t in portfolio['technologies'] if t in slugs))[:4]
            feature = dict(title=portfolio['title'], summary=portfolio['summary'], icons=icons)
        name = feature.get('title') or project['name']
        while renderer.tw('b8', name, 22) > 370:
            name = name[:-2].rstrip('…')+'…'
        lang = project.get('language') or 'Code'
        color = next((col for n,_,col in stats['langs'] if n == lang), renderer.TEXT)
        description = feature.get('summary') if portfolio else project.get('description') or feature.get('summary')
        renderer.REPOS.append((name, description or 'Explore this project on GitHub.', lang, color,
                               feature.get('icons') or [slug for _,items,_ in renderer.RINGS for slug in items][:4],
                               [renderer.TANG, renderer.BUTTER, renderer.SAGE, renderer.BLUSH][i % 4]))
    renderer.LINKS = [(slug, label) for slug,label,_ in links]
    renderer.CODING_TILES = live_data.coding(renderer.CFG.get('codeforces'))


def readme(renderer, projects, links, refreshed):
    def image(name, alt, width='100%'):
        return f'<img src="./profile/cards/{name}.svg" width="{width}" alt="{escape(alt, quote=True)}" />'
    def row(content):
        return '<p align="center">\n  '+content+'\n</p>\n'
    parts = [row(image('01-header', renderer.NAME+' — GitHub profile')),
             row(f'<img src="https://komarev.com/ghpvc/?username={renderer.USER}&amp;label=PROFILE%20VIEWS&amp;color=FF8A3D&amp;style=flat-square" alt="Profile views" />')]
    for name, alt in [('02-about', 'About me — animated chat'), ('03-stack', 'Tech stack — orbiting icons')]:
        parts.append(row(image(name, alt)))
    parts.append(row(image('04-stats','GitHub statistics','49%')+'\n  '+image('04-languages','Most used languages','49%')))
    for name, alt in [('05-streak','Contribution streaks'), ('06-contributions','Contribution Tetris'),
                      ('07-activity','Contribution activity — last 60 days'), ('08-trophies','Profile trophy cabinet'),
                      ('09-achievements','GitHub achievements')]:
        parts.append(row(image(name, alt)))
    handle = renderer.CFG.get('codeforces')
    coding_card = image('10-coding', 'Codeforces — '+(handle or 'competitive programming'))
    if handle:
        from urllib.parse import quote
        coding_card = f'<a href="https://codeforces.com/profile/{quote(handle, safe="")}">{coding_card}</a>'
    parts.append(row(coding_card))
    parts.append(row(image('11-featured', 'Selected projects from azrul.is-a.dev')))
    parts.append(row('\n  '.join(f'<a href="{escape(p["html_url"], quote=True)}">{image(f"11-repo-{i+1}", p["name"], "49%")}</a>' for i,p in enumerate(projects))))
    if renderer.CFG.get('portfolio_url'):
        parts.append(row(f'<a href="{escape(renderer.CFG["portfolio_url"], quote=True)}">Explore my portfolio ↗</a>'))
    if links:
        width = f'{min(31, 94/len(links)):.1f}%'
        parts.append(row('\n  '.join(f'<a href="{escape(url, quote=True)}">{image(f"12-link-{i+1}-{label.lower()}", label, width)}</a>' for i,(_,label,url) in enumerate(links))))
    parts.append(row(image('12-footer','Thanks for stopping by')))
    local_time = datetime.fromisoformat(refreshed).astimezone(timezone(timedelta(hours=6)))
    updated = local_time.strftime('%b %d, %Y at %I:%M %p')
    workflow = 'https://github.com/Azrul16/ProfilePortfolio/actions/workflows/profile-cards.yml'
    parts.append(row('<sub>Last updated: '+escape(updated)+' (Bangladesh)</sub> &nbsp;·&nbsp; '
                     f'<a href="{workflow}"><img src="{workflow}/badge.svg?branch=main" alt="Refresh workflow status" /></a>'))
    parts.append(row('<sub>Automatic refresh: 9:00 AM and 9:00 PM Bangladesh time daily</sub>'))
    parts.append('<p align="center"><sub>Animation design by <a href="https://github.com/lohithadamisetti123/lohithadamisetti123">Lohitha Damisetti</a> · Adapted for '+escape(renderer.NAME)+'</sub></p>\n')
    parts.append(f'<!-- Refreshed from GitHub: {refreshed}. Edit profile/config.json for custom overrides. -->\n')
    return '\n'.join(parts)


def render_all(renderer, stats, achievements):
    avatar = renderer.header(stats)
    renderer.about(avatar)
    renderer.stack()
    renderer.stats_card(stats)
    renderer.langs_card(stats)
    renderer.streak_card(stats)
    renderer.contrib(stats)
    renderer.activity(stats)
    renderer.trophies(stats)
    if achievements:
        renderer.achievements(achievements, False)
    else:
        body = renderer.card(1280, 300, 'GitHub Achievements', 'PUBLIC PROFILE')
        body += f'<text x="640" y="165" text-anchor="middle" class="m fade" font-size="20" fill="{renderer.MUTE}">No public achievement badges detected.</text>'
        renderer.doc('09-achievements.svg', 1280, 300, body)
    renderer.coding()
    body = renderer.card(1280, 105, 'Selected Projects', 'AZRUL.IS-A.DEV')
    body += f'<text x="32" y="79" class="m rise" font-size="14" fill="{renderer.MUTE}">Highlights from my portfolio — apps, developer tools and backend systems.</text>'
    renderer.doc('11-featured.svg', 1280, 105, body)
    renderer.repos()
    renderer.connect()


def validate(directory, markdown):
    for src in re.findall(r'src="(\./[^\"]+)"', markdown):
        path = directory / Path(src).name
        if not path.is_file():
            raise ValueError(f'Missing README image: {src}')
        ET.parse(path)
    for path in directory.glob('*.svg'):
        xml = path.read_text(encoding='utf-8')
        if any(person in xml for person in ['Lohitha', 'lohithadamisetti123', 'PolicyGuard', 'Aditya College']):
            raise ValueError(f'Unpersonalized content in {path.name}')


def main(renderer):
    profile, stats, projects, links, refreshed = live_data.load(renderer.CFG)
    badges = live_data.achievements(renderer.USER)
    personalize(renderer, profile, stats, projects, links)
    # Render and validate everything before replacing any existing published cards.
    final = renderer.ROOT / 'cards'
    final.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='profile-render-') as temporary:
        renderer.OUT = Path(temporary)
        render_all(renderer, stats, badges)
        markdown = readme(renderer, projects, links, refreshed)
        validate(renderer.OUT, markdown)
        generated = {p.name for p in renderer.OUT.glob('*.svg')}
        for path in renderer.OUT.glob('*.svg'):
            (final / path.name).write_bytes(path.read_bytes())
        # Only remove obsolete generated cards inside the resolved cards directory.
        for path in final.glob('*.svg'):
            if path.name not in generated and re.fullmatch(r'\d\d-[\w.-]+\.svg', path.name):
                assert path.resolve().parent == final.resolve()
                path.unlink()
        (renderer.ROOT.parent / 'README.md').write_text(markdown, encoding='utf-8')
    renderer.OUT = final
    print(f'Refreshed {len(generated)} cards for {renderer.USER} at {refreshed}.')
