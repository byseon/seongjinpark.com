#!/usr/bin/env python3
"""Finalize Quarto output: remove drafts and version local site stylesheets."""
import hashlib
import html
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from build_content import draft_note_paths

ROOT = Path(__file__).resolve().parents[1]


def prune(root=ROOT):
    removed = []
    for source in draft_note_paths(root):
        relative = source.relative_to(root)
        for suffix in ('.html', '.qmd'):
            target = root / 'docs' / relative.with_suffix(suffix)
            if target.is_file():
                target.unlink()
                removed.append(target)
    return removed


def version_stylesheets(root=ROOT):
    """Use CSS content hashes so returning visitors receive the current design."""
    output = (root / 'docs').resolve()
    versions = {output / name: hashlib.sha256((output / name).read_bytes()).hexdigest()[:12]
                for name in ('styles.css', 'styles-dark.css') if (output / name).is_file()}
    href_pattern = re.compile(r"(\bhref\s*=\s*)([\"'])(.*?)\2", re.I)
    stylesheet_pattern = re.compile(r"\brel\s*=\s*([\"'])stylesheet\1", re.I)
    changed = []
    for page in sorted(output.rglob('*.html')):
        def replace_link(match):
            tag = match.group(0)
            href = href_pattern.search(tag)
            if not href or not stylesheet_pattern.search(tag):
                return tag
            url = urlsplit(html.unescape(href.group(3)))
            if url.scheme or url.netloc:
                return tag
            target = (output / url.path.lstrip('/') if url.path.startswith('/') else page.parent / url.path).resolve()
            if target not in versions:
                return tag
            query = [(key, value) for key, value in parse_qsl(url.query, keep_blank_values=True) if key != 'v']
            query.append(('v', versions[target]))
            updated = html.escape(urlunsplit((url.scheme, url.netloc, url.path, urlencode(query), url.fragment)), quote=True)
            return tag[:href.start(3)] + updated + tag[href.end(3):]
        before = page.read_text()
        after = re.sub(r'<link\b[^>]*>', replace_link, before, flags=re.I)
        if after != before:
            page.write_text(after)
            changed.append(page)
    return changed


if __name__ == '__main__':
    print(f'Removed {len(prune())} draft output files.')
    print(f'Updated stylesheet versions in {len(version_stylesheets())} pages.')
