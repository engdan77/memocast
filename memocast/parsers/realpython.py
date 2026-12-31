import re
from typing import Iterable, Optional
from .. import io_
from bs4 import BeautifulSoup
from memocast.logging_ import logger
from .. import protocols

from .baseclass import BasePodcastParser


class RealPythonParser(BasePodcastParser):
    base_url = 'https://realpython.com/podcasts/rpp'

    @staticmethod
    def get_podcast_short_name() -> str:
        return "RealPython"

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
            raise ValueError('Unable to find Real Python episode number')
        heading = bs.find('h1', {'id': 'dialog_title'})
        title = heading.get_text(' ', strip=True) if heading else ''
        self.title = f'#{episode_number} {title}'.strip()
        return int(episode_number)

    def get_episode_number_amongst_all(self, description: str) -> Optional[int]:
        html = io_.download_html(self.base_url)
        bs = BeautifulSoup(html, 'html.parser')
        episode_number = None
        for e in bs.find_all('a'):
            if description in e.text:
                label = e.get_text(' ', strip=True).split(':', 1)[0].split()
                if len(label) >= 2 and label[1].isdigit():
                    return int(label[1])
        raise ValueError(f'Unable to find Real Python episode for {description!r}')

    def get_all_urls_from_podcast_html(self, episode_source_html: str):
        bs = BeautifulSoup(episode_source_html, 'html.parser')
        urls = []
        subjects = ('Show Links:', 'Projects:', 'Additional Links:')
        for paragraph in bs.find_all('p'):
            if paragraph.get_text(' ', strip=True) not in subjects:
                continue
            for sibling in paragraph.find_next_siblings():
                if sibling.name in ('p', 'h1', 'h2', 'h3', 'h4'):
                    break
                if sibling.name != 'ul':
                    continue
                for link in sibling.find_all('a'):
                    description = link.get_text(' ', strip=True)
                    url = link.get('href')
                    if not self.is_supported_url(url) or not description:
                        continue
                    logger.debug(f'Found URL item {link}')
                    urls.append(protocols.Url(url.strip(), description, self))
                break
        return urls
