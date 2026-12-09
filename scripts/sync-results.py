"""Conservative sync of existing fixtures against the official SIL results page."""
import re, sys, urllib.request, html
from html.parser import HTMLParser
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

URL = "https://www.sil.no/kamper/resultater/"
FILE = Path("src/data/games.ts")
MONTHS = dict(zip("jan feb mars apr mai juni juli aug sep okt nov des".split(), range(1,13)))
ALIASES = {"stavanger":"stavanger oilers","davos":"hc davos","sparta sarp":"sparta sarpsborg"}
def norm(s):
    s = " ".join(s.lower().strip().rstrip(".").split())
    return ALIASES.get(s,s)
class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
    def handle_data(self,data):
        self.parts.append(data.strip())
def parse_page(raw):
    p=Page(); p.feed(raw)
    t=" ".join(" ".join(p.parts).split())
    pattern=r"(EHL|CHL|Treningskamp)\s*\|\s*[^0-9]{1,12}(\d{1,2})\.\s*(jan|feb|mars|apr|mai|juni|juli|aug|sep|okt|nov|des)\.?\s+([^|<>]{1,80}?)\s+[-–]\s+([^|<>]{1,80}?)\s+(\d{1,2})\s*[-–]\s*(\d{1,2})(?:\s+(OT|SO|SD))?\b"
    out=[]
    for m in re.finditer(pattern,t,re.I):
        comp,day,month,home,away,h,a,kind=m.groups()
        comp="Trening" if comp.lower()=="treningskamp" else comp.upper()
        month=MONTHS[month.lower()]
        d=date(2026 if month>=8 else 2027,month,int(day))
        if not date(2026,8,1)<=d<=datetime.now(ZoneInfo("Europe/Oslo")).date(): continue
        h,a=int(h),int(a)
        kind=(kind or "REG").upper()
        if kind=="SD": kind="OT"
        if h==a or (kind!="REG" and abs(h-a)!=1): continue
        out.append((d.isoformat(),comp,norm(home),norm(away),h,a,kind))
    return out
ROW=re.compile(r"^(\s*\['(\d{4}-\d{2}-\d{2})T[^']+', '(EHL|CHL|Trening)', '([^']+)', '([^']+)', '[^']+', '[^']+')(.*)\],\s*$")
def sync(text, records):
    by_key={}
    for d,c,h,a,hs,as_,kind in records:
        by_key.setdefault((d,c,h,a),set()).add((hs,as_,kind))
    output=[]; matched=set(); changed=[]
    for line in text.splitlines(keepends=True):
        m=ROW.match(line.rstrip("\n"))
        if not m: output.append(line); continue
        prefix,d,c,h,a,tail=m.groups(); key=(d,c,norm(h),norm(a))
        values=by_key.get(key,set())
        if len(values)!=1:
            output.append(line); continue
        matched.add(key)
        hs,as_,kind=next(iter(values))
        # Preserve special tags and avoid overwriting already recorded scores.
        fields=re.fullmatch(r"(?:, (\d+|undefined), (\d+|undefined)(?:, ('(?:REG|OT|SO)'|undefined))?)?(, '[^']*')?",tail)
        if not fields: raise ValueError("Unrecognized row: "+line)
        oldh,olda,oldkind,special=fields.groups()
        if oldh not in (None,"undefined") and (int(oldh),int(olda))!=(hs,as_):
            print("::warning::Result conflict "+str(key)); output.append(line); continue
        if oldkind not in (None,"undefined",repr(kind)):
            print("::warning::Decision conflict "+str(key)); output.append(line); continue
        replacement=f"{prefix}, {hs}, {as_}, '{kind}'{special or ''}],\n"
        output.append(replacement)
        if replacement!=line: changed.append(key)
    for key in by_key.keys()-matched: print("::warning::Unmatched or conflicting source fixture "+str(key))
    if not matched: raise ValueError("No exact matches; refusing to modify register")
    print(f"Matched {len(matched)} fixtures; updated {len(changed)}.")
    return "".join(output)
def main():
    req=urllib.request.Request(URL,headers={"User-Agent":"Mitt-Storhamar result sync (daily)"})
    with urllib.request.urlopen(req,timeout=30) as response:
        raw=response.read(4_000_000).decode("utf-8")
    records=parse_page(raw)
    if not records: raise ValueError("No results parsed from official source")
    old=FILE.read_text(encoding="utf-8")
    new=sync(old,records)
    if new!=old: FILE.write_text(new,encoding="utf-8")
if __name__=="__main__": main()
