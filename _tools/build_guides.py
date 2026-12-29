#!/usr/bin/env python3
"""Guides build for amaviapp.com.   python3 _tools/build_guides.py

Sources
  _tools/guides/en/<slug>.html          English body fragment of each guide
  _tools/guides/<lang>/<slug>.html      the same guide in <lang> (file named by the English slug)
  _tools/guides/i18n/<lang>.json        per language: ui strings, guides index, guide metadata
                                        (slug, title, desc, h1, card), home teaser (ro), chrome
                                        labels (languages other than en and ro), optional order

Output
  guides/<slug>/index.html, ro/ghiduri/<ro-slug>/index.html, <lang>/guides/<slug>/index.html,
  the guides index of each language, the Guides link in the header and footer of every en/ro
  page, the guides teaser on / and /ro/, the guide URLs in sitemap.xml and the Guides block of
  llms.txt.

The site pages are hand-written (EN at the root, RO in ro/). Guide pages take their header and
footer from support.html / ro/support.html with root-absolute links. Languages other than en and
ro have no site of their own: they get the English chrome with its labels translated and without
the EN/RO button. Idempotent: run it after every edit of a fragment, a JSON file or a site page,
then run python3 _tools/check_guides.py (must print errors: 0). Bump CSS_V / JS_V on changes.
Same recipe as topoxyapp.com/_tools/build_guides.py.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_tools" / "guides"
BASE = "https://amaviapp.com"
APP_ID = "6833096412"
STORE = f"https://apps.apple.com/app/id{APP_ID}"
CSS_V = "20261229a"
JS_V = "20261222a"
LASTMOD = "2026-12-20"
ORG_ID = "https://vistoapps.com/#org"
ORG = {"@type": "Organization", "@id": ORG_ID, "name": "Visto Apps", "url": "https://vistoapps.com"}

LANG_ORDER = ["en", "ro", "es", "pt-BR", "fr", "de", "id"]
LANG_NAME = {"en": "English", "ro": "Română", "es": "Español", "pt-BR": "Português (Brasil)", "fr": "Français",
             "de": "Deutsch", "id": "Bahasa Indonesia"}
LOCALE = {"en": "en_GB", "ro": "ro_RO", "es": "es_ES", "pt-BR": "pt_BR", "fr": "fr_FR", "de": "de_DE", "id": "id_ID"}
CJK = ()

GUIDES_INDEX = {
    "title": "Amavi Guides: Period, Ovulation and Fertile Window",
    "desc": "Step by step guides to tracking your period on iPhone, working out ovulation and your fertile window, irregular cycles and ovulation tests.",
    "h1": "Period and cycle guides",
    "lede": "Plain, step by step answers to the cycle questions people search for most. Each guide starts with the free way, such as the Health app on your iPhone or a pen and a calendar, then shows how Amavi does it. Every date here is an estimate, not medical advice.",
}
# order = order on the guides index and the home teaser
GUIDES = {
    "track-period-iphone": {
        "title": "How to Track Your Period on iPhone",
        "desc": "Track your period on iPhone for free with Cycle Tracking in the Health app, or with a period tracker app, and see your next period coming.",
        "h1": "How to track your period on iPhone",
        "card": "Cycle Tracking in the Health app, step by step, and what a period tracker app adds.",
        "ct": "g-track-period",
    },
    "how-to-calculate-ovulation": {
        "title": "How to Calculate Your Ovulation Day",
        "desc": "Work out your likely ovulation day from your cycle length: the simple formula, a table for 21 to 35 day cycles, and why it is only an estimate.",
        "h1": "How to calculate your ovulation day",
        "card": "The formula from your cycle length, a table for every cycle from 21 to 35 days, and its limits.",
        "ct": "g-ovulation",
    },
    "fertile-window": {
        "title": "When Is My Fertile Window? How to Work It Out",
        "desc": "Your fertile window is the five days before ovulation plus ovulation day. How to work it out from your cycle, with examples for 28 and 30 days.",
        "h1": "When is my fertile window?",
        "card": "Which six days count, how to find them in your own cycle, and the days with the best chance.",
        "ct": "g-fertile-window",
    },
    "when-is-my-next-period": {
        "title": "When Is My Next Period? How to Calculate It",
        "desc": "Calculate when your next period is due from the first day of your last one and your cycle length, and when a late period is worth a test.",
        "h1": "When is my next period?",
        "card": "Count from the first day of your last period, use your own average, and know what late means.",
        "ct": "g-next-period",
    },
    "irregular-periods-tracking": {
        "title": "How to Track Irregular Periods and Ovulation",
        "desc": "Track irregular periods so the predictions get better: what counts as irregular, how to log it, ovulation signs to watch, and when to see a doctor.",
        "h1": "How to track irregular periods",
        "card": "What irregular means, how to log it so forecasts improve, and when it is worth seeing a doctor.",
        "ct": "g-irregular",
    },
    "track-ovulation": {
        "title": "How to Track Ovulation: Tests and Temperature",
        "desc": "Track ovulation with LH test strips and basal body temperature: when to test, how to read a positive, how to take your temperature and log both.",
        "h1": "How to track ovulation with tests and temperature",
        "card": "When to use ovulation tests, how to read them, and how a temperature rise confirms ovulation.",
        "ct": "g-track-ovulation",
    },
}
EN_UI = {
    "skip": "Skip to main content",
    "updated": "Updated",
    "date": "20 December 2026",
    "cta_h2": "Your cycle, <em>understood.</em>",
    "cta_lede": "Amavi is a period and cycle tracker for iPhone: log your period in a tap and see your next period, fertile window and ovulation as estimates. No account, and your logs stay on your iPhone. Free to download.",
    "download": "Download on the App Store",
    "more_guides": "More guides",
    "read_guide": "Read the guide",
    "crumb_guides": "Guides",
    "crumb_aria": "Breadcrumb",
    "langs_label": "Also in",
    "langs_aria": "Languages",
    "nav": "Guides",
    "og_alt": "The Amavi period tracker on an iPhone.",
    "safety": "This guide is general information, not medical advice. Cycle dates from any calendar or app are estimates. Talk to a doctor or gynecologist about your own health.",
}
EN_HOME = {"eyebrow": "Guides", "h2": "Cycle questions,<br><em>answered plainly.</em>",
           "lede": "Step by step help with the period and fertility questions people search for most, with the free way first.",
           "all": "All guides"}


# ---------- helpers ----------
def esc(s):
    return html.escape(s, quote=True)


def load_i18n():
    out = {}
    for lang in LANG_ORDER[1:]:
        f = SRC / "i18n" / f"{lang}.json"
        if f.exists():
            out[lang] = json.loads(f.read_text())
    return out


I18N = load_i18n()


def lang_dir(lang):
    return "" if lang == "en" else "/" + lang.lower()


def index_seg(lang):
    return "ghiduri" if lang == "ro" else "guides"


def has_guide(slug, lang):
    if lang == "en":
        return True
    return slug in I18N.get(lang, {}).get("guides", {}) and (SRC / lang / f"{slug}.html").exists()


def guide_langs(slug=None):
    langs = [l for l in LANG_ORDER if l == "en" or l in I18N]
    if slug is None:
        return [l for l in langs if l == "en" or any(has_guide(s, l) for s in GUIDES)]
    return [l for l in langs if has_guide(slug, l)]


def ordered(lang):
    """The guides of a language in its own order (i18n "order"), else the English order."""
    order = I18N.get(lang, {}).get("order") or list(GUIDES)
    return [s for s in order if has_guide(s, lang)]


def gmeta(slug, lang):
    return GUIDES[slug] if lang == "en" else I18N[lang]["guides"][slug]


def gslug(slug, lang):
    return slug if lang == "en" else gmeta(slug, lang)["slug"]


def guide_path(slug=None, lang="en"):
    return f"{lang_dir(lang)}/{index_seg(lang)}/" + (f"{gslug(slug, lang)}/" if slug else "")


def guide_url(slug=None, lang="en"):
    return BASE + guide_path(slug, lang)


def ui(lang):
    return EN_UI if lang == "en" else {**EN_UI, **I18N[lang]["ui"]}


def home_path(lang):
    return "/ro/" if lang == "ro" else "/"


def alternates(slug):
    alts = [(l, guide_url(slug, l)) for l in guide_langs(slug)]
    return alts + [("x-default", guide_url(slug, "en"))]


def store_link(ct):
    assert len(ct) <= 40, ct
    return f"https://apps.apple.com/app/apple-store/id{APP_ID}?pt=127986706&amp;ct={ct}&amp;mt=8"


def check_meta(title, desc, lang):
    if lang in CJK:
        assert len(title) <= 40, (lang, title, len(title))
        assert 45 <= len(desc) <= 125, (lang, title, len(desc))
    else:
        assert len(title) <= 60, (lang, title, len(title))
        assert 100 <= len(desc) <= 154, (lang, title, len(desc))


def plain(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


# ---------- the Guides link on every existing en/ro page ----------
FAQ_LI_RE = re.compile(r'([ \t]*)(<li><a href="[^"]*index\.html#faq"[^>]*>[^<]*</a></li>)')
GUIDES_LI_RE = re.compile(r'\n?[ \t]*<li><a href="[^"]*(?:/guides/|/ghiduri/)"[^>]*data-guides[^>]*>[^<]*</a></li>')


def patch_site_pages():
    """Adds (or refreshes) the Guides link after FAQ in the nav and in the footer."""
    for page in sorted(ROOT.glob("*.html")) + sorted((ROOT / "ro").glob("*.html")):
        if page.name == "404.html" or page.name.startswith("google"):
            continue
        text = page.read_text()
        ro = page.parent.name == "ro"
        label = "Ghiduri" if ro else "Guides"
        href = "/ro/ghiduri/" if ro else "/guides/"
        li = f'<li><a href="{href}" data-guides data-en="Guides" data-ro="Ghiduri">{label}</a></li>'
        new = GUIDES_LI_RE.sub("", text)
        new, n = FAQ_LI_RE.subn(lambda m: m.group(1) + m.group(2) + "\n" + m.group(1) + li, new, count=2)
        assert n == 2, (page, n)
        new = re.sub(r'styles\.css\?v=[0-9a-z]+', f"styles.css?v={CSS_V}", new)
        new = re.sub(r'animations\.js\?v=[0-9a-z]+', f"animations.js?v={JS_V}", new)
        if new != text:
            page.write_text(new)
    f = ROOT / "404.html"
    f.write_text(re.sub(r'styles\.css\?v=[0-9a-z]+', f"styles.css?v={CSS_V}", f.read_text()))


# ---------- header and footer for guide pages ----------
def site_chrome(lang, current, ct):
    """Header and footer of the support page of en or ro, with root-absolute links. Other
    languages take the English chrome with its labels translated and the EN/RO button removed."""
    src = ROOT / ("ro/support.html" if lang == "ro" else "support.html")
    page = src.read_text()
    prefix = "/ro/" if lang == "ro" else "/"
    parts = []
    for tag in ("header", "footer"):
        block = page[page.index(f"<{tag}>"):page.index(f"</{tag}>") + len(f"</{tag}>")]
        block = block.replace(' aria-current="page"', "")

        def fix(m):
            attr, url = m.group(1), m.group(2)
            if re.match(r"^(https?:|mailto:|tel:|#|/|data:)", url):
                return m.group(0)
            if url.startswith("../") or url.startswith(".././"):
                rest = re.sub(r"^(\.\./|\./)+", "", url)
                return f'{attr}="/{rest}"' if attr == "src" else f'{attr}="{prefix}{rest}"'
            if attr == "src":
                return f'{attr}="/{url}"'
            url = re.sub(r"^(\./|index\.html)", "", url)
            return f'{attr}="{prefix}{url}"'
        block = re.sub(r'\b(href|src)="([^"]*)"', fix, block)
        if lang not in ("en", "ro"):
            tr = I18N[lang].get("chrome", {})
            block = re.sub(r'\s*<li><button id="lang-toggle"[^>]*>[^<]*</button></li>', "", block)
            block = re.sub(r'\sdata-(en|ro)="[^"]*"', "", block)
            block = block.replace('href="/guides/"', f'href="{guide_path(None, lang)}"')

            def text(m):
                raw = m.group(1)
                t = html.unescape(raw.strip())
                return ">" + raw.replace(raw.strip(), esc(tr[t])) + "<" if t in tr else m.group(0)
            block = re.sub(r">([^<>]+)<", text, block)
            block = re.sub(r'\b(alt|aria-label|title)="([^"]*)"',
                           lambda m: f'{m.group(1)}="{esc(tr.get(m.group(2), m.group(2)))}"', block)
        if current and tag == "header":
            gp = guide_path(None, lang)
            block = re.sub(rf'(<a href="{re.escape(gp)}")', r'\1 aria-current="page"', block, count=1)
        # the header App Store button carries this page's own campaign token
        block = re.sub(r"(&ct=)[^&\"]+(?=&mt=8\" class=\"btn-glow nav-get\")", lambda m: m.group(1) + ct, block)
        parts.append(block)
    return parts


# ---------- JSON-LD from the visible page ----------
def howto_from_html(body, url, lang):
    m = re.search(r'<ol class="guide-steps" data-howto="([^"]+)">(.*?)</ol>', body, re.S)
    if not m:
        return None
    steps = []
    for i, li in enumerate(re.findall(r"<li>(.*?)</li>", m.group(2), re.S), 1):
        h = re.search(r"<h3>(.*?)</h3>", li, re.S)
        steps.append({"@type": "HowToStep", "position": i, "name": plain(h.group(1)) if h else f"Step {i}",
                      "text": plain(re.sub(r"<h3>.*?</h3>", "", li, flags=re.S))})
    return {"@type": "HowTo", "@id": url + "#howto", "name": html.unescape(m.group(1)), "inLanguage": lang, "step": steps}


def faq_from_html(body):
    items = re.findall(r'<details class="faq-item">\s*<summary>(.*?)</summary>(.*?)</details>', body, re.S)
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in items]}


# ---------- page parts ----------
def guide_cards(slugs, level, lang):
    u = ui(lang)
    cards = [f'<a class="guide-card" href="{guide_path(s, lang)}"><{level}>{esc(gmeta(s, lang)["h1"])}</{level}>'
             f'<p>{esc(gmeta(s, lang)["card"])}</p><span class="guide-more" aria-hidden="true">{esc(u["read_guide"])}</span></a>'
             for s in slugs]
    return '<div class="guide-cards">\n                ' + "\n                ".join(cards) + "\n            </div>"


def lang_switcher(slug, lang):
    u = ui(lang)
    langs = guide_langs(slug) if slug else guide_langs()
    items = [f'<li><a href="{guide_path(slug, l)}" hreflang="{l}" lang="{l}">{esc(LANG_NAME[l])}</a></li>'
             for l in langs if l != lang]
    if not items:
        return ""
    return (f'<nav class="guide-langs" aria-label="{esc(u["langs_aria"])}"><span>{esc(u["langs_label"])}</span>'
            f'<ul>{"".join(items)}</ul></nav>')


APPLE_SVG = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M18.71 19.5C17.88 20.74 17 21.95 15.66 21.97C14.32 22 13.89 21.18 12.37 21.18C10.84 21.18 10.37 21.95 9.1 22C7.79 22.05 6.8 20.68 5.96 19.47C4.25 17 2.94 12.45 4.7 9.39C5.57 7.87 7.13 6.91 8.82 6.88C10.1 6.86 11.32 7.75 12.11 7.75C12.89 7.75 14.37 6.68 15.92 6.84C16.57 6.87 18.39 7.1 19.56 8.82C19.47 8.88 17.39 10.1 17.41 12.63C17.44 15.65 20.06 16.66 20.09 16.67C20.06 16.74 19.67 18.11 18.71 19.5ZM13 3.5C13.73 2.67 14.94 2.04 15.94 2C16.07 3.17 15.6 4.35 14.9 5.19C14.21 6.04 13.07 6.7 11.95 6.61C11.8 5.46 12.36 4.26 13 3.5Z"/></svg>')


def cta(lang, ct):
    u = ui(lang)
    return f"""
            <section class="guide-cta" aria-labelledby="cta-title">
                <h2 id="cta-title">{u["cta_h2"]}</h2>
                <p>{esc(u["cta_lede"])}</p>
                <a class="btn-glow" href="{store_link(ct)}" rel="noopener">{APPLE_SVG}<span>{esc(u["download"])}</span></a>
                <p class="guide-safety">{esc(u["safety"])}</p>
            </section>"""


def render(lang, title, desc, url, alts, graph, crumbs, article, og_type, current, ct):
    check_meta(title, desc, lang)
    header, footer = site_chrome(lang, current, ct)
    u = ui(lang)
    alt_links = "\n".join(f'    <link rel="alternate" hreflang="{h}" href="{a}">' for h, a in alts)
    others = [LOCALE[l] for l, _ in alts if l not in ("x-default", lang)]
    og_alt = "".join(f'\n    <meta property="og:locale:alternate" content="{o}">' for o in others)
    crumb_items = [{"@type": "ListItem", "position": i + 1, "name": n, "item": c} for i, (n, c) in enumerate(crumbs)]
    graph = graph + [{"@type": "BreadcrumbList", "itemListElement": crumb_items}, ORG]
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")
    crumb_html = "".join(
        f'<li><a href="{c.replace(BASE, "")}">{esc(n)}</a></li>' if i < len(crumbs) - 1 else f'<li aria-current="page">{esc(n)}</li>'
        for i, (n, c) in enumerate(crumbs))
    return f"""<!DOCTYPE html>
