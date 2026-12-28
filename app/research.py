"""Keyword discovery, Google Trends screening and site overlap. No AI."""
import ipaddress
import math
import re
import socket
import time
import xml.etree.ElementTree as ET
from collections import Counter
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from trendspyg import download_google_trends_comparison, download_google_trends_csv, download_google_trends_explore, download_google_trends_interest_over_time

from checks import BRANDS, on_site

TARGET = 1000
HEADERS = {"User-Agent": "RankDesk/1.0 (content planning)"}
CACHE = {"cache": "disk", "cache_ttl": 30 * 86400}
NEWS = {"market-analysis", "trade-news", "company-news", "market-insights"}
STOP = set("a an the of to in on for and or is are was be do does how what why when which who it its your you with vs from by at as can should "
           "explained guide complete best top need know".split())
FLUFF = set("unlock potential smarter discover powerful award winning welcome learn more click join today world leading choose ultimate experience".split())
COMMON = set("new year day time open close happy christmas world general today week live home free first".split())
FOREIGN = set("con de el la los para como que en di untuk cara apa und der die das les des pour".split())
SAME = {"robot": "bot", "ea": "bot", "fx": "forex", "stock": "share", "strategies": "strategy", "indices": "index", "currencies": "currency"}


# ---------- Sorting ----------
def classify(kw, brand="", host=""):
    k = f" {kw.lower()} "
    has = lambda pat: re.search(rf"\b({pat})\b", k)
    asks = has("what|how|why|when|who|is|are|can|does|meaning|definition|explained|vs|versus|strategy|strategies|pattern|patterns|hours|forecast|beginners")
    offer = has("accounts?|brokers?|platforms?|apps?|mt4|mt5|metatrader|webtrader|copy trading|vps|cfds?|spreads?|pamm")
    if (brand and has(re.escape(brand.lower()))) or (host and has(re.escape(host.split(".")[0]))) or has("login|log in|sign in|customer service|support number"):
        intent = "Navigational"
    elif not asks and has("open|download|sign up|register|buy|deposit|bonus|demo account|live account|get|install|free trial"):
        intent = "Transactional"
    elif has("reviews?|compare|comparison|alternatives?|cheapest|lowest") or (has("best|top|regulated|trusted") and (offer or has("robots?|bots?|software"))) or (has("vs|versus") and offer):
        intent = "Conversional"
    else:
        intent = "Informational"
    return ("Product page" if offer and not asks else "Article"), intent


def autocomplete(seed):
    r = requests.get("https://suggestqueries.google.com/complete/search", params={"client": "firefox", "hl": "en", "q": seed}, timeout=20)
    r.raise_for_status()
    return [seed.strip().lower()] + [p.strip().lower() for p in r.json()[1]]


# ---------- What to look for ----------
def phrases(text, drop=()):
    """Two and three word phrases, never across punctuation and never starting or ending with a filler word."""
    for part in re.split(r"[^\w\s'&+-]|\s[-–]\s", text.lower()):
        w = re.findall(r"[a-z0-9][a-z0-9'&+-]*", part)
        for n in (2, 3):
            for g in zip(*(w[i:] for i in range(n))):
                if not any(x in STOP or x in FLUFF or x in drop for x in g) and not g[0].isdigit():
                    yield " ".join(g)


def distinct(items, limit):
    """The first few, leaving out the same words in another order."""
    seen, out = set(), []
    for p in items:
        key = frozenset(tokens(p))
        if key and key not in seen:
            seen.add(key)
            out.append(p)
    return out[:limit]


def site_topics(titles, brand, limit=8):
    """The subjects a website writes about most, from its page titles."""
    drop = set(brand.lower().split())
    count = Counter(p for t in titles for p in {p for p in phrases(t, drop) if p.count(" ") == 1})
    return distinct([p for p, n in count.most_common() if n > 1], limit)


