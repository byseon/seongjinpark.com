#!/usr/bin/env python3
"""Generate static website indexes from editable data; no third-party packages.

Publications use JSON syntax (a YAML subset) to keep a single data source without
requiring a YAML dependency. Note frontmatter supports the scalar/list subset
used by this site; unsupported syntax is rejected rather than silently changed.
"""
from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
KINDS = {'Journal articles': '학술지 논문', 'Conference papers': '학술대회 논문',
         'Talks & abstracts': '학술대회 발표·초록', 'Thesis': '학위논문'}


def escape(value):
    return html.escape(str(value), quote=True)


def bilingual(en, ko, tag='span', attrs=''):
    return f'<{tag}{attrs} data-en="{escape(en)}" data-ko="{escape(ko)}">{escape(en)}</{tag}>'


def https_url(value):
    if urlsplit(value).scheme != 'https' or not urlsplit(value).netloc:
        raise ValueError(f'External links must use https: {value!r}')
    return escape(value)


def scalar(value):
    value = value.strip()
    if value.startswith('"'):
        return json.loads(value)
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    if value in ('true', 'false'):
        return value == 'true'
    if value.startswith('[') and value.endswith(']'):
        return [scalar(v.strip()) for v in next(csv.reader([value[1:-1]], skipinitialspace=True)) if v.strip()]
    return value


def parse_frontmatter(text):
    """Return metadata and untouched body for the site's QMD frontmatter subset."""
    match = re.match(r'\A---\r?\n(.*?)\r?\n---\r?\n', text, re.S)
    if not match:
        raise ValueError('QMD note needs YAML frontmatter delimited by ---')
    lines = match.group(1).splitlines()
    meta = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key_match = re.match(r'^([\w-]+):\s*(.*)$', line)
        if not key_match:
            raise ValueError(f'Unsupported note frontmatter: {line!r}')
        key, raw = key_match.groups()
        if key in meta:
            raise ValueError(f'Duplicate frontmatter key: {key}')
        continuation = []
        while i < len(lines) and (lines[i].startswith((' ', '\t')) or not lines[i].strip()):
            continuation.append(lines[i])
            i += 1
        if raw in ('>', '>-', '|', '|-'):
            separator = ' ' if raw.startswith('>') else '\n'
            meta[key] = separator.join(v.strip() for v in continuation).strip()
        elif not raw and continuation:
            if not all(v.strip().startswith('- ') for v in continuation if v.strip()):
                raise ValueError(f'Only scalar lists supported for {key}')
            meta[key] = [scalar(v.strip()[2:]) for v in continuation if v.strip()]
        elif continuation and any(v.strip() for v in continuation):
            raise ValueError(f'Unsupported nested note metadata for {key}')
        else:
            meta[key] = scalar(raw)
    return meta, text[match.end():]


def read_publications(path):
    records = json.loads(path.read_text())
    if not isinstance(records, list):
        raise ValueError('publications.yml must be a JSON-formatted array')
    ids = set()
    for p in records:
        for key in ('id', 'title', 'authors', 'venue', 'year', 'kind', 'scholar_url'):
            if key not in p or p[key] == '':
                raise ValueError(f'Missing publication field: {key}')
        if p['id'] in ids:
            raise ValueError(f'Duplicate publication ID: {p["id"]}')
        ids.add(p['id'])
        if p['kind'] not in KINDS or not isinstance(p['year'], int):
            raise ValueError(f'Invalid publication kind/year: {p["id"]}')
        for key in ('scholar_url', 'doi', 'pdf'):
            if p.get(key):
                https_url(p[key])
    return sorted(records, key=lambda p: p['year'], reverse=True)


def read_patents(path):
    records = json.loads(path.read_text())
    if not isinstance(records, list):
        raise ValueError('patents.json must contain a list')
    ids = set()
    for patent in records:
        for key in ('id', 'number', 'title', 'assignee', 'issued', 'uspto_url', 'justia_url'):
            if not isinstance(patent.get(key), str) or not patent[key].strip():
                raise ValueError(f'Missing patent field: {key}')
        if patent['id'] in ids:
            raise ValueError(f'Duplicate patent ID: {patent["id"]}')
        ids.add(patent['id'])
        if not isinstance(patent.get('inventors'), list) or not patent['inventors'] or any(not isinstance(name, str) or not name.strip() for name in patent['inventors']):
            raise ValueError('Patent inventors must be a nonempty list of names')
        date.fromisoformat(patent['issued'])
        for key in ('uspto_url', 'justia_url'):
            https_url(patent[key])
    return sorted(records, key=lambda patent: patent['issued'], reverse=True)


def draft_note_paths(root):
    """Source paths explicitly withheld from the published website."""
    return [path for path in sorted((root / 'notes').glob('*/index.qmd'))
            if parse_frontmatter(path.read_text())[0].get('draft') is True]


