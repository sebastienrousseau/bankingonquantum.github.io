import datetime
import glob
import html
import json
import os
import re
import shutil
import subprocess

OUTPUT_DIR = "public"
DOCS_DIR = "docs"
BASE_URL = "https://bankingonquantum.com"
DEV_HOSTS = ("http://127.0.0.1:8000", "http://localhost:8000")

CLOCK_DATA = {
    "title": "Banking On Quantum Deadline Tracker",
    "last_verified": "2026-09-01",
    "deadlines": [
        {"date": "2026-01-31", "jurisdiction": "Israel", "title": "Bank of Israel Directive: PQC Roadmaps submitted", "binding": True, "source": "https://www.boi.org.il"},
        {"date": "2026-01-12", "jurisdiction": "G7 Nations", "title": "G7 Cyber Expert Group Roadmap published", "binding": False, "source": "https://home.treasury.gov/news/press-releases/sb0355"},
        {"date": "2026-07-31", "jurisdiction": "Hong Kong", "title": "HKMA Quantum Preparedness Index Baseline (2.3/10)", "binding": False, "source": "https://www.hkma.gov.hk"},
        {"date": "2026-09-21", "jurisdiction": "NIST CMVP", "title": "FIPS 140-2 modules to Historical List", "binding": True, "source": "https://csrc.nist.gov/projects/fips-140-3-transition-effort"},
        {"date": "2026-12-31", "jurisdiction": "European Union", "title": "Member-state PQC migration strategies & pilots", "binding": False, "source": "https://digital-strategy.ec.europa.eu/en/library/commission-recommendation-post-quantum-cryptography"},
        {"date": "2028-12-31", "jurisdiction": "United Kingdom", "title": "NCSC Cryptographic Discovery Milestone", "binding": False, "source": "https://www.ncsc.gov.uk/guidance/pqc-migration-timelines"},
        {"date": "2029-12-31", "jurisdiction": "Google", "title": "100% internal PQC encryption target", "binding": False, "source": "https://security.googleblog.com"},
        {"date": "2030-12-31", "jurisdiction": "United States", "title": "Executive Order 14412: High-Value Assets Key Establishment Migration", "binding": True, "source": "https://www.whitehouse.gov/presidential-actions/2026/06/securing-the-nation-against-advanced-cryptographic-attacks/"},
        {"date": "2030-12-31", "jurisdiction": "United States", "title": "Federal Contractors FIPS PQC Compliance", "binding": True, "source": "https://www.whitehouse.gov/wp-content/uploads/2026/06/M-26-15-Execution-of-the-Migration-to-Post-Quantum-Cryptography.pdf"},
        {"date": "2030-12-31", "jurisdiction": "European Union", "title": "High-risk critical financial infrastructure PQC transition target", "binding": False, "source": "https://digital-strategy.ec.europa.eu"},
        {"date": "2031-12-31", "jurisdiction": "United States", "title": "Executive Order 14412: High-Value Assets Digital Signatures Complete", "binding": True, "source": "https://www.whitehouse.gov/wp-content/uploads/2026/06/M-26-15-Execution-of-the-Migration-to-Post-Quantum-Cryptography.pdf"},
        {"date": "2031-12-31", "jurisdiction": "United Kingdom", "title": "NCSC High-Priority Infrastructure Transition Milestone", "binding": False, "source": "https://www.ncsc.gov.uk"},
        {"date": "2035-12-31", "jurisdiction": "G7 Cyber Expert Group", "title": "Target deprecation horizon for legacy asymmetric algorithms (RSA/ECC)", "binding": False, "source": "https://home.treasury.gov/news/press-releases/sb0355"}
    ]
}

# (label, directory path) pairs for llms.txt; each is served at BASE_URL + path.
LLMS_PAGES = [
    ("Banks & Infrastructure", "/banks/"),
    ("PQC Architecture & CBOM", "/banks/secure/"),
    ("Quantum Algorithms & Trading", "/banks/compute/"),
    ("Regulatory Matrix", "/banks/comply/"),
    ("Fintech Due Diligence", "/fintech/"),
    ("Board & Risk Committees", "/boards/"),
    ("Deadline Tracker (HTML)", "/clock/"),
    ("Deadline Tracker (JSON)", "/api/clock.json"),
    ("Resilience Index Scorecard", "/scorecard/"),
    ("Signed Research Papers", "/research/"),
    ("Open Source Toolkit (KyberLib, hsh)", "/toolkit/"),
    ("Vendor Landscape Map", "/vendors/"),
    ("Case Studies (HSBC, JPMorgan, BIS)", "/case-studies/"),
    ("Technical Advisory", "/services/"),
    ("Security Posture & Trust", "/trust/"),
    ("About Sebastien Rousseau", "/about/"),
    ("The Quantum-Safe Briefing", "/newsletter/"),
]

