import json
from pathlib import Path

from flask import g

_CACHE = {}


def load_translations(app):
    base = Path(app.root_path).parent / "translations"
    for locale in app.config["SUPPORTED_LOCALES"]:
        path = base / f"{locale}.json"
        try:
            with open(path, encoding="utf-8") as fh:
                _CACHE[locale] = json.load(fh)
        except (OSError, ValueError):
            _CACHE[locale] = {}
    app.extensions["translations"] = _CACHE
    return _CACHE


def translations():
    return _CACHE


def current_locale():
    return getattr(g, "locale", "en")


def t(key, **params):
    locale = current_locale()
    table = _CACHE.get(locale) or _CACHE.get("en") or {}
    value = table.get(key)
    if value is None:
        value = (_CACHE.get("en") or {}).get(key, key)
    value = str(value)
    for name, val in params.items():
        value = value.replace("{" + name + "}", str(val))
    return value


def missing_keys():
    base = _CACHE.get("en", {})
    report = {}
    for locale, table in _CACHE.items():
        report[locale] = sorted(set(base) - set(table))
    return report
