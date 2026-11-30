#!/usr/bin/env python3
"""Audit generated static HTML; run after `quarto render` (no network/browser)."""
import html
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_content import draft_note_paths, read_notes
VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.references = []
        self.h1_contexts = []
        self.stack = []
        self.body_classes = set()
        self.publications = []
        self.patents = []
        self.note_links = []
        self.active_note_link = None

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == 'body':
            self.body_classes.update(attrs.get('class', '').split())
        for field in ('href', 'src'):
            if attrs.get(field):
                self.references.append(attrs[field])
        if attrs.get('srcset'):
            self.references.extend(candidate.strip().split()[0] for candidate in attrs['srcset'].split(',') if candidate.strip())
        if 'data-patent' in attrs:
            self.patents.append(attrs['data-patent'])
        if 'data-publication' in attrs:
            self.publications.append(attrs['data-publication'])
        if tag == 'a' and 'note-entry' in attrs.get('class', '').split():
            self.active_note_link = {'href': attrs.get('href', ''), 'text': ''}
            self.note_links.append(self.active_note_link)
        if tag == 'h1':
            self.h1_contexts.append(any(parent_id == 'title-block-header' for _, parent_id in self.stack))
        if tag not in VOID_TAGS:
            self.stack.append((tag, attrs.get('id')))

    def handle_data(self, data):
        if self.active_note_link is not None:
            self.active_note_link['text'] += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.active_note_link = None
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                self.stack = self.stack[:index]
                break

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    @property
    def visible_h1_count(self):
        # content-index pages deliberately replace Quarto's generated title block.
        if 'content-index' in self.body_classes:
            return sum(not inside_title for inside_title in self.h1_contexts)
        return len(self.h1_contexts)


def local_target(reference, page, output):
    """Resolve root-relative, nested and URL-encoded local links; ignore remote URLs."""
    if not reference or reference.startswith(('#', '//')):
        return None
    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    decoded = unquote(parsed.path)
    target = output / decoded.lstrip('/') if decoded.startswith('/') else page.parent / decoded
    target = target.resolve()
    if not target.is_relative_to(output.resolve()):
        raise ValueError(f'Local reference leaves site output: {reference}')
    if target.is_dir():
        target /= 'index.html'
    return target


def inspect_page(page, output):
    text = page.read_text()
    parser = PageParser()
    parser.feed(text)
    issues = []
    for ref in sorted(set(parser.references)):
        try:
            target = local_target(ref, page, output)
            if target is not None and not target.is_file():
                issues.append(f'{page.relative_to(output)}: missing local target {ref}')
        except ValueError as exc:
            issues.append(f'{page.relative_to(output)}: {exc}')
    if parser.visible_h1_count != 1:
        issues.append(f'{page.relative_to(output)}: expected one page h1, found {parser.visible_h1_count}')
    unescaped = html.unescape(text)
    if re.search(r'\{\{\s*<', unescaped):
        issues.append(f'{page.relative_to(output)}: unresolved Quarto shortcode')
    for forbidden in ('images.unsplash.com', 'sample photo from Unsplash', 'Sample entry', 'Design study /', 'not published content'):
        if forbidden.lower() in unescaped.lower():
            issues.append(f'{page.relative_to(output)}: prototype content remains: {forbidden}')
    return parser, issues


def audit(root=ROOT):
    output = root / 'docs'
    drafts = draft_note_paths(root)
    expected = sorted([p.relative_to(root).with_suffix('.html') for p in root.glob('*.qmd')] + [p.relative_to(root).with_suffix('.html') for p in (root / 'notes').rglob('*.qmd') if p not in drafts])
    issues = []
    sitemap = (output / 'sitemap.xml').read_text() if (output / 'sitemap.xml').exists() else ''
    for source in drafts:
        relative = source.relative_to(root)
        for suffix in ('.html', '.qmd'):
            if (output / relative.with_suffix(suffix)).exists():
                issues.append(f'Draft output must not be public: {relative.with_suffix(suffix)}')
        if relative.with_suffix('.html').as_posix() in sitemap:
            issues.append(f'Draft URL remains in sitemap: {relative}')
    parsed = {}
    for relative in expected:
        path = output / relative
        if not path.is_file():
            issues.append(f'Missing rendered page: {relative}')
            continue
        parsed[relative.as_posix()], errors = inspect_page(path, output)
        issues.extend(errors)
    home = parsed.get('index.html')
    if home is not None:
        nonempty_notes = [link for link in home.note_links if link['text'].strip()]
        note_count = min(3, len(read_notes(root)))
        if len(home.note_links) != note_count or len(nonempty_notes) != note_count:
            issues.append(f'index.html: expected exactly {note_count} nonempty recent-note links, found {len(home.note_links)} links ({len(nonempty_notes)} nonempty)')
    research = parsed.get('publications.html')
    records = json.loads((root / 'publications.yml').read_text())
    if research is not None:
        expected_ids = Counter(p['id'] for p in records)
        found_ids = Counter(research.publications)
        if found_ids != expected_ids or any(n != 1 for n in found_ids.values()):
            issues.append(f'publications.html: expected each of {len(records)} source records exactly once, found {len(research.publications)} entries')
    patents_path = root / 'content/patents.json'
    if research is not None and patents_path.exists():
        patents = json.loads(patents_path.read_text())
        if Counter(research.patents) != Counter(p['id'] for p in patents) or any(n != 1 for n in Counter(research.patents).values()):
            issues.append(f'publications.html: expected each of {len(patents)} patents exactly once')
    return issues, len(parsed), len(records)


if __name__ == '__main__':
    problems, pages, publications = audit()
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        raise SystemExit(1)
    print(f'Static audit passed: {pages} pages, local links/assets, page headings, {publications} unique publications, no prototype copy or unresolved shortcodes.')
