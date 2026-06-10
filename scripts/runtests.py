#!/usr/bin/env python3
"""Minimal pytest-compatible test runner for the offline sandbox.

The test suite is standard pytest (plain asserts, test_* functions, tmp_path,
pytest.raises/approx/fixture). On a machine with pytest installed, just run
`pytest` — this runner exists only because the dev sandbox has no PyPI access.

Usage: python3 scripts/runtests.py [substring-filter ...]
"""
import importlib.util
import inspect
import shutil
import sys
import tempfile
import traceback
import types
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def _install_pytest_shim():
    try:
        import pytest  # noqa: F401
        return False
    except ImportError:
        pass
    shim = types.ModuleType("pytest")

    @contextmanager
    def raises(exc, match=None):
        class Info:
            value = None
        info = Info()
        try:
            yield info
        except exc as e:
            info.value = e
            if match is not None:
                import re
                assert re.search(match, str(e)), f"pattern {match!r} not found in {str(e)!r}"
        else:
            raise AssertionError(f"expected {exc.__name__} to be raised")

    class approx:
        def __init__(self, expected, rel=1e-6, abs=1e-12):
            self.expected, self.rel, self.abs = expected, rel, abs

        def __eq__(self, other):
            e = self.expected
            return abs(other - e) <= max(self.rel * abs(e), self.abs)

        def __req__(self, other):
            return self.__eq__(other)

    def fixture(fn=None, **kw):
        def deco(f):
            f._is_fixture = True
            return f
        return deco(fn) if fn else deco

    def skip(reason=""):
        raise _SkipTest(reason)

    class _SkipTest(Exception):
        pass

    def importorskip(modname, reason=None):
        try:
            return __import__(modname)
        except ImportError:
            raise _SkipTest(reason or f"{modname} not installed")

    class _Mark:
        def __getattr__(self, name):
            def deco(*a, **k):
                if a and callable(a[0]):
                    return a[0]
                return lambda f: f
            return deco

    shim.raises = raises
    shim.importorskip = importorskip
    shim.approx = approx
    shim.fixture = fixture
    shim.skip = skip
    shim.mark = _Mark()
    shim._SkipTest = _SkipTest
    sys.modules["pytest"] = shim
    return True


def main():
    filters = sys.argv[1:]
    shimmed = _install_pytest_shim()
    import pytest as pt
    skip_exc = getattr(pt, "_SkipTest", None) or type("never", (BaseException,), {})

    test_files = sorted((ROOT / "tests").rglob("test_*.py"))
    passed = failed = skipped = 0
    failures = []
    for tf in test_files:
        modname = "tests_" + tf.stem + "_" + str(abs(hash(tf)))[:6]
        spec = importlib.util.spec_from_file_location(modname, tf)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except BaseException as e:
            if type(e).__name__ in ("_SkipTest", "Skipped"):
                skipped += 1          # whole module skipped (importorskip)
                continue
            failed += 1
            failures.append((str(tf), traceback.format_exc()))
            continue
        fixtures = {n: f for n, f in vars(mod).items()
                    if callable(f) and getattr(f, "_is_fixture", False)}
        for name, fn in sorted(vars(mod).items()):
            if not (name.startswith("test_") and callable(fn)):
                continue
            label = f"{tf.relative_to(ROOT)}::{name}"
            if filters and not any(f in label for f in filters):
                continue
            params = inspect.signature(fn).parameters
            kwargs, tmpdirs = {}, []
            try:
                for p in params:
                    if p == "tmp_path":
                        d = Path(tempfile.mkdtemp(prefix="prtest_"))
                        tmpdirs.append(d)
                        kwargs[p] = d
                    elif p in fixtures:
                        kwargs[p] = fixtures[p]()
                fn(**kwargs)
                passed += 1
            except skip_exc:
                skipped += 1
            except Exception:
                failed += 1
                failures.append((label, traceback.format_exc()))
            finally:
                for d in tmpdirs:
                    shutil.rmtree(d, ignore_errors=True)
    for label, tb in failures:
        print(f"\nFAIL {label}\n{tb}")
    mode = "shim" if shimmed else "pytest-lib"
    print(f"\n[{mode}] {passed} passed, {failed} failed, {skipped} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
