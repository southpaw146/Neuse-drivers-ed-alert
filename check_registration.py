#!/usr/bin/env python3
import json, os, re, sys, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from pathlib import Path

PAGE = "https://www.wake.jordandrivered.com/services.phtml/raleigh_christian_academy"
TOPIC = os.environ.get("NTFY_TOPIC", "neuse-drivers-ed-jimmik")
STATE = Path("registration_state.json")

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.href=None; self.label=[]
    def handle_starttag(self, tag, attrs):
        if tag == "a": self.href=dict(attrs).get("href", ""); self.label=[]
    def handle_data(self, text):
        if self.href is not None: self.label.append(text)
    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            self.links.append((self.href, " ".join(self.label).strip())); self.href=None

def find_link(html):
    parser=Parser(); parser.feed(html)
    # Fail closed while the site explicitly says registration is TBA.
    text=re.sub(r"<[^>]+>", " ", html)
    if re.search(r"Registration\s*:\s*(?:\*|\s)*TBA\b", text, re.I): return None
    for href,label in parser.links:
        url=urljoin(PAGE, href)
        parsed=urlparse(url)
        if parsed.scheme not in ("http","https") or not parsed.netloc: continue
        if not re.search(r"\b(register|registration|enroll|sign\s*up)\b", label, re.I): continue
        if re.search(r"\b(login|contact|policy|information)\b",label,re.I): continue
        if url.split('#')[0].rstrip('/') == PAGE.rstrip('/'): continue
        return url
    return None

def main():
    req=urllib.request.Request(PAGE,headers={"User-Agent":"Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req,timeout=30) as response:
            html=response.read().decode("utf-8","replace")
    except Exception as exc:
        print("Page fetch failed, no notification:",exc,file=sys.stderr); sys.exit(1)
    link=find_link(html)
    previous=json.loads(STATE.read_text()).get("last_link","") if STATE.exists() else ""
    current=link or ""
    print("Registration link:", current or "not detected")
    if current != previous:
        STATE.write_text(json.dumps({"last_link":current},indent=2)+"\n")
    # Notification is sent only after the workflow commits the new state.
    if current and current != previous:
        Path("registration_alert.txt").write_text(current)

if __name__ == "__main__": main()
