<p align="center">
  <img src="docs/images/banner.svg" alt="Shinichi" width="100%"/>
</p>

Shinichi takes a username, asks 580 websites whether an account with that name exists, and then
cross-examines every "yes" before showing it to you.

<p align="center">
  <img src="docs/images/demo.svg" alt="Shinichi demo" width="85%"/>
</p>

## How a hit is decided

Some sites answer "found" for any name at all. Shinichi therefore does not trust a first answer.

1. **Filter.** If a username breaks a site's naming rules, that site is not contacted.
2. **Probe.** The remaining sites are queried in parallel (up to 20 at a time). Depending on the site,
   the verdict comes from the HTTP status, a "no such user" message in the page, or a redirect.
   Known bot-protection pages are recognised and never counted as a hit. Answers that mean "blocked"
   or "server failure" (HTTP 401, 403, 408, 429 and 5xx) are undetermined: neither found nor missing,
   unless the site is known to use that code for missing accounts.
3. **Cross-examine.** Each site that said "found" is asked again about two random usernames.
4. **Report.** The hit survives only if neither random name also comes back as found, blocked or
   undetermined. The random names are chosen to fit the site's naming rules.

Because of step 3, results are printed after the checks finish rather than one by one. In a terminal,
a counter shows how many sites have answered so far.
`--print-all` shows what was dropped and why. `--no-verify` turns steps 3 and 4 off: results come
sooner, with more false positives.

A surviving hit means the name is taken on that site. It does not show who owns the account.

## Install and run

Requires Python 3.10 or newer.

With `make`, which sets up `.venv` on first use with the newest Python 3.10+ it finds:

```bash
make run NAME=user123
make run NAME=user123 ARGS="--site GitHub --print-all"
```

By hand:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
shinichi user123
```

With Docker:

```bash
docker build -t shinichi .
docker run --rm shinichi user123
docker run --rm -v "$PWD:/shinichi" shinichi user123 --csv   # keep the output file
```

`python3 -m shinichi_project` works the same as the `shinichi` command.

## Common tasks

| I want to | Command |
|---|---|
| Check several names | `shinichi user1 user2 user3` |
| Check names from a file, one per line (`-` reads standard input) | `shinichi --input-file names.txt` |
| Try `john_doe`, `john-doe` and `john.doe` | `shinichi 'john{?}doe'` |
| Check only some sites | `shinichi user123 --site GitHub --site Reddit` |
| Find similar names on one site (`katiee` also tries `katie`, `katieee`, `kat1ee`, `katiee7`, ...) | `shinichi katiee --similar --site TikTok` |
| Include adult sites (23, skipped by default) | `shinichi user123 --nsfw` |
| See misses, errors and dropped hits | `shinichi user123 --print-all` |
| Give up on slow sites sooner (default 60 s) | `shinichi user123 --timeout 15` |
| Go through a proxy or Tor | `shinichi user123 --proxy socks5://127.0.0.1:9050` |
| Use another site list | `shinichi user123 --json my-sites.json` |

Naming a site with `--site` checks it even if it is an adult site. `--json` accepts a file or a URL.

## Saving results

Nothing is written to disk unless you ask.

| Option | Writes | Contents |
|---|---|---|
| `--txt` | `<username>.txt` | Found profile links and a total |
| `--csv` | `<username>.csv` | One row per found site, with HTTP status and response time |
| `--xlsx` | `<username>.xlsx` | The same columns as CSV, in a spreadsheet |

- With `--print-all`, CSV and XLSX list every site checked, not only the hits.
- `--folderoutput DIR` puts TXT, CSV and XLSX files in `DIR`, creating it if needed.
- Cells that start with `=`, `+`, `-` or `@` are saved as plain text, so opening a file in a
  spreadsheet app never runs them as formulas. XLSX links are clickable.
- `--filename-prefix PREFIX` puts `PREFIX` in front of every file name, for example `PREFIX-user123.csv`.
- `--output FILE` saves the TXT result to `FILE`, with or without `--txt`. It needs a single username.

Run `shinichi --help` for every option.

## What leaves your machine

The site list ships with the package, so a normal run contacts only the sites being checked. Those
sites see the username and your IP address (or your proxy's). Loading a list with `--json <URL>`
also contacts that URL.

## Development

```bash
make test    # tests that need no network
make lint    # ruff
make hooks   # block commits and pushes to main
make help    # all targets
```

Pull requests and pushes to `main` run ruff, the offline tests on Python 3.10 to 3.13, and a
Docker build. The online tests run once a week against live sites. Site definitions live in
`shinichi_project/resources/data.json`, described by `data.schema.json` next to it. Sites that could
not be checked reliably are recorded in [removed-sites.md](docs/removed-sites.md).

## Responsible use

Only look up your own accounts, or those of people who have agreed to it.

## Credits

Shinichi is based on [Sherlock](https://github.com/sherlock-project/sherlock) by the Sherlock Project
and its contributors. The site list and the core lookup code come from there. Both projects use the
MIT license; see [LICENSE](LICENSE).
