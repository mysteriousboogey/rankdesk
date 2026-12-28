"""Article checks and clean-up. No AI: everything here is counted or matched."""
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Comment

PASS, IMPROVE, FAIL, NA, MANUAL = "Passed", "Needs improvement", "Failed", "Not applicable", "Manual verification required"

TAGS = {"h2", "h3", "h4", "p", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "a", "strong", "em", "br", "blockquote"}
DROP = {"script", "style", "iframe", "object", "embed", "svg", "form", "template", "noscript"}

BRITISH = {
    r"analyz(e|ed|er|ers|es|ing)": r"analys\1", r"optimiz(e|ed|er|ers|es|ing|ation)": r"optimis\1",
    r"organiz(e|ed|er|ers|es|ing|ation|ations)": r"organis\1", r"recogniz(e|ed|es|ing)": r"recognis\1",
    r"minimiz(e|ed|es|ing)": r"minimis\1", r"maximiz(e|ed|es|ing)": r"maximis\1",
    r"summariz(e|ed|es|ing)": r"summaris\1", r"utiliz(e|ed|es|ing)": r"utilis\1",
    r"realiz(e|ed|es|ing)": r"realis\1", r"prioritiz(e|ed|es|ing)": r"prioritis\1",
    r"emphasiz(e|ed|es|ing)": r"emphasis\1", r"customiz(e|ed|es|ing|able)": r"customis\1",
    r"capitaliz(e|ed|es|ing|ation)": r"capitalis\1", r"specializ(e|ed|es|ing)": r"specialis\1",
    r"stabiliz(e|ed|es|ing)": r"stabilis\1", r"behavior(s|al)?": r"behaviour\1",
    r"favor(s|ed|ing|able|ite|ites)?": r"favour\1", r"color(s|ed|ing)?": r"colour\1",
    r"labor": "labour", r"center(s|ed)?": lambda m: {"": "centre", "s": "centres", "ed": "centred"}[m.group(1) or ""],
    r"fulfill": "fulfil", r"defense": "defence", r"catalog": "catalogue", r"modeling": "modelling",
    r"traveled": "travelled", r"canceled": "cancelled", r"signaling": "signalling", r"signaled": "signalled",
}

TRANSITIONS = """however therefore moreover furthermore additionally meanwhile instead similarly likewise consequently
otherwise nevertheless nonetheless finally firstly secondly thirdly first second third next then also because although though
while whereas since unless until besides hence thus still but so if when after before overall indeed specifically
especially particularly""".split()
TRANSITION_PHRASES = ["for example", "for instance", "in addition", "as a result", "in contrast", "by contrast", "on the other hand",
                      "in other words", "in short", "such as", "due to", "in particular", "even so", "as well as", "rather than", "in turn",
                      "at the same time", "in this case", "to begin with", "in general", "once"]
IRREGULAR = """made given taken seen known shown held kept paid sold bought built found set put driven drawn written
chosen based left lost won sent spent told meant led run done gone thought brought caught understood""".split()
RISKY = ["guaranteed profit", "guaranteed return", "risk-free", "risk free", "no risk", "without risk", "guaranteed income",
         "always profitable", "easy money", "cannot lose", "can't lose"]
BRANDS = """MetaTrader|MetaQuotes|MT4|MT5|cTrader|TradingView|eToro|Exness|XM|IG|Pepperstone|OANDA|Plus500|Binance|Coinbase|Kraken|Robinhood|
Interactive Brokers|Charles Schwab|Forex.com|IC Markets|AvaTrade|Bloomberg|Reuters|Investopedia|Investing.com|Google|Microsoft|Amazon|
Telegram|Reddit|YouTube|ZuluTrade|Myfxbook|FTMO|Vantage|FP Markets|Admirals|CMC Markets|Saxo|PU Prime|JustMarkets|Just Market|OKX|Bybit|Webull|Moomoo|Trading 212|HFM|
RoboForex|FBS|Octa|Pocket Option|IQ Option|ThinkMarkets|FXCM|Swissquote""".replace("\n", "").split("|")


