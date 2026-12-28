"""Offline tests for proxy output, --timeout checking and XLSX control characters."""

import sys
from argparse import ArgumentTypeError

import pytest
from openpyxl import load_workbook

from shinichi_project import cli
from shinichi_project.export import write_xlsx
from shinichi_project.result import QueryResult, QueryStatus


@pytest.mark.parametrize("proxy,shown", [
    ("socks5://user:secret@127.0.0.1:9050", "socks5://***@127.0.0.1:9050"),
    ("http://user:p@ss:word@proxy.example:8080", "http://***@proxy.example:8080"),
    ("user:secret@proxy.example:8080", "***@proxy.example:8080"),
    ("socks5h://token@127.0.0.1:1080", "socks5h://***@127.0.0.1:1080"),
    ("socks5://127.0.0.1:9050", "socks5://127.0.0.1:9050"),
])
def test_proxy_credentials_are_hidden(proxy, shown):
    assert cli.redact_proxy_credentials(proxy) == shown


def test_proxy_password_is_not_printed(monkeypatch, capsys, tmp_path):
    def fake_scan(username, site_data, query_notify, **kwargs):
        return {}

    sites = tmp_path / "sites.json"
    sites.write_text('{"Fake": {"urlMain": "", "url": "http://example.invalid/{}", "errorType": "status_code",'
                     ' "username_claimed": "a"}}')
    monkeypatch.setattr(cli, "shinichi", fake_scan)
    monkeypatch.setattr(sys, "argv", ["shinichi", "--json", str(sites), "--proxy", "socks5://bob:hunter2@h:1", "alice"])
    cli.main()
    output = capsys.readouterr().out
    assert "socks5://***@h:1" in output
    assert "hunter2" not in output
    assert "bob" not in output


@pytest.mark.parametrize("value", ["nan", "NaN", "inf", "-inf", "0", "-1", "abc", ""])
def test_bad_timeout_is_rejected(value):
    with pytest.raises(ArgumentTypeError, match="positive number"):
        cli.timeout_check(value)


@pytest.mark.parametrize("value,expected", [("2.5", 2.5), ("60", 60.0)])
def test_good_timeout_is_accepted(value, expected):
    assert cli.timeout_check(value) == expected


def test_xlsx_drops_control_characters(tmp_path):
    username = "ali\x07ce"
    status = QueryResult(username, "Fake", "http://example.invalid/a\x00b", QueryStatus.CLAIMED)
    results = {"Fake": {"url_main": "http://example.invalid", "url_user": "http://example.invalid/a\x00b",
                        "status": status, "http_status": 200}}
    path = tmp_path / "out.xlsx"
    write_xlsx(str(path), username, results, include_all=False)
    row = [cell.value for cell in load_workbook(path)["results"][2]]
    assert row[0] == "alice"
    assert row[3] == "http://example.invalid/ab"