NOT_FOUND_DIR = "404"
# Date every page carries in its front matter; the sitemap uses it as lastmod
# and the feeds as the publication date the generator leaves empty.
SITE_DATE = "2026-09-01"
# Pages kept out of search: the 404 page, the form thank-you page and the
# old URLs that Cloudflare 301-redirects (platform, solutions, pricing).
NOINDEX_DIRS = (NOT_FOUND_DIR, "thanks", "platform", "solutions", "pricing")
# Generator outputs not to publish: _headers would add a CSP that blocks the
# jsdelivr and Formspree hosts the pages use (the zone sets security headers),
# and the site has no news articles for a Google News sitemap.
DROPPED_OUTPUTS = ("_headers", "news-sitemap.xml")
# Kept at the root only: the copies in each page directory are an empty
# urlset and a one-item feed that nothing links to.
ROOT_ONLY_OUTPUTS = ("sitemap.xml", "rss.xml")
SECURITY_TXT = """Canonical: https://bankingonquantum.com/.well-known/security.txt
Contact: https://github.com/sebastienrousseau/bankingonquantum.github.io/security/advisories/new
Expires: 2027-10-30T23:59:59Z
Policy: https://sebastienrousseau.com/about/#security
Preferred-Languages: en
"""
# IndexNow key (https://www.indexnow.org): public by design, served at
# /<key>.txt so search engines can verify scripts/indexnow.py's submissions.
INDEXNOW_KEY = "a4817d2f50ffb1747d57f56a9a33f39c"
ROBOTS_META = re.compile(r'<meta name="robots" content="[^"]*">')
CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)">')
BARE_AMPERSAND = re.compile(r"&(?!(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);)")
PAGE_URL_TAGS = re.compile(
    r'<link rel="(?:canonical|alternate)" href="[^"]*"(?: hreflang="[^"]*")? ?/?>'
    r'|<meta property="og:url" content="[^"]*">'
)
POSTS_DIR = "_posts"
LAYOUTS_DIR = "_layouts"
SITE_NAME_SUFFIX = " | Banking On Quantum"
# Long-form pages that Ahrefs and Google read as articles.
ARTICLE_DIRS = ("made-with-ssg", "fintech", "scorecard", "banks/secure", "banks/comply", "banks/compute")
FAQ_DIR = "faqs"
AUTHOR_URLS = {"Sebastien Rousseau": "https://sebastienrousseau.com/"}
PUBLISHER = {"@type": "Organization", "@id": BASE_URL + "/#organization", "name": "Banking On Quantum", "url": BASE_URL + "/"}
FRONT_MATTER_LINE = re.compile(r'^(\w+): "(.*)"$', re.MULTILINE)
LD_JSON = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.DOTALL)
FAQ_ITEM = re.compile(r'<span class="apple-faq-question">(.*?)</span>.*?<div class="apple-faq-body">(.*?)</div>\s*</details>', re.DOTALL)
OG_IMAGE = re.compile(r'<meta property="og:image" content="([^"]+)">')
HTML_TAG = re.compile(r"<[^>]+>")
# Front matter and dates of each page, keyed by its directory ("" is the homepage).
PAGES = {}
INDEX_HREF = re.compile(r'href="((?:' + re.escape(BASE_URL) + r')?/(?:[^"#?]*/)?)index\.html')


def _last_changed(paths):
    """Date the paths last changed: today if uncommitted, else their last commit."""
    def git(*args):
        result = subprocess.run(["git", *args, "--", *paths], capture_output=True, text=True, check=False)
        return result.stdout.strip()
    if git("status", "--porcelain"):
        return datetime.date.today().isoformat()
    return git("log", "-1", "--format=%as") or SITE_DATE