def read_notes(root):
    notes = []
    for path in sorted((root / 'notes').glob('*/index.qmd')):
        meta, _ = parse_frontmatter(path.read_text())
        if meta.get('draft') is True:
            continue
        for key in ('title', 'date'):
            if not meta.get(key):
                raise ValueError(f'{path}: missing {key}')
        date.fromisoformat(str(meta['date']))
        lang = meta.get('lang', 'en')
        if lang not in ('en', 'ko'):
            raise ValueError(f'{path}: lang must be en or ko')
        categories = meta.get('categories', [])
        if isinstance(categories, str):
            categories = [categories]
        if not isinstance(categories, list):
            raise ValueError(f'{path}: categories must be a list')
        notes.append(dict(meta, lang=lang, categories=categories,
                          url='/' + quote(path.relative_to(root).with_suffix('.html').as_posix(), safe='/')))
    return sorted(notes, key=lambda n: (str(n['date']), n['url']), reverse=True)


def page(title, content):
    return f'---\ntitle: "{title}"\ntoc: false\nbody-classes: content-index\n---\n\n```{{=html}}\n{content}\n```\n'


def page_head(title, description_en, description_ko):
    return '<div class="page-head"><h1>' + escape(title) + '</h1>' + bilingual(description_en, description_ko, 'p', ' class="lede"') + '</div>'


def render_patents(patents):
    if not patents:
        return ''
    content = '<section class="patent-section" aria-labelledby="patents-heading"><div class="section-head">' + bilingual('Patents', '특허', 'h2', ' id="patents-heading"') + '</div>'
    for patent in patents:
        issued = date.fromisoformat(patent['issued'])
        date_en = f'{issued.strftime("%B")} {issued.day}, {issued.year}'
        date_ko = f'{issued.year}년 {issued.month}월 {issued.day}일'
        content += f'<article class="entry pub-entry" data-patent="{escape(patent["id"])}"><div class="meta"><span class="tag">{escape(patent["number"])}</span></div>'
        content += f'<h3 class="pub-title"><a href="{https_url(patent["uspto_url"])}" target="_blank" rel="noreferrer">{escape(patent["title"])}</a></h3>'
        content += '<p class="pub-authors">' + bilingual('Inventors', '발명자') + ': ' + ' · '.join(f'<strong>{escape(name)}</strong>' if name == 'Seongjin Park' else escape(name) for name in patent['inventors']) + '</p>'
        content += '<p class="pub-venue">' + bilingual('Assignee', '특허권자') + ': ' + escape(patent['assignee']) + '</p>'
        content += '<p class="pub-venue">' + bilingual(f'Issued {date_en}', f'등록일 {date_ko}', 'time', f' datetime="{escape(patent["issued"])}"') + '</p><div class="pub-links">'
        for key, label in [('uspto_url', 'USPTO'), ('justia_url', 'Justia')]:
            content += f'<a href="{https_url(patent[key])}" target="_blank" rel="noreferrer">{label} ↗</a>'
        content += '</div></article>'
    return content + '</section>'


def render_research(records, patents=()):
    count = len(records)
    counts = Counter(p['kind'] for p in records)
    content = page_head('Research', 'How we hear speech. How machines understand it. Research in phonetics, perception, and speech technology.', '말소리를 듣고 이해하는 과정과 이를 바탕으로 한 음성 기술을 연구합니다.')
    content += render_patents(patents)
    content += '<div class="section-head">' + bilingual('Publications', '논문·발표', 'h2', ' id="publications-heading"') + '</div>'
    content += '<div class="research-top"><a href="https://scholar.google.com/citations?user=-Bc2U_oAAAAJ&amp;hl=en" target="_blank" rel="noreferrer">Google Scholar ↗</a></div>'
    content += '<div class="js-only" hidden><label class="research-search">' + bilingual('Find a publication', '논문·발표 검색') + '<input id="research-search" type="search" placeholder="Title, author, venue, or year" data-placeholder-en="Title, author, venue, or year" data-placeholder-ko="제목, 저자, 학술지·학회명, 연도로 검색" autocomplete="off"></label><div class="filters" aria-label="Publication type">'
    for kind, ko in {'All': '전체', **KINDS}.items():
        content += f'<button type="button" data-research-kind="{escape(kind)}" aria-pressed="{str(kind == "All").lower()}">' + bilingual(kind, ko) + f' <small>{count if kind == "All" else counts[kind]}</small></button>'
    content += '</div></div>'
    content += bilingual(f'Showing {count} of {count} works', f'전체 {count}건', 'p', f' id="research-count" class="research-count" role="status" data-total="{count}"')
    content += '<div class="research-list">'
    for year in dict.fromkeys(p['year'] for p in records):
        content += f'<section class="research-year" data-year="{year}" aria-label="{year}"><h2 class="pub-year">{year}</h2><div>'
        for p in (x for x in records if x['year'] == year):
            search = ' '.join(str(p[k]) for k in ('title', 'authors', 'venue', 'year')).replace('**', '')
            authors = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', escape(p['authors']))
            content += f'<article class="entry pub-entry" data-publication="{escape(p["id"])}" data-kind="{escape(p["kind"])}" data-search="{escape(search)}">'
            content += '<div class="meta"><span class="tag">' + bilingual(p['kind'], KINDS[p['kind']]) + '</span></div>'
            content += f'<h3 class="pub-title"><a href="{https_url(p["scholar_url"])}" target="_blank" rel="noreferrer">{escape(p["title"].rstrip("."))}</a></h3><p class="pub-authors">{authors}</p><p class="pub-venue">{escape(p["venue"])}</p><div class="pub-links">'
            for key, label in [('scholar_url', 'Scholar'), ('doi', 'DOI'), ('pdf', 'PDF')]:
                if p.get(key):
                    content += f'<a href="{https_url(p[key])}" target="_blank" rel="noreferrer">{label} ↗</a>'
            content += '</div></article>'
        content += '</div></section>'
    content += '</div>' + bilingual('No matching work. Try another title, author, or year.', '검색 결과가 없습니다. 다른 검색어를 입력해 보세요.', 'p', ' class="research-empty" id="research-empty" hidden')
    return page('Research', content)


