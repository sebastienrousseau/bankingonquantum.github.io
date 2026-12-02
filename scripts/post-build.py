import os, glob, re, json, shutil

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
# Pages kept out of search: the 404 page, the form thank-you page and the
# old URLs that Cloudflare 301-redirects (platform, solutions, pricing).
NOINDEX_DIRS = (NOT_FOUND_DIR, "thanks", "platform", "solutions", "pricing")
# Generator outputs not to publish: _headers would add a CSP that blocks the
# jsdelivr and Formspree hosts the pages use (the zone sets security headers),
# and the site has no news articles for a Google News sitemap.
DROPPED_OUTPUTS = ("_headers", "news-sitemap.xml")
SECURITY_TXT = """Canonical: https://bankingonquantum.com/.well-known/security.txt
Contact: mailto:sebastian.rousseau@gmail.com
Expires: 2027-10-30T23:59:59Z
Policy: https://sebastienrousseau.com/about/#security
Preferred-Languages: en
"""
ROBOTS_META = re.compile(r'<meta name="robots" content="[^"]*">')
CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)">')
INDEX_HREF = re.compile(r'href="((?:' + re.escape(BASE_URL) + r')?/(?:[^"#?]*/)?)index\.html')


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
    entry = "  <url>\n    <loc>{}</loc>\n    <lastmod>2026-09-01</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.8</priority>\n  </url>\n"
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += "".join(entry.format(p) for p in sorted(pages)) + "</urlset>\n"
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
        content = content.replace('<link rel="alternate" href="" hreflang="en" />', f'<link rel="alternate" href="{url}" hreflang="en" />')
    return content


def fix_html(html_file):
    with open(html_file, "r", encoding="utf-8") as f:
        content = f.read()
    content = unwrap_code_blocks(replace_dev_hosts(content))
    content = re.sub(r' \| Banking On Quantum</h1>', '</h1>', content)
    content = fix_page_urls(content)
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
        targets = [page] + ([os.path.join(base_path, "404.html")] if name == NOT_FOUND_DIR else [])
        for target in targets:
            with open(target, "w", encoding="utf-8") as f:
                f.write(content)


def drop_outputs(base_path):
    """Remove DROPPED_OUTPUTS wherever the generator wrote them (it puts a
    news-sitemap.xml in every page directory as well as at the root)."""
    for root, _dirs, files in os.walk(base_path):
        for name in DROPPED_OUTPUTS:
            if name in files:
                os.remove(os.path.join(root, name))


def fix_output(base_path):
    if not os.path.exists(base_path):
        return
    for html_file in glob.glob(f"{base_path}/**/*.html", recursive=True):
        fix_html(html_file)
    fix_feeds(base_path)
    mark_noindex(base_path)
    drop_outputs(base_path)


def post_build():
    if os.path.exists("favicon.ico"):
        shutil.copy("favicon.ico", os.path.join(OUTPUT_DIR, "favicon.ico"))
        shutil.copy("favicon.ico", os.path.join(DOCS_DIR, "favicon.ico"))
    write_clock()
    count = write_sitemap()
    write_llms_txt()
    write_robots()
    write_each("security.txt", SECURITY_TXT)
    for base_path in [OUTPUT_DIR, DOCS_DIR]:
        fix_output(base_path)
    write_each("CNAME", "bankingonquantum.com\n")
    print(f"Post-build optimization and full sitemap generated ({count} URLs).")


if __name__ == "__main__":
    post_build()