<html lang="{lang}" data-lang-fixed="{lang}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="apple-itunes-app" content="app-id={APP_ID}">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="author" content="Visto Apps">
    <meta name="robots" content="index, follow, max-image-preview:large">
    <link rel="canonical" href="{url}">
{alt_links}
    <meta property="og:type" content="{og_type}">
    <meta property="og:site_name" content="Amavi">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{url}">
    <meta property="og:image" content="{BASE}/og-image.jpg">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:image:alt" content="{esc(u["og_alt"])}">
    <meta property="og:locale" content="{LOCALE[lang]}">{og_alt}
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="{BASE}/og-image.jpg">
    <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
    <link rel="icon" type="image/x-icon" href="/favicon.ico">
    <link rel="apple-touch-icon" href="/apple-touch-icon.png">
    <meta name="theme-color" content="#501950" data-scrolled="#1b0b26">
    <meta name="apple-mobile-web-app-title" content="Amavi">
    <link rel="stylesheet" href="/styles.css?v={CSS_V}">
    <script type="application/ld+json">{ld}</script>
    <script src="/animations.js?v={JS_V}" defer></script>
</head>
<body>
    <a href="#main" class="skip-link">{esc(u["skip"])}</a>
    <div class="animated-bg" aria-hidden="true"></div>
    {header}
    <main id="main">
        <article class="legal-page guide">
            <nav class="crumbs" aria-label="{esc(u["crumb_aria"])}"><ol>{crumb_html}</ol></nav>
{article}
        </article>
    </main>
    {footer}
