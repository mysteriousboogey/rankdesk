"""Checks the full path without the internet: uv run --with-requirements is not needed, just run with the app's packages."""
import io, json, os, sys, tempfile, time
os.environ["RANKDESK_DATA"] = tempfile.mkdtemp()
import app, checks, research
from PIL import Image

VOL = {"what is forex": 90000, "copy trading": 12000, "leverage trading": 700}
def fake_avg(ks):
    v = {k: next((r["sv"] for r in app.query("SELECT sv FROM keywords WHERE keyword=?", k) if r["sv"]), VOL.get(k, 200)) for k in ks}
    top = max(v.values())
    return {k: round(100 * x / top) for k, x in v.items()}
SITE = [f"https://www.brand.example/academy/{s}/" for s in ["what-is-a-forex-robot-is-it-accurate", "what-is-margin-trading", "short-selling", "how-to-start-trading-stocks-as-a-beginner", "whats-the-best-indicators-for-gold-trading"]] + ["https://www.brand.example/mt5/"]
research.averages, research.weeks_with_data = fake_avg, lambda k: 1
research.autocomplete = lambda s: [s, s + " meaning", s + " etoro", "unrelated thing"]
RISING = [("what is a forex robot", "+300%"), ("gold price forecast", "Breakout"), ("etoro fees", "+90%"), ("consejos de trading", "+80%")]
research.related = lambda t: (RISING, ["what is forex", "leverage trading"]) if t != "down" else (_ for _ in ()).throw(app.TrendspygException("x"))
research.download_google_trends_csv = lambda **kw: [{"Trends": "Stocks trading hours"}, {"Trends": "Gold trading today"}, {"Trends": "happy new year"}]

class Reply:
    """A small pretend website, so the real crawler code runs."""
    def __init__(self, body, status=200, location=None):
        self.content, self.text, self.status_code, self.is_redirect = body.encode(), body, status, bool(location)
        self.headers = {"Content-Type": "text/html", "Location": location}
    def raise_for_status(self):
        if self.status_code >= 400:
            raise research.requests.HTTPError(str(self.status_code))
def fake_get(url, **kw):
    path = url.replace("https://www.brand.example", "")
    loc = lambda us: "".join(f"<url><loc>{u}</loc></url>" for u in us)
    ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    if path == "/product/gold-cfd/":
        return Reply('<title>Gold CFD Trading | Example Brand</title><meta name="description" content="Trade gold."><nav>Careers Careers</nav><main><h1>Gold CFD</h1><h2>Gold CFD spreads</h2><p>Gold CFD trading lets you speculate on gold.</p></main><footer>Cookie notice</footer>')
    pages = {"/robots.txt": "User-agent: *\nDisallow: /private/\n", "/sitemap_index.xml": f"<sitemapindex {ns}><sitemap><loc>https://www.brand.example/a.xml</loc></sitemap><sitemap><loc>https://evil.example/b.xml</loc></sitemap></sitemapindex>",
             "/a.xml": f"<urlset {ns}>{loc(SITE + ['https://www.brand.example/pl/mt5/', 'https://evil.example/x/', 'https://www.brand.example/market-analysis/gold-up/', 'https://www.brand.example/private/x/'])}</urlset>",
             "/": '<title>Example Brand | Trade CFDs</title><meta name="description" content="A CFD broker."><h1>Trade with us</h1><a href="/mt5/">m</a><a href="https://evil.example/">e</a>', "/moved/": None}
    assert "evil.example" not in url and "/private/" not in url, url
    if path == "/moved/":
        return Reply("", 302, "http://127.0.0.1/secret")
    if path in pages:
        return Reply(pages[path])
    if url in SITE:
        return Reply(f"<h1>{research.title_from(url)}?</h1><article><h2>What it is</h2><h2>Are robots accurate</h2></article>")
    return Reply("", 404)
