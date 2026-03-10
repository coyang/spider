#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web Spider - Download content from a URL.

Supports two modes:
  1. Generic mode (default):  Recursively crawl and download all content
     under the given URL, preserving directory structure.
  2. Confluence mode:  When -u/--username and -p/--password are provided,
     log in to Confluence and download all page content including
     attachments, images, and linked files.

Usage:
    python spider.py <url> [options]

Examples:
    # Generic recursive crawl (no login)
    python spider.py http://example.com/docs/
    python spider.py http://example.com/docs/ -o ./my_files

    # Confluence mode (with credentials)
    python spider.py http://xxx:8090/pages/viewpage.action?pageId=12345 -u user -p pass
    python spider.py <url> -u <username> -p <password> -o <output_dir>
"""

import argparse
import os
import re
import sys
import urllib.parse
from pathlib import Path
from typing import List, Optional, Set, Tuple

import requests
from bs4 import BeautifulSoup


# ===========================================================================
# Shared helpers
# ===========================================================================

def get_base_url(url: str) -> str:
    """Return scheme + netloc, e.g. http://host:8090"""
    parsed = urllib.parse.urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def sanitize_filename(name: str) -> str:
    """Remove or replace characters that are invalid in file names."""
    name = urllib.parse.unquote(name)
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    return name.strip()


def is_html_content(response: requests.Response) -> bool:
    """Check if response is HTML content."""
    content_type = response.headers.get('Content-Type', '').lower()
    return 'text/html' in content_type


