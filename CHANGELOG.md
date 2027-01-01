# Changelog

Notable changes to Shinichi. Versions follow [Semantic Versioning](https://semver.org/).

## [0.1.0] - Unreleased

First release under the Shinichi name. The version number starts again from 0.1.0.

### Changed

- Python 3.10 or newer is required.
- Usernames are fully encoded in URLs, so a name such as `a/b?c` is looked up as typed. Sites that put
  the username in the host name are skipped when the name does not fit there.
- Characters that file names cannot hold are percent-encoded in output files: `a/b` gives `a%2Fb.txt`.
- `--folderoutput` now applies to XLSX files as well as TXT and CSV.
- XLSX files are written with `openpyxl` directly. URLs are clickable links instead of
  `=HYPERLINK()` formulas.
- CSV and XLSX cells that start with `=`, `+`, `-` or `@` are saved as text, so a spreadsheet app
  does not run them as formulas.
- The command line code moved from `shinichi_project/shinichi.py` to `shinichi_project/cli.py`, and
  file output to `shinichi_project/export.py`. The `shinichi` command now points to
  `shinichi_project.cli:main`.
- The Docker image uses Debian bookworm and runs as a non-root user.
- Ctrl-C stops a scan at once instead of waiting for pending requests, and exits with code 130.
- CI runs ruff and a Docker build, on pull requests and on pushes to `main`. Online tests run weekly.

### Fixed

- `--output FILE` writes the file without `--txt` too. Before, nothing was saved and no error was shown.
  It is refused for a name with `{?}`, which overwrote the file for each variant.
- An unusable entry in a `--json` list is skipped with a warning instead of stopping the scan, and a list
  with no usable sites is an error. A local file whose name starts with `http` can be loaded.
- A username such as `a..b`, or one longer than 63 characters, no longer stops the whole scan. Sites that
  put the name in the host name are skipped, and an invalid address from a site is reported as an error.
- An empty username is rejected by every site instead of being reported as found.
- Response times no longer include the wait for a free connection slot.
- A connection that times out is reported as "Timeout Error", not "Error Connecting".
- A site list entry whose `errorType` is a list is checked the same way as one with a single value.
- 48 site entries that no longer gave correct results were replaced with the fixed versions from the
  Sherlock project, among them Instagram, Spotify, Discord.bio, Wikipedia, Duolingo, LeetCode, Kaggle and
  Hashnode. Each was tested with a known account and two random names.
- The proxy user name and password are no longer printed: `socks5://user:pass@host` is shown as
  `socks5://***@host`.
- `--timeout` rejects `nan`, `inf` and text, instead of accepting them.
- `--xlsx` no longer fails on a username with control characters. They are left out of the cells.
- A site that answers HEAD with 405 or 501 is asked again with GET, instead of being reported as
  "not found".
- More bot-check pages are recognised (Reddit, DDoS-Guard, TikTok, Houzz, Yandex SmartCaptcha and
  others), as is the Cloudflare `cf-mitigated: challenge` header. They are reported as blocked.
- Random usernames used to verify hits now fit every bundled site's naming rules. Before, 18 sites
  could skip one or both verification rounds, and 1337x, ResearchGate and RuneScape always did.
- Tuna: missing accounts are recognised by HTTP 500, and the sample username is a valid one.
- HTTP 401, 403, 408, 429 and 5xx answers are reported as undetermined instead of "found" or
  "not found". `--print-all` shows the code. A site that uses one of them for missing accounts lists
  it in `errorCode`.

### Added

- A misspelled `--site` name gets suggestions: `tiktk` suggests `TikTok`.
- A warning when no site gave a usable answer, so a network failure does not look like "not found".
- 123 sites from the Sherlock project (Modrinth, crates.io, NuGet Gallery, Wallhaven
  and more). Each one was tested with a known account and two random names before it was added. Sherlock
  entries that were blocked from the test network were left out.
- `--similar` checks similar names on one site chosen with `--site`. `katiee` also tries `katie` and
  `katieee` (a letter repeated less or more often), `kat1ee` (i written as 1) and `katiee0` to `katiee9`
  (a digit at the end). A summary line lists the names found.
- `--input-file FILE` reads usernames from a file, one per line (`-` for standard input). Blank lines
  and lines starting with `#` are skipped, and repeated names are checked once.
- `--filename-prefix PREFIX` adds a prefix to the TXT, CSV and XLSX file names.
- A counter in the terminal shows how many sites have answered during a scan.
- `LICENSE` file (MIT), keeping the upstream copyright notice.

### Removed

- 24 sites that no longer gave usable results, such as PyPi, npm, Trakt, Splits.io and PCGamer. The
  Sherlock project has dropped them as well. Each is recorded in `docs/removed-sites.md`.
- Unused dependencies `stem`, `certifi` and `pandas`. `tomli` is installed only on Python 3.10.
- The check for running `shinichi_project/shinichi.py` directly as a script.
- Author and maintainer fields inherited from the upstream project.
