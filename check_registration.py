#!/usr/bin/env python3
"""Check the school-specific Jordan Driving School page; fail closed on ambiguity."""
import os, re, sys, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

PAGE = 'https://www.wake.jordandrivered.com/services.phtml/raleigh_christian_academy'
TOPIC = os.environ.get('NTFY_TOPIC', 'neuse-drivers-ed-jimmik')

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.href=None; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.href=dict(attrs).get('href',''); self.parts=[]
    def handle_data(self, data):
        if self.href is not None: self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.href is not None:
            self.links.append((self.href,' '.join(self.parts).strip())); self.href=None; self.parts=[]

def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (registration availability monitor)'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode('utf-8','replace')

def find_registration(html):
    # Require explicit enrollment language; ordinary links and the $65 package are not evidence.
    parser=Links(); parser.feed(html)
    for href, text in parser.links:
        target=urljoin(PAGE,href)
        parsed=urlparse(target)
        if parsed.scheme not in ('http','https') or not parsed.netloc: continue
        if not re.search(r'\b(register|registration|enroll|sign\s*up|book\s*now)\b', text, re.I): continue
        if re.search(r'(contact|login|account|policy|home|newsletter)',text,re.I): continue
        # Require a concrete class-registration destination, not this same info page.
        if target.rstrip('/') == PAGE.rstrip('/') or target.endswith('#'): continue
        if parsed.netloc.endswith('jordandrivered.com') or parsed.netloc.endswith('wake.jordandrivered.com') or parsed.netloc:
            return target
    return None

def notify(link):
    payload=('Neuse Christian Academy driver ed registration may be OPEN. Verify and register: '+link).encode()
    req=urllib.request.Request('https://ntfy.sh/'+TOPIC,data=payload,method='POST',headers={
        'Title':'Driver Ed registration link found','Priority':'urgent','Click':link,'Tags':'rotating_light'})
    with urllib.request.urlopen(req,timeout=25) as r: r.read()

def main():
    try: link=find_registration(get(PAGE))
    except Exception as exc:
        print('Page check failed; no alert sent:',exc,file=sys.stderr); sys.exit(1)
    # GitHub repository variable is used as durable state through the Actions API.
    # If it cannot be read, do not send an alert, to avoid repeated false notifications.
    token=os.environ.get('GH_TOKEN',''); repo=os.environ.get('GITHUB_REPOSITORY','')
    if not token or not repo:
        print('Missing GitHub Actions environment'); sys.exit(1)
    base='https://api.github.com/repos/'+repo+'/actions/variables/NEUSE_LAST_LINK'
    headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
    try:
        req=urllib.request.Request(base,headers=headers)
        with urllib.request.urlopen(req,timeout=25) as r:
            import json
            old=json.load(r).get('value','')
    except urllib.error.HTTPError as exc:
        if exc.code != 404: raise
        old=None
    if old is None:
        # Initialize state before sending. First run alerts if registration is already open.
        data=__import__('json').dumps({'name':'NEUSE_LAST_LINK','value':link or ''}).encode()
        req=urllib.request.Request('https://api.github.com/repos/'+repo+'/actions/variables',data=data,method='POST',headers={**headers,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=25) as r: r.read()
    elif old != (link or ''):
        data=__import__('json').dumps({'name':'NEUSE_LAST_LINK','value':link or ''}).encode()
        req=urllib.request.Request(base,data=data,method='PATCH',headers={**headers,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=25) as r: r.read()
    if link and link != old:
        notify(link); print('Alert sent:',link)
    else: print('No new active registration link detected.')

if __name__=='__main__': main()
