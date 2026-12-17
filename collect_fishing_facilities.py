"""Import explicitly identified ODbL fishing facilities; never infer fishing from a beach or cape."""
import re, time, urllib.request, urllib.parse, urllib.robotparser, urllib.error, unicodedata, math
from html.parser import HTMLParser
BASE="https://choka-archive.com"
UA="JapanFishingMap/1.2 (ODbL attribution; personal fishing map)"
class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.heading=None; self.section=""; self.title=""; self.links=[]; self.text=[]; self.anchor=None; self.anchor_text=[]
        self.feed(raw)
    def handle_starttag(self, tag, attrs):
        if tag in ("h1","h2"): self.heading=tag; self.htext=[]
        if tag=="a": self.anchor=dict(attrs).get("href");self.anchor_text=[]
    def handle_data(self, data):
        self.text.append(data)
        if self.heading:self.htext.append(data)
        if self.anchor:self.anchor_text.append(data)
    def handle_endtag(self,tag):
        if tag==self.heading:
            val="".join(self.htext).strip()
            if tag=="h1": self.title=val
            else:self.section=val
            self.heading=None
        if tag=="a" and self.anchor:
            self.links.append((self.section,urllib.parse.urljoin(BASE,self.anchor),"".join(self.anchor_text).strip()))
            self.anchor=None
def norm(s):
    return re.sub(r"[\s・･()（）]","",unicodedata.normalize("NFKC",s)).replace("海づり","海釣り").replace("つり","釣り")
def metres(a,b):
    return math.hypot((a["lat"]-b["lat"])*111195,(a["lon"]-b["lon"])*111195*math.cos(math.radians((a["lat"]+b["lat"])/2)))
def collect(existing):
    robot=urllib.robotparser.RobotFileParser()
    try:
        req=urllib.request.Request(BASE+"/robots.txt",headers={"User-Agent":UA})
        with urllib.request.urlopen(req,timeout=12) as r: robot.parse(r.read(200000).decode("utf-8").splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404,410): raise
        robot.parse([])
    last=0
    def fetch(url):
        nonlocal last
        if not robot.can_fetch(UA,url): raise RuntimeError("robots.txt does not permit "+url)
        time.sleep(max(0,1-(time.monotonic()-last)))
        req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html"})
        last=time.monotonic()
        with urllib.request.urlopen(req,timeout=12) as r:
            raw=r.read(2000001)
            if len(raw)>2000000:raise ValueError("oversize page")
        return Page(raw.decode("utf-8"))
    index=fetch(BASE+"/spots/")
    prefs=sorted(set(u for _,u,_ in index.links if re.fullmatch(BASE+r"/pref/\d+/",u)))
    if len(prefs)<40:raise ValueError("incomplete prefecture index: "+str(len(prefs)))
    print("ARCHIVE_PREFS",len(prefs),flush=True)
    candidates={}; errors=[]
    for url in prefs:
        try:
            page=fetch(url)
            for section,u,name in page.links:
                if not section.startswith("釣り施設") or not re.fullmatch(BASE+r"/spot/[0-9a-f]+/",u):continue
                if not name or re.search(r"名称不明|釣船|釣り船|遊漁船|川魚料理",name):continue
                candidates[u]=name
        except Exception as e:errors.append(url);print("ARCHIVE_PREF_ERROR",url,str(e),flush=True)
    print("ARCHIVE_CANDIDATES",len(candidates),flush=True)
    result=[]; duplicate=0; held=0
    for i,(url,name) in enumerate(candidates.items()):
        try:
            page=fetch(url)
            if norm(page.title)!=norm(name):raise ValueError("name mismatch")
            match=re.search(r"座標\s*(\d{2}\.\d+)\s*[,，]\s*(\d{3}\.\d+)"," ".join(page.text))
            if not match:raise ValueError("no published coordinates")
            lat,lon=map(float,match.groups())
            if not (24<=lat<=46 and 122<=lon<=146):raise ValueError("outside Japan bounding box")
            p={"name":name,"lat":lat,"lon":lon,"kind":"facility","status":"unknown","url":url,"note":"OSM由来の釣り施設掲載座標（またいこう・ODbL）。施設代表点であり、釣り座・営業状況・立入規制は未確認。"}
            if any((norm(p["name"])==norm(q["name"]) and metres(p,q)<1000) or metres(p,q)<30 or (metres(p,q)<150 and (norm(p["name"]) in norm(q["name"]) or norm(q["name"]) in norm(p["name"]))) for q in existing+result if q.get("kind")!="portcandidate"):
                duplicate+=1;continue
            result.append(p)
        except Exception as e:held+=1;print("ARCHIVE_SPOT_HOLD",url,str(e),flush=True)
        if i%20==19:print("ARCHIVE_PROGRESS",i+1,len(result),duplicate,held,flush=True)
    print("ARCHIVE_SUMMARY",len(result),duplicate,held,len(errors),flush=True)
    return result,{"collected":len(result),"duplicates":duplicate,"held":held,"prefecture_errors":len(errors)}
