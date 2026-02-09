#!/usr/bin/env python3 -*- coding: utf-8 -*-
"""
Web Spider - Recursively crawl all content from a given URL and save with
original directory structure

Usage:
    python spider.py <url> [output_dir]

Examples:
    python spider.py <URL>
    python spider.py <URL> <output_dir>
"""

import os
import sys
import urllib.parse
from pathlib import Path
from typing import Set

import requests
from bs4 import BeautifulSoup


def normalize_url(url: str) -> str:
    """Normalize URL, ensuring trailing slash for directories"""
    parsed = urllib.parse.urlparse(url)
    if not parsed.path or parsed.path == '/':
        return url.rstrip('/') + '/'
    return url


def get_base_path(url: str) -> str:
    """Extract base path from URL"""
    parsed = urllib.parse.urlparse(url)
    return parsed.path


def url_to_local_path(url: str, base_url: str, output_dir: str) -> str:
    """Convert URL to local file path"""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)

    # Get path relative to base URL
    relative_path = parsed.path
    if relative_path.startswith(base_parsed.path):
        relative_path = relative_path[len(base_parsed.path):]

    # Remove leading slash
    relative_path = relative_path.lstrip('/')

    # URL decode path
    relative_path = urllib.parse.unquote(relative_path)

    # If path is empty or ends with slash, add index.html
    if not relative_path or relative_path.endswith('/'):
        relative_path = os.path.join(relative_path, 'index.html')

    return os.path.join(output_dir, relative_path)


def is_same_origin(url: str, base_url: str) -> bool:
    """Check if URL has same origin as base URL"""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)
    return parsed.netloc == base_parsed.netloc


def is_sub_path(url: str, base_url: str) -> bool:
    """Check if URL is a sub-path of base URL"""
    parsed = urllib.parse.urlparse(url)
    base_parsed = urllib.parse.urlparse(base_url)

    if not is_same_origin(url, base_url):
        return False

    # Check if path starts with base path
    return parsed.path.startswith(base_parsed.path)


def extract_links(html: str, current_url: str) -> Set[str]:
    """Extract all links from HTML"""
    soup = BeautifulSoup(html, 'html.parser')
    links = set()

    # Extract links from <a> tags
    for tag in soup.find_all('a', href=True):
        href = tag['href']
        # Skip anchor links and javascript
        if href.startswith('#') or href.startswith('javascript:'):
            continue

        # Convert to absolute URL
        absolute_url = urllib.parse.urljoin(current_url, href)
        links.add(absolute_url)

    # Extract other resource links (img, link, script, etc.)
    for tag in soup.find_all(['img', 'link', 'script']):
        src = tag.get('src') or tag.get('href')
        if src and not src.startswith('#') and not src.startswith('javascript:'):
            absolute_url = urllib.parse.urljoin(current_url, src)
            links.add(absolute_url)

    return links


def download_file(url: str, local_path: str, session: requests.Session) -> bool:
    """Download file to local path"""
    try:
        response = session.get(url, timeout=30, stream=True)
        response.raise_for_status()

        # Create directory
        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        # Write file
        with open(local_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        return True
    except Exception as e:
        print(f"  [FAILED] Download failed: {url} - {e}")
        return False


def is_html_content(response: requests.Response) -> bool:
    """Check if response is HTML content"""
    content_type = response.headers.get('Content-Type', '').lower()
    return 'text/html' in content_type


def spider(base_url: str, output_dir: str):
    """
    Main spider function

    Args:
        base_url: Starting URL output_dir: Output directory
    """
    base_url = normalize_url(base_url)
    output_dir = os.path.abspath(output_dir)

    print("Spider started")
    print(f"  Base URL: {base_url}")
    print(f"  Output directory: {output_dir}")
    print("-" * 50)

    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })

    # URLs to visit and visited URLs
    to_visit = {base_url}
    visited = set()
    downloaded_files = []
    failed_files = []

    while to_visit:
        url = to_visit.pop()

        # Skip already visited URLs
        if url in visited:
            continue
        visited.add(url)

        # Only process same-origin URLs under base path
        if not is_sub_path(url, base_url):
            continue

        print(f"[DOWNLOAD] Processing: {url}")

        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()

            local_path = url_to_local_path(url, base_url, output_dir)

            # If HTML page, parse links
            if is_html_content(response):
                # If URL doesn't end with / but content is HTML directory
                # listing, adjust local path
                if not url.endswith('/') and not Path(local_path).suffix:
                    local_path = os.path.join(local_path, 'index.html')

                # Extract links and add to visit queue
                links = extract_links(response.text, url)
                for link in links:
                    if link not in visited and is_sub_path(link, base_url):
                        to_visit.add(link)

            # Save file
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'wb') as f:
                f.write(response.content)

            downloaded_files.append(local_path)
            print(f"  [OK] Saved: {local_path}")

        except requests.exceptions.RequestException as e:
            print(f"  [FAILED] Request failed: {url} - {e}")
            failed_files.append(url)
        except Exception as e:
            print(f"  [FAILED] Processing failed: {url} - {e}")
            failed_files.append(url)

    # Print statistics
    print("-" * 50)
    print("Crawl completed!")
    print(f"  Successfully downloaded: {len(downloaded_files)} files")
    print(f"  Failed: {len(failed_files)}")

    if failed_files:
        print("\nFailed URLs:")
        for url in failed_files:
            print(f"  - {url}")

    return downloaded_files, failed_files


def main():
    """Main function"""
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else './downloaded'

    # Validate URL
    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        print(f"[ERROR] Invalid URL: {url}")
        sys.exit(1)

    spider(url, output_dir)


if __name__ == '__main__':
    main()
