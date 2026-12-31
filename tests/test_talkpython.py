from pathlib import Path

import pytest

from memocast import io_
from memocast.parsers.talkpython import TalkPythonToMeParser


FIXTURES = Path(__file__).parent / 'fixtures'


def read_fixture(name):
    return (FIXTURES / name).read_text()


@pytest.fixture
def parser():
    return TalkPythonToMeParser(read_fixture('talkpython_episode.html'))


def test_episode_parsing(parser, monkeypatch):
    source_html = read_fixture('talkpython_source.html')
    requested_urls = []

    def download_source(url):
        requested_urls.append(url)
        return source_html

    monkeypatch.setattr(io_, 'download_html', download_source)

    assert parser.get_podcast_short_name() == 'TalkPython'
    assert parser.get_current_episode_number() == 410
    assert parser.get_linked_url_podcast_source(410) == 'https://talkpython.fm/410'
    links = parser.parse()

    assert requested_urls == ['https://talkpython.fm/410']
    assert [(link.url, link.description) for link in links] == [
        ('https://talkpython.fm/episodes/show-notes', 'Episode notes'),
        ('https://docs.example.test/data', 'Data library'),
    ]


def test_malformed_episode_markup_is_reported():
    with pytest.raises(ValueError, match='Talk Python episode number'):
        TalkPythonToMeParser('<span>not an episode number</span>').get_current_episode_number()
