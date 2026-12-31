from pathlib import Path

import pytest

from memocast import io_
from memocast.parsers.realpython import RealPythonParser


FIXTURES = Path(__file__).parent / 'fixtures'


def read_fixture(name):
    return (FIXTURES / name).read_text()


@pytest.mark.parametrize(
    ('episode_fixture', 'expected_episode_number'),
    [
        ('realpython_episode_153.html', 153),
        ('realpython_episode_148.html', 148),
    ],
)
def test_episode_parsing(episode_fixture, expected_episode_number, monkeypatch):
    parser = RealPythonParser(read_fixture(episode_fixture))
    source_html = read_fixture('realpython_source.html')
    requested_urls = []

    def download_source(url):
        requested_urls.append(url)
        return source_html

    monkeypatch.setattr(io_, 'download_html', download_source)

    assert parser.get_podcast_short_name() == 'RealPython'
    assert parser.get_current_episode_number() == expected_episode_number
    assert parser.get_linked_url_podcast_source(expected_episode_number) == (
        f'https://realpython.com/podcasts/rpp/{expected_episode_number}'
    )
    links = parser.parse()

    assert requested_urls == [f'https://realpython.com/podcasts/rpp/{expected_episode_number}']
    assert [(link.url, link.description) for link in links] == [
        ('https://docs.example.test/real-python', 'Real Python docs'),
        ('https://github.com/example/project', 'Example project'),
        ('mailto:hello@example.test', 'Contact'),
    ]


def test_malformed_episode_markup_is_reported():
    with pytest.raises(ValueError, match='Real Python episode number'):
        RealPythonParser('<span>not an episode number</span>').get_current_episode_number()