def product_seeds(facts, brand, limit=7):
    """What a product page is about: its address, title and main heading first, then words it repeats."""
    drop = set(brand.lower().split())
    main = Counter(p for t in (facts["slug"], facts["h1"], facts["title"]) for p in phrases(t, drop))
    count = Counter({p: 5 * n for p, n in main.items()})
    for h in facts["headings"]:
        count.update(2 * list(phrases(h, drop)))
    count.update(phrases(facts["text"], drop))
    slug = " ".join(w for w in facts["slug"].lower().split() if w not in drop)
    # A piece of the address, such as "size calculator" from "position size calculator", would bring unrelated searches
    return distinct([slug] + [p for p, n in count.most_common() if n >= 4 and p not in slug], limit)


def fits_page(kw, facts):
    """How well a suggestion suits the product, from 0 (it only shares a word) to 1 (the page covers all of it)."""
    main = tokens(" ".join((facts["slug"], facts["h1"], facts["title"])))
    page = main | tokens(" ".join([*facts["headings"], facts["description"], facts["text"]]))
    want = tokens(kw)
    share = len(want & page) / len(want)
    return share if want & main and share >= (0.6 if facts["text"] else 0.5) else 0


def names_brand(kw, allowed=(), page=""):
    """True when a search names another company, which the writing rules do not allow."""
    has = lambda b, text: re.search(rf"(?<!\w){re.escape(b.lower())}(?!\w)", text.lower())
    ok = {a.lower() for a in allowed}
    return any(b.lower() not in ok and has(b, kw) and not has(b, page) for b in BRANDS)


def usable(kw):
    return bool(re.fullmatch(r"[\x20-\x7e]{3,100}", kw)) and bool(tokens(kw)) and not FOREIGN & set(kw.lower().split())


# ---------- Google Trends ----------
def related(topic):
    """Searches around a topic in the last 3 months: the fastest growing with their growth, then the most common."""
    time.sleep(3)
    q = download_google_trends_explore(topic, geo="", timeframe="today 3-m", include_geo=False, cache="disk", cache_ttl=86400)["related_queries"]
    return [(r["query"], str(r["formatted_value"])) for r in q["rising"]], [r["query"] for r in q["top"]]


def trending_now(titles):
    """This week's trending searches that are about what the website covers."""
    count = Counter(w for t in titles for w in tokens(t))
    known = {w for w, n in count.items() if n > 1 and not w.isdigit()} - COMMON
    rows = [r for geo in ("US", "GB") for r in download_google_trends_csv(geo=geo, hours=168, category="business", output_format="dict")]
    out = []
    for r in rows:
        want = {w for w in tokens(r["Trends"]) if not w.isdigit()}
        if len(want & known) >= 2 and len(want & known) >= 0.6 * len(want):
            out.append(r["Trends"].lower())
    return distinct(out, 15)


def averages(keywords):
    """12-month worldwide average interest per keyword, all on one scale."""
    time.sleep(3)
    data = download_google_trends_comparison(keywords, geo="", include_geo=False, **CACHE)
    weeks = [p["values"] for p in data["interest_over_time"] if not p["is_partial"]]
    return {k: sum(w[k] for w in weeks) / len(weeks) for k in keywords}


def weeks_with_data(keyword):
    time.sleep(3)
    weeks = [p["value"] for p in download_google_trends_interest_over_time(keyword, geo="", **CACHE) if not p["is_partial"]]
    return sum(v > 0 for v in weeks) / len(weeks)


def pick_anchor(benchmarks):
    """The known keyword nearest the target that Trends has steady data for."""
    for k in sorted(benchmarks, key=lambda k: abs(benchmarks[k] - TARGET)):
        if weeks_with_data(k) >= 0.5:
            return k


def screen(candidates, anchor, volume, save, stopped=lambda: False, averages=averages):
    """Estimate monthly volume by scaling each candidate against the anchor's known volume."""
    queue = list(candidates)
    while queue and not stopped():
        batch, queue = queue[:4], queue[4:]
        avg = averages([anchor] + batch)
        base = avg[anchor]
        top = max(batch, key=avg.get)
        # A huge keyword squashes the rest towards 0, so set it aside and compare the others again.
        if base < 10 and avg[top] > 2 * base:
            save(top, avg[top] / max(base, 0.5) * volume)
            batch.remove(top)
            queue = batch + queue
            continue
        for k in batch:
            save(k, avg[k] / max(base, 0.5) * volume)


