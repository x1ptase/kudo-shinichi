"""Shinichi Command Line Module

Parses arguments, runs the scan for each username and writes the requested
output files.
"""

from __future__ import annotations

import math
import os
import re
import signal
import sys
from argparse import ArgumentParser, ArgumentTypeError, RawDescriptionHelpFormatter
from difflib import get_close_matches

from colorama import Fore, Style, init

from shinichi_project import __longname__, __shortname__, __version__
from shinichi_project.export import output_path, write_csv, write_txt, write_xlsx
from shinichi_project.notify import QueryNotifyPrint
from shinichi_project.result import QueryStatus
from shinichi_project.shinichi import check_for_parameter, multiple_usernames, shinichi, similar_usernames
from shinichi_project.sites import SitesInformation


def timeout_check(value):
    """Check Timeout Argument.

    Checks timeout for validity.

    Keyword Arguments:
    value                  -- Time in seconds to wait before timing out request.

    Return Value:
    Floating point number representing the time (in seconds) that should be
    used for the timeout.

    NOTE:  Will raise an exception if the timeout in invalid.
    """

    try:
        float_value = float(value)
    except (TypeError, ValueError) as error:
        raise ArgumentTypeError(
            f"Invalid timeout value: {value}. Timeout must be a positive number."
        ) from error

    # "nan" and "inf" are numbers to float(), but make no sense as a timeout.
    if not math.isfinite(float_value) or float_value <= 0:
        raise ArgumentTypeError(
            f"Invalid timeout value: {value}. Timeout must be a positive number."
        )

    return float_value


def redact_proxy_credentials(proxy: str) -> str:
    """Hide the user name and password in a proxy URL, for printing.

    Everything up to the last ``@`` is hidden, so a password that contains
    ``@`` is not partly shown.
    """
    return re.sub(r"^((?:[A-Za-z][A-Za-z0-9+.-]*://)?).*@", r"\1***@", proxy)


