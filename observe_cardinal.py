#!/usr/bin/env python3
"""Temporary reference-school observation. Does not alter the Neuse checker."""
import hashlib, json, os, re, sys, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from html.parser import HTMLParser

URL = 'https://www.wake.jordandrivered.com/services.phtml/cardinal_gibbons_high_school'
TOPIC = 'neuse-drivers-ed-jimmik'
DIR = Path('cardinal_observations')
NOW = datetime.now(ZoneInfo('America/New_York'))

class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.text=[]; self.links=[]; self.current=None; self.label=[]; self.controls=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag == 'a': self.current=a.get('href',''); self.label=[]
        if tag in ('form','button','input','select'):
            self.controls.append({'tag':tag,'attrs':{k:v for k,v in attrs if k in ('action','type','value','name','id','class','onclick')}})
    def handle_data(self, text):
        if text.strip(): self.text.append(text.strip())
        if self.current is not None: self.label.append(text)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.links.append({'href':self.current,'label':' '.join(self.label).strip()}); self.current=None

def send_notice(summary):
    msg=('Cardinal Gibbons reference page changed after the scheduled opening. '
         'This is NOT a Neuse registration alert. Review the saved GitHub observations. '+URL)
    req=urllib.request.Request('https://ntfy.sh/'+TOPIC,data=msg.encode(),method='POST',headers={
        'Title':'Reference-school page changed','Priority':'default','Click':URL})
    with urllib.request.urlopen(req,timeout=20) as r: r.read()

def main():
    # Observe on Dec 20 for a baseline, and Dec 21 around the 2 PM opening.
    if not (NOW.year == 2026 and ((NOW.month,NOW.day)==(12,20) and NOW.hour>=12 or
       (NOW.month,NOW.day)==(12,21) and 9<=NOW.hour<=18)):
        print('Outside observation window:',NOW.isoformat()); return
    req=urllib.request.Request(URL,headers={'User-Agent':'Mozilla/5.0 (compatible; class availability observer)'})
    with urllib.request.urlopen(req,timeout=30) as r:
        html=r.read().decode('utf-8','replace')
    page=Page(); page.feed(html)
    snapshot={'observed_at_eastern':NOW.isoformat(),'url':URL,
              'text':re.sub(r'\s+',' ',' '.join(page.text)),
              'links':page.links,'controls':page.controls}
    DIR.mkdir(exist_ok=True)
    last_file=DIR/'latest.json'
    old=json.loads(last_file.read_text()) if last_file.exists() else None
    def comparable(obj): return {'text':obj['text'],'links':obj['links'],'controls':obj['controls']}
    changed=old is None or comparable(old)!=comparable(snapshot)
    if changed:
        stamp=NOW.strftime('%Y%m%d-%H%M%S')
        (DIR/f'{stamp}.json').write_text(json.dumps(snapshot,indent=2,ensure_ascii=False)+'\n')
        last_file.write_text(json.dumps(snapshot,indent=2,ensure_ascii=False)+'\n')
        print('New snapshot:',stamp,'previous baseline:',old is not None)
        # Only notify when a changed page is seen on Dec 21 at/after 2 PM ET.
        # This is a change alert, NOT a claim that registration is open.
        if old is not None and NOW.month==12 and NOW.day==21 and NOW.hour>=14:
            Path('cardinal_alert_pending.txt').write_text('changed')
    else: print('No material text/link/control change')

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('Observation failed:',repr(e),file=sys.stderr); raise