def create_session() -> requests.Session:
    """Create a requests session with a common User-Agent."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
    })
    return session


def download_file(
    url: str,
    local_path: str,
    session: requests.Session,
) -> bool:
    """Stream-download a file and save it locally."""
    try:
        resp = session.get(url, timeout=60, stream=True)
        resp.raise_for_status()

        # Try to get the real filename from Content-Disposition header
        cd = resp.headers.get("Content-Disposition", "")
        if "filename" in cd:
            match = re.search(
                r"filename\*?=['\"]?(?:UTF-8'')?([^'\";\\r\\n]+)",
                cd, re.IGNORECASE,
            )
            if match:
                real_name = sanitize_filename(match.group(1))
                local_path = os.path.join(os.path.dirname(local_path), real_name)

        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        with open(local_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        size_kb = os.path.getsize(local_path) / 1024
        print(f"  [OK] {local_path}  ({size_kb:.1f} KB)")
        return True
    except Exception as e:
        print(f"  [FAILED] {url} - {e}")
        return False


# ===========================================================================
# Generic crawl mode (original spider)
# ===========================================================================

def normalize_url(url: str) -> str:
    """Normalize URL, ensuring trailing slash for directories."""
    parsed = urllib.parse.urlparse(url)
    if not parsed.path or parsed.path == '/':
        return url.rstrip('/') + '/'
    return url


def is_same_origin(url: str, base_url: str) -> bool:
    """Check if URL has same origin as base URL."""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)
    return parsed.netloc == base_parsed.netloc


def is_sub_path(url: str, base_url: str) -> bool:
    """Check if URL is a sub-path of base URL."""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)
    if not is_same_origin(url, base_url):
        return False
    return parsed.path.startswith(base_parsed.path)


def url_to_local_path_generic(url: str, base_url: str, output_dir: str) -> str:
    """Convert URL to local file path (generic mode)."""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)

    relative_path = parsed.path
    if relative_path.startswith(base_parsed.path):
        relative_path = relative_path[len(base_parsed.path):]

    relative_path = relative_path.lstrip('/')
    relative_path = urllib.parse.unquote(relative_path)

    if not relative_path or relative_path.endswith('/'):
        relative_path = os.path.join(relative_path, 'index.html')

    return os.path.join(output_dir, relative_path)


def extract_links(html: str, current_url: str) -> Set[str]:
    """Extract all links from HTML."""
    soup = BeautifulSoup(html, 'html.parser')
    links = set()

    for tag in soup.find_all('a', href=True):
        href = tag['href']
        if href.startswith('#') or href.startswith('javascript:'):
            continue
        absolute_url = urllib.parse.urljoin(current_url, href)
        links.add(absolute_url)

    for tag in soup.find_all(['img', 'link', 'script']):
        src = tag.get('src') or tag.get('href')
        if src and not src.startswith('#') and not src.startswith('javascript:'):
            absolute_url = urllib.parse.urljoin(current_url, src)
            links.add(absolute_url)

    return links


def spider_generic(
    base_url: str,
    output_dir: str,
) -> Tuple[List[str], List[str]]:
    """
    Generic recursive spider — crawl all content under base_url.

    Args:
        base_url:   Starting URL
        output_dir: Output directory

    Returns:
        (downloaded_files, failed_files)
    """
    base_url = normalize_url(base_url)
    output_dir = os.path.abspath(output_dir)

    print("=" * 60)
    print("Spider (generic mode)")
    print(f"  Base URL : {base_url}")
    print(f"  Output   : {output_dir}")
    print("=" * 60)

    session = create_session()

    to_visit = {base_url}
    visited: Set[str] = set()
    downloaded: List[str] = []
    failed: List[str] = []

    while to_visit:
        url = to_visit.pop()

        if url in visited:
            continue
        visited.add(url)

        if not is_sub_path(url, base_url):
            continue

        print(f"[DOWNLOAD] Processing: {url}")

        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()

            local_path = url_to_local_path_generic(url, base_url, output_dir)

            if is_html_content(response):
                if not url.endswith('/') and not Path(local_path).suffix:
                    local_path = os.path.join(local_path, 'index.html')

                links = extract_links(response.text, url)
                for link in links:
                    if link not in visited and is_sub_path(link, base_url):
                        to_visit.add(link)

            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'wb') as f:
                f.write(response.content)

            downloaded.append(local_path)
            print(f"  [OK] Saved: {local_path}")

        except requests.exceptions.RequestException as e:
            print(f"  [FAILED] Request failed: {url} - {e}")
            failed.append(url)
        except Exception as e:
            print(f"  [FAILED] Processing failed: {url} - {e}")
            failed.append(url)

    # Summary
    print("-" * 60)
    print("Crawl completed!")
    print(f"  Successfully downloaded: {len(downloaded)} files")
    print(f"  Failed: {len(failed)}")

    if failed:
        print("\nFailed URLs:")
        for url in failed:
            print(f"  - {url}")

    return downloaded, failed


# ===========================================================================
# Confluence mode
# ===========================================================================

def confluence_login(
    session: requests.Session,
    base_url: str,
    username: str,
    password: str,
) -> bool:
    """
    Login to Confluence via the standard login form.

    Args:
        session:  requests Session (cookies will be persisted)
        base_url: Confluence base URL, e.g. http://host:8090
        username: Confluence username
        password: Confluence password

    Returns:
        True if login succeeded, False otherwise
    """
    login_url = f"{base_url}/dologin.action"

    payload = {
        "os_username": username,
        "os_password": password,
        "login": "Log In",
        "os_destination": "",
    }

    print(f"[LOGIN] Logging in as '{username}' ...")
    try:
        resp = session.post(login_url, data=payload, allow_redirects=True, timeout=30)
        if "login" in resp.url.lower() and resp.status_code == 200:
            if "loginform" in resp.text.lower() or "os_username" in resp.text:
                print("[LOGIN] Login failed – please check username / password.")
                return False
        print("[LOGIN] Login succeeded.")
        return True
    except requests.RequestException as e:
        print(f"[LOGIN] Login request failed: {e}")
        return False


def extract_attachment_links(soup: BeautifulSoup, base_url: str) -> Set[str]:
    """Extract Confluence attachment download links."""
    links: Set[str] = set()
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        if "/download/attachments/" in href or "/download/thumbnails/" in href:
            abs_url = urllib.parse.urljoin(base_url, href)
            links.add(abs_url)
    return links


def extract_image_links(soup: BeautifulSoup, base_url: str) -> Set[str]:
    """Extract all image sources from the page."""
    links: Set[str] = set()
    for img in soup.find_all("img", src=True):
        src = img["src"]
        if src.startswith("data:"):
            continue
        abs_url = urllib.parse.urljoin(base_url, src)
        links.add(abs_url)
    return links


def extract_resource_links(
    soup: BeautifulSoup,
    current_url: str,
    base_url: str,
) -> Set[str]:
    """
    Extract all downloadable resource links from a Confluence page.
    Includes: attachments, embedded images, and other files linked in the
    page body.
    """
    resources: Set[str] = set()

    resources.update(extract_attachment_links(soup, base_url))
    resources.update(extract_image_links(soup, base_url))

    downloadable_exts = {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp",
        ".mp3", ".mp4", ".avi", ".mov", ".wmv",
        ".txt", ".csv", ".json", ".xml", ".yaml", ".yml",
        ".apk", ".exe", ".msi", ".dmg", ".iso",
    }
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        if href.startswith("#") or href.startswith("javascript:"):
            continue
        parsed = urllib.parse.urlparse(href)
        ext = Path(parsed.path).suffix.lower()
        if ext in downloadable_exts:
            abs_url = urllib.parse.urljoin(current_url, href)
            resources.add(abs_url)

    return resources


def spider_confluence(
    page_url: str,
    output_dir: str,
    username: str,
    password: str,
) -> Tuple[List[str], List[str]]:
    """
    Confluence spider — login and download all page content.

    Args:
        page_url:   Confluence page URL
        output_dir: Output directory
        username:   Confluence username
        password:   Confluence password

    Returns:
        (downloaded_files, failed_files)
    """
    output_dir = os.path.abspath(output_dir)
    base_url = get_base_url(page_url)

    print("=" * 60)
    print("Spider (Confluence mode)")
    print(f"  Page URL : {page_url}")
    print(f"  Output   : {output_dir}")
    print("=" * 60)

    session = create_session()

    # ── Login ──────────────────────────────────────────────────
    if not confluence_login(session, base_url, username, password):
        print("[ERROR] Cannot continue without login.")
        return [], []

    # ── Fetch the page ─────────────────────────────────────────
    print(f"\n[PAGE] Fetching page: {page_url}")
    try:
        resp = session.get(page_url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[ERROR] Failed to fetch page: {e}")
        return [], []

    soup = BeautifulSoup(resp.text, "html.parser")
    page_title = (
        soup.title.string.strip()
        if soup.title and soup.title.string
        else "untitled"
    )
    page_title_safe = sanitize_filename(page_title)
    print(f"[PAGE] Title: {page_title}")

    # Create a subdirectory named after the page title
    page_dir = os.path.join(output_dir, page_title_safe)
    os.makedirs(page_dir, exist_ok=True)

    downloaded: List[str] = []
    failed: List[str] = []

    # ── Save the HTML page ─────────────────────────────────────
    html_path = os.path.join(page_dir, "page.html")
    with open(html_path, "wb") as f:
        f.write(resp.content)
    downloaded.append(html_path)
    print(f"  [OK] Saved HTML: {html_path}")

    # ── Extract and download resources ─────────────────────────
    resources = extract_resource_links(soup, page_url, base_url)
    print(f"\n[RESOURCES] Found {len(resources)} downloadable resource(s)")

    attachments_dir = os.path.join(page_dir, "attachments")
    images_dir = os.path.join(page_dir, "images")

    for i, res_url in enumerate(sorted(resources), 1):
        print(f"\n[{i}/{len(resources)}] {res_url}")

        if "/download/attachments/" in res_url or "/download/thumbnails/" in res_url:
            target_dir = attachments_dir
        else:
            parsed = urllib.parse.urlparse(res_url)
            ext = Path(parsed.path).suffix.lower()
            image_exts = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp"}
            target_dir = images_dir if ext in image_exts else attachments_dir

        parsed = urllib.parse.urlparse(res_url)
        filename = sanitize_filename(os.path.basename(parsed.path)) or "unnamed_file"
        local_path = os.path.join(target_dir, filename)

        if os.path.exists(local_path):
            name, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(local_path):
                local_path = os.path.join(target_dir, f"{name}_{counter}{ext}")
                counter += 1

        if download_file(res_url, local_path, session):
            downloaded.append(local_path)
        else:
            failed.append(res_url)

    # ── Also check Confluence REST API for attachments ─────────
    parsed_url = urllib.parse.urlparse(page_url)
    page_id = urllib.parse.parse_qs(parsed_url.query).get("pageId", [None])[0]

    if page_id:
        api_url = f"{base_url}/rest/api/content/{page_id}/child/attachment?limit=100"
        print(f"\n[API] Checking attachments via REST API: {api_url}")
        try:
            api_resp = session.get(api_url, timeout=30)
            if api_resp.status_code == 200:
                data = api_resp.json()
                results = data.get("results", [])
                print(f"[API] Found {len(results)} attachment(s) via REST API")

                for att in results:
                    title = att.get("title", "unnamed")
                    download_link = att.get("_links", {}).get("download", "")
                    if download_link:
                        att_url = base_url + download_link
                        local_path = os.path.join(
                            attachments_dir, sanitize_filename(title),
                        )
                        if os.path.exists(local_path):
                            print(f"  [SKIP] Already exists: {local_path}")
                            continue
                        print(f"\n[API-DL] {att_url}")
                        if download_file(att_url, local_path, session):
                            downloaded.append(local_path)
                        else:
                            failed.append(att_url)
            else:
                print(f"[API] REST API returned status {api_resp.status_code}, skipping.")
        except Exception as e:
            print(f"[API] REST API check failed: {e}")

    # ── Summary ────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("Download complete!")
    print(f"  Total downloaded : {len(downloaded)}")
    print(f"  Failed           : {len(failed)}")
    print(f"  Output directory : {page_dir}")
    if failed:
        print("\nFailed URLs:")
        for url in failed:
            print(f"  - {url}")
    print("=" * 60)

    return downloaded, failed


# ===========================================================================
# CLI
# ===========================================================================

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Web Spider – download content from a URL.  "
            "Without -u/-p: generic recursive crawl.  "
            "With -u/-p: Confluence login mode."
        ),
    )
    parser.add_argument(
        "url",
        help="URL to crawl",
    )
    parser.add_argument(
        "-u", "--username",
        default=None,
        help="Confluence username (enables Confluence mode)",
    )
    parser.add_argument(
        "-p", "--password",
        default=None,
        help="Confluence password (enables Confluence mode)",
    )
    parser.add_argument(
        "-o", "--output",
        default="./downloaded",
        help="Output directory (default: ./downloaded)",
    )
    return parser.parse_args()


def main():
    """Entry point."""
    args = parse_args()

    # Validate URL
    parsed = urllib.parse.urlparse(args.url)
    if not parsed.scheme or not parsed.netloc:
        print(f"[ERROR] Invalid URL: {args.url}")
        sys.exit(1)

    # Choose mode based on credentials
    if args.username and args.password:
        print("[MODE] Confluence mode (credentials provided)\n")
        downloaded, failed = spider_confluence(
            args.url, args.output, args.username, args.password,
        )
    else:
        print("[MODE] Generic crawl mode (no credentials)\n")
        downloaded, failed = spider_generic(args.url, args.output)

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
