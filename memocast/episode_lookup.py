import json
import uuid
import xml.etree.ElementTree as ET
from typing import NamedTuple, Optional
from urllib.parse import urlsplit

import requests

from . import io_


class Podcast(NamedTuple):
    short_name: str
    uuid: str
    feed_url: str


class ResolvedEpisode(NamedTuple):
    podcast: Podcast
    pocketcasts_episode_uuid: str
    episode_number: Optional[int]
    title: str
    audio_url: str
    rss_guid: str
    publisher_url: str
    notes_html: str


class EpisodeLookupError(ValueError):
    """Raised when a shared episode cannot be resolved unambiguously."""


PODCASTS = (
    Podcast(
        'PythonBytes',
        '38fe3d80-8823-0134-9073-3327a14bcdba',
        'https://pythonbytes.fm/episodes/rss',
    ),
    Podcast(
        'RealPython',
        '6f21a8f0-422b-0138-9751-0acc26574db2',
        'https://realpython.com/podcasts/rpp/feed',
    ),
    Podcast(
        'TalkPython',
        'b6264df0-b4c5-0132-32ce-0b39892d38e0',
        'https://talkpython.fm/episodes/rss',
    ),
)

CATALOG_URL = 'https://podcast-api.pocketcasts.com/podcast/full/{podcast_uuid}'
POCKETCASTS_HOSTS = {'pocketcasts.com', 'www.pocketcasts.com', 'play.pocketcasts.com'}


def resolve_episode_url(shared_url: str) -> Optional[ResolvedEpisode]:
    """Resolve a supported Pocket Casts episode share through its RSS GUID."""
    parsed = _parse_url(shared_url)
    if parsed is None:
        return None

    host, path = parsed
    show, episode_uuid = _identify_episode_url(host, path)
    if episode_uuid is None and host == 'pca.st' and len(path) == 1:
        host, path = _follow_short_share(shared_url)
        show, episode_uuid = _identify_episode_url(host, path)
    if episode_uuid is None:
        return None

    if show is not None:
        catalog_episode = _find_catalog_episode(show, episode_uuid)
        return _resolve_rss_episode(show, catalog_episode)

    matches = []
    for podcast in PODCASTS:
        catalog_episodes = _get_catalog_episodes(podcast)
        matches.extend(
            (podcast, episode)
            for episode in catalog_episodes
            if _episode_uuid_matches(episode, episode_uuid)
        )
    if not matches:
        raise EpisodeLookupError(
            f'Pocket Casts episode {episode_uuid} was not found in supported podcast catalogs'
        )
    if len(matches) != 1:
        raise EpisodeLookupError(
            f'Pocket Casts episode {episode_uuid} matched multiple supported podcasts'
        )
    podcast, catalog_episode = matches[0]
    return _resolve_rss_episode(podcast, catalog_episode)


def is_pocketcasts_url(url: str) -> bool:
    """Return whether a URL uses a recognized Pocket Casts host."""
    return _parse_url(url) is not None


def _parse_url(url: str):
    if not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return None
    if parsed.scheme.lower() != 'https' or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    try:
        if parsed.port not in (None, 443):
            return None
    except ValueError:
        return None
    host = parsed.hostname.lower()
    if host not in POCKETCASTS_HOSTS | {'pca.st'}:
        return None
    return host, [part for part in parsed.path.split('/') if part]


def _identify_episode_url(host: str, path):
    if path and path[0] == 'episode' and len(path) == 2:
        return None, _normalize_episode_uuid(path[1])
    if host == 'pca.st' or not path or path[0] != 'podcast' or len(path) < 5:
        return None, None

    show_uuid = _normalize_episode_uuid(path[2])
    show = next((podcast for podcast in PODCASTS if podcast.uuid == show_uuid), None)
    if show is None:
        return None, None
    return show, _normalize_episode_uuid(path[-1])


def _normalize_episode_uuid(value):
    try:
        return str(uuid.UUID(value))
    except (AttributeError, TypeError, ValueError) as error:
        raise EpisodeLookupError(f'Invalid Pocket Casts episode UUID: {value!r}') from error


def _episode_uuid_matches(episode: dict, episode_uuid: str) -> bool:
    try:
        return _normalize_episode_uuid(episode.get('uuid')) == episode_uuid
    except EpisodeLookupError:
        return False


def _follow_short_share(url: str):
    response = requests.get(
        url,
        verify=False,
        timeout=io_.REQUEST_TIMEOUT,
        allow_redirects=True,
    )
    for redirect in getattr(response, 'history', []):
        if _parse_url(getattr(redirect, 'url', None)) is None:
            raise EpisodeLookupError('Pocket Casts short link redirected outside Pocket Casts')
    destination = _parse_url(response.url)
    if destination is None or destination[0] not in POCKETCASTS_HOSTS | {'pca.st'}:
        raise EpisodeLookupError('Pocket Casts short link redirected outside Pocket Casts')
    if _identify_episode_url(*destination)[1] is None:
        response.raise_for_status()
        raise EpisodeLookupError('Pocket Casts short link did not resolve to an episode URL')
    return destination


