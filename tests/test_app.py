import sys
from types import SimpleNamespace

import pytest

from memocast import clipboard_
from memocast import episode_lookup
from memocast.protocols import DeviceType
from memocast.shareios import get_share_url_from_ios

import app


PYTHONBYTES_URL = (
    'https://pocketcasts.com/podcast/python-bytes/'
    f'{episode_lookup.PODCASTS[0].uuid}/505-introducing-diskcache-oxide/'
    '27f31cff-e93a-4017-9568-b18c3e3a4ac6'
)


class StaticClipboard(clipboard_.BaseClipboard):
    def __init__(self, value):
        self.value = value

    def _get(self):
        return self.value


def make_episode(notes_html):
    return episode_lookup.ResolvedEpisode(
        episode_lookup.PODCASTS[0],
        '27f31cff-e93a-4017-9568-b18c3e3a4ac6',
        505,
        'Introducing DiskCache Oxide',
        'https://media.example.test/pythonbytes-505.mp3',
        'pythonbytes-feed-guid-505',
        'https://pythonbytes.fm/505',
        notes_html,
    )


def test_clipboard_accepts_pca_and_canonical_pocketcasts_urls():
    assert StaticClipboard('https://pca.st/episode/abc').get_and_verify() == (
        'https://pca.st/episode/abc'
    )
    assert StaticClipboard(PYTHONBYTES_URL).get_and_verify() == PYTHONBYTES_URL
    assert StaticClipboard('https://example.test/episode/abc').get_and_verify() is None


def test_ios_share_accepts_current_pocketcasts_domain(monkeypatch):
    monkeypatch.setitem(sys.modules, 'appex', SimpleNamespace(get_url=lambda: PYTHONBYTES_URL))

    assert get_share_url_from_ios() == PYTHONBYTES_URL


def test_resolved_episode_uses_rss_show_note_links():
    episode = make_episode(
        '<a href="https://docs.example.test/diskcache">DiskCache project</a>'
    )

    links = app.get_links_for_episode(episode)

    assert [(link.url, link.description) for link in links] == [
        ('https://docs.example.test/diskcache', 'DiskCache project')
    ]
    assert links[0].parser.get_podcast_short_name() == 'PythonBytes'
    assert links[0].parser.episode_number == 505


@pytest.mark.parametrize(
    ('podcast_index', 'episode_number', 'notes_html', 'expected_short_name'),
    [
        (
            1,
            153,
            '<p>Show Links:</p><ul><li><a href="https://docs.example.test/rp">RP docs</a></li></ul>',
            'RealPython',
        ),
        (
            2,
            410,
            '<ul><li><a href="https://docs.example.test/tp">TP docs</a></li></ul>',
            'TalkPython',
        ),
    ],
)
def test_resolved_episode_uses_matching_podcast_parser(
    podcast_index, episode_number, notes_html, expected_short_name
):
    episode = make_episode(notes_html)._replace(
        podcast=episode_lookup.PODCASTS[podcast_index],
        episode_number=episode_number,
    )

    links = app.get_links_for_episode(episode)

    assert links[0].parser.get_podcast_short_name() == expected_short_name
    assert links[0].parser.episode_number == episode_number


def test_resolved_episode_falls_back_to_publisher_page(monkeypatch):
    episode = make_episode('<p>No show-note links</p>')
    requested_urls = []

    def download(url):
        requested_urls.append(url)
        return '<a href="https://docs.example.test/from-publisher">Publisher docs</a>'

    monkeypatch.setattr(app.io_, 'download_html', download)

    links = app.get_links_for_episode(episode)

    assert requested_urls == ['https://pythonbytes.fm/505']
    assert [(link.url, link.description) for link in links] == [
        ('https://docs.example.test/from-publisher', 'Publisher docs')
    ]


def test_process_podcast_routes_shared_episode_through_rss_parser(monkeypatch):
    episode = make_episode(
        '<a href="https://docs.example.test/diskcache">DiskCache project</a>'
    )
    received_urls = []
    shown_links = []

    class View:
        def show(self, links):
            shown_links.extend(links)

    monkeypatch.setattr(app, 'get_source_url', lambda: PYTHONBYTES_URL)
    monkeypatch.setattr(
        app.episode_lookup,
        'resolve_episode_url',
        lambda url: received_urls.append(url) or episode,
    )
    monkeypatch.setattr(app, 'get_device_and_import_modules', lambda: DeviceType.ios)
    monkeypatch.setattr(app, 'view_factory', lambda: View)

    app.process_podcast()

    assert received_urls == [PYTHONBYTES_URL]
    assert [(link.url, link.description) for link in shown_links] == [
        ('https://docs.example.test/diskcache', 'DiskCache project')
    ]