"""Offline tests for --similar."""

import sys

import pytest

from shinichi_project import cli
from shinichi_project.result import QueryResult, QueryStatus
from shinichi_project.shinichi import similar_usernames

REPEATS_OF_KATIEE = {"kkatiee", "kaatiee", "kattiee", "katiiee", "katieee", "katie"}


def test_example_from_the_feature_request():
    names = similar_usernames("katiee")
    assert names[0] == "katiee"
    assert {"katie", "katieee"} <= set(names)
    assert set(names) == {"katiee", "kat1ee", *REPEATS_OF_KATIEE, *(f"katiee{digit}" for digit in range(10))}


def test_i_becomes_1_in_each_place_and_in_all_places():
    assert {"1ris", "ir1s", "1r1s"} <= set(similar_usernames("iris"))
    assert "1an" in similar_usernames("Ian")
    assert not any("1" in name for name in similar_usernames("katee")[:7])


def test_digits_are_added_to_the_original_name_only():
    names = similar_usernames("katiee")
    assert [f"katiee{digit}" for digit in range(10)] == names[-10:]
    assert "katieee0" not in names
    assert "kat1ee0" not in names


@pytest.mark.parametrize("username,expected", [
    ("a", ["a", "aa"]),
    ("aa", ["aa", "aaa", "a"]),
    ("ab", ["ab", "aab", "abb"]),
    ("i", ["i", "ii", "1"]),
])
def test_small_names(username, expected):
    assert similar_usernames(username) == [*expected, *(f"{username}{digit}" for digit in range(10))]


def test_empty_name_stays_empty():
    assert similar_usernames("") == [""]


@pytest.mark.parametrize("username", ["katiee", "john_doe", "aaabbb", "x", "Émile", "a b"])
def test_names_are_unique_and_never_empty(username):
    names = similar_usernames(username)
    assert len(names) == len(set(names))
    assert all(names)
    assert names[0] == username


@pytest.fixture()
def run(monkeypatch, tmp_path):
    """Run the command line without network; return (usernames scanned, printed text)."""
    scanned = []

    def make(claimed):
        def fake_scan(username, site_data, query_notify, **kwargs):
            scanned.append(username)
            status = QueryStatus.CLAIMED if username in claimed else QueryStatus.AVAILABLE
            result = QueryResult(username, "Fake", "http://example.invalid/" + username, status)
            return {"Fake": {"url_main": "", "url_user": result.site_url_user, "status": result, "http_status": 200}}

        return fake_scan

    sites = tmp_path / "sites.json"
    sites.write_text('{"Fake": {"urlMain": "", "url": "http://example.invalid/{}", "errorType": "status_code",'
                     ' "username_claimed": "a"}, "Other": {"urlMain": "", "url": "http://example.invalid/{}",'
                     ' "errorType": "status_code", "username_claimed": "a"}}')
    monkeypatch.chdir(tmp_path)

    def go(*argv, claimed=()):
        monkeypatch.setattr(cli, "shinichi", make(set(claimed)))
        monkeypatch.setattr(sys, "argv", ["shinichi", "--json", str(sites), "--no-color", *argv])
        cli.main()
        return scanned

    return go


def test_scans_every_similar_name_and_lists_the_ones_found(run, capsys):
    scanned = run("katiee", "--similar", "--site", "Fake", claimed={"katie", "katiee"})
    assert scanned[0] == "katiee"
    assert set(scanned) == set(similar_usernames("katiee"))
    assert len(scanned) == 18
    output = capsys.readouterr().out
    assert "Checking 18 similar usernames on Fake" in output
    assert "Found on Fake: katiee, katie" in output


def test_summary_says_none_when_nothing_is_found(run, capsys):
    run("katiee", "--similar", "--site", "Fake")
    assert "Found on Fake: none" in capsys.readouterr().out


def test_without_the_flag_only_the_given_name_is_scanned(run):
    assert run("katiee", "--site", "Fake") == ["katiee"]


@pytest.mark.parametrize("extra,message", [
    ([], "--similar needs exactly one --site"),
    (["--site", "Fake", "--site", "Other"], "--similar needs exactly one --site"),
    (["--site", "Fake", "--output", "x.txt", "--txt"], "--output cannot be used with --similar"),
])
def test_similar_needs_one_site(run, capsys, extra, message):
    with pytest.raises(SystemExit) as exit_info:
        run("katiee", "--similar", *extra)
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err


def test_names_from_several_usernames_are_merged_without_repeats(run):
    scanned = run("ab", "aab", "--similar", "--site", "Fake")
    assert len(scanned) == len(set(scanned))
    assert {"ab", "aab", "abb", "aaab", "aabb", "ab0", "aab9"} <= set(scanned)
