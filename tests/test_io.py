import requests
import pytest

from memocast import io_


def test_download_html_sets_timeout_and_disables_verification(monkeypatch):
    response = requests.Response()
    response.status_code = 200
    response._content = b'<html>episode</html>'
    response.encoding = 'utf-8'
    calls = []

    def get(url, **kwargs):
        calls.append((url, kwargs))
        return response

    monkeypatch.setattr(io_.requests, 'get', get)

    assert io_.download_html('https://example.test/episode') == '<html>episode</html>'
    assert calls == [
        (
            'https://example.test/episode',
            {'verify': False, 'timeout': io_.REQUEST_TIMEOUT},
        )
    ]


def test_download_html_raises_for_http_errors(monkeypatch):
    response = requests.Response()
    response.status_code = 403
    response.url = 'https://example.test/episode'
    monkeypatch.setattr(io_.requests, 'get', lambda *args, **kwargs: response)

    with pytest.raises(requests.HTTPError, match='403'):
        io_.download_html(response.url)


def test_download_html_propagates_timeout(monkeypatch):
    def get(*args, **kwargs):
        raise requests.Timeout('request timed out')

    monkeypatch.setattr(io_.requests, 'get', get)

    with pytest.raises(requests.Timeout, match='request timed out'):
        io_.download_html('https://example.test/episode')