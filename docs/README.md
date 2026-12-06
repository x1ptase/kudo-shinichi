<p align="center">
  <img src="images/banner.svg" alt="Shinichi" width="100%"/>
</p>

Find which social networks and websites have an account for a given username.
Shinichi checks about 480 sites in parallel and prints the profile links it finds.

<p align="center">
  <img src="images/demo.svg" alt="Shinichi demo" width="85%"/>
</p>

## Quick start

Requires Python 3.9+.

```bash
make run NAME=user123
```

`make` creates `.venv`, installs the dependencies and runs the scan. Without `make`:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m shinichi_project user123
# or install the command: pip install -e . && shinichi user123
```

## Usage

```bash
shinichi user123                          # one username, all sites
shinichi user1 user2 user3                # several usernames
shinichi 'john{?}doe'                     # tries john_doe, john-doe and john.doe
shinichi user123 --site GitHub --site Reddit   # only some sites
shinichi user123 --print-all              # also show sites where it was not found
shinichi user123 --txt --csv --xlsx       # save results (user123.txt / .csv / .xlsx)
shinichi user123 --folderoutput results   # save into a folder
shinichi user123 --proxy socks5://127.0.0.1:9050   # go through a proxy / Tor
```

With `make`, pass options through `ARGS`:

```bash
make run NAME=user123 ARGS="--site GitHub --print-all"
make test      # offline tests
make help      # all targets
```

## How it works

- Each site is probed with the username and judged by HTTP status, an error message in the page, or a redirect.
- **False-positive check:** every hit is probed again with two random usernames. A site that also reports those as found is dropped as unreliable (`--no-verify` skips this; `--print-all` shows what was dropped).
- **Privacy:** the bundled `shinichi_project/resources/data.json` is used by default, so the only requests sent are the probes to the sites being scanned. `--remote` downloads the upstream site list instead.
- Results are hints, not proof: a matching username does not mean the same person, and sites change their pages over time.

## Options

```console
$ shinichi --help
usage: shinichi [-h] [--version] [--verbose] [--folderoutput FOLDEROUTPUT] [--output OUTPUT]
                [--csv] [--xlsx] [--site SITE_NAME] [--proxy PROXY_URL] [--dump-response]
                [--json JSON_FILE] [--timeout TIMEOUT] [--print-all] [--print-found]
                [--no-color] [--browse] [--no-verify] [--remote] [--local] [--nsfw] [--txt]
                [--ignore-exclusions]
                USERNAMES [USERNAMES ...]

Shinichi: Find Usernames Across Social Networks (Version 0.16.2)

positional arguments:
  USERNAMES             One or more usernames to check with social networks. Check similar
                        usernames using {?} (replace to '_', '-', '.').

options:
  -h, --help            show this help message and exit
  --version             Display version information and dependencies.
  --verbose, -v, -d, --debug
                        Display extra debugging information and metrics.
  --folderoutput FOLDEROUTPUT, -fo FOLDEROUTPUT
                        If using multiple usernames, the output of the results will be saved to
                        this folder.
  --output OUTPUT, -o OUTPUT
                        If using single username, the output of the result will be saved to this
                        file.
  --csv                 Create Comma-Separated Values (CSV) File.
  --xlsx                Create the standard file for the modern Microsoft Excel spreadsheet
                        (xlsx).
  --site SITE_NAME      Limit analysis to just the listed sites. Add multiple options to specify
                        more than one site.
  --proxy PROXY_URL, -p PROXY_URL
                        Make requests over a proxy. e.g. socks5://127.0.0.1:1080
  --dump-response       Dump the HTTP response to stdout for targeted debugging.
  --json JSON_FILE, -j JSON_FILE
                        Load the site list from this JSON file or URL instead of the bundled one.
  --timeout TIMEOUT     Time (in seconds) to wait for response to requests (Default: 60)
  --print-all           Output sites where the username was not found.
  --print-found         Output sites where the username was found (also if exported as file).
  --no-color            Don't color terminal output
  --browse, -b          Browse to all results on default browser.
  --no-verify           Skip the false-positive check (by default every hit is re-probed with a
                        random username and dropped if the site also reports that one as found).
  --remote              Download the site list and exclusions from the upstream online manifest
                        instead of using the bundled data.json (sends requests to third-party
                        servers; off by default).
  --local, -l           Deprecated: the bundled data.json is now the default.
  --nsfw                Include checking of NSFW sites from default list.
  --txt                 Enable creation of a txt file
  --ignore-exclusions   With --remote: ignore upstream exclusions (may return more false
                        positives)
```

Only scan accounts that are yours or that the owner has agreed to.