def british(text, keyphrase=""):
    """British spelling for the wording only: tags, web addresses and the exact keyphrase stay as they are."""
    skip = r"<[^>]*>|https?://[^\s<]+" + (rf"|(?<!\w){re.escape(keyphrase)}(?!\w)" if keyphrase.strip() else "")
    parts = re.split(f"({skip})", text, flags=re.I)
    parts[::2] = map(_british, parts[::2])
    return "".join(parts)


def _british(text):
    for us, uk in BRITISH.items():
        def swap(m, uk=uk):
            out = uk(m) if callable(uk) else m.expand(uk.replace(r"\1", m.group(1) or "") if m.re.groups else uk)
            return out[0].upper() + out[1:] if m.group(0)[0].isupper() else out
        text = re.sub(rf"\b{us}\b", swap, text, flags=re.I)
    return text


def clean(html):
    """Keep only plain article markup, so pasted content can never run code or carry styling."""
    soup = BeautifulSoup(html, "html.parser")
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for t in soup.find_all(list(DROP)):
        t.decompose()
    for old, new in (("b", "strong"), ("i", "em")):
        for t in soup.find_all(old):
            t.name = new
    for t in soup.find_all(["h1", "div"]):
        if t.name == "div" and not t.find(["p", "h2", "h3", "ul", "ol", "table", "div"]):
            t.name = "p"
        elif t.name == "h1":
            t.decompose()
    for t in soup.find_all(True):
        if t.name not in TAGS:
            t.unwrap()
            continue
        href = t.get("href", "").strip()
        t.attrs = {}
        if t.name == "a":
            if urlsplit(href).scheme in ("http", "https"):
                t["href"] = href
            else:
                t.unwrap()
    for t in soup.find_all(["p", "h2", "h3"]):
        if not t.get_text(strip=True):
            t.decompose()
    return str(soup).strip()


def norm_url(url):
    p = urlsplit(url)
    return p.netloc.lower().removeprefix("www.") + p.path.rstrip("/").lower()


def on_site(url, host):
    p = urlsplit(url)
    netloc = p.netloc.lower().split(":")[0]
    return p.scheme in ("http", "https") and (netloc == host or netloc.endswith("." + host))


def words(text):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-./%]*", text)


def sentences(text):
    text = re.sub(r"\b(e\.g|i\.e|vs|etc|U\.S|U\.K)\.", lambda m: m.group(0).replace(".", "․"), text)
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[\"“'A-Z0-9])", text.strip()) if words(s)]


def count_phrase(phrase, text):
    return len(re.findall(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.I)) if phrase.strip() else 0


def pixel_width(text):
    """Rough width of a Google result title (Arial, 20 px)."""
    w = 0
    for ch in text:
        w += 5 if ch in "ilj.,:;'|! " else 7 if ch in "ftr()-I" else 17 if ch in "mwMW" else 14 if ch.isupper() else 11
    return w


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def add_toc(html):
    soup = BeautifulSoup(html, "html.parser")
    items, used = [], set()
    for h in soup.find_all("h2"):
        base = i = slugify(h.get_text()) or "section"
        n = 2
        while i in used:
            i, n = f"{base}-{n}", n + 1
        used.add(i)
        h["id"] = i
        items.append((i, h.get_text(" ", strip=True)))
    if items:
        toc = BeautifulSoup("<p>Table of Contents</p><ul></ul>", "html.parser")
        for i, t in items:
            li, a = toc.new_tag("li"), toc.new_tag("a", href=f"#{i}")
            a.string = t
            li.append(a)
            toc.ul.append(li)
        soup.find("h2").insert_before(toc)
    return str(soup)