</body>
</html>
"""


def localize_links(body, lang):
    def fix(m):
        slug, rest = m.group(1), m.group(2) or ""
        if slug in GUIDES and has_guide(slug, lang):
            return f'href="{guide_path(slug, lang)}{rest}"'
        return m.group(0)
    body = re.sub(r'href="/guides/([a-z0-9-]+)/(#[^"]*)?"', fix, body)
    if lang == "ro":
        body = re.sub(r'href="/(support|privacy|terms)\.html', r'href="/ro/\1.html', body)
    return body


def build_lang(lang):
    u = ui(lang)
    slugs = ordered(lang)
    home = BASE + home_path(lang)
    updated = f'<p class="last-updated">{esc(u["updated"])} <time datetime="{LASTMOD}">{esc(u["date"])}</time></p>'
    written = []
    for i, slug in enumerate(slugs):
        g = gmeta(slug, lang)
        url = guide_url(slug, lang)
        body = localize_links((SRC / lang / f"{slug}.html").read_text().strip(), lang)
        others = slugs[i + 1:] + slugs[:i]
        ct = f'{GUIDES[slug]["ct"]}-{lang.lower()}'
        related = ""
        if others:
            related = f"""
            <section class="guide-related" aria-labelledby="more-title">
                <h2 id="more-title">{esc(u["more_guides"])}</h2>
            {guide_cards(others, "h3", lang)}
            </section>"""
        article = f"""            <h1>{esc(g["h1"])}</h1>
            {updated}
            {lang_switcher(slug, lang)}
{body}
{cta(lang, ct)}{related}"""
        graph = [{"@type": "Article", "@id": url + "#article", "headline": g["h1"], "description": g["desc"],
                  "inLanguage": lang, "datePublished": LASTMOD, "dateModified": LASTMOD, "mainEntityOfPage": url,
                  "image": BASE + "/og-image.jpg", "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
                  "about": {"@type": "MobileApplication", "name": "Amavi: Period Tracker", "operatingSystem": "iOS",
                            "applicationCategory": "HealthApplication", "installUrl": STORE, "url": BASE + "/"}}]
        howto = howto_from_html(body, url, lang)
        assert howto, (lang, slug, "no guide-steps with data-howto")
        graph.append(howto)
        faq = faq_from_html(body)
        assert faq["mainEntity"], (lang, slug)
        graph.append(faq)
        crumbs = [("Amavi", home), (u["crumb_guides"], guide_url(None, lang)), (g["h1"], url)]
        out = ROOT / guide_path(slug, lang).strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(lang, g["title"], g["desc"], url, alternates(slug), graph, crumbs, article, "article", False, ct))
        written.append(out)

    gi = GUIDES_INDEX if lang == "en" else I18N[lang]["index"]
    url = guide_url(None, lang)
    article = f"""            <h1>{esc(gi["h1"])}</h1>
            {lang_switcher(None, lang)}
            <p class="guide-lede">{esc(gi["lede"])}</p>
            {guide_cards(slugs, "h2", lang)}
{cta(lang, "guides-" + lang.lower())}"""
    graph = [{"@type": "CollectionPage", "@id": url + "#page", "url": url, "name": gi["title"], "inLanguage": lang,
              "publisher": {"@id": ORG_ID},
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": i + 1, "url": guide_url(s, lang), "name": gmeta(s, lang)["h1"]}
                  for i, s in enumerate(slugs)]}}]
    out = ROOT / guide_path(None, lang).strip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(lang, gi["title"], gi["desc"], url, alternates(None), graph,
                          [("Amavi", home), (u["crumb_guides"], url)], article, "website", True, "guides-" + lang.lower()))
    written.append(out)
    return written


# ---------- home teaser, sitemap, llms.txt ----------
def home_teaser(lang):
    h = EN_HOME if lang == "en" else I18N[lang]["home_section"]
    slugs = ordered(lang)
    return f"""<!--guides:start-->
        <section id="guides" class="guides-teaser" aria-labelledby="guides-title">
            <div class="container">
                <span class="section-label">{esc(h["eyebrow"])}</span>
                <h2 id="guides-title">{h["h2"]}</h2>
                <p class="guides-intro">{esc(h["lede"])}</p>
            {guide_cards(slugs, "h3", lang)}
                <p class="guides-all"><a href="{guide_path(None, lang)}">{esc(h["all"])}</a></p>
            </div>
        </section>
        <!--guides:end-->
