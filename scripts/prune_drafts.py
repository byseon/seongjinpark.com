#!/usr/bin/env python3
"""Remove draft URLs and source copies after Quarto has generated the site."""
from pathlib import Path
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


if __name__ == '__main__':
    print(f'Removed {len(prune())} draft output files.')