def run(html, meta, keyphrase, site_urls, used_before, allowed, brand, host):
    soup = BeautifulSoup(html, "html.parser")
    out = []

    def add(group, name, status, value, note=""):
        out.append({"group": group, "name": name, "status": status, "value": value, "note": note})

    def band(ok, near=False):
        return PASS if ok else IMPROVE if near else FAIL

    text = soup.get_text(" ", strip=True)
    n = max(len(words(text)), 1)
    h2s, h3s = soup.find_all("h2"), soup.find_all("h3")
    heads = [h.get_text(" ", strip=True) for h in soup.find_all(["h2", "h3"])]
    synonyms = [s for s in meta.get("synonyms", []) if s.strip()]
    terms = [keyphrase, *synonyms]
    has_term = lambda t: any(count_phrase(x, t) for x in terms)

    # Sections: the introduction, then one per H2
    sections, cur = [], ["Introduction", []]
    for el in soup.find_all(["h2", "h3", "h4", "p", "li", "td", "th"]):
        if el.name == "h2":
            sections.append(cur)
            cur = [el.get_text(" ", strip=True), []]
        elif not el.find(["p", "li"]):
            cur[1].append(el)
    sections.append(cur)
    intro = [e for e in sections[0][1] if e.name == "p"]

    # Keyphrase
    g = "Keyphrase"
    hits = count_phrase(keyphrase, text)
    density = 100 * hits / n
    low = 0.5 * min(1, 3 / max(len(keyphrase.split()), 1))  # longer phrases need fewer uses
    add(g, "Keyphrase density", band(low <= density <= 3, density > 0 and density < 4), f"{hits} uses, {density:.1f}%", f"Aim for {low:.1f}% to 3%.")
    all_words = words(text)
    q = max(len(all_words) // 4, 1)
    parts = [" ".join(all_words[i * q:(i + 1) * q if i < 3 else None]) for i in range(4)]
    covered = sum(has_term(p) for p in parts)
    add(g, "Keyphrase distribution", band(covered == 4, covered == 3), f"In {covered} of 4 parts", "The keyphrase or a synonym should appear throughout.")
    first = intro[0].get_text(" ", strip=True) if intro else ""
    add(g, "Keyphrase in introduction", band(count_phrase(keyphrase, first)), "Yes" if count_phrase(keyphrase, first) else "Not in first paragraph")
    share = 100 * sum(has_term(h) for h in heads) / max(len(heads), 1)
    add(g, "Keyphrase in H2 and H3", band(30 <= share <= 75, 15 <= share <= 90), f"{share:.0f}% of headings", "Aim for 30% to 75%, including synonyms.")
    used = sum(bool(count_phrase(s, text)) for s in synonyms)
    add(g, "Synonyms used", band(used >= 2, used == 1), f"{used} of {len(synonyms)}")
    add(g, "Keyphrase used before", MANUAL if used_before else PASS, "; ".join(used_before[:3]) or "No match found",
        "Check that these do not target the same search." if used_before else "")

    # Metadata
    g = "Metadata"
    st, md, slug = meta.get("seo_title", ""), meta.get("meta_description", ""), meta.get("slug", "")
    pos = st.lower().find(keyphrase.lower())
    add(g, "Keyphrase in SEO title", band(0 <= pos <= 5, pos > 5), "At the start" if 0 <= pos <= 5 else "Too late in the title" if pos > 5 else "Missing")
    w = pixel_width(st)
    add(g, "SEO title width", band(0 < w <= 600), f"About {w} px", "600 px maximum, estimated.")
    add(g, "Meta description length", band(120 <= len(md) <= 155, 0 < len(md) < 120), f"{len(md)} characters", "About 153, 155 maximum.")
    add(g, "Keyphrase in meta description", band(count_phrase(keyphrase, md)), "Yes" if count_phrase(keyphrase, md) else "Missing")
    slug_ok = bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug)) and not re.search(r"(^|-)20\d\d(-|$)", slug)
    add(g, "URL slug", band(slug_ok and slugify(keyphrase) in slug and slug.count("-") <= 7, slug_ok), slug or "Missing", "Lowercase, short, includes the keyphrase, no year.")
    cats = [meta.get(k) for k in ("content_type", "category", "primary_category")]
    add(g, "Content type and categories", MANUAL if all(cats) else FAIL, " / ".join(c or "?" for c in cats), "Confirm these exist in WordPress.")

    # Structure
    g = "Structure"
    add(g, "Word count", band(600 <= n <= 1500, 300 <= n <= 1650), f"{n} words", "1,500 maximum.")
    add(g, "One H1", PASS if meta.get("title") else FAIL, "Title is the H1", "WordPress adds it from the post title.")
    add(g, "H2 sections", band(7 <= len(h2s) <= 8, 5 <= len(h2s) <= 10), f"{len(h2s)}", "Aim for 7 or 8.")
    order = [int(h.name[1]) for h in soup.find_all(["h2", "h3", "h4"])]
    bad = (order and order[0] != 2) or any(b - a > 1 for a, b in zip(order, order[1:]))
    add(g, "Heading order", FAIL if bad or not order else PASS, "A level is skipped" if bad else "Correct" if order else "No headings")
    long_h = [h.get_text(" ", strip=True) for h in h2s if len(h.get_text(strip=True)) > 60]
    add(g, "H2 length", band(not long_h, True), "; ".join(long_h) or "All short", "60 characters or fewer.")
    dup = {h for h in heads if [x.lower() for x in heads].count(h.lower()) > 1}
    add(g, "Repeated headings", band(not dup), "; ".join(dup) or "None")
    add(g, "Introduction", band(bool(intro)), "Present" if intro else "Missing")
    long_s = []
    for h2, els in sections:
        run_len = 0
        for e in els:
            run_len = 0 if e.name in ("h3", "h4") else run_len + len(words(e.get_text(" ")))
            if run_len > 350:
                long_s.append(h2)
                break
    add(g, "Section length", band(not long_s, True), "; ".join(long_s) or "All under 350 words")
    faq = next((h for h in h2s if re.search(r"faq|frequently asked", h.get_text(), re.I)), None)
    answers, cur_q = {}, None
    if faq:
        for el in faq.find_next_siblings():
            if el.name == "h2":
                break
            if el.name == "h3":
                cur_q = el.get_text(" ", strip=True)
                answers[cur_q] = 0
            elif cur_q:
                answers[cur_q] += len(sentences(el.get_text(" ", strip=True)))
    add(g, "FAQ section", band(3 <= len(answers) <= 5, len(answers) > 0), f"{len(answers)} questions", "3 to 5 questions.")
    numbered = [q for q in answers if re.match(r"\s*(q?\d+[.):])", q, re.I)]
    add(g, "FAQ questions unnumbered", band(not numbered) if answers else NA, "; ".join(numbered) or "Correct")
    long_a = [q for q, c in answers.items() if c > 3]
    add(g, "FAQ answer length", (MANUAL if long_a else PASS) if answers else NA, "; ".join(long_a) or "3 sentences or fewer",
        "Longer is fine only for accuracy or risk." if long_a else "")
    concl = bool(h2s) and bool(re.search(r"conclusion|final thoughts|takeaway|summary|summing up", h2s[-1].get_text(), re.I))
    add(g, "Conclusion", band(concl), "Present" if concl else "Last H2 is not a conclusion")
    bold = [p for p in soup.find_all("p") if p.find("strong") and p.get_text(strip=True) == "".join(s.get_text(strip=True) for s in p.find_all("strong"))]
    add(g, "Bold used as headings", band(not bold), f"{len(bold)} bold paragraphs")

    # Readability
    g = "Readability"
    paras = [p.get_text(" ", strip=True) for p in soup.find_all(["p", "li"]) if not p.find(["p", "li"])]
    sents = [s for p in paras for s in sentences(p)] or [""]
    share = lambda k: 100 * k / len(sents)
    long_p = share(sum(len(words(s)) > 20 for s in sents))
    add(g, "Sentence length", band(long_p <= 25, long_p <= 30), f"{long_p:.0f}% over 20 words", "25% maximum.")
    big = max((len(words(p)) for p in paras), default=0)
    add(g, "Paragraph length", band(big <= 150, big <= 200), f"Longest is {big} words", "150 maximum.")
    passive = re.compile(rf"\b(is|are|was|were|be|been|being)\s+(?:\w+ly\s+)?(\w{{3,}}ed|{'|'.join(IRREGULAR)})\b", re.I)
    pas = share(sum(bool(passive.search(s)) for s in sents))
    add(g, "Passive voice", band(pas < 10, pas <= 15), f"{pas:.0f}% of sentences", "Under 10%, estimated.")
    trans = share(sum(any(t in TRANSITIONS for t in re.findall(r"[a-z]+", s.lower())) or any(p in s.lower() for p in TRANSITION_PHRASES) for s in sents))
    add(g, "Transition words", band(trans >= 30, trans >= 20), f"{trans:.0f}% of sentences", "30% or more, estimated.")
    worst = ""
    for p in paras:
        firsts = [words(s)[0].lower() for s in sentences(p)]
        worst = next((a for a, b, c in zip(firsts, firsts[1:], firsts[2:]) if a == b == c), worst)
    add(g, "Sentence openings", band(not worst), f"3 in a row start with “{worst}”" if worst else "Varied")

    # Links
    g = "Links"
    links = [a["href"] for a in soup.find_all("a", href=True)]
    ours = [u for u in links if on_site(u, host)]
    outside = [u for u in links if u not in ours]
    known = {norm_url(u) for u in site_urls}
    add(g, "Internal links", band(bool(ours), True), f"{len(ours)}", "Add at least one relevant link." if not ours else "")
    unknown = [u for u in ours if norm_url(u) not in known]
    add(g, "Internal link addresses", (MANUAL if unknown else PASS) if ours else NA, "; ".join(unknown) or "All in the site list")
    seen = [norm_url(u) for u in links]
    dups = {u for u, k in zip(links, seen) if seen.count(k) > 1}
    add(g, "Duplicate link destinations", band(not dups), "; ".join(dups) or "None")
    add(g, "External links", FAIL if outside else NA, "; ".join(outside) or "Excluded by editorial policy", "Remove these." if outside else "")

    # Images
    g = "Images"
    imgs = meta.get("images", [])
    add(g, "Image plan", band(2 <= len(imgs) <= 3, bool(imgs)), f"{len(imgs)} images", "2 or 3.")
    alts = [str(i.get("alt", "")).strip() for i in imgs]
    want = f"{keyphrase} - {brand}".lower()
    add(g, "Brand alt text", band(want in [a.lower() for a in alts]), "Present" if want in [a.lower() for a in alts] else f"Missing: {keyphrase} - {brand}")
    add(g, "Different alt text", band(len({a.lower() for a in alts}) == len(alts) and all(alts)) if alts else FAIL, "All different" if len(set(alts)) == len(alts) else "Repeated or empty")

    # Compliance
    g = "Compliance"
    everything = " ".join([text, meta.get("title", ""), st, md])
    ok = {a.lower() for a in allowed}
    found = [b for b in BRANDS if b.lower() not in ok and re.search(rf"(?<!\w){re.escape(b)}(?!\w)", everything)]
    add(g, "Third-party names", MANUAL if found else PASS, "; ".join(found) or "None of the known names found",
        "Remove them, or add them to Allowed names in Settings if authorised." if found else "Covers common names only.")
    risky = [r for r in RISKY if count_phrase(r, everything)]
    add(g, "Risky claims", MANUAL if risky else PASS, "; ".join(risky) or "None of the known phrases found")
    add(g, "Facts", MANUAL, f"{len(meta.get('facts_to_check', []))} listed by the AI", "A person must check these.")
    return out
