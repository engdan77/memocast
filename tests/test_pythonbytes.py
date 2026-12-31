from pathlib import Path

import pytest

from memocast import io_
from memocast.parsers.pythonbytes import PythonBytesParser


FIXTURES = Path(__file__).parent / 'fixtures'


def read_fixture(name):
    return (FIXTURES / name).read_text()


@pytest.fixture
def parser():
    return PythonBytesParser(read_fixture('pythonbytes_episode.html'))


def test_get_podcast_short_name(parser):
    assert parser.get_podcast_short_name() == 'PythonBytes'


def test_get_current_episode_number(parser):
    assert parser.get_current_episode_number() == 329
    assert parser.title == '#329 Creating Very Old Python Code'


def test_get_linked_url_podcast_source(parser):
    assert parser.get_linked_url_podcast_source(329) == 'https://pythonbytes.fm/329'


def test_parse_extracts_only_supported_described_links(parser, monkeypatch):
    source_html = read_fixture('pythonbytes_source.html')
    monkeypatch.setattr(io_, 'download_html', lambda url: source_html)

    links = parser.parse()

    assert [(link.url, link.description) for link in links] == [
        ('https://docs.example.test/python', 'Python documentation'),
        ('mailto:team@example.test', 'Email the team'),
    ]


def test_missing_episode_heading_is_reported():
    with pytest.raises(ValueError, match='Python Bytes episode title'):
        PythonBytesParser('<html><body>No episode title</body></html>').get_current_episode_number()


def test_missing_episode_number_is_reported():
    html = '<h1 id="dialog_title">An episode without a number</h1>'
    with pytest.raises(ValueError, match='Python Bytes episode number'):
        PythonBytesParser(html).get_current_episode_number()

