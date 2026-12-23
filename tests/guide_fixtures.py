"""Guias mínimos versionados: os testes não dependem de hsr/, genshin/ e zzz/, que ficam fora do Git."""

import os
from contextlib import contextmanager
from unittest.mock import patch

import meta_comparator

GUIDES_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "guides")
_CACHES = ("_CACHE", "_GUIDE_DIR_INDEX_CACHE", "_GUIDE_PRELIM_CACHE")


@contextmanager
def use_guide_fixtures():
    """Aponta a busca de guias para tests/fixtures/guides, com caches vazios na entrada e isolados na saída."""
    with patch.object(meta_comparator, "BASE_DIR", GUIDES_ROOT):
        with patch.multiple(meta_comparator, **{name: {} for name in _CACHES}):
            yield