def read_usernames(path: str) -> list[str]:
    """Read usernames from ``path`` (``-`` is standard input), one per line.

    Blank lines and lines that start with ``#`` are skipped.
    """
    if path == "-":
        text = sys.stdin.read()
    else:
        with open(path, encoding="utf-8") as file:
            text = file.read()
    lines = (line.strip() for line in text.removeprefix("\ufeff").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def merge_usernames(*groups: list[str]) -> list[str]:
    """Join lists of usernames, dropping repeats and keeping the first order."""
    return list(dict.fromkeys(name for group in groups for name in group))


def main():
    """Run the command line, and stop at once on Ctrl-C."""
    # Set explicitly: a process started in the background may inherit "ignore".
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        run()
    except KeyboardInterrupt:
        print(f"{Style.RESET_ALL}\nStopped.")
        sys.stdout.flush()
        # A normal exit waits for every request thread, up to --timeout each.
        # 130 is the usual exit code for a program stopped by Ctrl-C.
        os._exit(130)


def run():
    """Parse arguments, scan each username and write the requested files."""
    parser = ArgumentParser(
        formatter_class=RawDescriptionHelpFormatter,
        description=f"{__longname__} (Version {__version__})",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{__shortname__} v{__version__}",
        help="Display version information and dependencies.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        "-d",
        "--debug",
        action="store_true",
        dest="verbose",
        default=False,
        help="Display extra debugging information and metrics.",
    )
    parser.add_argument(
        "--folderoutput",
        "-fo",
        dest="folderoutput",
        help="Save TXT, CSV and XLSX files in this folder (created if missing).",
    )
    parser.add_argument(
        "--output",
        "-o",
        dest="output",
        help="Save the TXT result to this file (turns on --txt). Needs a single username.",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        dest="csv",
        default=False,
        help="Create Comma-Separated Values (CSV) File.",
    )
    parser.add_argument(
        "--xlsx",
        action="store_true",
        dest="xlsx",
        default=False,
        help="Create the standard file for the modern Microsoft Excel spreadsheet (xlsx).",
    )
    parser.add_argument(
        "--site",
        action="append",
        metavar="SITE_NAME",
        dest="site_list",
        default=[],
        help="Limit analysis to just the listed sites. Add multiple options to specify more than one site.",
    )
    parser.add_argument(
        "--proxy",
        "-p",
        metavar="PROXY_URL",
        action="store",
        dest="proxy",
        default=None,
        help="Make requests over a proxy. e.g. socks5://127.0.0.1:1080",
    )
    parser.add_argument(
        "--dump-response",
        action="store_true",
        dest="dump_response",
        default=False,
        help="Dump the HTTP response to stdout for targeted debugging.",
    )
    parser.add_argument(
        "--json",
        "-j",
        metavar="JSON_FILE",
        dest="json_file",
        default=None,
        help="Load the site list from this JSON file or URL instead of the bundled one.",
    )
    parser.add_argument(
        "--timeout",
        action="store",
        metavar="TIMEOUT",
        dest="timeout",
        type=timeout_check,
        default=60,
        help="Time (in seconds) to wait for response to requests (Default: 60)",
    )
    parser.add_argument(
        "--print-all",
        action="store_true",
        dest="print_all",
        default=False,
        help="Output sites where the username was not found.",
    )
    parser.add_argument(
        "--print-found",
        action="store_true",
        dest="print_found",
        default=True,
        help="Output sites where the username was found (also if exported as file).",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        dest="no_color",
        default=False,
        help="Don't color terminal output",
    )
    parser.add_argument(
        "username",
        nargs="*",
        metavar="USERNAMES",
        action="store",
        help="One or more usernames to check with social networks. Check similar usernames using {?} (replace to '_', '-', '.').",
    )
    parser.add_argument(
        "--input-file",
        metavar="FILE",
        dest="input_file",
        help="Read usernames from FILE, one per line (use - for standard input). "
             "Blank lines and lines starting with # are skipped.",
    )
    parser.add_argument(
        "--filename-prefix",
        metavar="PREFIX",
        dest="filename_prefix",
        default="",
        help="Add PREFIX to the start of the TXT, CSV and XLSX file names.",
    )
    parser.add_argument(
        "--similar",
        action="store_true",
        dest="similar",
        default=False,
        help="Also check similar names: letters repeated more or less often (katiee: katie, katieee), "
             "i written as 1 (kat1ee) and a digit at the end (katiee7). Needs exactly one --site.",
    )
    parser.add_argument(
        "--browse",
        "-b",
        action="store_true",
        dest="browse",
        default=False,
        help="Browse to all results on default browser.",
    )

    parser.add_argument(
        "--no-verify",
        action="store_true",
        dest="no_verify",
        default=False,
        help="Skip the false-positive check (by default every hit is re-probed "
             "with two random usernames and dropped if the site reports either "
             "one as found).",
    )

    parser.add_argument(
        "--local",
        "-l",
        action="store_true",
        default=False,
        help="Deprecated: the bundled data.json is now the default.",
    )

    parser.add_argument(
        "--nsfw",
        action="store_true",
        default=False,
        help="Include checking of NSFW sites from default list.",
    )

    parser.add_argument(
        "--txt",
        action="store_true",
        dest="output_txt",
        default=False,
        help="Enable creation of a txt file",
    )

    args, unknown = parser.parse_known_args()

    if args.input_file is not None:
        try:
            file_usernames = read_usernames(args.input_file)
        except (OSError, UnicodeDecodeError) as error:
            parser.error(f"could not read {args.input_file}: {error}")
        args.username = merge_usernames(args.username, file_usernames)
    else:
        args.username = merge_usernames(args.username)

    # Checked by hand, so that a missing username is reported before an
    # unknown option, as it is for a required argument.
    if not args.username:
        parser.error("the following arguments are required: USERNAMES")
    if unknown:
        parser.error(f"unrecognized arguments: {' '.join(unknown)}")

    # Make prompts
    if args.proxy is not None:
        print("Using the proxy: " + redact_proxy_credentials(args.proxy))

    if args.no_color:
        # Disable color output.
        init(strip=True, convert=False)
    else:
        # Enable color output.
        init(autoreset=True)

    # Check if both output methods are entered as input.
    if args.output is not None and args.folderoutput is not None:
        print("You can only use one of the output methods.")
        sys.exit(1)

    # Check validity for single username output.
    # A name with {?} stands for several names.
    if args.output is not None and (len(args.username) != 1 or check_for_parameter(args.username[0])):
        print("You can only use --output with a single username")
        sys.exit(1)

    if args.similar and len(args.site_list) != 1:
        parser.error("--similar needs exactly one --site, for example: --similar --site TikTok")
    if args.similar and args.output is not None:
        parser.error("--output cannot be used with --similar, which writes one file per username")

    # Create object with all information about sites we are aware of.
    # The bundled data.json is used unless --json points somewhere else.
    try:
        sites = SitesInformation(args.json_file)
    except (OSError, ValueError) as error:
        print(f"ERROR:  {error}")
        sys.exit(1)

    if not args.nsfw:
        sites.remove_nsfw_sites(do_not_remove=args.site_list)

    # Create original dictionary from SitesInformation() object.
    # Eventually, the rest of the code will be updated to use the new object
    # directly, but this will glue the two pieces together.
    site_data_all = {site.name: site.information for site in sites}
    if args.site_list == []:
        # Not desired to look at a sub-set of sites
        site_data = site_data_all
    else:
        # User desires to selectively run queries on a sub-set of the site list.
        # Make sure that the sites are supported & build up pruned site database.
        site_data = {}
        site_missing = []
        for site in args.site_list:
            matches = {
                name: info for name, info in site_data_all.items()
                if site.lower() == name.lower()
            }
            site_data.update(matches)
            if not matches:
                # Build up list of sites not supported for future error message.
                site_missing.append(site)

        if site_missing:
            print(f"Error: Desired sites not found: {', '.join(repr(site) for site in site_missing)}.")
            known = {name.lower(): name for name in site_data_all}
            for site in site_missing:
                close = get_close_matches(site.lower(), known, n=3, cutoff=0.7)
                if close:
                    print(f"For {site!r}, did you mean {', '.join(repr(known[name]) for name in close)}?")

        if not site_data:
            sys.exit(1)

    # Create notify object for query results.
    query_notify = QueryNotifyPrint(
        result=None, verbose=args.verbose, print_all=args.print_all, browse=args.browse
    )

    # Run report on all specified users.
    all_usernames = []
    for username in args.username:
        if check_for_parameter(username):
            all_usernames.extend(multiple_usernames(username))
        else:
            all_usernames.append(username)
    if args.similar:
        site_name = next(iter(site_data))
        all_usernames = list(dict.fromkeys(name for username in all_usernames for name in similar_usernames(username)))
        print(f"Checking {len(all_usernames)} similar usernames on {site_name}: {', '.join(all_usernames)}\n")
    found = []
    for username in all_usernames:
        results = shinichi(
            username,
            site_data,
            query_notify,
            dump_response=args.dump_response,
            proxy=args.proxy,
            timeout=args.timeout,
            verify=not args.no_verify,
        )

        include_all = args.print_all

        contacted = [
            data["status"].status for data in results.values() if data["status"].status != QueryStatus.ILLEGAL
        ]
        if contacted and not include_all and set(contacted) <= {QueryStatus.UNKNOWN, QueryStatus.WAF}:
            print(
                f"Warning: no site gave a usable answer for {username}. "
                "Check your network or proxy, or add --print-all to see why.",
                file=sys.stderr,
            )

        if args.output_txt or args.output is not None:
            txt_file = args.output or output_path(username, "txt", args.folderoutput, args.filename_prefix)
            write_txt(txt_file, results)

        if args.csv:
            write_csv(
                output_path(username, "csv", args.folderoutput, args.filename_prefix),
                username, results, include_all,
            )

        if args.xlsx:
            write_xlsx(
                output_path(username, "xlsx", args.folderoutput, args.filename_prefix),
                username, results, include_all,
            )

        if args.similar and results[site_name]["status"].status == QueryStatus.CLAIMED:
            found.append(username)

        print()
    if args.similar:
        found_text = ", ".join(found) if found else "none"
        print(f"{Style.BRIGHT}{Fore.GREEN}[*]{Style.RESET_ALL} Found on {site_name}: {found_text}")
    query_notify.finish()


if __name__ == "__main__":
    main()
