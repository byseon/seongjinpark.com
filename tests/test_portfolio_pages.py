"""Portfolio markup contracts that must work before site JavaScript runs."""
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_photos import render_photos


class PortfolioMarkup(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.nodes = []
        self.stack = []
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        node = (tag, dict(attrs))
        self.nodes.append((node, list(self.stack)))
        if tag not in {'img', 'br', 'meta', 'link', 'input', 'hr'}:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                self.stack = self.stack[:index]
                break


class PortfolioPageTests(unittest.TestCase):
    def test_music_player_is_present_visible_and_outside_artwork_row_without_javascript(self):
        markup = PortfolioMarkup((ROOT / 'music.qmd').read_text())
        players = [(attrs, ancestors) for (tag, attrs), ancestors in markup.nodes if tag == 'iframe']
        self.assertEqual(len(players), 1)
        player, ancestors = players[0]
        url = urlsplit(player['src'])
        self.assertEqual(url.netloc, 'open.spotify.com')
        self.assertEqual(url.path, '/embed/artist/01ThAJgM52ZkQaMF4Fe12Q')
        self.assertEqual(parse_qs(url.query), {'theme': ['0']})
        self.assertEqual(player['loading'], 'eager')
        self.assertEqual(player['width'], '100%')
        self.assertEqual(player['height'], '352')
        self.assertTrue(player['title'])
        self.assertFalse(any('hidden' in attrs or 'js-only' in attrs.get('class', '').split() for _, attrs in ancestors))
        self.assertFalse(any('artist-feature' in attrs.get('class', '').split() for _, attrs in ancestors))
        self.assertFalse(any(attrs.get('id') == 'load-player' for (_, attrs), _ in markup.nodes))

    def test_portfolios_link_to_each_other_with_bilingual_labels(self):
        for source, destination, english, korean in [
            ((ROOT / 'music.qmd').read_text(), '/photo.html', 'Explore the photographs', '사진도 둘러보세요'),
            (render_photos([]), '/music.html', 'Listen to the music', '음악도 들어보세요'),
        ]:
            with self.subTest(destination=destination):
                markup = PortfolioMarkup(source)
                labels = [ancestors for (_, attrs), ancestors in markup.nodes if attrs.get('data-en') == english and attrs.get('data-ko') == korean]
                self.assertEqual(len(labels), 1)
                self.assertTrue(any(tag == 'a' and attrs.get('href') == destination for tag, attrs in labels[0]))
                self.assertTrue(any('portfolio-signoff' in attrs.get('class', '').split() for _, attrs in labels[0]))


if __name__ == '__main__':
    unittest.main()
