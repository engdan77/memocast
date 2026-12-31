import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from memocast import episode_lookup


FIXTURES = Path(__file__).parent / 'fixtures'
EPISODE_IDS = {
    'pythonbytes': '27f31cff-e93a-4017-9568-b18c3e3a4ac6',
    'realpython_153': 'a363615d-633c-44f4-ad58-abce82862393',
    'realpython_148': '43682a9e-a7a8-4021-9da5-0734ab49eb0c',
    'talkpython': '648d2a6b-ba67-48f0-9a77-177ef4d84fde',
}
FIXTURE_FILES = {
    'PythonBytes': ('pocketcasts_pythonbytes_catalog.json', 'pythonbytes_feed.xml'),
    'RealPython': ('pocketcasts_realpython_catalog.json', 'realpython_feed.xml'),
    'TalkPython': ('pocketcasts_talkpython_catalog.json', 'talkpython_feed.xml'),
}


def read_fixture(name):
    return (FIXTURES / name).read_text()


def mock_download_html(monkeypatch, changes=None):
    changes = changes or {}

    def download(url):
        for podcast in episode_lookup.PODCASTS:
            catalog_url = episode_lookup.CATALOG_URL.format(podcast_uuid=podcast.uuid)
            catalog_fixture, feed_fixture = FIXTURE_FILES[podcast.short_name]
            if url == catalog_url:
                return changes.get(catalog_url, read_fixture(catalog_fixture))
            if url == podcast.feed_url:
                return changes.get(podcast.feed_url, read_fixture(feed_fixture))
        raise AssertionError(f'Unexpected URL requested: {url}')

    monkeypatch.setattr(episode_lookup.io_, 'download_html', download)


@pytest.mark.parametrize(
    ('url', 'expected_podcast', 'expected_id', 'expected_guid'),
    [
        (
            f'https://pca.st/episode/{EPISODE_IDS["pythonbytes"]}',
            'PythonBytes',
            EPISODE_IDS['pythonbytes'],
            'pythonbytes-feed-guid-505',
        ),
        (
            'https://pocketcasts.com/podcast/the-real-python-podcast/'
            f'{episode_lookup.PODCASTS[1].uuid}/seeking-faster-text-processing/{EPISODE_IDS["realpython_153"]}',
            'RealPython',
            EPISODE_IDS['realpython_153'],
            'realpython-feed-guid-153',
        ),
        (
            f'https://pocketcasts.com/podcast/talk-python-to-me/{episode_lookup.PODCASTS[2].uuid}/episode/'
            f'{EPISODE_IDS["talkpython"]}',
            'TalkPython',
            EPISODE_IDS['talkpython'],
            'talkpython-feed-guid-410',
        ),
    ],
)
def test_resolve_supported_shared_episode_urls(
    url, expected_podcast, expected_id, expected_guid, monkeypatch
):
    mock_download_html(monkeypatch)

    episode = episode_lookup.resolve_episode_url(url)

    assert episode.podcast.short_name == expected_podcast
    assert episode.pocketcasts_episode_uuid == expected_id
    assert episode.rss_guid == expected_guid
    assert episode.audio_url.startswith('https://media.example.test/')
    assert episode.notes_html


def test_old_pythonbytes_329_share_is_not_replaced_by_episode_number(monkeypatch):
    mock_download_html(monkeypatch)

    with pytest.raises(episode_lookup.EpisodeLookupError, match='not found'):
        episode_lookup.resolve_episode_url(
            'https://pca.st/episode/815d5c9f-9cc6-4f47-be31-79ffdda9cd4e'
        )


def test_episode_uuid_duplicated_across_catalogs_is_rejected(monkeypatch):
    talk_catalog_url = episode_lookup.CATALOG_URL.format(
        podcast_uuid=episode_lookup.PODCASTS[2].uuid
    )
    talk_catalog = json.loads(read_fixture('pocketcasts_talkpython_catalog.json'))
    talk_catalog['podcast']['episodes'].append(
        json.loads(read_fixture('pocketcasts_pythonbytes_catalog.json'))['podcast']['episodes'][0]
    )
    mock_download_html(monkeypatch, {talk_catalog_url: json.dumps(talk_catalog)})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='multiple supported podcasts'):
        episode_lookup.resolve_episode_url(
            f'https://pca.st/episode/{EPISODE_IDS["pythonbytes"]}'
        )