research.requests.get = fake_get
real_check = research.check_public
research.check_public = lambda u: None
REAL_SLEEP = time.sleep
app.time.sleep = lambda s: None

KW = "forex trading bot"
body = "<p>A forex trading bot follows set rules and places trades for you. However, it can still lose money. This guide explains how it works, and it shows what to check first.</p>"
for i, h in enumerate(["What Is a Forex Trading Bot?", "How a Trading Bot Works", "Setting Up a Trading Bot", "Common Strategies", "Main Risks", "Testing Before You Start"]):
    body += f"<h2>{h}</h2>" + "<p>First, choose clear rules for each trade. Then test the forex trading bot on a demo account. For example, you can review the largest loss. Because markets change, results may differ. Check the settings every week.</p><p>Traders often analyze past results. However, past results do not promise future returns. Next, set a firm limit on each position. If the trading bot reaches that limit, stop and review it.</p>" * 2
body += '<h2>Frequently Asked Questions</h2>' + "".join(f"<h3>{q}</h3><p>Yes, it can. However, results vary.</p>" for q in ["Can a trading bot lose money?", "Do beginners need coding skills?", "Is testing useful?"])
body += '<h2>Conclusion</h2><p>A forex trading bot saves time, but it still needs supervision.</p><script>alert(1)</script><p onclick="x()">Read about <a href="https://www.brand.example/academy/what-is-margin-trading/">margin trading</a>. MetaTrader is popular.</p>'
META = {"title": "Forex Trading Bot: How to Test One Safely", "seo_title": "Forex Trading Bot: How to Test One Safely", "meta_description": "Learn how a forex trading bot works, how to test one on a demo account and which risks to check first, so you can decide whether automated trading suits you.",
        "slug": "forex-trading-bot-testing", "synonyms": ["trading bot", "automated forex trading"], "content_type": "Academy", "category": "Forex", "primary_category": "Forex",
        "images": [{"concept": "Desk with charts", "placement": "Top", "purpose": "Cover", "stock_search": "trading desk", "prompt": "A desk", "alt": "Trader reviewing charts at a desk"}, {"concept": "Flow", "placement": "Middle", "purpose": "Explain", "stock_search": "automation", "prompt": "A flow", "alt": f"{KW} - Example Brand"}], "facts_to_check": ["Leverage limits differ by region"]}
TOPICS = "Sure:\n```json\n" + json.dumps({"topics": [{"title": f"Topic {i}: Testing a Forex Trading Bot", "angle": "Practical testing", "covers": "Steps", "secondary_keywords": ["trading bot risks"], "questions": ["Can it lose money?"], "facts_to_check": ["Leverage rules"], "content_type": "Academy", "overlap": "Focuses on testing", "strong": i < 3} for i in range(8)]}) + "\n```"
DRAFT = f"```json\n{json.dumps(META)}\n```\n\n```html\n{body}\n```"
REVIEW = "```json\n" + json.dumps({"edits": [{"reason": "Third-party name", "find": " MetaTrader is popular.", "replace": ""}, {"reason": "Not there", "find": "zzz", "replace": ""}], "meta": {"seo_title": "Forex Trading Bot: A Safe Testing Guide"}, "flags": ["Confirm regional leverage limits"]}) + "\n```"

def begin():
    """Made-up details for the tests."""
    for k, v in {"website": "https://www.brand.example", "brand": "Example Brand", "article_seeds": "what is forex\nleverage trading"}.items():
        app.setting(k, v)
    for kw, sv in {"regulated forex brokers": 1000, "forex robot": 1100, "forex trading bot": 1400, "forex vps": 1500, "forex market hours": 2600}.items():
        app.add_keyword(kw, "Ahrefs", sv, 20, kind="Article")

if __name__ == "__main__" and "serve" in sys.argv:
    app.setup(); begin(); print(app.DATA, flush=True); app.app.run("127.0.0.1", 3055, threaded=True); sys.exit()

