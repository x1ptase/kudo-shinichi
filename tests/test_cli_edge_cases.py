"""Offline tests for --output, --site suggestions, failed scans and bad site lists."""

import json
import sys

import pytest

from shinichi_project import cli
from shinichi_project.result import QueryResult, QueryStatus
from shinichi_project.sites import SitesInformation

GOOD = {"urlMain": "", "url": "http://example.invalid/{}", "errorType": "status_code", "username_claimed": "a"}


@pytest.fixture()
def run(monkeypatch, tmp_path):
    """Run the command line without network, with every site giving ``status``."""
    (tmp_path / "sites.json").write_text(json.dumps({"TikTok": GOOD, "GitHub": GOOD}))
    monkeypatch.chdir(tmp_path)

    def go(*argv, status=QueryStatus.CLAIMED):
        def fake_scan(username, site_data, query_notify, **kwargs):
            return {
                name: {"url_main": "", "url_user": "http://example.invalid/" + username, "http_status": 200,
                       "status": QueryResult(username, name, "", status)}
                for name in site_data
            }

        monkeypatch.setattr(cli, "shinichi", fake_scan)
        monkeypatch.setattr(sys, "argv", ["shinichi", "--json", "sites.json", *argv])
        cli.main()

    return go


def test_output_works_without_txt(run, tmp_path):
    run("alice", "--output", "result.txt")
    assert "http://example.invalid/alice" in (tmp_path / "result.txt").read_text()
    assert not (tmp_path / "alice.txt").exists()


def test_output_is_refused_for_several_names(run, tmp_path, capsys):
    with pytest.raises(SystemExit):
        run("a{?}b", "--output", "result.txt")
    assert "single username" in capsys.readouterr().out
    assert not (tmp_path / "result.txt").exists()


def test_misspelled_site_gets_a_suggestion(run, capsys):
    with pytest.raises(SystemExit):
        run("alice", "--site", "tiktk")
    assert "For 'tiktk', did you mean 'TikTok'?" in capsys.readouterr().out


def test_unrelated_site_gets_no_suggestion(run, capsys):
    with pytest.raises(SystemExit):
        run("alice", "--site", "zzzzzz")
    assert "did you mean" not in capsys.readouterr().out


@pytest.mark.parametrize("status,extra,warned", [
    (QueryStatus.UNKNOWN, [], True),
    (QueryStatus.WAF, [], True),
    (QueryStatus.UNKNOWN, ["--print-all"], False),
    (QueryStatus.AVAILABLE, [], False),
    (QueryStatus.ILLEGAL, [], False),
])
def test_warning_when_every_site_failed(run, capsys, status, extra, warned):
    run("alice", *extra, status=status)
    assert ("no site gave a usable answer for alice" in capsys.readouterr().err) is warned


@pytest.mark.parametrize("bad", [
    5,
    {key: value for key, value in GOOD.items() if key != "url"},
    {key: value for key, value in GOOD.items() if key != "errorType"},
    {**GOOD, "errorType": 5},
    {**GOOD, "errorType": []},
    {**GOOD, "errorType": "telepathy"},
    {**GOOD, "errorType": "message"},
    {**GOOD, "request_method": "DELETE"},
    {**GOOD, "regexCheck": "("},
])
def test_bad_entry_is_skipped(tmp_path, capsys, bad):
    path = tmp_path / "sites.json"
    path.write_text(json.dumps({"Bad": bad, "Good": GOOD}))
    assert [site.name for site in SitesInformation(str(path))] == ["Good"]
    assert "Skipping 1 unusable site(s): Bad (" in capsys.readouterr().err


@pytest.mark.parametrize("content", [[1], "text", {}, {"Bad": 5}])
def test_list_without_usable_sites_is_an_error(tmp_path, content):
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(content))
    with pytest.raises(ValueError, match=r"sites"):
        SitesInformation(str(path))


def test_local_file_may_start_with_http(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "http_sites.json").write_text(json.dumps({"Good": GOOD}))
    assert len(SitesInformation("http_sites.json")) == 1


def test_bundled_list_has_no_bad_entries(capsys):
    assert len(SitesInformation()) > 0
    assert capsys.readouterr().err == ""
