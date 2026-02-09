# Spider - Web Crawler Tool

A simple and efficient Python web crawler that recursively downloads all content
from a given URL and saves files preserving the original directory structure.

## Features

- **Recursive crawling** - Automatically discovers and follows all links within
  the same domain
- **Preserves directory structure** - Downloaded files are saved according to
  original URL path
- **Smart link extraction** - Parses links from `<a>`, `<img>`, `<link>`,
  `<script>` tags
- **Safe restrictions** - Only crawls content under the specified base path
- **Progress feedback** - Real-time download status and statistics
- **Error handling** - Detailed error reporting for troubleshooting

## Installation

```bash
# After cloning or downloading the project, install dependencies
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
python spider.py <URL> [output_directory]
```

### Examples

```bash
# Crawl content to default directory (./downloaded)
python spider.py http://100.100.100.100/index/xbin/

# Specify output directory
python spider.py http://100.100.100.100/index/xbin/ ./my_files

# Crawl other websites
python spider.py https://example.com/docs/ ./example_docs
```

## Output Structure

Downloaded files are saved according to the original URL path structure. For
example:

```
URL: http://example.com/docs/api/guide.html
     http://example.com/docs/images/logo.png

Output directory structure:
downloaded/
├── index.html          # Directory page
├── api/
│   └── guide.html
└── images/
    └── logo.png
```

## Dependencies

- Python 3.7+
- requests >= 2.28.0
- beautifulsoup4 >= 4.11.0

## Notes

1. **Sub-path only** - The crawler only downloads content under the specified
   URL path, not parent directories or other domains
2. **Respect servers** - Please use responsibly to avoid overloading target
   servers
3. **Network permissions** - Ensure you have permission to access the target URL

## License

MIT License
