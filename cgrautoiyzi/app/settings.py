"""Global settings — proxy storage, persisted to cgr_settings.json."""
import os, json, threading

_SETTINGS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cgr_settings.json')
_lock = threading.Lock()
_cache = {}


def _load():
    global _cache
    with _lock:
        if os.path.exists(_SETTINGS_PATH):
            try:
                with open(_SETTINGS_PATH, 'r') as f:
                    _cache = json.load(f)
            except Exception:
                _cache = {}
        return dict(_cache)


def _save():
    with _lock:
        with open(_SETTINGS_PATH, 'w') as f:
            json.dump(_cache, f, indent=2)


def get_proxy():
    """Return saved proxy string or empty string."""
    d = _load()
    return d.get('proxy', '')


def set_proxy(proxy_str):
    """Save proxy string."""
    _cache['proxy'] = proxy_str.strip()
    _save()


def get_proxy_formatted():
    """Return proxy as http://user:pass@host:port or empty."""
    p = get_proxy()
    if not p:
        return ''
    if '://' not in p:
        return f'http://{p}'
    return p


def get_proxy_dict():
    """Return {'http': ..., 'https': ...} or {} if no proxy."""
    p = get_proxy_formatted()
    if not p:
        return {}
    return {'http': p, 'https': p}


# load on import
_load()
