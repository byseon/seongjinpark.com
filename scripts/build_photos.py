#!/usr/bin/env python3
"""Build the Photo page from web-ready files; never modify original images."""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def escape(value):
    return html.escape(str(value), quote=True)


def bilingual(en, ko):
    return f'<span data-en="{escape(en)}" data-ko="{escape(ko)}">{escape(en)}</span>'


def jpeg_dimensions(path):
    """Read JPEG frame dimensions without decoding or altering image pixels."""
    data = path.read_bytes()
    if data[:2] != b'\xff\xd8':
        raise ValueError(f'Not a JPEG: {path}')
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f'Invalid JPEG marker: {path}')
        while pos < len(data) and data[pos] == 0xFF:
            pos += 1
        if pos >= len(data):
            break
        marker = data[pos]
        pos += 1
        if marker in (0xD9, 0xDA):
            break
        if marker in range(0xD0, 0xD9) or marker == 0x01:
            continue
        length = int.from_bytes(data[pos:pos + 2], 'big')
        if length < 2 or pos + length > len(data):
            raise ValueError(f'Invalid JPEG segment: {path}')
        if marker in SOF_MARKERS:
            if length < 8:
                break
            height = int.from_bytes(data[pos + 3:pos + 5], 'big')
            width = int.from_bytes(data[pos + 5:pos + 7], 'big')
            if width > 0 and height > 0:
                return width, height
            break
        pos += length
    raise ValueError(f'JPEG frame dimensions not found: {path}')


def read_photos(root=ROOT):
    photos = json.loads((root / 'content/photos.json').read_text())
    if not isinstance(photos, list):
        raise ValueError('photos.json must contain a list')
    seen = set()
    result = []
    for item in photos:
        p = dict(item)
        slug = p.get('slug', '')
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
            raise ValueError(f'Invalid photo slug: {slug!r}')
        if slug in seen:
            raise ValueError(f'Duplicate photo slug: {slug}')
        seen.add(slug)
        for field in ('filename', 'alt'):
            if not isinstance(p.get(field), str) or not p[field].strip():
                raise ValueError(f'{slug}: nonempty {field} is required')
        if any(type(p.get(key)) is not int or not 0 < p[key] <= 20000 for key in ('width', 'height')):
            raise ValueError(f'{slug}: positive integer dimensions are required')
        for key in ('wide', 'light'):
            if key in p and not isinstance(p[key], bool):
                raise ValueError(f'{slug}: {key} must be true or false')
            p.setdefault(key, False)
        full = root / 'assets/photos' / f'{slug}.jpg'
        small = root / 'assets/photos' / f'{slug}-900.jpg'
        for path in (full, small):
            if not path.is_file():
                raise ValueError(f'Missing photo file: {path}')
        if jpeg_dimensions(full) != (p['width'], p['height']):
            raise ValueError(f'{slug}: metadata dimensions do not match the JPEG')
        small_width, small_height = jpeg_dimensions(small)
        if small_width > p['width'] or small_height > p['height']:
            raise ValueError(f'{slug}: the small image must not exceed the full image')
        if abs(small_width / small_height - p['width'] / p['height']) > .005:
            raise ValueError(f'{slug}: responsive images must preserve aspect ratio')
        p['small_width'] = small_width
        result.append(p)
    return result


def render_photos(photos):
    count = len(photos)
    content = '<div class="portfolio-head"><div><p class="eyebrow">SEONGJIN PARK / SELECTED PHOTOGRAPHS</p><h1>Photo</h1></div><p data-en="Light, colour, and the things that make me look twice." data-ko="일상과 여행에서 눈길이 머물렀던 장면들입니다.">Light, colour, and the things that make me look twice.</p></div>'
    content += '<div class="gallery-meta">' + bilingual(f'Selected photographs / {count} photograph' + ('' if count == 1 else 's'), f'사진 {count}장') + bilingual('Click a photograph to view', '사진을 누르면 크게 볼 수 있습니다.') + '</div><div class="photo-collection">'
    for index, p in enumerate(photos):
        slug, alt = escape(p['slug']), escape(p['alt'])
        url = f'assets/photos/{slug}.jpg'
        wide = ' wide' if p.get('wide') else ''
        light = ' on-light' if p.get('light') else ''
        sizes = '(max-width: 620px) 100vw, 100vw' if p.get('wide') else '(max-width: 620px) 100vw, 50vw'
        content += f'<figure class="photo-item{wide}"><a class="photo-link" href="{url}" data-photo aria-label="Enlarge photograph: {alt}"><span class="photo-frame"><img src="{url}" srcset="assets/photos/{slug}-900.jpg {p["small_width"]}w, {url} {p["width"]}w" sizes="{sizes}" width="{p["width"]}" height="{p["height"]}" alt="{alt}" loading="{"eager" if index == 0 else "lazy"}" decoding="async"><span class="photo-mark{light}" aria-hidden="true"></span></span></a></figure>'
    if not photos:
        content += '<p class="photo-empty">' + bilingual('No photographs yet.', '아직 공개한 사진이 없습니다.') + '</p>'
    content += '</div><div class="portfolio-signoff"><span>Photo / Seongjin Park</span><a href="/music.html">' + bilingual('Listen to the music', '음악도 들어보세요') + ' — Music ↗</a></div>'
    return '---\ntitle: "Photo"\ndescription: "A collection of light, colour, places and quiet moments. Photography by Seongjin Park."\nbody-classes: content-index\n---\n\n```{=html}\n' + content + '\n```\n'


def build(root=ROOT):
    text = render_photos(read_photos(root))
    target = root / 'photo.qmd'
    if not target.exists() or target.read_text() != text:
        target.write_text(text)
    return target


if __name__ == '__main__':
    print(f'Photo index ready: {build()}')
