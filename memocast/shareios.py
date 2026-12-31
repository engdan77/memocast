from .episode_lookup import is_pocketcasts_url


def get_share_url_from_ios():
    import appex

    url = appex.get_url()
    okay = is_pocketcasts_url(url)
    if not okay:
        print(f'The URL you are sharing is {url} but we require a Pocket Casts URL')
    result = url if okay else None
    return result