"""


def patch_home(lang):
    f = ROOT / ("ro/index.html" if lang == "ro" else "index.html")
    text = f.read_text()
    text = re.sub(r"<!--guides:start-->.*?<!--guides:end-->\n?\s*", "", text, flags=re.S)
    i = text.index('<section class="faq" id="faq"')
    line_start = text.rindex("\n", 0, i) + 1
    text = text[:line_start] + "        " + home_teaser(lang) + "        " + text[line_start:].lstrip(" ")
    f.write_text(text)


def patch_sitemap():
    f = ROOT / "sitemap.xml"
    text = f.read_text()
    text = re.sub(r"\s*<url>\s*<loc>[^<]*/(?:guides|ghiduri)/[^<]*</loc>.*?</url>", "", text, flags=re.S)
    rows = []
    for slug in [None] + list(GUIDES):
        alts = alternates(slug)
        for lang, url in alts[:-1]:
            rows.append("  <url>\n    <loc>" + url + "</loc>\n    <lastmod>" + LASTMOD + "</lastmod>\n" +
                        "".join(f'    <xhtml:link rel="alternate" hreflang="{h}" href="{u}"/>\n' for h, u in alts) + "  </url>")
    text = text.replace("</urlset>", "\n".join(rows) + "\n</urlset>")
    f.write_text(text)


def patch_llms():
    f = ROOT / "llms.txt"
    text = re.sub(r"\n## Guides\n.*?(?=\n## |\Z)", "", f.read_text(), flags=re.S).rstrip("\n") + "\n"
    lines = ["", "## Guides", f"- [Guides index (English)]({guide_url(None, 'en')})"]
    lines += [f"- [{GUIDES[s]['h1']}]({guide_url(s, 'en')})" for s in GUIDES]
    for lang in guide_langs()[1:]:
        gi = I18N[lang]["index"]
        lines.append(f"- [{gi['h1']} ({LANG_NAME[lang]})]({guide_url(None, lang)})")
        lines += [f"  - [{gmeta(s, lang)['h1']}]({guide_url(s, lang)})" for s in ordered(lang)]
    f.write_text(text + "\n".join(lines) + "\n")


def main():
    for slug, g in GUIDES.items():
        check_meta(g["title"], g["desc"], "en")
    cts = [g["ct"] for g in GUIDES.values()]
    assert len(set(cts)) == len(cts)
    patch_site_pages()
    written = []
    for lang in guide_langs():
        written += build_lang(lang)
    for lang in ("en", "ro"):
        if lang in guide_langs():
            patch_home(lang)
    patch_sitemap()
    patch_llms()
    print("wrote", len(written), "guide pages:", ", ".join(guide_langs()))


if __name__ == "__main__":
    main()
