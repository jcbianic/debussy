"""The `proves` marker's hook (ADR 0072, amended by card 309): each criterion a test declares, `@pytest.mark.proves("309:C1")`, is copied into
the test's `user_properties`, so that the JUnit file says it (`<property name="proves" value="309:C1"/>`) and `tools/report.py` reads it there.
A module of its own, loaded by the root `conftest.py` (`pytest_plugins`), so that a test can load it in a run of its own (`-p proves_plugin`)."""

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        for mark in item.iter_markers("proves"):
            item.user_properties.extend(("proves", criterion) for criterion in mark.args)
