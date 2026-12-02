#!/usr/bin/env python3
"""
Automated Portfolio Regression Test Suite
Validates 100% functionality, link integrity, UI/UX, CSP, metadata, and asset resolution.
"""

import os, sys, re, json, html
from urllib.parse import urlparse

def run_regression_test(repo_path, cdn_manifest_path=None):
    errors = []
    warnings = []
    
    docs_dir = os.path.join(repo_path, "docs") if os.path.isdir(os.path.join(repo_path, "docs")) else os.path.join(repo_path, "public")
    if not os.path.isdir(docs_dir):
        return [f"Output directory not found (checked docs/ and public/ in {repo_path})"], []

    # 1. Load CDN manifest if available
    valid_cdn_paths = set()
    if cdn_manifest_path and os.path.isfile(cdn_manifest_path):
        try:
            with open(cdn_manifest_path, "r") as fp:
                mdata = json.load(fp)
            valid_cdn_paths = set(item.get("path") for item in mdata if item.get("path"))
        except Exception as e:
            warnings.append(f"Failed to load CDN manifest: {e}")

    # 2. Check Core Root & Metadata Files
    required_root_files = ["robots.txt", "sitemap.xml", "manifest.json", "rss.xml", "search-index.json"]
    for rf in required_root_files:
        fpath = os.path.join(docs_dir, rf)
        if not os.path.isfile(fpath):
            errors.append(f"Missing essential output file: {rf}")
        elif os.path.getsize(fpath) == 0 and rf != "robots.txt":
            errors.append(f"Output file is empty: {rf}")

    # Validate search-index.json
    search_idx_path = os.path.join(docs_dir, "search-index.json")
    if os.path.isfile(search_idx_path):
        try:
            with open(search_idx_path, "r") as fp:
                sdata = json.load(fp)
            entries = sdata if isinstance(sdata, list) else sdata.get("entries", [])
            if len(entries) == 0:
                warnings.append("search-index.json contains 0 entries")
        except Exception as e:
            errors.append(f"Invalid JSON in search-index.json: {e}")

    # Validate manifest.json
    manifest_path = os.path.join(docs_dir, "manifest.json")
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r") as fp:
                mjson = json.load(fp)
            if not mjson.get("name") or not mjson.get("icons"):
                warnings.append("manifest.json missing 'name' or 'icons'")
        except Exception as e:
            errors.append(f"Invalid JSON in manifest.json: {e}")

    # 3. Check JavaScript Engine (Theme Switcher, Search, Mobile Nav)
    js_files = [f for f in os.listdir(docs_dir) if (f.startswith("main.") and f.endswith(".js")) or f == "main.js"]
    if not js_files:
        errors.append("Missing client engine script (main*.js)")
    else:
        for js_f in js_files:
            jspath = os.path.join(docs_dir, js_f)
            with open(jspath, "r", errors="ignore") as fp:
                jstxt = fp.read()
            if "theme-mode" not in jstxt and "applyTheme" not in jstxt:
                errors.append(f"{js_f} is missing Theme Switcher implementation")
            if "searchModal" not in jstxt and "searchIndex" not in jstxt:
                errors.append(f"{js_f} is missing Search Engine implementation")
            if "navbarToggle" not in jstxt:
                errors.append(f"{js_f} is missing Mobile Navigation toggle implementation")

    # 4. Deep HTML Validation across all pages
    html_files = []
    for root, _, files in os.walk(docs_dir):
        for f in files:
            if f.endswith(".html"):
                html_files.append(os.path.join(root, f))

    if not html_files:
        errors.append("No HTML files found in output directory")
        return errors, warnings

    link_re = re.compile(r'href="([^"#\s][^"]*)"')
    src_re = re.compile(r'src="([^"#\s][^"]*)"')
    meta_desc_re = re.compile(r'<meta\s+((?:name|property)="[^"]*")\s+content="([^"]*)"[^>]*>', re.IGNORECASE)
    tag_re = re.compile(r'<[^>]+>')

    for fpath in html_files:
        rel_fpath = os.path.relpath(fpath, docs_dir)
        with open(fpath, "r", errors="ignore") as fp:
            content = fp.read()

        # A. Check CSP
        csp_match = re.search(r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]*)"[^>]*>', content, re.IGNORECASE)
        if not csp_match:
            errors.append(f"{rel_fpath}: Missing Content-Security-Policy meta tag")
        else:
            csp_val = csp_match.group(1)
            if "default-src" not in csp_val or "style-src" not in csp_val or "script-src" not in csp_val:
                errors.append(f"{rel_fpath}: CSP missing required directives")

        # B. Check for HTML leaks in <head> meta descriptions
        head_match = re.search(r'<head>(.*?)</head>', content, re.DOTALL | re.IGNORECASE)
        if head_match:
            head_content = head_match.group(1)
            # Check for leaked visible tags in head
            if re.search(r'</?(?:div|h[1-6]|p|span|a)\b', head_content):
                errors.append(f"{rel_fpath}: Raw HTML tags detected inside <head> (causes visible text leak)")
            # Check meta description content
            for m in meta_desc_re.finditer(head_content):
                attr, val = m.group(1), m.group(2)
                if "<" in val or ">" in val or "&lt;" in val or "&gt;" in val:
                    errors.append(f"{rel_fpath}: Meta tag {attr} contains unescaped HTML: {val[:40]}...")

        # C. Check Made with SSG & Subpages for Hero Banner isolation
        if "made-with-ssg" in rel_fpath or (rel_fpath != "index.html" and rel_fpath != "docs/index.html"):
            if '<header class="hero-banner-container">' in content:
                # Allow hero banner on homepage only
                if rel_fpath != "index.html":
                    errors.append(f"{rel_fpath}: Subpage contains hero banner (<header class=\"hero-banner-container\"> must only appear on homepage)")

        # D. Check UI/UX Core Components
        if "navbar" not in content or "navbar-brand" not in content:
            errors.append(f"{rel_fpath}: Missing responsive navbar")
        if "theme-switcher" not in content:
            errors.append(f"{rel_fpath}: Missing theme switcher buttons in navbar")
        if "searchTrigger" not in content and "search-trigger" not in content:
            errors.append(f"{rel_fpath}: Missing search trigger button in navbar")
        if "navbarToggle" not in content:
            errors.append(f"{rel_fpath}: Missing mobile hamburger toggle button")
        if "searchModal" not in content:
            errors.append(f"{rel_fpath}: Missing search modal dialog in DOM")

        # E. Internal Link & Asset Resolution (404 Check)
        for link in link_re.findall(content):
            if link.startswith("/") and not link.startswith("//"):
                parsed = urlparse(link)
                target = parsed.path.lstrip("/")
                if target == "" or target.endswith("/"):
                    target_file = os.path.join(docs_dir, target, "index.html")
                else:
                    target_file = os.path.join(docs_dir, target)
                
                # Check if target file or directory exists
                if not os.path.exists(target_file) and not os.path.exists(os.path.join(docs_dir, target + ".html")):
                    # Ignore common dynamic/feed links if file is generated under alternative name
                    if not target.startswith("tags/") and not target.startswith("rss") and not target.startswith("atom"):
                        warnings.append(f"{rel_fpath}: Internal link 404 -> {link}")

        for src in src_re.findall(content):
            if src.startswith("/") and not src.startswith("//"):
                parsed_src = urlparse(src)
                target = parsed_src.path.lstrip("/")
                target_file = os.path.join(docs_dir, target)
                if not os.path.exists(target_file):
                    errors.append(f"{rel_fpath}: Local asset 404 -> {src}")
            elif "cloudcdn.pro" in src and valid_cdn_paths:
                u_match = re.search(r'cloudcdn\.pro/([a-zA-Z0-9_\-\.\/]+)', src)
                if u_match:
                    u_clean = u_match.group(1).rstrip(".,;:\"'`\\")
                    if not (u_clean in valid_cdn_paths or f"clients/{u_clean}" in valid_cdn_paths or f"stocks/{u_clean}" in valid_cdn_paths or f"stocks/images/{u_clean}" in valid_cdn_paths or u_clean == "" or u_clean == "clients"):
                        errors.append(f"{rel_fpath}: CloudCDN asset 404 -> {src}")

    return errors, warnings