def label(estimate):
    if estimate is None:
        return ""
    return "Likely" if estimate >= 2 * TARGET else "Borderline" if estimate >= TARGET else "Unlikely"


# ---------- Existing content ----------
class Site:
    """Reads one public website politely: its own domain only, robots.txt respected, one request at a time."""

    def __init__(self, home):
        self.home, self.host = home, host_of(home)
        self.robots = RobotFileParser()
        try:
            text = self.get(f"{home}/robots.txt").text
        except requests.HTTPError:
            text = ""
        self.robots.parse(text.splitlines())

    def get(self, url):
        for _ in range(5):
            if not on_site(url, self.host):
                raise requests.RequestException("The page is on another website.")
            check_public(url)
            r = requests.get(url, headers=HEADERS, timeout=40, allow_redirects=False)
            if not r.is_redirect:
                r.raise_for_status()
                return r
            url = urljoin(url, r.headers["Location"])
        raise requests.RequestException("Too many redirects.")

    def allowed(self, url):
        return self.robots.can_fetch(HEADERS["User-Agent"], url)

    def urls(self, progress, stopped):
        """All pages from the sitemaps, or from following links when there is no sitemap."""
        queue = list(self.robots.site_maps() or []) + [f"{self.home}/sitemap_index.xml", f"{self.home}/sitemap.xml"]
        found, seen = {}, set()
        while queue and not stopped():
            sm = queue.pop(0)
            if sm in seen or len(seen) > 200:
                continue
            seen.add(sm)
            try:
                root = ET.fromstring(self.get(sm).content)
            except (requests.RequestException, ET.ParseError):
                continue
            locs = [e.text.strip() for e in root.iter() if e.tag.endswith("}loc") and "image" not in e.tag and e.text]
            if root.tag.endswith("sitemapindex"):
                queue = locs + queue
            else:
                found.update(dict.fromkeys(locs))
            progress(len(found))
            time.sleep(0.5)
        return self.tidy(found) or self.tidy(self.follow_links(progress, stopped))

    def follow_links(self, progress, stopped, limit=300):
        # shortcut: 300 pages for sites without a sitemap, raise it if a real site needs more
        queue, seen = [self.home + "/"], {self.home + "/"}
        done = {}
        while queue and len(done) < limit and not stopped():
            url = queue.pop(0)
            if not self.allowed(url):
                continue
            try:
                r = self.get(url)
            except requests.RequestException:
                if not done:
                    raise
                continue
            if "html" not in r.headers.get("Content-Type", ""):
                continue
            done[url] = None
            progress(len(done))
            for a in BeautifulSoup(r.content, "html.parser").find_all("a", href=True):
                u = urljoin(url, a["href"]).split("#")[0].split("?")[0]
                if u not in seen and on_site(u, self.host):
                    seen.add(u)
                    queue.append(u)
            time.sleep(0.5)
        return done

    def tidy(self, urls):
        """Same site, English pages, no files."""
        skip = re.compile(r"^/(?!en/)[a-z]{2}(-[a-z]{2})?/|\.(jpe?g|png|gif|webp|svg|pdf|zip|xml|mp4)$", re.I)
        return [u for u in urls if on_site(u, self.host) and not skip.search(urlsplit(u).path)]

    def about(self, urls):
        """What the company says about itself: its home page and the names of its main pages."""
        soup = BeautifulSoup(self.get(self.home + "/").content, "html.parser")
        meta = soup.find("meta", attrs={"name": "description"}) or {}
        lines = [soup.title.get_text(" ", strip=True) if soup.title else "", meta.get("content", "").strip()]
        heads = list(dict.fromkeys(h.get_text(" ", strip=True)[:90] for h in soup.find_all(["h1", "h2"])))
        main = [title_from(u) for u in urls if urlsplit(u).path.strip("/").count("/") == 0 and urlsplit(u).path.strip("/")]
        if heads:
            lines.append("Home page headings: " + "; ".join(h for h in heads[:10] if h))
        if main:
            lines.append("Main pages: " + "; ".join(dict.fromkeys(main[:30])))
        return "\n".join(line for line in lines if line)

    def facts(self, url):
        """What a product page says, without its menus."""
        soup = BeautifulSoup(self.get(url).content, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        meta = soup.find("meta", attrs={"name": "description"}) or {}
        for t in soup(["script", "style", "noscript", "svg", "nav", "header", "footer", "form"]):
            if not (t.name == "header" and t.find("h1")):
                t.decompose()
        root = soup.find("main") or soup.find("article") or soup.body or soup
        h1 = root.find("h1") or soup.find("h1")
        return link_facts(url) | {"title": title[:200], "h1": h1.get_text(" ", strip=True)[:200] if h1 else "",
                "description": meta.get("content", "").strip()[:400], "headings": [h.get_text(" ", strip=True)[:120] for h in root.find_all(["h2", "h3"])][:25],
                "text": re.sub(r"\s+", " ", root.get_text(" ", strip=True))[:6000]}

    def page(self, url):
        """Real title and main headings."""
        soup = BeautifulSoup(self.get(url).content, "html.parser")
        root = soup.find("article") or soup.find("main") or soup
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else ""
        return title[:200] or title_from(url), [h.get_text(" ", strip=True)[:90] for h in root.find_all("h2")][:12]


def link_facts(url, text=""):
    """What the link alone says, for websites that do not let apps read them. The person can paste the page's text."""
    return {"slug": title_from(url) if urlsplit(url).path.strip("/") else "", "title": "", "h1": "", "description": "", "headings": [], "text": re.sub(r"\s+", " ", text).strip()[:6000]}


def host_of(url):
    return urlsplit(url).netloc.lower().split(":")[0].removeprefix("www.")


def clean_home(text):
    text = text.strip()
    p = urlsplit(text if "://" in text else "https://" + text)
    if p.scheme not in ("http", "https") or "." not in p.netloc or "@" in p.netloc:
        raise ValueError("Enter a website address such as www.example.com.")
    return f"{p.scheme}://{p.netloc.lower()}"


def check_public(url):
    """Only public websites, never devices on the local network."""
    p = urlsplit(url)
    try:
        found = socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise requests.ConnectionError("That website could not be found.")
    if not all(ipaddress.ip_address(f[4][0]).is_global for f in found):
        raise requests.RequestException("Only public websites can be read.")


def is_news(url):
    return bool(NEWS & set(urlsplit(url).path.split("/")))


def title_from(url):
    return urlsplit(url).path.rstrip("/").split("/")[-1].replace("-", " ").strip().capitalize() or "Home"


def tokens(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        w = SAME.get(w, w)
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(SAME.get(w, w))
    return out


def prepared(pages):
    """The work shared by every comparison, so many keywords can be checked quickly."""
    pages = [(u, t, tokens(t)) for u, t in pages if not is_news(u)]
    return pages, Counter(w for _, _, tk in pages for w in tk)


def overlaps(keyword, pages, limit=8, ready=None):
    """Closest existing pages. Rare shared words count more than common ones such as 'trading'."""
    pages, freq = ready or prepared(pages)
    weight = lambda w: math.log((len(pages) + 1) / (freq.get(w, 0) + 1)) + 0.3
    want = tokens(keyword)
    total = sum(map(weight, want)) or 1
    out = []
    for u, t, tk in pages:
        score = sum(map(weight, want & tk)) / total
        if score >= 0.5:
            # Few extra words means the page is about the same thing
            focus = sum(map(weight, want & tk)) / (sum(map(weight, tk)) or 1)
            out.append({"url": u, "title": t, "score": round(score, 2), "level": "Same topic" if score >= 0.7 and focus >= 0.5 else "Related", "_s": score + focus})
    out.sort(key=lambda o: -o.pop("_s"))
    return out[:limit]