def load_pages():
    """Read each page's front matter; date it from the source and its layout."""
    for root, _dirs, files in os.walk(POSTS_DIR):
        for name in (f for f in files if f.endswith(".md")):
            source = os.path.join(root, name)
            rel = os.path.relpath(source, POSTS_DIR)[:-3].replace(os.sep, "/")
            with open(source, "r", encoding="utf-8") as f:
                page = dict(FRONT_MATTER_LINE.findall(f.read().split("\n---", 1)[0]))
            layout = os.path.join(LAYOUTS_DIR, page.get("layout", "page") + ".html")
            page["dir"] = "" if rel == "index" else rel
            page["published"] = page.get("date", SITE_DATE)
            page["modified"] = max(page["published"], _last_changed([source, layout]))
            PAGES[page["dir"]] = page


def _page_for_url(url):
    path = url[len(BASE_URL):].strip("/") if url.startswith(BASE_URL) else None
    return PAGES.get(path, {}) if path is not None else {}


def _latest_date():
    return max((p["modified"] for p in PAGES.values()), default=SITE_DATE)


def _plain_text(fragment):
    return " ".join(html.unescape(HTML_TAG.sub(" ", fragment)).split())


def _fix_breadcrumbs(node):
    """Point breadcrumb items at canonical URLs and name them by page title."""
    for item in node.get("itemListElement", []):
        link = item.get("item", "")
        if link.startswith(BASE_URL) and not link.endswith("/"):
            item["item"] = link = link + "/"
        title = _page_for_url(link).get("title")
        if title and link != BASE_URL + "/":
            item["name"] = title.removesuffix(SITE_NAME_SUFFIX)


def _type_page_node(node, page, url, content):
    """Make long-form pages Articles and the FAQ page an FAQPage."""
    if page["dir"] in ARTICLE_DIRS:
        node["@type"] = "Article"
        node["headline"] = node.get("name", page.get("title", "")).removesuffix(SITE_NAME_SUFFIX)[:110]
        node["mainEntityOfPage"] = url
        image = OG_IMAGE.search(content)
        if image:
            node["image"] = image.group(1)
    elif page["dir"] == FAQ_DIR:
        node["@type"] = "FAQPage"
        node["mainEntity"] = [
            {"@type": "Question", "name": _plain_text(q), "acceptedAnswer": {"@type": "Answer", "text": _plain_text(a)}}
            for q, a in FAQ_ITEM.findall(content)
        ]


def _fix_ld_node(node, page, url, content, in_graph):
    if node.get("@type") == "BreadcrumbList":
        _fix_breadcrumbs(node)
    if node.get("@type") not in ("WebPage", "Article"):
        return
    # Google reads a bare date as invalid; give midnight UTC.
    node["datePublished"] = page["published"] + "T00:00:00+00:00"
    node["dateModified"] = page["modified"] + "T00:00:00+00:00"
    author = node.get("author")
    if isinstance(author, dict) and author.get("name") in AUTHOR_URLS:
        author.setdefault("url", AUTHOR_URLS[author["name"]])
    if in_graph:
        return
    # The generator writes the /index.html URL and the title run into the description.
    node["url"] = url
    node["description"] = page.get("description", node.get("description", ""))
    node["publisher"] = PUBLISHER
    _type_page_node(node, page, url, content)


def fix_structured_data(content, directory):
    """Rewrite a page's JSON-LD with its canonical URL, dates and type."""
    page = PAGES.get(directory)
    canonical = CANONICAL.search(content)
    if page is None or canonical is None:
        return content

    def rewrite(match):
        data = json.loads(match.group(2))
        in_graph = "@graph" in data
        for node in data["@graph"] if in_graph else [data]:
            _fix_ld_node(node, page, canonical.group(1), content, in_graph)
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        return match.group(1) + text + match.group(3)

    return LD_JSON.sub(rewrite, content)


def write_each(name, text, dirs=(OUTPUT_DIR, DOCS_DIR)):
    for d in dirs:
        if os.path.isdir(d):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)


def write_clock():
    for d in [OUTPUT_DIR, DOCS_DIR]:
        api_dir = os.path.join(d, "api")
        os.makedirs(api_dir, exist_ok=True)
        with open(os.path.join(api_dir, "clock.json"), "w", encoding="utf-8") as f:
            json.dump(CLOCK_DATA, f, indent=2)


def page_url(rel_path):
    """Public URL of a built page: its directory, as the canonical tags use."""
    directory = os.path.dirname(rel_path).replace(os.sep, "/")
    return f"{BASE_URL}/{directory}/" if directory else f"{BASE_URL}/"