def _find_catalog_episode(podcast: Podcast, episode_uuid: str):
    matches = [
        episode
        for episode in _get_catalog_episodes(podcast)
        if _episode_uuid_matches(episode, episode_uuid)
    ]
    if not matches:
        raise EpisodeLookupError(
            f'Pocket Casts episode {episode_uuid} was not found in {podcast.short_name}'
        )
    if len(matches) != 1:
        raise EpisodeLookupError(
            f'Pocket Casts episode {episode_uuid} is duplicated in {podcast.short_name}'
        )
    return matches[0]


def _get_catalog_episodes(podcast: Podcast):
    catalog_url = CATALOG_URL.format(podcast_uuid=podcast.uuid)
    try:
        payload = json.loads(io_.download_html(catalog_url))
    except (TypeError, json.JSONDecodeError) as error:
        raise EpisodeLookupError(f'Invalid Pocket Casts catalog response for {podcast.short_name}') from error
    if not isinstance(payload, dict) or not isinstance(payload.get('podcast'), dict):
        raise EpisodeLookupError(f'Missing podcast data in Pocket Casts catalog for {podcast.short_name}')
    catalog = payload['podcast']
    catalog_uuid = catalog.get('uuid')
    if not isinstance(catalog_uuid, str) or catalog_uuid.lower() != podcast.uuid:
        raise EpisodeLookupError(f'Unexpected podcast identity in Pocket Casts catalog for {podcast.short_name}')
    episodes = catalog.get('episodes')
    if not isinstance(episodes, list):
        raise EpisodeLookupError(f'Missing episode list in Pocket Casts catalog for {podcast.short_name}')
    return [episode for episode in episodes if isinstance(episode, dict)]


def _resolve_rss_episode(podcast: Podcast, catalog_episode: dict) -> ResolvedEpisode:
    audio_url = catalog_episode.get('url')
    if not isinstance(audio_url, str) or not audio_url.strip():
        raise EpisodeLookupError('Pocket Casts catalog episode has no audio URL')

    try:
        root = ET.fromstring(io_.download_html(podcast.feed_url))
    except ET.ParseError as error:
        raise EpisodeLookupError(f'Invalid RSS feed for {podcast.short_name}') from error
    items = [element for element in root.iter() if _local_name(element.tag) == 'item']
    enclosure_matches = [
        item
        for item in items
        for enclosure in _children(item, 'enclosure')
        if enclosure.get('url') == audio_url
    ]
    if not enclosure_matches:
        raise EpisodeLookupError(
            f'No {podcast.short_name} RSS item matches the catalog audio URL for {catalog_episode.get("uuid")}'
        )
    if len(enclosure_matches) != 1:
        raise EpisodeLookupError('Pocket Casts audio URL matched multiple RSS enclosure entries')

    item = enclosure_matches[0]
    guid_elements = _children(item, 'guid')
    if len(guid_elements) != 1:
        raise EpisodeLookupError('RSS episode must have exactly one GUID')
    rss_guid = _element_text(guid_elements[0])
    if not rss_guid:
        raise EpisodeLookupError('RSS episode GUID is empty')
    matching_guids = [
        _element_text(guid)
        for rss_item in items
        for guid in _children(rss_item, 'guid')
        if _element_text(guid) == rss_guid
    ]
    if len(matching_guids) != 1:
        raise EpisodeLookupError(f'RSS GUID {rss_guid!r} is not unique')

    episode_number = catalog_episode.get('number')
    try:
        episode_number = int(episode_number) if episode_number is not None else None
    except (TypeError, ValueError):
        episode_number = None
    title = _first_child_text(item, 'title') or catalog_episode.get('title', '')
    publisher_url = _first_child_text(item, 'link')
    notes_html = _first_child_text(item, 'encoded') or _first_child_text(item, 'description')
    return ResolvedEpisode(
        podcast,
        _normalize_episode_uuid(catalog_episode.get('uuid')),
        episode_number,
        title.strip() if isinstance(title, str) else '',
        audio_url,
        rss_guid,
        publisher_url,
        notes_html,
    )


def _children(element, name: str):
    return [child for child in element if _local_name(child.tag) == name]


def _first_child_text(element, name: str) -> str:
    children = _children(element, name)
    return _element_text(children[0]) if children else ''


def _element_text(element) -> str:
    return ''.join(element.itertext()).strip()


def _local_name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]