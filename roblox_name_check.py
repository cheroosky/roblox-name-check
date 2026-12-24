#!/usr/bin/env python3
"""Roblox Name Check: see who already uses a game name before you publish."""
import argparse, json, re, sys, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request, uuid, webbrowser
from difflib import SequenceMatcher
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SEARCH = 'https://apis.roblox.com/search-api/omni-search?'
SITE = 'https://www.roblox.com/discover/?Keyword='
LIMITS = ('Roblox hides many new games and games for older players from this check. '
          'Before you publish, also search while signed in')
GAMES = 'https://games.roblox.com/v1/games?universeIds='
FILLER = {'a', 'an', 'the', 'for', 'of', 'to', 'and', 'in', 'on', 'my', 'your', 'be'}
gate, last_call = threading.Lock(), [0.0]


class RobloxError(Exception): pass


def get(url):
    """One polite request at a time; Roblox allows about four searches a second."""
    for attempt in range(3):
        with gate:
            time.sleep(max(0, last_call[0] + .35 - time.monotonic())); last_call[0] = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'roblox-name-check/1.0'}), timeout=15) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2:
                raise RobloxError('Roblox is limiting searches. Wait a minute and try again.' if e.code == 429
                                  else f'Roblox answered with error {e.code}.')
            time.sleep(2 * (attempt + 1))
        except (OSError, ValueError):
            raise RobloxError('Could not reach Roblox. Check your internet connection.')


def words(name):
    """The words people remember: no emoji, [UPDATE] tags, accents or punctuation."""
    bare = re.sub(r'\[[^\]]*\]|\([^)]*\)|\{[^}]*\}|【[^】]*】', ' ', name)
    for text in (bare, name):       # a name made only of a tag keeps the tag
        text = unicodedata.normalize('NFKD', text).casefold()
        text = ''.join(c for c in text if not unicodedata.combining(c))
        found = re.findall(r'\w+', re.sub(r"['’]", '', text))
        if found: return found
    return []


def stem(word):
    if len(word) > 4 and word.endswith('ies'): return word[:-3] + 'y'
    return word[:-1] if len(word) > 3 and word.endswith('s') and not word.endswith('ss') else word


def likeness(a, b):
    """0 to 1. 1 means a player would read them as the same name."""
    a, b = [stem(w) for w in words(a)], [stem(w) for w in words(b)]
    if not a or not b: return 0.0
    if ''.join(a) == ''.join(b): return 1.0
    letters = SequenceMatcher(None, ' '.join(a), ' '.join(b), False).ratio()
    ka, kb = set(a) - FILLER or set(a), set(b) - FILLER or set(b)
    close = lambda w, others: max(SequenceMatcher(None, w, o, False).ratio() for o in others)
    hit = lambda x, y: sum(s for w in x if (s := close(w, y)) >= .8) / len(x)
    shared = (hit(ka, kb) + hit(kb, ka)) / 2
    return min(.99, .5 * letters + .5 * shared)


def searches(name):
    """The name itself, and shorter forms that bring up copies Roblox ranks low."""
    w = words(name); key = [x for x in w if x not in FILLER]
    options = [name.strip(), ' '.join(w), ' '.join(key), ''.join(w) if 1 < len(w) <= 3 else '', ' '.join(key[-2:]) if len(key) > 2 else '']
    out = []
    for o in options:
        if o and o.casefold() not in (x.casefold() for x in out): out.append(o)
    return out


def search(query, pages=2):
    found, token, session = {}, '', str(uuid.uuid4())
    for _ in range(pages):
        q = {'searchQuery': query, 'sessionId': session, 'pageType': 'all'}
        if token: q['pageToken'] = token
        data = get(SEARCH + urllib.parse.urlencode(q))
        for group in data.get('searchResults') or []:
            if group.get('contentGroupType') != 'Game': continue
            for g in group.get('contents') or []:
                if g.get('universeId') and g.get('name'): found[g['universeId']] = g
        token = data.get('nextPageToken')
        if not token: break
    return found