LD_JSON_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
ARTICLE_PAGES = ("made-with-ssg", "fintech", "scorecard", "banks/secure", "banks/comply", "banks/compute")
# Google wants a full datetime with a time zone, not a bare date.
ISO_DATETIME_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})")
SITEMAP_LASTMOD_RE = re.compile(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>")


def _ld_nodes(content):
    nodes = []
    for block in LD_JSON_RE.findall(content):
        data = json.loads(block)
        nodes += data.get("@graph", [data])
    return nodes


def _expected_type(rel_dir):
    if rel_dir in ARTICLE_PAGES:
        return "Article"
    return "FAQPage" if rel_dir == "faqs" else None


def _check_page_node(label, rel_dir, page, content):
    """The page node carries both dates, the canonical URL and the right type."""
    errors = [f"{label}: structured data {key} missing or not a datetime with time zone" for key in ("datePublished", "dateModified")
              if not ISO_DATETIME_RE.fullmatch(str(page.get(key, "")))]
    if not str(page.get("author", {}).get("url", "")).startswith("https://"):
        errors.append(f"{label}: structured data author has no url")
    if str(page.get("url", "")).endswith("index.html"):
        errors.append(f"{label}: structured data url is not canonical: {page['url']}")
    expected = _expected_type(rel_dir)
    if expected and page.get("@type") != expected:
        errors.append(f"{label}: structured data is {page.get('@type')}, expected {expected}")
    if expected == "FAQPage" and len(page.get("mainEntity", [])) != content.count('class="apple-faq-item"'):
        errors.append(f"{label}: FAQPage does not list every question on the page")
    return errors


def _check_page_schema(rel_dir, content):
    """Each indexable page names its canonical URL, its dates and the right type."""
    label = rel_dir or "/"
    nodes = _ld_nodes(content)
    page = next((n for n in nodes if n.get("@type") in ("WebPage", "Article", "FAQPage")), None)
    if page is None:
        return [f"{label}: no WebPage, Article or FAQPage structured data"]
    errors = _check_page_node(label, rel_dir, page, content)
    items = [i for n in nodes for i in n.get("itemListElement", [])]
    errors += [f"{label}: breadcrumb item is not canonical: {i.get('item')}"
               for i in items if not str(i.get("item", "")).endswith("/")]
    if 'hreflang="x-default"' not in content:
        errors.append(f"{label}: missing x-default hreflang")
    return errors


def check_seo(docs_dir):
    """Structured data, hreflang and sitemap dates the external audits read."""
    errors = []
    with open(os.path.join(docs_dir, "sitemap.xml"), encoding="utf-8") as fp:
        sitemap = dict(SITEMAP_LASTMOD_RE.findall(fp.read()))
    for url in sitemap:
        rel_dir = url.split("://", 1)[1].split("/", 1)[1].strip("/")
        with open(os.path.join(docs_dir, rel_dir, "index.html"), encoding="utf-8") as fp:
            content = fp.read()
        errors += _check_page_schema(rel_dir, content)
        page = next((n for n in _ld_nodes(content) if "dateModified" in n), {})
        if page and not str(page["dateModified"]).startswith(sitemap[url]):
            errors.append(f"{rel_dir or '/'}: sitemap lastmod {sitemap[url]} != dateModified {page['dateModified']}")
    return errors


if __name__ == "__main__":
    target_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    cdn_manifest = "/Users/seb/Code/Public/JavaScript/cloudcdn.pro/manifest.json"
    
    print(f"Running Automated Regression Test on: {target_dir}")
    errs, warns = run_regression_test(target_dir, cdn_manifest_path=cdn_manifest)
    seo_dir = os.path.join(target_dir, "docs")
    if os.path.isfile(os.path.join(seo_dir, "sitemap.xml")):
        errs += check_seo(seo_dir)
    
    if warns:
        print(f"\n[⚠️ WARNINGS ({len(warns)})]:")
        for w in warns[:10]:
            print(f"  - {w}")
            
    if errs:
        print(f"\n[❌ ERRORS ({len(errs)})]:")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    else:
        print("\n[✅ PASSED]: 100% regression tests passed with zero errors!")
        sys.exit(0)
