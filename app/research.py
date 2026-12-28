"""Keyword discovery, Google Trends screening and site overlap. No AI."""
import ipaddress
import math
import re
import socket
import time
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from trendspyg import download_google_trends_comparison, download_google_trends_interest_over_time

from checks import on_site

TARGET = 1000
HEADERS = {"User-Agent": "RankDesk/1.0 (content planning)"}
CACHE = {"cache": "disk", "cache_ttl": 30 * 86400}
NEWS = {"market-analysis", "trade-news", "company-news", "market-insights"}
STOP = set("a an the of to in on for and or is are was be do does how what why when which who it its your you with vs from by at as can should "
           "explained guide complete best top need know".split())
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


# ---------- Google Trends ----------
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

    def page(self, url):
        """Real title and main headings."""
        soup = BeautifulSoup(self.get(url).content, "html.parser")
        root = soup.find("article") or soup.find("main") or soup
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else ""
        return title[:200] or title_from(url), [h.get_text(" ", strip=True)[:90] for h in root.find_all("h2")][:12]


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


def overlaps(keyword, pages, limit=8):
    """Closest existing pages. Rare shared words count more than common ones such as 'trading'."""
    pages = [(u, t, tokens(t)) for u, t in pages if not is_news(u)]
    freq = {}
    for _, _, tk in pages:
        for w in tk:
            freq[w] = freq.get(w, 0) + 1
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
