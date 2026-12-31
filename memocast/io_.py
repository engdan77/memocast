import requests
from .protocols import DeviceType

requests.packages.urllib3.disable_warnings()

REQUEST_TIMEOUT = 15


def get_device_and_import_modules() -> DeviceType:
    """import required packages and return type"""
    try:
        import clipboard as iosclipboard
    except ImportError:
        device = DeviceType.other
    else:
        device = DeviceType.ios
    return device


def download_html(url: str) -> str:
    """Download a URL and reject unsuccessful HTTP responses."""
    response = requests.get(url, verify=False, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.text
