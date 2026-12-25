"""Offline tests for the random usernames that hits are verified with."""

import re

import pytest

from shinichi_project import shinichi as module
from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryResult, QueryStatus


def test_every_bundled_site_accepts_a_control_username(sites_info):
    for _ in range(20):
        groups = module._group_by_control(sites_info)
        covered = {name for sites in groups.values() for name in sites}
        assert covered == set(sites_info)
        for control, sites in groups.items():
            for name, info in sites.items():
                assert re.search(info.get("regexCheck", ""), control), name


def test_sample_usernames_follow_their_site_rules(sites_info):
    broken = [
        name for name, info in sites_info.items()
        if not re.search(info.get("regexCheck", ""), info["username_claimed"])
    ]
    assert broken == []


@pytest.mark.parametrize("regex", [None, r"^[A-Za-z0-9]{4,12}$", r"^[a-zA-Z]{1,35}$", r"\w+_\w+"])
def test_site_that_accepts_any_name_is_dropped(monkeypatch, regex):
    """A site that says "found" for every name must fail, whatever its rules."""
    def scan(username, site_data, *args, progress=None, **kwargs):
        progress(len(site_data), len(site_data))
        return {
            name: {"status": QueryResult(username, name, "", QueryStatus.CLAIMED)}
            for name in site_data
        }

    monkeypatch.setattr(module, "_scan", scan)
    site = {"regexCheck": regex} if regex else {}
    results = module.shinichi("John_Smith", {"Fake": site}, QueryNotify(), verify=True)
    assert results["Fake"]["status"].status is QueryStatus.UNKNOWN


def test_progress_covers_all_groups_in_one_count(monkeypatch):
    calls = []

    class Recorder(QueryNotify):
        def progress(self, stage, done, total):
            calls.append((stage, done, total))

    def scan(username, site_data, *args, progress=None, **kwargs):
        for done in range(1, len(site_data) + 1):
            progress(done, len(site_data))
        return {
            name: {"status": QueryResult(username, name, "", QueryStatus.CLAIMED)}
            for name in site_data
        }

    monkeypatch.setattr(module, "_scan", scan)
    module.shinichi("John_Smith", {"A": {}, "B": {"regexCheck": r"\w+_\w+"}, "C": {}}, Recorder(), verify=True)
    for attempt in (1, 2):
        stage = f"Verifying hits, round {attempt} of 2"
        assert [call[1:] for call in calls if call[0] == stage] == [(1, 3), (2, 3), (3, 3)]