def test_episode_uuid_duplicated_in_one_catalog_is_rejected(monkeypatch):
    catalog_url = episode_lookup.CATALOG_URL.format(
        podcast_uuid=episode_lookup.PODCASTS[1].uuid
    )
    catalog = json.loads(read_fixture('pocketcasts_realpython_catalog.json'))
    catalog['podcast']['episodes'].append(catalog['podcast']['episodes'][0])
    mock_download_html(monkeypatch, {catalog_url: json.dumps(catalog)})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='is duplicated'):
        episode_lookup.resolve_episode_url(
            f'https://pocketcasts.com/podcast/the-real-python-podcast/{episode_lookup.PODCASTS[1].uuid}'
            f'/episode/{EPISODE_IDS["realpython_153"]}'
        )


def test_malformed_catalog_response_is_reported(monkeypatch):
    catalog_url = episode_lookup.CATALOG_URL.format(
        podcast_uuid=episode_lookup.PODCASTS[1].uuid
    )
    mock_download_html(monkeypatch, {catalog_url: '{not json'})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='Invalid Pocket Casts catalog'):
        episode_lookup.resolve_episode_url(
            f'https://pocketcasts.com/podcast/the-real-python-podcast/{episode_lookup.PODCASTS[1].uuid}'
            f'/episode/{EPISODE_IDS["realpython_153"]}'
        )


def test_duplicate_rss_enclosures_are_rejected(monkeypatch):
    podcast = episode_lookup.PODCASTS[1]
    feed = read_fixture('realpython_feed.xml')
    enclosure = '<enclosure url="https://media.example.test/realpython-153.mp3" type="audio/mpeg" />'
    feed = feed.replace('</item>', f'{enclosure}</item>', 1)
    mock_download_html(monkeypatch, {podcast.feed_url: feed})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='multiple RSS enclosure entries'):
        episode_lookup.resolve_episode_url(
            f'https://pca.st/episode/{EPISODE_IDS["realpython_153"]}'
        )


def test_duplicate_rss_guids_are_rejected(monkeypatch):
    podcast = episode_lookup.PODCASTS[1]
    feed = read_fixture('realpython_feed.xml')
    duplicate = (
        '<item><title>Another item</title><guid>realpython-feed-guid-153</guid>'
        '<enclosure url="https://media.example.test/other.mp3" /></item>'
    )
    feed = feed.replace('</channel>', f'{duplicate}</channel>')
    mock_download_html(monkeypatch, {podcast.feed_url: feed})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='not unique'):
        episode_lookup.resolve_episode_url(
            f'https://pca.st/episode/{EPISODE_IDS["realpython_153"]}'
        )


def test_missing_rss_guid_is_rejected(monkeypatch):
    podcast = episode_lookup.PODCASTS[2]
    feed = read_fixture('talkpython_feed.xml').replace(
        '<guid isPermaLink="false">talkpython-feed-guid-410</guid>', '<guid></guid>'
    )
    mock_download_html(monkeypatch, {podcast.feed_url: feed})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='GUID is empty'):
        episode_lookup.resolve_episode_url(
            f'https://pca.st/episode/{EPISODE_IDS["talkpython"]}'
        )


def test_malformed_rss_is_reported(monkeypatch):
    podcast = episode_lookup.PODCASTS[0]
    mock_download_html(monkeypatch, {podcast.feed_url: '<rss><channel>'})

    with pytest.raises(episode_lookup.EpisodeLookupError, match='Invalid RSS feed'):
        episode_lookup.resolve_episode_url(
            f'https://pca.st/episode/{EPISODE_IDS["pythonbytes"]}'
        )


