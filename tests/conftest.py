import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: GPU/model-heavy host tests")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-slow", default=False):
        return
    skip = pytest.mark.skip(reason="pass --run-slow to run GPU audio host tests")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


def pytest_addoption(parser):
    parser.addoption("--run-slow", action="store_true", default=False,
                     help="run GPU-heavy audio host contract tests")
