"""Regression tests for cache/utils helper definitions.

Defends against duplicate helper definitions introduced when multiple PRs from
the same author/session are squash-merged and both add the same helper. See
PR cleanup run 2026-07-28 / issue #740.
"""

import ast
import pathlib

import pytest

TEST_INPUT = "https://example.com/guide"
TEST_SOURCE = "direct_fetch"
TEST_RESULT = {"source": TEST_SOURCE, "content": "cached fixture"}


def test_empty_disk_cache_accepts_its_first_entry(monkeypatch, tmp_path):
    from scripts import utils
    from scripts.utils import cache as cache_utils
    from scripts.utils.cache import SQLiteCache as Cache

    with Cache(str(tmp_path / "empty-cache")) as cache:
        assert not cache
        monkeypatch.setattr(utils, "_get_cache", lambda: cache)

        cache_utils._save_to_cache(TEST_INPUT, TEST_SOURCE, TEST_RESULT)

        assert cache_utils._get_from_cache(TEST_INPUT, TEST_SOURCE) == TEST_RESULT
        assert len(cache) == 1


@pytest.mark.unit
class TestNoDuplicateHelpers:
    """Ensure cache helpers are defined exactly once after merges."""

    def test_l1_clear_defined_once(self):
        """Issue #740: two _l1_clear definitions coexisted on main.

        Uses AST (not inspect.getsource) to be robust against false positives
        from comments, docstrings, or string literals containing the substring
        ``def _l1_clear(``.
        """
        from scripts.utils import cache

        src = pathlib.Path(cache.__file__).read_text()
        tree = ast.parse(src)
        module_level_defs = [
            n.name
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "_l1_clear"
        ]
        assert len(module_level_defs) == 1, (
            "Duplicate _l1_clear helper detected in scripts/utils/cache.py. "
            "This regression appeared when two PRs from the same session "
            "added the helper and both squash-merged; see plans/GOAP_STATE.md "
            "(run 2026-07-28)."
        )

    def test_l1_clear_export_once_in_utils_all(self):
        """Issue #740: duplicates in scripts/utils/__init__.py __all__."""
        from scripts.utils import __all__ as utils_all

        assert utils_all.count("_l1_clear") == 1, (
            "Duplicate '_l1_clear' string in scripts.utils.__all__."
        )


@pytest.mark.unit
class TestL1ClearBehavior:
    """Verify the kept _l1_clear semantics (no .clear(), lock held)."""

    def test_l1_clear_resets_to_none(self):
        """The kept variant sets _cache = None (not calls .clear())."""
        from scripts.utils import cache

        original = cache._cache
        try:
            cache._cache = object()  # sentinel non-None
            cache._l1_clear()
            assert cache._cache is None, "_l1_clear must reset _cache to None"
        finally:
            cache._cache = original

    def test_l1_clear_traverses_cache_lock_global(self):
        """Verify _l1_clear references _cache_lock (no plain assignment path).

        Mocks ``_cache_lock`` with a sentinel context manager. The sentinel's
        ``__enter__`` records the call. If a future refactor drops the
        ``with _cache_lock:`` guard, this test fails.
        """
        from scripts.utils import cache

        entered = []

        class _SentinelLock:
            def __enter__(inner):
                entered.append(True)
                return inner

            def __exit__(inner, *exc):
                return False

        original_lock = cache._cache_lock
        original_cache = cache._cache
        try:
            cache._cache_lock = _SentinelLock()
            cache._cache = object()
            cache._l1_clear()
            assert entered == [True], (
                "_l1_clear must enter _cache_lock as a context manager"
            )
            assert cache._cache is None
        finally:
            cache._cache_lock = original_lock
            cache._cache = original_cache
