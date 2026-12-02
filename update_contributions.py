import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from html import escape

USER = 'Kamalani09'
START = '<!-- CONTRIBUTIONS:START -->'
END = '<!-- CONTRIBUTIONS:END -->'

def collect():
    items = {}
    for state in ('merged', 'open', 'unmerged'):
        qualifier = 'is:closed is:unmerged' if state == 'unmerged' else 'is:' + state
        for page in range(1, 11):
            query = f'author:{USER} is:pr is:public -user:{USER} {qualifier}'
            url = 'https://api.github.com/search/issues?' + urlencode(dict(q=query, per_page=100, page=page, sort='created', order='desc'))
            headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'profile-readme-updater'}
            if os.getenv('GH_TOKEN'):
                headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                data = json.load(response)
            if data.get('incomplete_results') or data['total_count'] > 1000:
                raise RuntimeError('Incomplete search; preserving README')
            for item in data['items']:
                items[item['html_url']] = (item, state)
            if page * 100 >= data['total_count']:
                break
    return sorted(items.values(), key=lambda pair: pair[0]['created_at'], reverse=True)

def safe(value):
    return escape(value).replace('|', '&#124;').replace('[', '&#91;').replace(']', '&#93;').replace('*', '&#42;').replace('`', '&#96;').replace('\n', ' ').replace('\r', ' ')

def render(old, items):
    if not items or old.count(START) != 1 or old.count(END) != 1 or old.index(START) > old.index(END):
        raise RuntimeError('Missing PRs or invalid markers; preserving README')
    # Retain existing curated descriptions for known PRs.
    descriptions = {}
    for line in old.splitlines():
        match = re.match(r'^\| .*?\| \[PR #\d+\]\((https://github.com/[^)]+)\) \| .*? \| (.*?) \|$', line)
        if match:
            descriptions[match[1]] = match[2]
    merged = sum(state == 'merged' for _, state in items)
    rows = [f'**{len(items)} public external PRs · {merged} merged**', '', '| Project | Pull Request | Status | What I Built |', '|:---:|:---:|:---:|:---|']
    for item, state in items:
        label, color = {'merged': ('Merged','8957E5'), 'open': ('Open','238636'), 'unmerged': ('Closed','DA3633')}[state]
        repo = item['repository_url'].split('/repos/')[-1]
        link = item['html_url']
        description = descriptions.get(link, safe(item['title']))
        rows.append(f'| **{safe(repo)}** | [PR #{item["number"]}]({link}) | ![{label}](https://img.shields.io/badge/{label}-{color}?style=flat-square&logo=github&logoColor=white) | {description} |')
    return re.sub(re.escape(START)+r'.*?'+re.escape(END), lambda _: START+'\n\n'+'\n'.join(rows)+'\n\n'+END, old, flags=re.S)

def main():
    path = Path('README.md')
    old = path.read_text(encoding='utf-8')
    new = render(old, collect())
    if new != old:
        path.write_text(new, encoding='utf-8')

if __name__ == '__main__':
    main()
