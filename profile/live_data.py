"""Live GitHub data for the original profile-card animation renderer."""
from collections import Counter
import datetime as dt
from html.parser import HTMLParser
from functools import lru_cache
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request


@lru_cache(maxsize=1)
def github_token():
    value = os.getenv('GITHUB_TOKEN') or os.getenv('GH_TOKEN')
    if value:
        return value
    if shutil.which('gh'):
        result = subprocess.run(['gh', 'auth', 'token', '--hostname', 'github.com'], capture_output=True, text=True, timeout=15)
        if result.returncode == 0:
            return result.stdout.strip()
    return None


def request(url, payload=None, authenticated=True):
    headers = {'User-Agent': 'Azrul16-profile-cards', 'Accept': 'application/vnd.github+json'}
    token = github_token() if authenticated else None
    if authenticated and token:
        headers['Authorization'] = f'Bearer {token}'
    data = None if payload is None else json.dumps(payload).encode()
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, headers=headers, data=data)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except urllib.error.URLError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def api(path, payload=None):
    result = json.loads(request('https://api.github.com/' + path, payload))
    if isinstance(result, dict) and result.get('errors'):
        raise RuntimeError(result['errors'])
    return result


class Calendar(HTMLParser):
    """Public GitHub calendar fallback for local runs without authentication."""
    def __init__(self):
        super().__init__()
        self.dates, self.counts = {}, {}
        self.target, self.buffer = None, ''

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('data-date') and attrs.get('id'):
            self.dates[attrs['id']] = attrs['data-date']
        if tag == 'tool-tip':
            self.target, self.buffer = attrs.get('for'), ''

    def handle_data(self, value):
        if self.target:
            self.buffer += value

    def handle_endtag(self, tag):
        if tag == 'tool-tip' and self.target:
            match = re.search(r'\b([\d,]+|No) contributions? on\b', self.buffer)
            if match:
                self.counts[self.target] = 0 if match[1] == 'No' else int(match[1].replace(',', ''))
            self.target = None

    def days(self):
        if not self.dates or set(self.dates) - set(self.counts):
            raise RuntimeError('GitHub calendar markup changed; refusing to invent contribution counts.')
        days = sorted((date, self.counts[key]) for key, date in self.dates.items())
        if len(days) < 60:
            raise RuntimeError('Incomplete GitHub contribution calendar.')
        return days


def public_calendar(user):
    parser = Calendar()
    parser.feed(request(f'https://github.com/users/{user}/contributions', authenticated=False).decode())
    return parser.days()


def search_count(kind, query):
    result = api(f'search/{kind}?q={urllib.parse.quote(query)}&per_page=1')
    if result.get('incomplete_results'):
        raise RuntimeError('GitHub returned incomplete search results.')
    return result['total_count']


class Portfolio(HTMLParser):
    """Read selected case studies, excluding carousel copies and More Projects."""
    def __init__(self):
        super().__init__()
        self.in_projects = False
        self.current = None
        self.heading = self.summary = False
        self.projects = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section' and attrs.get('id') == 'projects':
            self.in_projects = True
        classes = attrs.get('class', '').split()
        if self.in_projects and tag == 'article' and 'case-study-card' in classes:
            self.current = {'title': '', 'summary': '', 'technologies': [], 'repository': ''}
        if self.current is None:
            return
        if tag == 'h3':
            self.heading = True
        if tag == 'p' and 'case-study-summary' in classes:
            self.summary = True
        if 'project-technology-icon' in classes and attrs.get('title'):
            self.current['technologies'].append(attrs['title'])
        if tag == 'a':
            url = urllib.parse.urlparse(attrs.get('href', ''))
            parts = url.path.strip('/').split('/')
            if url.hostname == 'github.com' and len(parts) == 2:
                self.current['repository'] = '/'.join(parts)

    def handle_data(self, value):
        if self.current is not None:
            if self.heading:
                self.current['title'] += value
            if self.summary:
                self.current['summary'] += value

    def handle_endtag(self, tag):
        if tag == 'h3': self.heading = False
        if tag == 'p': self.summary = False
        if tag == 'article' and self.current is not None:
            project = self.current
            if project['repository'] and project['title'] and project['summary']:
                if project['repository'].lower() not in [p['repository'].lower() for p in self.projects]:
                    project['title'] = ' '.join(project['title'].split())
                    project['summary'] = ' '.join(project['summary'].split())
                    self.projects.append(project)
            self.current = None
        if tag == 'section': self.in_projects = False


