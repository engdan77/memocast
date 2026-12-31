import os

import pytest

from memocast.episode_lookup import resolve_episode_url


LIVE_EPISODES = (
    (
        'https://pca.st/episode/27f31cff-e93a-4017-9568-b18c3e3a4ac6',
        'PythonBytes',
        505,
    ),
    (
        'https://pocketcasts.com/podcast/the-real-python-podcast/6f21a8f0-422b-0138-9751-0acc26574db2/seeking-faster-text-processing-pythons-__repr__-vs-__str__/a363615d-633c-44f4-ad58-abce82862393',
        'RealPython',
        153,
    ),
    (
        'https://pocketcasts.com/podcast/the-real-python-podcast/6f21a8f0-422b-0138-9751-0acc26574db2/sharing-your-python-app-across-platforms-with-beeware/43682a9e-a7a8-4021-9da5-0734ab49eb0c',
        'RealPython',
        148,
    ),
    (
        'https://pocketcasts.com/podcast/talk-python-to-me/b6264df0-b4c5-0132-32ce-0b39892d38e0/the-intersection-of-tabular-data-and-generative-ai/648d2a6b-ba67-48f0-9a77-177ef4d84fde',
        'TalkPython',
        410,
    ),
)


@pytest.mark.live
@pytest.mark.skipif(
    os.environ.get('MEMOCAST_LIVE_TESTS') != '1',
    reason='Set MEMOCAST_LIVE_TESTS=1 to run live Pocket Casts checks',
)
@pytest.mark.parametrize(('url', 'expected_podcast', 'expected_number'), LIVE_EPISODES)
def test_live_episode_resolves_to_rss_guid(url, expected_podcast, expected_number):
    episode = resolve_episode_url(url)

    assert episode.podcast.short_name == expected_podcast
    assert episode.episode_number == expected_number
    assert episode.rss_guid