def check(name, mine=None, limit=12):
    name = name.strip()
    if not words(name): raise ValueError('Type a name with letters or numbers in it.')
    if len(name) > 50: raise ValueError('Roblox game names can be 50 characters at most.')
    pool = {}
    for q in searches(name): pool.update(search(q))
    ranked = sorted(((likeness(name, g['name']), i, g) for i, g in pool.items() if str(i) != str(mine or '')),
                    key=lambda x: (-x[0], -(x[2].get('playerCount') or 0)))
    top = [x for x in ranked if x[0] >= .5][:limit]
    extra = {}
    if top:
        for d in get(GAMES + ','.join(str(i) for _, i, _ in top)).get('data') or []: extra[d['id']] = d
    games = []
    for score, i, g in top:
        d = extra.get(i, {})
        games.append({'name': g['name'], 'id': i, 'likeness': round(score, 2), 'playing': d.get('playing', g.get('playerCount') or 0),
                      'visits': d.get('visits'), 'by': (d.get('creator') or {}).get('name'), 'updated': (d.get('updated') or '')[:10],
                      'url': f"https://www.roblox.com/games/{g['rootPlaceId']}"})
    level, text = verdict(games)
    return {'name': name, 'level': level, 'verdict': text, 'games': games, 'looked_at': len(pool), 'search': SITE + urllib.parse.quote(name)}


def verdict(games):
    same = [g for g in games if g['likeness'] == 1]
    close = [g for g in games if .8 <= g['likeness'] < 1]
    if same:
        big = max(same, key=lambda g: g['visits'] or 0)
        visits = f"{big['visits'] or 0:,} visits."
        if len(same) == 1: return 'used', f'A game already uses this name. It has {visits}'
        return 'used', f'{len(same)} games already use this name. The biggest has {visits}'
    if close: return 'close', f"No exact match found, but {len(close)} {'name is' if len(close) == 1 else 'names are'} easy to mix up with yours."
    if games: return 'similar', 'No exact match found. A few names share some words with yours.'
    return 'clear', 'Nothing similar turned up in the games this check can see.'


PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Roblox Name Check</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{background:#000;color:#eee;font:16px/1.5 system-ui,sans-serif;max-width:900px;margin:48px auto;padding:0 20px}
h1{font-size:28px;margin:0}p{color:#aaa;margin:6px 0 20px}form{display:flex;gap:10px}input{flex:1;min-width:0}
input,button{background:#000;color:#eee;border:1px solid #444;padding:12px 14px;font:inherit}button{cursor:pointer}button:hover:enabled{border-color:#eee}button:disabled{color:#777}
:focus-visible{outline:2px solid #fff;outline-offset:2px}#verdict{font-size:20px;color:#eee;border-left:4px solid #555;padding-left:14px;margin:28px 0 16px}#verdict:empty{display:none}
.used{border-color:#ff5a4f!important}.close{border-color:#ffb74d!important}.similar{border-color:#fff176!important}.clear{border-color:#81c784!important}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}td,th{border:1px solid #333;padding:10px;text-align:left}th{color:#aaa;font-weight:500}td.n,th.n{text-align:right;white-space:nowrap}a{color:#eee}.go{display:inline-block;margin-top:14px;border:1px solid #444;padding:10px 14px;text-decoration:none}.go:hover{border-color:#eee}
</style><h1>Roblox Name Check</h1><p>See who already uses a game name before you publish.</p>
<form><input name="q" maxlength="50" required autofocus aria-label="Game name" placeholder="Your game name"><button>Check</button></form>
<p id="verdict" role="status"></p><div class="wrap" id="out"></div><p id="note"></p><script>
const f=document.forms[0],v=document.getElementById('verdict'),out=document.getElementById('out'),note=document.getElementById('note'),b=f.querySelector('button');
const cell=(r,t,c)=>{const d=r.insertCell();d.textContent=t;if(c)d.className=c;return d};
f.onsubmit=async e=>{e.preventDefault();b.disabled=true;v.className='';v.textContent='Searching Roblox...';out.replaceChildren();note.textContent='';
try{const r=await fetch('/check?q='+encodeURIComponent(f.q.value)),d=await r.json();if(!r.ok)throw Error(d.error);v.textContent=d.verdict;v.className=d.level;
if(d.games.length){const t=document.createElement('table'),h=t.insertRow();[['Game'],['By'],['Playing','n'],['Visits','n'],['Alike','n']].forEach(([x,c])=>{const th=document.createElement('th');th.textContent=x;if(c)th.className=c;h.append(th)});
for(const g of d.games){const r=t.insertRow(),a=document.createElement('a');a.href=g.url;a.target='_blank';a.rel='noreferrer';a.textContent=g.name;cell(r,'').append(a);cell(r,g.by||'');cell(r,g.playing.toLocaleString(),'n');cell(r,g.visits==null?'':g.visits.toLocaleString(),'n');cell(r,Math.round(g.likeness*100)+'%','n')}out.append(t)}
const l=document.createElement('a');l.href=d.search;l.target='_blank';l.rel='noreferrer';l.textContent='Search Roblox signed in';l.className='go';
note.replaceChildren(`Looked at ${d.looked_at} games. LIMITS. This does not check trademarks.`,document.createElement('br'),l)}
catch(x){v.textContent=x.message||'Something went wrong.'}b.disabled=false};
const q=new URLSearchParams(location.search).get('q');if(q){f.q.value=q;f.requestSubmit()}
</script></html>'''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def reply(self, code, body, kind):
        self.send_response(code)
        for k, v in (('Content-Type', kind + '; charset=utf-8'), ('Content-Length', str(len(body))), ('X-Content-Type-Options', 'nosniff'),
                     ('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'")):
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        port = self.server.server_address[1]
        if self.headers.get('Host') not in (f'127.0.0.1:{port}', f'localhost:{port}'):     # other sites must not use this
            return self.reply(403, b'{}', 'application/json')
        url = urllib.parse.urlparse(self.path)
        if url.path == '/': return self.reply(200, PAGE.replace('LIMITS', LIMITS).encode(), 'text/html')
        if url.path != '/check': return self.reply(404, b'{}', 'application/json')
        q = urllib.parse.parse_qs(url.query).get('q', [''])[0]
        try: code, data = 200, check(q)
        except ValueError as e: code, data = 400, {'error': str(e)}
        except RobloxError as e: code, data = 502, {'error': str(e)}
        self.reply(code, json.dumps(data).encode(), 'application/json')


def main(argv=None):
    p = argparse.ArgumentParser(prog='roblox-name-check', description=__doc__)
    p.add_argument('name', nargs='*', help='the name to check; leave it out to open the page')
    p.add_argument('--mine', metavar='UNIVERSE_ID', help='leave your own game out of the results')
    p.add_argument('--json', action='store_true', help='print the result as JSON')
    p.add_argument('--port', type=int, default=8437); p.add_argument('--no-browser', action='store_true')
    a = p.parse_args(argv)
    if not a.name:
        try: server = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
        except OSError: sys.exit(f'Port {a.port} is in use. It may already be running: http://127.0.0.1:{a.port}')
        url = f'http://127.0.0.1:{a.port}'; print(f'Open {url} (Ctrl+C stops it)', flush=True)
        if not a.no_browser: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: return 0
    try: r = check(' '.join(a.name), a.mine)
    except (ValueError, RobloxError) as e: sys.exit(str(e))
    if a.json: print(json.dumps(r, indent=2, ensure_ascii=False)); return 0
    print(f"\n{r['name']}: {r['verdict']}\n")
    for g in r['games']:
        visits = '' if g['visits'] is None else f"{g['visits']:,} visits"
        print(f"  {g['likeness']:4.0%}  {g['name']}\n        by {g['by'] or 'unknown'}, {g['playing']:,} playing, {visits}  {g['url']}")
    print(f"\nLooked at {r['looked_at']} games. {LIMITS}:\n{r['search']}\nThis does not check trademarks.")
    return 0


if __name__ == '__main__': sys.exit(main())
