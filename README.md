# Spider - Web Crawler Tool

A Python web spider that supports two modes:

1. **Generic mode** (default) — Recursively crawl and download all content
   under a URL, preserving directory structure.
2. **Confluence mode** — When credentials are provided, log in to Confluence
   and download all page content including attachments, images, and files.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Generic Mode (no credentials)

Recursively crawl all content under the given URL:

```bash
# Download to default directory (./downloaded)
python spider.py http://example.com/docs/

# Specify output directory
python spider.py http://example.com/docs/ -o ./my_files
```

### Confluence Mode (with credentials)

Provide `-u` and `-p` to enable Confluence login:

```bash
python spider.py http://xxx:8090/pages/viewpage.action?pageId=12345 \
  -u myuser -p mypass

# With custom output directory
python spider.py http://xxx:8090/pages/viewpage.action?pageId=12345 \
  -u myuser -p mypass -o ./output
```

### CLI Options

| Option           | Default        | Description                                   |
| ---------------- | -------------- | --------------------------------------------- |
| `url`            | _(required)_   | URL to crawl                                  |
| `-u, --username` | `None`         | Confluence username (enables Confluence mode) |
| `-p, --password` | `None`         | Confluence password (enables Confluence mode) |
| `-o, --output`   | `./downloaded` | Output directory                              |

## Output Structure

### Generic Mode

```
downloaded/
├── index.html
├── api/
│   └── guide.html
└── images/
    └── logo.png
```

### Confluence Mode

```
downloaded/
└── <Page Title>/
    ├── page.html
    ├── attachments/
    │   ├── design_spec.docx
    │   └── release.zip
    └── images/
        ├── diagram.png
        └── screenshot.jpg
```

## Features

**Generic mode:**

- Recursive crawling within the same domain/path
- Preserves original directory structure
- Extracts links from `<a>`, `<img>`, `<link>`, `<script>` tags

**Confluence mode:**

- Form-based authentication (`/dologin.action`)
- Downloads attachments, images, and linked files
- REST API attachment discovery as fallback
- Content-Disposition filename support
- Duplicate file handling

## Dependencies

- Python 3.7+
- requests >= 2.28.0
- beautifulsoup4 >= 4.11.0

## License

MIT License