def portfolio_projects(url):
    parser = Portfolio()
    parser.feed(request(url, authenticated=False).decode('utf-8'))
    if not parser.projects:
        raise RuntimeError('No selected projects detected on the portfolio; keeping the previous cards.')
    return parser.projects


def link_icon(label, url):
    """Identify the destination instead of assigning unrelated GitHub branding."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme == 'mailto':
        return 'gmail'
    host = (parsed.hostname or '').lower().removeprefix('www.')
    for domains, slug in [
        (('github.com',), 'github'),
        (('youtube.com', 'youtu.be'), 'youtube'),
        (('facebook.com', 'fb.com'), 'facebook'),
        (('linkedin.com',), 'linkedin'),
        (('codeforces.com',), 'codeforces'),
    ]:
        if any(host == domain or host.endswith('.'+domain) for domain in domains):
            return slug
    return 'globe'


def load(config):
    username = config['username']
    profile = api(f'users/{username}')
    repos, page = [], 1
    while True:
        batch = api(f'users/{username}/repos?per_page=100&page={page}&sort=pushed')
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    original = [r for r in repos if not r['fork']]
    colors = {'Dart': '#00B4AB', 'Python': '#3572A5', 'C++': '#F34B7D', 'C': '#555555',
              'JavaScript': '#F1E05A', 'TypeScript': '#3178C6', 'HTML': '#E34C26', 'CSS': '#663399'}
    languages = Counter(r['language'] for r in original if r['language'])
    now = dt.datetime.now(dt.timezone.utc)
    stats = dict(repos=len(original), stars=sum(r['stargazers_count'] for r in original),
                 followers=profile['followers'], years=max(1, (now.date()-dt.date.fromisoformat(profile['created_at'][:10])).days//365),
                 langs=[(lang, count, colors.get(lang, '#A29C94')) for lang, count in languages.most_common()],
                 sample=False, language_basis='PUBLIC REPOSITORY COUNT', metric_basis='public-search', contributed=len(original))
    pinned = []
    if github_token():
        query = '''query($user:String!){user(login:$user){
          pullRequests{totalCount} issues{totalCount}
          repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE]){totalCount}
          pinnedItems(first:4,types:REPOSITORY){nodes{... on Repository{name owner{login}}}}
          contributionsCollection{totalCommitContributions restrictedContributionsCount
            contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
        }}'''
        user = api('graphql', {'query': query, 'variables': {'user': username}})['data']['user']
        cc = user['contributionsCollection']
        stats.update(commits=cc['totalCommitContributions'], prs=user['pullRequests']['totalCount'],
                     issues=user['issues']['totalCount'], contributed=user['repositoriesContributedTo']['totalCount'],
                     days=[(d['date'], d['contributionCount']) for w in cc['contributionCalendar']['weeks'] for d in w['contributionDays']],
                     total=cc['contributionCalendar']['totalContributions'], metric_basis='graphql')
        pinned = [f"{r['owner']['login']}/{r['name']}" for r in user['pinnedItems']['nodes']]
        sizes, cursor = {}, None
        while True:
            query = '''query($user:String!,$cursor:String){user(login:$user){
              repositories(first:100,after:$cursor,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
                pageInfo{hasNextPage endCursor}
                nodes{languages(first:100,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}
              }}}'''
            connection = api('graphql', {'query': query, 'variables': {'user': username, 'cursor': cursor}})['data']['user']['repositories']
            for repo in connection['nodes']:
                for edge in repo['languages']['edges']:
                    lang = edge['node']['name']
                    sizes.setdefault(lang, [0, edge['node']['color'] or '#A29C94'])
                    sizes[lang][0] += edge['size']
            if not connection['pageInfo']['hasNextPage']:
                break
            cursor = connection['pageInfo']['endCursor']
        stats['langs'] = sorted([(k, v[0], v[1]) for k,v in sizes.items()], key=lambda item: -item[1])
        stats['language_basis'] = 'PUBLIC CODE BYTES'
    else:
        days = public_calendar(username)
        stats.update(days=days, total=sum(count for _,count in days),
                     commits=search_count('commits', f'author:{username} committer-date:>={days[0][0]}'),
                     prs=search_count('issues', f'author:{username} type:pr'),
                     issues=search_count('issues', f'author:{username} type:issue'))
    social = api(f'users/{username}/social_accounts')
    links = [('github', 'GitHub', profile['html_url'])]
    if profile.get('blog'):
        url = profile['blog']
        url = url if url.startswith(('https://', 'http://')) else 'https://'+url
        links.append((link_icon('Website', url), 'Website', url))
    if profile.get('email'):
        links.append(('gmail', 'Email', 'mailto:'+profile['email']))
    for account in social:
        provider = account['provider']
        label = 'LinkedIn' if provider == 'linkedin' else provider.title()
        links.append((link_icon(label, account['url']), label, account['url']))
    for label, url in config.get('extra_links', []):
        group = lambda name: 'website' if name.lower() in ('website', 'portfolio') else name.lower()
        if any(group(existing[1]) == group(label) or existing[2].rstrip('/') == url.rstrip('/') for existing in links):
            continue
        slug = link_icon(label, url)
        links.append((slug, label, url))
    portfolio = portfolio_projects(config['portfolio_url']) if config.get('portfolio_url') and not config.get('projects') else []
    selected = config.get('projects') or [p['repository'] for p in portfolio] or pinned or [r['full_name'] for r in original if r['name'].lower() != username.lower()][:4]
    features = {p['repository'].lower(): p for p in portfolio}
    by_name = {r['full_name'].lower(): r for r in repos}
    projects = []
    for item in selected:
        full = item if '/' in item else username+'/'+item
        repo = by_name.get(full.lower()) or api('repos/'+full)
        if not repo.get('private'):
            repo = dict(repo)
            if full.lower() in features:
                repo['portfolio_feature'] = features[full.lower()]
            projects.append(repo)
    return profile, stats, projects, links, now.isoformat(timespec='seconds')


def achievements(username):
    html = request(f'https://github.com/{username}?tab=achievements', authenticated=False).decode()
    result = []
    for match in re.finditer(r'achievement=([a-z0-9-]+)(?:&amp;|&)tab=achievements', html):
        slug = match[1]
        if slug not in [s for s,_ in result]:
            tier = re.search(r'>\s*x(\d+)\s*<', html[match.end():match.end()+1500])
            result.append((slug, int(tier[1]) if tier else 1))
    return result


def coding(handle):
    """Use the public handle already linked from the user's GitHub README."""
    labels = ['Current rating', 'Peak rating', 'Problems solved', 'Rated contests']
    values, captions, progress = ['—'] * 4, ['data unavailable'] * 4, [0] * 4
    if handle:
        try:
            def cf(method, **params):
                url = 'https://codeforces.com/api/' + method + '?' + urllib.parse.urlencode(dict(params, lang='en'))
                for attempt in range(3):
                    # Codeforces permits at most one API call every two seconds.
                    time.sleep(2.1 * (attempt + 1))
                    result = json.loads(request(url, authenticated=False))
                    if result['status'] == 'OK':
                        return result['result']
                    if 'call limit exceeded' not in result.get('comment', '').lower() or attempt == 2:
                        raise RuntimeError(result.get('comment', 'Codeforces API failed'))
            info = cf('user.info', handles=handle)[0]
            if info['handle'].casefold() != handle.casefold():
                raise RuntimeError('Codeforces returned a different account')
            ratings = cf('user.rating', handle=handle)
            solved, start = set(), 1
            while True:
                submissions = cf('user.status', handle=handle, **{'from': start, 'count': 10000})
                for item in submissions:
                    if item.get('verdict') == 'OK':
                        problem = item['problem']
                        # Names can be translated or renamed; use the API identity.
                        if problem.get('contestId') is not None:
                            key = ('contest', problem['contestId'], problem['index'])
                        elif problem.get('problemsetName'):
                            key = ('problemset', problem['problemsetName'], problem['index'])
                        else:
                            raise RuntimeError('Accepted problem has no stable identity')
                        solved.add(key)
                if len(submissions) < 10000:
                    break
                start += len(submissions)
            values = [str(info.get('rating', '—')), str(info.get('maxRating', '—')), str(len(solved)), str(len(ratings))]
            captions = [info.get('rank', 'unrated'), info.get('maxRank', 'unrated'), 'unique accepted problems', 'rated contest history']
            progress = [min(1, info.get('rating', 0)/3000), min(1, info.get('maxRating', 0)/3000), min(1, len(solved)/1000), min(1, len(ratings)/100)]
        except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as exc:
            print(f'Codeforces unavailable ({type(exc).__name__}); displaying unavailable values.')
    return [('codeforces', label, value, caption, fraction) for label,value,caption,fraction in zip(labels,values,captions,progress)]
