#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Submit every sitemap URL to IndexNow after a production deploy.

Usage: indexnow.py <output-dir> <site-url>
       indexnow.py --check <preview-url> <output-dir> <site-url>

The key is the one file in <output-dir> named <32 hex>.txt whose content
is its own name, written by post-build.py. The script first checks that
the live site serves that file, because search engines verify the key
against it, then posts the sitemap's URLs to api.indexnow.org.

--check submits nothing. Run after a preview deploy, it proves from the
same runner that production will use: the preview serves the key file,
<site-url> answers this script's requests (not a bot-protection 403),
and the sitemap yields a payload for <site-url>.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_FILE = re.compile(r"^([0-9a-f]{32})\.txt$")
LOC = re.compile(r"<loc>([^<]+)</loc>")
# Cloudflare's bot protection answers 403 to Python's default User-Agent.
USER_AGENT = "bankingonquantum-deploy/1 (IndexNow submitter)"


def find_key(out_dir):
    keys = []
    for name in os.listdir(out_dir):
        match = KEY_FILE.match(name)
        if match:
            with open(os.path.join(out_dir, name), encoding="utf-8") as f:
                if f.read().strip() == match.group(1):
                    keys.append(match.group(1))
    if len(keys) != 1:
        sys.exit(f"indexnow: expected one key file in {out_dir}, found {len(keys)}")
    return keys[0]


def sitemap_urls(out_dir, site):
    with open(os.path.join(out_dir, "sitemap.xml"), encoding="utf-8") as f:
        urls = LOC.findall(f.read())
    if not urls or any(not u.startswith(site + "/") for u in urls):
        sys.exit("indexnow: sitemap is empty or lists another host")
    return urls


def key_is_live(key_url, key, attempts=6):
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(key_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.read().decode().strip() == key:
                    return True
        except urllib.error.URLError as err:
            print(f"indexnow: {key_url} not ready ({err})")
        time.sleep(5 * (attempt + 1))
    return False


def submit(site, key, urls):
    body = json.dumps({
        "host": site.split("://", 1)[1],
        "key": key,
        "keyLocation": f"{site}/{key}.txt",
        "urlList": urls,
    }).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body, method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def fetch_status(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def check(preview, out_dir, site):
    key = find_key(out_dir)
    urls = sitemap_urls(out_dir, site)
    if not key_is_live(f"{preview}/{key}.txt", key):
        sys.exit("indexnow: the preview does not serve the key file")
    code = fetch_status(f"{site}/robots.txt")
    print(f"indexnow: {site}/robots.txt answered HTTP {code}")
    if code != 200:
        sys.exit("indexnow: the site blocks this script's requests")
    print(f"indexnow: check passed; would submit {len(urls)} URLs")


def run(out_dir, site):
    key = find_key(out_dir)
    urls = sitemap_urls(out_dir, site)
    if not key_is_live(f"{site}/{key}.txt", key):
        sys.exit("indexnow: the live site does not serve the key file")
    code = submit(site, key, urls)
    print(f"indexnow: submitted {len(urls)} URLs, HTTP {code}")
    if code not in (200, 202):
        sys.exit(1)


def main(argv):
    if len(argv) == 5 and argv[1] == "--check":
        check(argv[2].rstrip("/"), argv[3], argv[4].rstrip("/"))
    elif len(argv) == 3:
        run(argv[1], argv[2].rstrip("/"))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