def write_sitemap():
    """List every indexable page once, by its canonical directory URL."""
    pages = set()
    for root, _dirs, files in os.walk(OUTPUT_DIR):
        for f in files:
            rel_path = os.path.relpath(os.path.join(root, f), OUTPUT_DIR)
            if f == "index.html" and rel_path.split(os.sep)[0] not in NOINDEX_DIRS:
                pages.add(page_url(rel_path))
    entry = "  <url>\n    <loc>{}</loc>\n    <lastmod>{}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.8</priority>\n  </url>\n"
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += "".join(entry.format(p, _page_for_url(p).get("modified", SITE_DATE)) for p in sorted(pages))
    xml += "</urlset>\n"
    write_each("sitemap.xml", xml)
    return len(pages)


def write_llms_txt():
    lines = [
        "# Banking On Quantum",
        "> The independent reference desk for quantum-era finance: regulatory clock, readiness index, and open-source cryptography for banks, payment infrastructures and fintechs.",
        "",
        "## Core Documentation & Resources",
        f"- Homepage: {BASE_URL}/",
    ]
    lines += [f"- {label}: {BASE_URL}{path}" for label, path in LLMS_PAGES]
    write_each("llms.txt", "\n".join(lines) + "\n")


def write_robots():
    write_each("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")


def replace_dev_hosts(text):
    for host in DEV_HOSTS:
        text = text.replace(host, BASE_URL)
    return text


def unwrap_code_blocks(content):
    """Strip pre/code wrappers the generator puts around raw HTML."""
    content = re.sub(r'<pre><code><span class="text plain">(.*?)</span></code></pre>', r'\1', content, flags=re.DOTALL)
    content = re.sub(r'<pre><code class="language-html">(.*?)</code></pre>', r'\1', content, flags=re.DOTALL)
    content = re.sub(r'<pre><code>(.*?)</code></pre>', lambda m: m.group(1) if ('<div' in m.group(1) or '<section' in m.group(1) or '<details' in m.group(1) or '<table' in m.group(1)) else m.group(0), content, flags=re.DOTALL)
    if "&lt;details" in content or "&lt;section" in content or "&lt;div" in content:
        for ent, val in [("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&#x27;", "'")]:
            content = content.replace(ent, val)
    return content


def fix_page_urls(content):
    """Point internal links, og:url and hreflang at the canonical URL."""
    content = INDEX_HREF.sub(r'href="\1', content)
    canonical = CANONICAL.search(content)
    if canonical:
        url = canonical.group(1)
        content = content.replace('<meta property="og:url" content="">', f'<meta property="og:url" content="{url}">')
        content = content.replace(
            '<link rel="alternate" href="" hreflang="en" />',
            f'<link rel="alternate" href="{url}" hreflang="en" />'
            f'<link rel="alternate" href="{url}" hreflang="x-default" />',
        )
    return content


def fix_html(html_file, base_path):
    with open(html_file, "r", encoding="utf-8") as f:
        content = f.read()
    content = unwrap_code_blocks(replace_dev_hosts(content))
    content = re.sub(r' \| Banking On Quantum</h1>', '</h1>', content)
    content = fix_page_urls(content)
    rel_path = os.path.relpath(html_file, base_path)
    if os.path.basename(rel_path) == "index.html":
        content = fix_structured_data(content, os.path.dirname(rel_path).replace(os.sep, "/"))
    with open(html_file, "w", encoding="utf-8") as f:
        f.write(content)


def fix_feeds(base_path):
    """Feeds and API files carry the dev server host; publish the real one."""
    for pattern in ("*.xml", "*.json", "*.txt"):
        for path in glob.glob(f"{base_path}/**/{pattern}", recursive=True):
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            fixed = replace_dev_hosts(text)
            if fixed != text:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(fixed)