def test_unrecognized_urls_are_not_resolved(monkeypatch):
    def unexpected_download(url):
        raise AssertionError(f'Unexpected download for {url}')

    monkeypatch.setattr(episode_lookup.io_, 'download_html', unexpected_download)

    assert episode_lookup.resolve_episode_url('https://example.test/episode/1') is None
    assert episode_lookup.resolve_episode_url(
        f'https://pocketcasts.com/podcast/python-bytes/{episode_lookup.PODCASTS[0].uuid}'
    ) is None
    assert not episode_lookup.is_pocketcasts_url('http://pocketcasts.com/episode/1')
    assert not episode_lookup.is_pocketcasts_url('https://user@pocketcasts.com/episode/1')
    assert not episode_lookup.is_pocketcasts_url('https://pocketcasts.com:444/episode/1')


def test_short_pcast_share_requires_pocketcasts_redirect(monkeypatch):
    class Response:
        url = (
            'https://pocketcasts.com/podcast/the-real-python-podcast/'
            f'{episode_lookup.PODCASTS[1].uuid}/episode/{EPISODE_IDS["realpython_153"]}'
        )
        history = [SimpleNamespace(url='https://pca.st/short')]

        @staticmethod
        def raise_for_status():
            raise requests.HTTPError('403 episode page')

    monkeypatch.setattr(episode_lookup.requests, 'get', lambda *args, **kwargs: Response())
    mock_download_html(monkeypatch)

    episode = episode_lookup.resolve_episode_url('https://pca.st/short')

    assert episode.rss_guid == 'realpython-feed-guid-153'


def test_short_pcast_share_can_redirect_to_episode_short_form(monkeypatch):
    calls = []

    class Response:
        url = f'https://pca.st/episode/{EPISODE_IDS["realpython_153"]}'

        @staticmethod
        def raise_for_status():
            return None

    def get(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(episode_lookup.requests, 'get', get)
    mock_download_html(monkeypatch)

    episode = episode_lookup.resolve_episode_url('https://pca.st/short')

    assert episode.rss_guid == 'realpython-feed-guid-153'
    assert calls == [
        (
            'https://pca.st/short',
            {
                'verify': False,
                'timeout': episode_lookup.io_.REQUEST_TIMEOUT,
                'allow_redirects': True,
            },
        )
    ]


def test_external_short_link_redirect_is_rejected(monkeypatch):
    class Response:
        url = 'https://example.test/episode/abc'

        @staticmethod
        def raise_for_status():
            return None

    monkeypatch.setattr(episode_lookup.requests, 'get', lambda *args, **kwargs: Response())

    with pytest.raises(episode_lookup.EpisodeLookupError, match='outside Pocket Casts'):
        episode_lookup.resolve_episode_url('https://pca.st/short')


def test_short_link_with_untrusted_intermediate_redirect_is_rejected(monkeypatch):
    class Response:
        url = (
            'https://pocketcasts.com/podcast/the-real-python-podcast/'
            f'{episode_lookup.PODCASTS[1].uuid}/episode/{EPISODE_IDS["realpython_153"]}'
        )
        history = [SimpleNamespace(url='https://attacker.example.test/redirect')]

        @staticmethod
        def raise_for_status():
            raise requests.HTTPError('403 episode page')

    monkeypatch.setattr(episode_lookup.requests, 'get', lambda *args, **kwargs: Response())

    with pytest.raises(episode_lookup.EpisodeLookupError, match='outside Pocket Casts'):
        episode_lookup.resolve_episode_url('https://pca.st/short')


def test_catalog_transport_error_is_propagated(monkeypatch):
    def timeout(url):
        raise requests.Timeout('catalog timed out')

    monkeypatch.setattr(episode_lookup.io_, 'download_html', timeout)

    with pytest.raises(requests.Timeout, match='catalog timed out'):
        episode_lookup.resolve_episode_url(
            f'https://pocketcasts.com/podcast/the-real-python-podcast/{episode_lookup.PODCASTS[1].uuid}'
            f'/episode/{EPISODE_IDS["realpython_153"]}'
        )


def test_invalid_episode_uuid_is_reported_without_catalog_request(monkeypatch):
    def unexpected_download(url):
        raise AssertionError(f'Unexpected download for {url}')

    monkeypatch.setattr(episode_lookup.io_, 'download_html', unexpected_download)

    with pytest.raises(episode_lookup.EpisodeLookupError, match='Invalid Pocket Casts episode UUID'):
        episode_lookup.resolve_episode_url('https://pca.st/episode/not-a-uuid')