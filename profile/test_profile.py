"""Regression checks for live personalization and original animation parity."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build
import live_data
import render


class ProfileTests(unittest.TestCase):
    def test_codeforces_exact_values_and_paginated_unique_problems(self):
        import json
        from urllib.parse import urlparse, parse_qs
        accepted = {'verdict': 'OK', 'problem': {'contestId': 123, 'index': 'A', 'name': 'Original'}}
        calls = []
        def request(url, **kwargs):
            self.assertFalse(kwargs['authenticated'])
            params = parse_qs(urlparse(url).query)
            self.assertEqual(params['lang'], ['en'])
            method = urlparse(url).path.rsplit('/', 1)[1]
            calls.append((method, params))
            if method == 'user.info':
                data = [{'handle': 'Azrul_Amaline', 'rating': 1048, 'maxRating': 1078,
                         'rank': 'newbie', 'maxRank': 'newbie'}]
            elif method == 'user.rating':
                data = [{'contestId': i} for i in range(20)]
            elif params['from'] == ['1']:
                data = [accepted] * 10000
            else:
                self.assertEqual(params['from'], ['10001'])
                data = [dict(accepted, problem=dict(accepted['problem'], name='Renamed')),
                        {'verdict': 'WRONG_ANSWER', 'problem': {'contestId': 123, 'index': 'B'}},
                        {'verdict': 'OK', 'problem': {'contestId': 124, 'index': 'A'}},
                        {'verdict': 'OK', 'problem': {'problemsetName': 'acmsguru', 'index': '1'}}]
            return json.dumps({'status': 'OK', 'result': data}).encode()
        with patch.object(live_data, 'request', side_effect=request), patch.object(live_data.time, 'sleep') as sleep:
            tiles = live_data.coding('Azrul_Amaline')
        self.assertEqual([tile[2] for tile in tiles], ['1048', '1078', '3', '20'])
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(call.args[0] >= 2 for call in sleep.call_args_list))

    def test_codeforces_rate_limit_retry_and_unrated_account(self):
        import json
        responses = [{'status': 'FAILED', 'comment': 'Call limit exceeded'},
                     {'status': 'OK', 'result': [{'handle': 'new-user'}]},
                     {'status': 'OK', 'result': []}, {'status': 'OK', 'result': []}]
        with patch.object(live_data, 'request', side_effect=[json.dumps(r).encode() for r in responses]), patch.object(live_data.time, 'sleep'):
            tiles = live_data.coding('new-user')
        self.assertEqual([tile[2] for tile in tiles], ['—', '—', '0', '0'])
        self.assertEqual(tiles[0][3], 'unrated')

    def test_codeforces_failure_never_publishes_partial_counts(self):
        import json
        responses = [{'status': 'OK', 'result': [{'handle': 'someone', 'rating': 1000}]},
                     {'status': 'OK', 'result': []},
                     {'status': 'FAILED', 'comment': 'Unavailable'}]
        with patch.object(live_data, 'request', side_effect=[json.dumps(r).encode() for r in responses]), patch.object(live_data.time, 'sleep'):
            tiles = live_data.coding('someone')
        self.assertTrue(all(tile[2] == '—' and tile[3] == 'data unavailable' for tile in tiles))

    def test_original_animation_fragments_are_unchanged(self):
        def fragments(path):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
                    and isinstance(n.value, str)
                    and any(x in n.value for x in ['@keyframes', 'animation:', '<animate'])]
        original = fragments(render.ROOT / 'upstream_render.py')
        self.assertEqual(len(original), 44)
        self.assertEqual(original, fragments(render.ROOT / 'render.py'))

    def test_changed_profile_replaces_name_bio_and_header_details(self):
        stats = {'langs': []}
        profile = {'name': 'New Name & Co', 'login': 'new-user', 'bio': 'A changed biography.',
                   'location': 'New location', 'blog': 'https://new.example', 'created_at': '2020-01-01',
                   'public_repos': 5, 'html_url': 'https://github.com/new-user'}
        with patch.object(live_data, 'coding', return_value=[]):
            build.personalize(render, profile, stats, [], [('github', 'GitHub', profile['html_url'])])
        self.assertEqual(render.NAME, profile['name'])
        self.assertIn(profile['bio'], render.ROLES)
        self.assertIn(('out', profile['bio']), render.ABOUT_MESSAGES)
        self.assertIn(('pin', profile['location']), render.HEADER_CHIPS)
        self.assertIn(('out', 'Explore my portfolio: https://azrul.is-a.dev'), render.ABOUT_MESSAGES)
        self.assertTrue(any('ResearchLens AI:' in text and 'PDF search, cited answers,' in text for _,text in render.ABOUT_MESSAGES))
        profile.update(name='Changed Again', bio='Second biography.', blog='')
        with patch.object(live_data, 'coding', return_value=[]):
            build.personalize(render, profile, stats, [], [])
        self.assertEqual(render.NAME, 'Changed Again')
        self.assertIn('Second biography.', render.ROLES)

    def test_calendar_joins_dates_to_tooltip_counts(self):
        parser = live_data.Calendar()
        parser.feed('<td id="day" data-date="2026-12-01"></td><tool-tip for="day">1,234 contributions on December 1st.</tool-tip>')
        self.assertEqual(parser.counts['day'], 1234)
        with self.assertRaises(RuntimeError):
            parser.days()  # Refuse partial calendars.

    def test_api_pagination_and_pinned_projects_and_live_links(self):
        config = {'username': 'someone', 'projects': [], 'extra_links': [['Portfolio', 'https://old.example']]}
        profile = {'login': 'someone', 'name': 'Someone', 'created_at': '2020-01-01', 'public_repos': 101,
                   'followers': 3, 'html_url': 'https://github.com/someone', 'blog': 'https://new.example'}
        repos = [{'name': f'repo-{i}', 'full_name': f'someone/repo-{i}', 'fork': False,
                  'language': 'Python', 'stargazers_count': 1} for i in range(101)]
        calendar = {'totalCommitContributions': 42, 'restrictedContributionsCount': 3,
                    'contributionCalendar': {'totalContributions': 60, 'weeks': [{'contributionDays': [{'date':'2026-12-01','contributionCount':2}]}]}}
        user = {'pullRequests': {'totalCount': 5}, 'issues': {'totalCount': 6},
                'repositoriesContributedTo': {'totalCount': 7}, 'pinnedItems': {'nodes': [{'name':'repo-100','owner':{'login':'someone'}}]},
                'contributionsCollection': calendar}
        calls = []
        def api(path, payload=None):
            calls.append((path, payload))
            if path == 'users/someone': return profile
            if path == 'users/someone/social_accounts': return []
            if '/repos?' in path: return repos[:100] if 'page=1&' in path else repos[100:]
            if path == 'graphql':
                if 'cursor' not in payload['variables']: return {'data': {'user': user}}
                second = payload['variables']['cursor'] is not None
                return {'data': {'user': {'repositories': {
                    'pageInfo': {'hasNextPage': not second, 'endCursor': 'next'},
                    'nodes': [{'languages': {'edges': [{'size': 30 if second else 70, 'node': {'name':'Python','color':'#3572A5'}}]}}]}}}}
            self.fail(path)
        with patch.object(live_data, 'api', side_effect=api), patch.object(live_data, 'github_token', return_value='test'):
            _, stats, projects, links, _ = live_data.load(config)
        self.assertEqual(stats['repos'], 101)
        self.assertEqual(stats['stars'], 101)
        self.assertEqual(stats['langs'], [('Python', 100, '#3572A5')])
        self.assertEqual(stats['commits'], 42)
        self.assertEqual(projects[0]['name'], 'repo-100')
        self.assertIn(('globe', 'Website', 'https://new.example'), links)
        self.assertNotIn('https://old.example', [url for _,_,url in links])

    def test_contact_icons_match_destination_and_rendered_buttons(self):
        cases = [('GitHub', 'https://github.com/Azrul16', 'github'),
                 ('Email', 'mailto:azrul.amaline16@gmail.com', 'gmail'),
                 ('Portfolio', 'https://azrul.is-a.dev', 'globe'),
                 ('LinkedIn', 'https://linkedin.com/in/azrul-amaline', 'linkedin'),
                 ('YouTube', 'https://www.youtube.com/@thirstybot69', 'youtube'),
                 ('Facebook', 'https://fb.com/azrulamaline16', 'facebook'),
                 ('Codeforces', 'https://codeforces.com/profile/Azrul_Amaline', 'codeforces')]
        for i, (label, url, expected) in enumerate(cases, 1):
            with self.subTest(label=label):
                self.assertEqual(live_data.link_icon(label, url), expected)
                svg = (render.ROOT / f'cards/12-link-{i}-{label.lower()}.svg').read_text(encoding='utf-8')
                if label == 'Portfolio':
                    import base64
                    import xml.etree.ElementTree as ET
                    image = ET.fromstring(svg).find('{http://www.w3.org/2000/svg}image')
                    self.assertIsNotNone(image)
                    self.assertEqual(base64.b64decode(image.attrib['href'].split(',', 1)[1]),
                                     (render.ROOT.parent / 'assets/portfolio_logo.png').read_bytes())
                else:
                    self.assertIn(render.ICONS[expected]['d'], svg)
                if expected != 'github':
                    self.assertNotIn(render.ICONS['github']['d'], svg)
        self.assertEqual(live_data.link_icon('Other', 'https://github.com.example.org'), 'globe')

    def test_failed_refresh_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'profile'
            root.mkdir()
            readme = root.parent / 'README.md'
            readme.write_text('previous successful output', encoding='utf-8')
            with patch.object(render, 'ROOT', root), patch.object(live_data, 'load', side_effect=RuntimeError('API unavailable')):
                with self.assertRaises(RuntimeError):
                    build.main(render)
            self.assertEqual(readme.read_text(encoding='utf-8'), 'previous successful output')

    def test_generated_readme_and_svg_files(self):
        markdown = (render.ROOT.parent / 'README.md').read_text(encoding='utf-8')
        build.validate(render.ROOT / 'cards', markdown)
        for filename in ['01-header', '03-stack', '06-contributions', '07-activity', '08-trophies', '10-coding']:
            xml = (render.ROOT / 'cards' / (filename+'.svg')).read_text(encoding='utf-8')
            self.assertTrue('@keyframes' in xml or '<animate' in xml)

    def test_codeforces_brand_and_curated_project_links(self):
        markdown = (render.ROOT.parent / 'README.md').read_text(encoding='utf-8')
        self.assertIn('<a href="https://codeforces.com/profile/Azrul_Amaline"><img src="./profile/cards/10-coding.svg"', markdown)
        coding = (render.ROOT / 'cards/10-coding.svg').read_text(encoding='utf-8')
        self.assertIn('>Codeforces</text>', coding)
        self.assertIn('>@Azrul_Amaline</text>', coding)
        self.assertIn(render.ICONS['codeforces']['d'], coding)
        self.assertIn('https://azrul.is-a.dev', markdown)
        import re
        projects = re.findall(r'<a href="(https://github.com/[^\"]+)"><img src="\./profile/cards/(11-repo-\d+\.svg)"', markdown)
        self.assertGreaterEqual(len(projects), 4)
        for url, filename in projects:
            self.assertTrue(url.startswith('https://github.com/Azrul16/'))
            self.assertTrue((render.ROOT / 'cards' / filename).is_file())

    def test_portfolio_excludes_more_projects_and_carousel_duplicates(self):
        def article(title, repository):
            return f'<article class="case-study-card"><h3><button>{title}</button></h3><p class="case-study-summary">A useful app.</p><span class="project-technology-icon" title="Flutter"></span><a href="https://github.com/Azrul16/{repository}">GitHub</a></article>'
        parser = live_data.Portfolio()
        parser.feed('<section id="projects">'+article('First App', 'first')+article('First App','first')+article('Second App','second')+'<article class="project-card"><h3>Other project</h3><a href="https://github.com/Azrul16/other">GitHub</a></article></section>')
        self.assertEqual([p['repository'] for p in parser.projects], ['Azrul16/first','Azrul16/second'])
        self.assertEqual(parser.projects[0]['technologies'], ['Flutter'])
        changed = live_data.Portfolio()
        changed.feed('<section id="projects">'+article('New highlight','new')+'</section>')
        self.assertEqual(changed.projects[0]['title'], 'New highlight')


if __name__ == '__main__':
    unittest.main()
