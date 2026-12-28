"""Offline tests for --input-file and --filename-prefix."""

import io
import os
import sys

import pytest

from shinichi_project import cli
from shinichi_project.export import output_path
from shinichi_project.result import QueryResult, QueryStatus


@pytest.fixture()
def scanned(monkeypatch, tmp_path):
    """Run the command line without network and return the usernames it scanned."""
    names = []

    def fake_scan(username, site_data, query_notify, **kwargs):
        names.append(username)
        status = QueryResult(username, "Fake", "http://example.invalid/" + username, QueryStatus.CLAIMED)
        return {"Fake": {"url_main": "", "url_user": status.site_url_user, "status": status, "http_status": 200}}

    sites = tmp_path / "sites.json"
    sites.write_text('{"Fake": {"urlMain": "", "url": "http://example.invalid/{}", "errorType": "status_code",'
                     ' "username_claimed": "a"}}')
    monkeypatch.setattr(cli, "shinichi", fake_scan)
    monkeypatch.chdir(tmp_path)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["shinichi", "--json", str(sites), *argv])
        cli.main()
        return names

    return run


def test_reads_names_skipping_blanks_and_comments(tmp_path):
    path = tmp_path / "names.txt"
    path.write_text("\ufeffalice\n\n  # comment\n  bob  \r\ncarol\n", encoding="utf-8")
    assert cli.read_usernames(str(path)) == ["alice", "bob", "carol"]


def test_reads_standard_input(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("alice\nbob\n"))
    assert cli.read_usernames("-") == ["alice", "bob"]


def test_merge_keeps_order_and_drops_repeats():
    assert cli.merge_usernames(["b", "a"], ["a", "c", "b"]) == ["b", "a", "c"]


def test_names_from_file_and_command_line_are_both_scanned(scanned, tmp_path):
    (tmp_path / "names.txt").write_text("bob\nalice\n")
    assert scanned("alice", "--input-file", "names.txt") == ["alice", "bob"]


def test_wildcards_in_file_are_expanded(scanned, tmp_path):
    (tmp_path / "names.txt").write_text("a{?}b\n")
    assert scanned("--input-file", "names.txt") == ["a_b", "a-b", "a.b"]


def test_missing_file_is_a_usage_error(scanned, capsys):
    with pytest.raises(SystemExit) as exit_info:
        scanned("--input-file", "no-such-file.txt")
    assert exit_info.value.code == 2
    assert "could not read no-such-file.txt" in capsys.readouterr().err


def test_empty_file_means_no_usernames(scanned, tmp_path, capsys):
    (tmp_path / "names.txt").write_text("# nothing here\n")
    with pytest.raises(SystemExit):
        scanned("--input-file", "names.txt")
    assert "required: USERNAMES" in capsys.readouterr().err


def test_unknown_option_is_still_an_error(scanned, capsys):
    with pytest.raises(SystemExit):
        scanned("alice", "--egiotr")
    assert "unrecognized arguments: --egiotr" in capsys.readouterr().err


def test_prefix_applies_to_every_file(scanned, tmp_path):
    scanned("alice", "--txt", "--csv", "--xlsx", "--filename-prefix", "run1-", "--folderoutput", "out")
    assert sorted(os.listdir(tmp_path / "out")) == ["run1-alice.csv", "run1-alice.txt", "run1-alice.xlsx"]


def test_prefix_cannot_leave_the_folder():
    assert output_path("alice", "txt", "out", "../x/") == os.path.join("out", "..%2Fx%2Falice.txt")
    assert output_path("alice", "txt") == "alice.txt"
