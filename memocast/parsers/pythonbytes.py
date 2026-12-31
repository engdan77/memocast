from typing import Iterable
from .. import io_
from bs4 import BeautifulSoup
from memocast.logging_ import logger
from .. import protocols

from .baseclass import BasePodcastParser


class PythonBytesParser(BasePodcastParser):
    base_url = 'https://pythonbytes.fm'

    @staticmethod
    def get_podcast_short_name() -> str:
        return "PythonBytes"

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
        heading = bs.find('h1', {'id': 'dialog_title'})
        if heading is None:
            raise ValueError('Unable to find Python Bytes episode title')
        episode_number, separator, title = heading.get_text(' ', strip=True).strip('#\n ').partition(':')
        if not separator:
            raise ValueError('Unable to find Python Bytes episode number')
        episode_number = episode_number.strip()
        title = title.strip()
        self.title = f'#{episode_number} {title}'
        return int(episode_number)

    def get_all_urls_from_podcast_html(self, episode_source_html: str):
        bs = BeautifulSoup(episode_source_html, 'html.parser')
        urls = []
        for a in bs.find_all('a'):
            url = a.get('href')
            description = a.get_text(' ', strip=True)
            if not self.is_supported_url(url) or not description:
                continue
            logger.debug(f'Found URL item {a}')
            urls.append(protocols.Url(url.strip(), description, self))
        # Removing unnecessary links
        urls = [u for u in urls if not any(u.url.startswith(_) for _ in ('#play-at', '#transcript-section'))]
        return urls
