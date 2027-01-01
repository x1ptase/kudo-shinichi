"""Shinichi Sites Information Module

This module supports storing information about websites.
This is the raw data that will be used to search for usernames.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sys

import requests

DEFAULT_DATA_FILE = os.path.join(os.path.dirname(__file__), "resources", "data.json")

def _entry_problem(entry) -> str | None:
    """Return why a site list entry cannot be used, or None if it can."""
    if not isinstance(entry, dict):
        return "not an object"
    for key in ("urlMain", "url", "username_claimed"):
        if not isinstance(entry.get(key), str):
            return f"no valid {key}"

    error_types = entry.get("errorType")
    if isinstance(error_types, str):
        error_types = [error_types]
    if not isinstance(error_types, list) or not error_types:
        return "no valid errorType"
    for error_type in error_types:
        if error_type not in ("message", "status_code", "response_url"):
            return f"unknown errorType {error_type!r}"
    if "message" in error_types and not entry.get("errorMsg"):
        return "no errorMsg"

    if entry.get("request_method") not in (None, "GET", "HEAD", "POST", "PUT"):
        return "unknown request_method"
    try:
        re.compile(entry.get("regexCheck") or "")
    except (re.error, TypeError):
        return "invalid regexCheck"
    return None


class SiteInformation:
    def __init__(self, name, url_home, url_username_format, username_claimed,
                information, is_nsfw, username_unclaimed=None):
        """Create Site Information Object.

        Contains information about a specific website.

        Keyword Arguments:
        self                   -- This object.
        name                   -- String which identifies site.
        url_home               -- String containing URL for home of site.
        url_username_format    -- String containing URL for Username format
                                  on site.
                                  NOTE:  The string should contain the
                                         token "{}" where the username should
                                         be substituted.  For example, a string
                                         of "https://somesite.com/users/{}"
                                         indicates that the individual
                                         usernames would show up under the
                                         "https://somesite.com/users/" area of
                                         the website.
        username_claimed       -- String containing username which is known
                                  to be claimed on website.
        username_unclaimed     -- String containing username which is known
                                  to be unclaimed on website.
        information            -- Dictionary containing all known information
                                  about website.
                                  NOTE:  Custom information about how to
                                         actually detect the existence of the
                                         username will be included in this
                                         dictionary.  This information will
                                         be needed by the detection method,
                                         but it is only recorded in this
                                         object for future use.
        is_nsfw                -- Boolean indicating if site is Not Safe For Work.

        Return Value:
        Nothing.
        """

        self.name = name
        self.url_home = url_home
        self.url_username_format = url_username_format

        self.username_claimed = username_claimed
        self.username_unclaimed = username_unclaimed or secrets.token_urlsafe(32)
        self.information = information
        self.is_nsfw  = is_nsfw


    def __str__(self):
        """Convert Object To String.

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        Nicely formatted string to get information about this object.
        """

        return f"{self.name} ({self.url_home})"


class SitesInformation:
    def __init__(
            self,
            data_file_path: str | None = None,
        ):
        """Create Sites Information Object.

        Contains information about all supported websites.

        Keyword Arguments:
        self                   -- This object.
        data_file_path         -- String which indicates path to data file.
                                  The file name must end in ".json".

                                  There are 3 possible formats:
                                   * Absolute File Format
                                     For example, "c:/stuff/data.json".
                                   * Relative File Format
                                     The current working directory is used
                                     as the context.
                                     For example, "data.json".
                                   * URL Format
                                     For example,
                                     "https://example.com/data.json", or
                                     "http://example.com/data.json".

                                  An exception will be thrown if the path
                                  to the data file is not in the expected
                                  format, or if there was any problem loading
                                  the file.

                                  If this option is not specified, then a
                                  bundled data.json is used.

        Return Value:
        Nothing.
        """

        if not data_file_path:
            data_file_path = DEFAULT_DATA_FILE

        if data_file_path.lower().startswith(("http://", "https://")):
            # Reference is to a URL.
            try:
                response = requests.get(url=data_file_path, timeout=30)
            except requests.exceptions.RequestException as error:
                raise FileNotFoundError(
                    f"Problem while attempting to access data file URL '{data_file_path}':  {error}"
                ) from error

            if response.status_code != 200:
                raise FileNotFoundError(f"Bad response while accessing "
                                        f"data file URL '{data_file_path}'."
                                        )
            try:
                site_data = response.json()
            except ValueError as error:
                raise ValueError(
                    f"Problem parsing json contents at '{data_file_path}':  {error}."
                ) from error

        else:
            # Reference is to a file.
            try:
                with open(data_file_path, encoding="utf-8") as file:
                    try:
                        site_data = json.load(file)
                    except ValueError as error:
                        raise ValueError(
                            f"Problem parsing json contents at '{data_file_path}':  {error}."
                        ) from error

            except FileNotFoundError as error:
                raise FileNotFoundError(f"Problem while attempting to access "
                                        f"data file '{data_file_path}'."
                                        ) from error

        if not isinstance(site_data, dict):
            raise ValueError(f"Problem parsing json contents at '{data_file_path}':  Expected an object of sites.")

        site_data.pop('$schema', None)

        self.sites = {}

        # Add all site information from the json file to internal site list.
        # One bad entry must not stop the whole scan.
        problems = []
        for site_name, entry in site_data.items():
            problem = _entry_problem(entry)
            if problem is not None:
                problems.append(f"{site_name} ({problem})")
                continue
            self.sites[site_name] = SiteInformation(
                site_name,
                entry["urlMain"],
                entry["url"],
                entry["username_claimed"],
                entry,
                entry.get("isNSFW", False),
            )

        if problems:
            print(f"Warning: Skipping {len(problems)} unusable site(s): {', '.join(problems)}", file=sys.stderr)
        if not self.sites:
            raise ValueError(f"No usable sites in '{data_file_path}'.")


    def remove_nsfw_sites(self, do_not_remove: list | None = None):
        """
        Remove NSFW sites from the sites, if isNSFW flag is true for site

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        None
        """
        sites = {}
        do_not_remove = [site.casefold() for site in (do_not_remove or [])]
        for site in self.sites:
            if self.sites[site].is_nsfw and site.casefold() not in do_not_remove:
                continue
            sites[site] = self.sites[site]
        self.sites =  sites

    def site_name_list(self):
        """Get Site Name List.

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        List of strings containing names of sites.
        """

        return sorted([site.name for site in self], key=str.lower)

    def __iter__(self):
        """Iterator For Object.

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        Iterator for sites object.
        """

        for site_name in self.sites:
            yield self.sites[site_name]

    def __len__(self):
        """Length For Object.

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        Length of sites object.
        """
        return len(self.sites)