def note_entry(note):
    categories = ' / '.join(note.get('categories', []))
    title = escape(note["title"])
    languages = note["lang"]
    badge = languages.upper()
    if note.get("title_ko"):
        title = bilingual(note["title"], note["title_ko"])
        languages, badge = "en ko", "EN / KO"
    return f'<a class="entry note-entry" href="{escape(note["url"])}" data-note-lang="{escape(languages)}" lang="{escape(note["lang"])}"><div class="meta"><span class="tag">{escape(categories)}</span><span class="langtag">{escape(badge)}</span><time datetime="{escape(note["date"])}">{escape(note["date"])}</time></div><h3>{title}</h3><p>{escape(note.get("description", ""))}</p></a>'


def render_notes(notes):
    result = page_head('Notes', 'Things I’m trying, reading, and thinking about. Some finished; some still taking shape.', '읽은 논문과 작은 실험, 연구하면서 떠오른 생각을 기록합니다.')
    if not notes:
        result += bilingual('No notes published yet.', '아직 공개한 글이 없습니다.', 'p', ' id="notes-empty" role="status"')
        return page('Notes', result)
    result += '<div class="filters js-only" hidden aria-label="Filter notes by language">'
    for lang, en, ko in [('All', 'All languages', '전체'), ('en', 'English', 'English'), ('ko', '한국어', '한국어')]:
        result += f'<button type="button" data-note-language="{lang}" aria-pressed="{str(lang == "All").lower()}">' + bilingual(en, ko) + '</button>'
    result += '</div><div class="notes-layout">' + ''.join(note_entry(n) for n in notes) + '</div>'
    result += bilingual('No notes in this language yet.', '선택한 언어로 쓴 글이 아직 없습니다.', 'p', ' id="notes-empty" hidden role="status"')
    return page('Notes', result)


def tool_card(tool):
    return f'<article class="software-card tool"><span class="code">{escape(tool["language"])}</span><h3>{escape(tool["name"])}</h3>' + bilingual(tool['description'], tool['description_ko'], 'p') + f'<div class="card-links"><a class="small-link" href="{https_url(tool["url"])}" target="_blank" rel="noreferrer">GitHub ↗</a></div></article>'


def render_tools(tools):
    return page('Tools', page_head('Tools', 'Small, useful things for working with speech. Research scripts and other projects.', '음성학 연구에 사용하는 스크립트와 직접 만든 도구를 공유합니다.') + '<div class="software-grid">' + ''.join(tool_card(t) for t in tools) + '</div>')


def render_home_work(notes, tools):
    tools_head = '<div class="section-head"><h2>' + bilingual('Things I build', '만든 도구') + '</h2><a href="/software.html">' + bilingual('All tools', '도구 전체 보기') + ' ↗</a></div>'
    cards = ''.join(tool_card(t) for t in tools[:2])
    if notes:
        notes_head = '<div class="section-head"><h2>' + bilingual('From the notebook', '최근 글') + '</h2><a href="/notes/index.html">' + bilingual('All notes', '글 전체 보기') + ' ↗</a></div>'
        content = '<section class="work-grid"><div>' + notes_head + '<div class="recent-note-list">' + ''.join(note_entry(n) for n in notes[:3]) + '</div></div><aside>' + tools_head + cards + '</aside></section>'
    else:
        content = '<section class="featured-work">' + tools_head + '<div class="software-grid">' + cards + '</div></section>'
    return '```{=html}\n' + content + '\n```\n'


def build(root=ROOT):
    records = read_publications(root / 'publications.yml')
    patents = read_patents(root / 'content/patents.json')
    notes = read_notes(root)
    tools = json.loads((root / 'content/tools.json').read_text())
    if len({t['name'] for t in tools}) != len(tools):
        raise ValueError('Duplicate tool name')
    outputs = {
        'publications.qmd': render_research(records, patents),
        'software.qmd': render_tools(tools),
        'notes/index.qmd': render_notes(notes),
        'includes/recent-notes.html': render_home_work(notes, tools),
        'includes/featured-tools.html': ''.join(tool_card(t) for t in tools[:2]),
    }
    for path, text in outputs.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_text() != text:
            target.write_text(text)
    return outputs


if __name__ == '__main__':
    from build_photos import build as build_photos
    build_photos(ROOT)
    outputs = build()
    print(f'Content indexes ready: {len(outputs)} generated files.')
