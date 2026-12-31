import re
from typing import Iterable
from .. import io_
from bs4 import BeautifulSoup
from memocast.logging_ import logger
from .. import protocols

from .baseclass import BasePodcastParser


class TalkPythonToMeParser(BasePodcastParser):
    base_url = 'https://talkpython.fm'

    @staticmethod
    def get_podcast_short_name() -> str:
        return "TalkPython"

    def parse(self) -> Iterable[protocols.Url]:
        """Parse and return iterable Urls"""
        logger.info('Start parsing')
        episode_number = self.get_current_episode_number()
        episode_url = self.get_linked_url_podcast_source(episode_number)
        episode_source_html = io_.download_html(episode_url)
        urls = self.get_all_urls_from_podcast_html(episode_source_html)
        return urls

    def get_linked_url_podcast_source(self, episode_number) -> str:
        """Get source URL based on episode in podcast page"""
        return f'{self.__class__.base_url}/{episode_number}'

    def get_current_episode_number(self) -> int:
        """Get episode number from html"""
        if self.episode_number:
            return self.episode_number
        bs = BeautifulSoup(self.podcast_html, 'html.parser')
        episode_number = next(
            (
                match.group(1)
                for span in bs.find_all('span')
                if (match := re.match(r'^\s*E(\d+)\b', span.get_text(strip=True)))
            ),
            None,
        )
        if episode_number is None:
            raise ValueError('Unable to find Talk Python episode number')
        heading = bs.find('h1', {'id': 'dialog_title'})
        title = heading.get_text(' ', strip=True) if heading else ''
        self.title = f'#{episode_number} {title}'.strip()
        return int(episode_number)

    def get_all_urls_from_podcast_html(self, episode_source_html: str):
        urls = []
        raw_urls = {}
        bs = BeautifulSoup(episode_source_html, 'html.parser')
        for sub_link in bs.select('li a'):
            title = sub_link.get_text(' ', strip=True)
            url = sub_link.get('href')
            if self.is_supported_url(url) and title:
                raw_urls[title] = url.strip()
        for description, url in raw_urls.items():
            urls.append(protocols.Url(url, description, self))
        return urls