if __name__ == "__main__":
    app.setup()
    c = app.app.test_client()
    def call(path, body=None, method=None, ok=True):
        r = c.open("/api/" + path, method=method or ("POST" if body is not None else "GET"), json=body, headers={"X-RankDesk": "1"})
        assert (r.status_code == 200) == ok, (path, r.status_code, r.get_data(as_text=True)[:300])
        return r.json if r.is_json else r
    wait = lambda: [time.sleep(0) for _ in iter(lambda: app.job["running"], False)]
    # Safety: other sites cannot call the app
    assert c.post("/api/find", json={}).status_code == 403
    assert c.get("/api/state", headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.get("/api/state", headers={"Host": "evil.example"}).status_code == 403
    # Starts blank, and says what to do first
    st = call("state"); assert not st["keywords"] and not st["projects"] and not st["about"] and not any(st["settings"].values()) and not st["sync"]["repo"]
    call("find", {}); wait(); assert "Type a few topics" in app.job["error"], app.job
    call("site", {}); wait(); assert "first" in app.job["error"], app.job
    # The first page: website, brand and product links in one go
    GOLD, GONE = "https://www.brand.example/product/gold-cfd/", "https://www.brand.example/product/copy-trading/"
    first = {"website": "www.brand.example", "brand": "Example Brand", "products": GOLD + "#top\n" + GONE}
    call("setup", first | {"website": ""}, ok=False); call("setup", first | {"brand": " "}, ok=False); call("setup", first | {"products": "https://evil.example/x"}, ok=False)
    assert not call("state")["products"] and not call("state")["host"]
    call("setup", first); wait(); assert not app.job["error"] and not app.job["running"], app.job
    st = call("state"); of = lambda u: {k["keyword"] for k in st["keywords"] if k["page_url"] == u}
    assert [p["title"] for p in st["products"]] == ["Gold CFD", "Copy trading"] and not st["products"][0]["error"] and "does not let apps" in st["products"][1]["error"]
    assert "gold cfd" in of(GOLD) and "gold cfd meaning" in of(GOLD) and "copy trading" in of(GONE) and not any("etoro" in k or "unrelated" in k for k in of(GOLD) | of(GONE))
    facts = json.loads(app.query("SELECT facts FROM products WHERE url=?", GOLD)[0]["facts"]); assert "Careers" not in facts["text"] and "Cookie" not in facts["text"] and facts["description"] == "Trade gold."
    ideas = {k["keyword"]: k for k in st["keywords"] if k["purpose"] == "Article"}
    assert ideas["gold price forecast"]["trend"] == "New search" and ideas["what is forex"]["trend"] == "" and "happy new year" not in ideas and "etoro fees" not in ideas and "consejos de trading" not in ideas
    assert ideas["what is a forex robot"]["trend"] == "Up 300%" and "forex-robot" in ideas["what is a forex robot"]["written"] and not ideas["gold price forecast"]["written"]
    assert research.trending_now(["Gold trading", "Gold trading hours", "New year"]) == ["gold trading today"]
    assert st["site"]["read"] and st["settings"]["article_seeds"]
    # Pasted text replaces a page the app may not open
    call("products/find", {"url": GONE, "text": "Copy trading signals. Copy trading signals. Trading signals for all. Trading signals daily. Trading signals."}); wait()
    st = call("state"); assert not st["products"][1]["error"] and "trading signals" in of(GONE)
    call("products/find", {"url": "https://www.brand.example/none/"}, ok=False)
    # A product page has no topic to choose, needs no volume and does not count as its own duplicate
    app.execute("INSERT OR IGNORE INTO site (url,title) VALUES (?,?)", GOLD, "Gold cfd")
    gid = call("projects", {"keyword_id": next(k["id"] for k in st["keywords"] if k["keyword"] == "gold cfd")})["id"]; g = call(f"projects/{gid}")
    assert g["stage"] == "brief" and g["topic"]["title"] == "Gold CFD" and "not confirmed" in g["brief"] and "speculate on gold" in g["brief"] and GOLD not in [o["url"] for o in g["overlap"]]
    call(f"projects/{gid}/brief", {"brief": g["brief"]}); assert GOLD not in call(f"projects/{gid}/task/draft")["text"].split("URLs you may link to:")[1].split("Site categories")[0]
    call(f"projects/{gid}", method="DELETE")
    # Reading page titles makes way for a new request
    import threading
    slow = threading.Event()
    def bonus():
        app.job["optional"] = True
        while not app.job["stop"]: slow.wait(0.01)
    app.start(bonus); slow.wait(0.05); app.start(lambda: app.job.update(message="mine")); wait(); assert app.job["message"] == "mine"
    # A link that is taken out leaves the list, and its keywords come back with it
    call("setup", first | {"products": GOLD}); wait(); assert len(call("state")["products"]) == 1
    call("setup", first); wait(); st = call("state"); assert len(st["products"]) == 2 and "trading signals" in of(GONE)
    # Google not answering is explained
    call("settings", {"article_seeds": "down"}); research.trending_now, real_now = (lambda t: []), research.trending_now; call("find", {}); wait(); assert "did not answer" in app.job["error"], app.job
    research.trending_now = real_now
    app.execute("DELETE FROM keywords"); app.execute("DELETE FROM site"); app.execute("DELETE FROM products")
    begin()
    # Keywords
    call("find", {}); wait(); assert not app.job["error"], app.job
    ks = {k["keyword"]: k for k in call("state")["keywords"]}
    assert ks["what is forex"]["label"] == "Likely" and ks["leverage trading"]["label"] == "Unlikely" and ks["forex vps"]["label"] == "Borderline"
    assert call("keywords", {"text": "gold cfd (semrush)\t1.9k\t44\ncopy trading app 12,000 5\njust words\n", "source": "Ahrefs"})["added"] == 3
    ks = {k["keyword"]: k for k in call("state")["keywords"]}
    assert (ks["gold cfd"]["sv"], ks["gold cfd"]["kd"], ks["gold cfd"]["source"]) == (1900, 44, "Semrush") and ks["copy trading app"]["sv"] == 12000 and ks["just words"]["sv"] is None
    # A number that belongs to the keyword is not its volume
    for line, want in {"best shoes 2026": ("best shoes 2026", None, None), "iphone 15": ("iphone 15", None, None), "python 3.12": ("python 3.12", None, None),
                       "best shoes 2026, 1400": ("best shoes 2026", 1400, None), "iphone 15, 90": ("iphone 15", 90, None), "iphone 15\t1400\t30": ("iphone 15", 1400, 30),
                       "iphone 15 (semrush) 1.4k 30": ("iphone 15", 1400, 30), "iphone 15 12,000": ("iphone 15", 12000, None), "shoes,1400,58": ("shoes", 1400, 58),
                       "shoes, 12,000, 5": ("shoes", 12000, 5), "shoes 1.1k 58": ("shoes", 1100, 58), "shoes 1400 58": ("shoes", 1400, 58)}.items():
        kw, _, sv, kd = app.read_line(line); assert (kw, sv, kd) == want, (line, kw, sv, kd)
    r = call("keywords", {"text": "best shoes 2026\n1400\n", "source": "Ahrefs"}); assert (r["added"], r["skipped"], r["unsure"]) == (1, ["1400"], ["best shoes 2026"]), r
    k = next(k for k in call("state")["keywords"] if k["keyword"] == "best shoes 2026"); assert k["sv"] is None and not k["source"]; call(f"keywords/{k['id']}", {"hidden": 1})
    # British spelling leaves addresses and the exact keyphrase alone
    link = '<a href="https://www.brand.example/help-center/">'
    assert checks.british(f"<p>{link}Color center</a> Color Printer color https://x.example/color/</p>", "color printer") == f"<p>{link}Colour centre</a> Color Printer colour https://x.example/color/</p>"
    # Whole path
    call("site", {}); wait(); assert not app.job["error"], app.job
    st = call("state"); assert st["site"]["count"] == len(SITE) + 2 and st["site"]["read"] == len(SITE), st["site"]
    assert "A CFD broker." in st["about"] and "Mt5" in st["about"]
    # The AI suggests settings, and nothing counts until the person saves
    call("suggest", {}); task = app.TASKS / app.suggest_name(); t = task.read_text(encoding="utf-8"); res = app.RESULTS / task.name
    assert str(res) in t and "Reply in the chat" not in t and "www.brand.example" in t and call("suggest")["waiting"]
    def reply(text): res.write_text(text, encoding="utf-8"); os.utime(res, (1, 1)); return call("suggest")
    r = reply("nothing useful"); assert r["waiting"] and "asked again" in r["notice"] and "REJECTED" in task.read_text(encoding="utf-8")
    had = call("state"); r = reply('```json\n{"about": "A broker.", "article_seeds": ["gold trading", " "], "allowed": ["TradingView", "cTrader"], "taxonomy": []}\n```')
    assert not r["waiting"] and not r["notice"] and r["values"] == {"about": "A broker.", "article_seeds": "gold trading", "allowed": "TradingView, cTrader", "taxonomy": ""} and not task.exists() and not res.exists()
    assert call("state")["settings"] == had["settings"] and call("state")["about"] == had["about"]
    call("settings", {"about": had["about"]}); assert call("suggest")["values"] == {}
    call("suggest", {}); call("suggest", method="DELETE"); assert not call("suggest")["waiting"]
    # The crawler stays on the site and never reaches the local network
    site = research.Site("https://www.brand.example")
    for bad in ("https://www.brand.example/moved/", "https://notbrand.example/"):
        try: site.get(bad); raise AssertionError(bad)
        except research.requests.RequestException: pass
    try: real_check("http://localhost:3000/"); raise AssertionError("local")
    except research.requests.RequestException: pass
    assert site.follow_links(lambda n: None, lambda: False).keys() == {"https://www.brand.example/", "https://www.brand.example/mt5/"}
    # Another website: its own list, and the first one is kept
    call("settings", {"website": "example.org/blog", "brand": "Example"}); assert call("state")["host"] == "example.org" and call("state")["site"]["count"] == 0
    call("settings", {"website": "javascript:alert(1)"}, ok=False); call("settings", {"website": "www.brand.example", "brand": "Example Brand"}); assert call("state")["site"]["count"] == len(SITE) + 2
    pid = call("projects", {"keyword_id": ks[KW]["id"]})["id"]
    P = lambda: call(f"projects/{pid}")
    assert P()["overlap"][0]["level"] == "Same topic" and "forex-robot" in P()["overlap"][0]["url"]
    t = call(f"projects/{pid}/task/topics")["text"]; assert "Are robots accurate" in t and "A CFD broker." in t
    call(f"projects/{pid}/result/topics", {"text": "```json\n{\"topics\": [{\"ti"}, ok=False)
    # The AI beside the app answers through files
    def answer(kind, text):
        f = app.RESULTS / f"{pid}-{kind}.md"; f.write_text(text); assert not P()["notice"] and f.exists()  # still being written
        os.utime(f, (1, 1)); return P()
    call(f"projects/{pid}/task/topics", {}); task = app.TASKS / f"{pid}-topics.md"; assert P()["waiting"] == ["topics"] and str(app.RESULTS / task.name) in task.read_text() and "Reply in the chat" not in task.read_text()
    p = answer("topics", "nonsense"); assert "asked again" in p["notice"] and p["waiting"] and task.read_text().startswith("PREVIOUS ANSWER REJECTED")
    p = answer("topics", "nonsense"); assert not p["waiting"] and p["notice"]
    call(f"projects/{pid}/task/topics", {}); call(f"projects/{pid}/task/topics", method="DELETE"); assert not P()["waiting"]
    call(f"projects/{pid}/task/topics", {}); p = answer("topics", TOPICS); assert len(p["topics"]) == 8 and not p["waiting"] and not p["notice"]
    call(f"projects/{pid}/task/draft", ok=False)
    call(f"projects/{pid}/select", {"index": 1}); assert "1,400 searches" in P()["brief"]
    call(f"projects/{pid}/brief", {"brief": P()["brief"]})
    t = call(f"projects/{pid}/task/draft")["text"]; assert "A CFD broker." in t and "{brand}" not in t and "forex-robot" in t
    call(f"projects/{pid}/result/draft", {"text": "```json\n{\"title\": \"x\"}\n```"}, ok=False)
    call(f"projects/{pid}/result/draft", {"text": DRAFT})
    p = P(); st = {x["name"]: x for x in p["checks"]}
    assert "script" not in p["html"] and "onclick" not in p["html"] and "analyse past" in p["html"]
    assert st["Third-party names"]["status"] == checks.MANUAL and "MetaTrader" in st["Third-party names"]["value"]
    for n in ("Keyphrase in introduction", "FAQ section", "Conclusion", "Internal link addresses", "Brand alt text", "URL slug", "H2 sections", "Heading order"):
        assert st[n]["status"] == checks.PASS, st[n]
    call(f"projects/{pid}/task/review"); call(f"projects/{pid}/result/review", {"text": REVIEW})
    before = p["html"]; assert P()["html"] == before and [e["ok"] for e in P()["review"]["edits"]] == [True, False]
    assert call(f"projects/{pid}/edits", {"edits": [0, 1], "meta": ["seo_title"]})["failed"] == ["Not there"]
    p = P(); assert "MetaTrader" not in p["html"] and p["meta"]["seo_title"].endswith("Guide") and len(p["versions"]) == 2
    call(f"projects/{pid}/restore", {"version": p["versions"][1]["id"]}); assert P()["html"] == before and len(P()["versions"]) == 3
    # Bad article: checks must catch it
    bad = {x["name"]: x["status"] for x in checks.run('<h2>1</h2><p>Guaranteed profit. The bot is good. The bot is fast. The bot is new.</p><h4>x</h4><p><strong>Bold</strong></p><p><a href="https://a.com/">a</a><a href="https://a.com">b</a></p>', {"slug": "Bad_2026"}, KW, [], [], [], "Example Brand", "brand.example")}
    for n in ("Keyphrase density", "Heading order", "External links", "Duplicate link destinations", "Bold used as headings", "URL slug", "Sentence openings", "Introduction"):
        assert bad[n] == checks.FAIL, n
    assert bad["Risky claims"] == checks.MANUAL
    # Export and publish
    out = call(f"projects/{pid}/export")["html"]
    from bs4 import BeautifulSoup
    s = BeautifulSoup(out, "html.parser"); toc = [a["href"][1:] for a in s.select('a[href^="#"]')]
    assert len(toc) == 8 and all(s.find(id=i) for i in toc) and not s.find("h1")
    call(f"projects/{pid}/publish", {"url": "https://www.brand.example/academy/x/"}, ok=False)
    call(f"projects/{pid}/checklist", {"done": app.CHECKLIST})
    call(f"projects/{pid}/publish", {"url": "https://evil.com/x"}, ok=False)
    call(f"projects/{pid}/publish", {"url": "https://www.brand.example/academy/x/"}); assert P()["stage"] == "published"
    # Image
    b = io.BytesIO(); Image.effect_noise((1600, 1200), 60).convert("RGB").save(b, "PNG"); b.seek(0)
    r = c.post("/api/image", data={"file": (b, "a.png"), "type": "cover", "name": "x"}, headers={"X-RankDesk": "1"}); assert r.status_code == 200 and len(r.data) <= 100_000 and Image.open(io.BytesIO(r.data)).size == (393, 179)
    # Backup and restore
    saved = c.get("/api/backup").data; call(f"projects/{pid}", method="DELETE"); assert not call("state")["projects"]
    up = lambda data: c.post("/api/restore", data={"file": (io.BytesIO(data), "b.db")}, headers={"X-RankDesk": "1"}).status_code
    assert up(b"junk" * 500) == 400 and up(saved) == 200 and call("state")["projects"][0]["id"] == pid
    # A copy from an older version gets what is new
    import sqlite3
    old = os.path.join(tempfile.mkdtemp(), "old.db"); open(old, "wb").write(saved)
    o = sqlite3.connect(old); o.execute("DROP TABLE products"); [o.execute(f"ALTER TABLE keywords DROP COLUMN {x}") for x in ("page_url", "trend", "written")]; o.commit(); o.close()
    assert up(open(old, "rb").read()) == 200 and call("state")["products"] == [] and call("state")["projects"][0]["id"] == pid and call("state")["keywords"][0]["trend"] == ""
    # Two laptops sharing one private repository
    import subprocess
    from pathlib import Path
    tmp = Path(tempfile.mkdtemp()); subprocess.run(["git", "init", "--bare", str(tmp / "hub.git")], check=True, capture_output=True)
    app.remote_url = lambda: str(tmp / "hub.git")
    status = [404]; app.requests.get = lambda url, **kw: type("R", (), {"status_code": status[0], "json": lambda self: {"private": False}})()
    def laptop(n):
        app.DATA = tmp / n; app.TASKS, app.RESULTS = app.DATA / "tasks", app.DATA / "results"; app.setup(); app.sync.update(error="", conflict=False)
        app.sync_now(starting=True) if (app.DATA / "sync-repo.txt").exists() else call("sync/connect", {"repo": "https://github.com/me/my-data"})
        assert not app.sync["error"], app.sync
    has = lambda kw: bool(app.query("SELECT 1 FROM keywords WHERE keyword=?", kw))
    laptop("a"); assert not app.remote_commit()  # a blank app sends nothing
    app.add_keyword("from a"); app.sync_now(); old = app.last_sync(); app.sync_now(); assert app.last_sync() == old
    laptop("b"); assert has("from a"); app.add_keyword("from b"); app.sync_now()
    laptop("a"); assert has("from b") and not app.sync["conflict"]
    laptop("b"); app.add_keyword("b2"); app.sync_now()
    app.DATA = tmp / "a"; app.add_keyword("a2"); app.sync_now(); assert app.sync["conflict"] and has("a2") and not has("b2")
    call("sync", {"keep": "github"}); assert has("b2") and not has("a2") and not app.sync["conflict"] and list(app.DATA.glob("before-replace-*.db"))
    status[0] = 200; app.private_until = 0; app.add_keyword("secret"); tip = app.remote_commit()
    try: app.sync_now(); raise AssertionError("sent to a public repository")
    except RuntimeError as e: assert "public" in str(e) and app.remote_commit() == tip and has("secret")
    call("sync/connect", {"repo": "me/public"}, ok=False); assert app.sync["repo"] == "me/my-data"
    call("sync/connect", {"repo": "https://evil.example/x"}, ok=False); call("sync/connect", {"repo": ""}); assert not app.sync["repo"]
    # Install makes the command work in every chat
    home = tmp / "home"; app.Path.home = staticmethod(lambda: home); app.install()
    for d in (".claude", ".agents"):
        t = (home / d / "skills/rankdesk/SKILL.md").read_text(); assert t.startswith("---\nname: rankdesk") and str(app.HERE.parent / "AGENTS.md") in t and "project folder" not in t
    print("ok")