def mark_noindex(base_path):
    """Keep NOINDEX_DIRS out of search; serve the 404 page at the root 404.html."""
    for name in NOINDEX_DIRS:
        page = os.path.join(base_path, name, "index.html")
        if not os.path.exists(page):
            continue
        with open(page, "r", encoding="utf-8") as f:
            content = ROBOTS_META.sub('<meta name="robots" content="noindex, follow">', f.read())
        if name == NOT_FOUND_DIR:
            # Served for any missing URL: it names no URL of its own.
            content = PAGE_URL_TAGS.sub("", content)
            page = os.path.join(base_path, "404.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(content)


def _is_noindex(url):
    path = url[len(BASE_URL):].strip("/") if url.startswith(BASE_URL) else ""
    return path.split("/")[0] in NOINDEX_DIRS if path else False


def _rfc822(day):
    return datetime.date.fromisoformat(day).strftime("%a, %d %b %Y 00:00:00 GMT")


def _date_feed_item(text, page):
    """Fill a feed item's empty dates from its page; fall back to SITE_DATE."""
    published = page.get("published", SITE_DATE)
    modified = page.get("modified", published)
    text = text.replace("<pubDate></pubDate>", f"<pubDate>{_rfc822(published)}</pubDate>")
    text = text.replace("<updated></updated>", f"<updated>{modified}T00:00:00Z</updated>")
    return text.replace("<published></published>", f"<published>{published}T00:00:00Z</published>")


def _prune_xml_feed(text, item_tag, link_re):
    """Drop feed items for NOINDEX_DIRS pages and fill the empty dates."""
    def keep(match):
        link = re.search(link_re, match.group(0))
        if link and _is_noindex(link.group(1)):
            return ""
        return _date_feed_item(match.group(0), _page_for_url(link.group(1)) if link else {})
    text = re.sub(rf"\s*<{item_tag}>.*?</{item_tag}>", keep, text, flags=re.DOTALL)
    # The generator leaves a bare "&" in titles, which no XML parser accepts.
    text = BARE_AMPERSAND.sub("&amp;", text)
    return _date_feed_item(text, {"published": _latest_date(), "modified": _latest_date()})


def _prune_json_feed(text):
    feed = json.loads(text)
    feed["items"] = [i for i in feed.get("items", []) if not _is_noindex(i.get("url", ""))]
    for item in feed["items"]:
        page = _page_for_url(item.get("url", ""))
        dates = {"date_published": page.get("published", SITE_DATE), "date_modified": page.get("modified", SITE_DATE)}
        for key, day in dates.items():
            if not item.get(key):
                item[key] = f"{day}T00:00:00Z"
    return json.dumps(feed, indent=2, ensure_ascii=False) + "\n"


def prune_feeds(base_path):
    """Feeds list every page with empty dates; keep indexable pages, dated."""
    rewriters = {
        "rss.xml": lambda t: _prune_xml_feed(t, "item", r"<link>([^<]+)</link>"),
        "atom.xml": lambda t: _prune_xml_feed(t, "entry", r'<link href="([^"]+)"'),
        "feed.json": _prune_json_feed,
    }
    for name, rewrite in rewriters.items():
        path = os.path.join(base_path, name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                text = rewrite(f.read())
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)


def drop_not_found_dir(base_path):
    """Serve the 404 page only as the root 404.html, so /404/ is a real 404
    rather than a 200 page Google reports as a soft 404."""
    directory = os.path.join(base_path, NOT_FOUND_DIR)
    if os.path.exists(os.path.join(base_path, "404.html")) and os.path.isdir(directory):
        shutil.rmtree(directory)


def drop_outputs(base_path):
    """Remove DROPPED_OUTPUTS wherever the generator wrote them, and the
    per-directory copies of ROOT_ONLY_OUTPUTS (it writes all of them into
    every page directory as well as at the root)."""
    for root, _dirs, files in os.walk(base_path):
        nested = os.path.abspath(root) != os.path.abspath(base_path)
        names = DROPPED_OUTPUTS + (ROOT_ONLY_OUTPUTS if nested else ())
        for name in set(names) & set(files):
            os.remove(os.path.join(root, name))


def fix_output(base_path):
    if not os.path.exists(base_path):
        return
    for html_file in glob.glob(f"{base_path}/**/*.html", recursive=True):
        fix_html(html_file, base_path)
    fix_feeds(base_path)
    mark_noindex(base_path)
    prune_feeds(base_path)
    drop_not_found_dir(base_path)
    drop_outputs(base_path)


def post_build():
    if os.path.exists("favicon.ico"):
        shutil.copy("favicon.ico", os.path.join(OUTPUT_DIR, "favicon.ico"))
        shutil.copy("favicon.ico", os.path.join(DOCS_DIR, "favicon.ico"))
    load_pages()
    write_clock()
    count = write_sitemap()
    write_llms_txt()
    write_robots()
    write_each("security.txt", SECURITY_TXT)
    write_each(INDEXNOW_KEY + ".txt", INDEXNOW_KEY)
    for base_path in [OUTPUT_DIR, DOCS_DIR]:
        fix_output(base_path)
    write_each("CNAME", "bankingonquantum.com\n")
    print(f"Post-build optimization and full sitemap generated ({count} URLs).")


if __name__ == "__main__":
    post_build()
