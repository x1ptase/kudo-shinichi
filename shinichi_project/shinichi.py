"""
Shinichi: Find Usernames Across Social Networks Module

This module contains the main logic to search for usernames at social
networks. The command line interface lives in ``shinichi_project.cli``.
"""

from __future__ import annotations

import random
import re
import string
from concurrent.futures import as_completed
from functools import partial
from urllib.parse import quote, urlsplit

import requests
from requests_futures.sessions import FuturesSession
from urllib3.exceptions import LocationParseError

from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryResult, QueryStatus


class ShinichiFuturesSession(FuturesSession):
    def request(self, method, url, hooks=None, *args, **kwargs):
        """Request URL.

        This extends the FuturesSession request method to calculate a response
        time metric to each request.

        It is taken (almost) directly from the following Stack Overflow answer:
        https://github.com/ross/requests-futures#working-in-the-background

        Keyword Arguments:
        self                   -- This object.
        method                 -- String containing method desired for request.
        url                    -- String containing URL for request.
        hooks                  -- Dictionary containing hooks to execute after
                                  request finishes.
        args                   -- Arguments.
        kwargs                 -- Keyword arguments.

        Return Value:
        Request object.
        """
        if hooks is None:
            hooks = {}
        total_elapsed = 0.0

        def response_time(resp, *args, **kwargs):
            """Response Time Hook.

            Keyword Arguments:
            resp                   -- Response object.
            args                   -- Arguments.
            kwargs                 -- Keyword arguments.

            Return Value:
            Nothing.
            """
            # requests times each hop from when it is really sent, so waiting
            # for a free worker is not counted. Add up the hops of a redirect.
            nonlocal total_elapsed
            total_elapsed += resp.elapsed.total_seconds()
            resp.elapsed = total_elapsed


        # Install hook to execute when response completes.
        # Make sure that the time measurement hook is first, so we will not
        # track any later hook's execution time.
        try:
            if isinstance(hooks["response"], list):
                hooks["response"].insert(0, response_time)
            elif isinstance(hooks["response"], tuple):
                # Convert tuple to list and insert time measurement hook first.
                hooks["response"] = list(hooks["response"])
                hooks["response"].insert(0, response_time)
            else:
                # Must have previously contained a single hook function,
                # so convert to list.
                hooks["response"] = [response_time, hooks["response"]]
        except KeyError:
            # No response hook was already defined, so install it ourselves.
            hooks["response"] = [response_time]

        return super().request(method, url, *args, hooks=hooks, **kwargs)


def get_response(request_future, error_type, social_network):
    # Default for Response object if some failure occurs.
    response = None

    error_context = "General Unknown Error"
    exception_text = None
    try:
        response = request_future.result()
        if response.status_code:
            # Status code exists in response object
            error_context = None
    except requests.exceptions.HTTPError as errh:
        error_context = "HTTP Error"
        exception_text = str(errh)
    except requests.exceptions.ProxyError as errp:
        error_context = "Proxy Error"
        exception_text = str(errp)
    except requests.exceptions.Timeout as errt:
        # Before ConnectionError: ConnectTimeout is both.
        error_context = "Timeout Error"
        exception_text = str(errt)
    except requests.exceptions.ConnectionError as errc:
        error_context = "Error Connecting"
        exception_text = str(errc)
    except requests.exceptions.RequestException as err:
        error_context = "Unknown Error"
        exception_text = str(err)
    except LocationParseError as err:
        # requests lets this one through, for example on a redirect to a bad host.
        error_context = "Invalid URL"
        exception_text = str(err)
    except UnicodeError as err:
        error_context = "Encoding Error"
        exception_text = str(err)

    return response, error_context, exception_text


def _is_inconclusive(response, net_info) -> bool:
    """Tell whether a response says nothing about the username.

    Sites answer 401, 403 or 429 when they block or rate limit a client, and
    408 or 5xx when they fail. Such an answer still counts if the page holds
    the site's "no such user" message, or if the site lists the code in
    ``errorCode``.
    """
    code = response.status_code
    if code not in (401, 403, 408, 429) and code < 500:
        return False

    error_codes = net_info.get("errorCode", [])
    if isinstance(error_codes, int):
        error_codes = [error_codes]
    if code in error_codes:
        return False

    messages = net_info.get("errorMsg", [])
    if isinstance(messages, str):
        messages = [messages]
    return not any(message in response.text for message in messages)


def interpolate_string(input_object, username):
    if isinstance(input_object, str):
        return input_object.replace("{}", username)
    elif isinstance(input_object, dict):
        return {k: interpolate_string(v, username) for k, v in input_object.items()}
    elif isinstance(input_object, list):
        return [interpolate_string(i, username) for i in input_object]
    return input_object


def check_for_parameter(username):
    """checks if {?} exists in the username
    if exist it means that shinichi is looking for more multiple username"""
    return "{?}" in username


def _fits_in_host(url_template, encoded_username):
    """Tell whether the username can be used where the site's URL needs it.

    Some sites put the username in the host name (``https://{}.example.com``).
    Characters such as ``/`` or ``@`` would send the request to another host,
    and each part between dots must have 1 to 63 characters.
    """
    if not url_template or "{}" not in urlsplit(url_template).netloc:
        return True
    if "%" in encoded_username:
        return False
    host = urlsplit(interpolate_string(url_template, encoded_username)).hostname or ""
    return len(host) <= 253 and all(0 < len(label) <= 63 for label in host.split("."))


checksymbols = ["_", "-", "."]


def similar_usernames(username):
    """Return the username followed by names that look like it.

    Each kind of change is made to the original name only, never on top of
    another one:

    * Every run of the same character is made one longer, and one shorter
      when it has two or more characters: ``katiee`` gives ``kkatiee``,
      ``kaatiee``, ``kattiee``, ``katiiee``, ``katieee`` and ``katie``.
    * The letter i becomes the digit 1, in each place alone and in all
      places at once: ``kat1ee``.
    * A digit from 0 to 9 is added at the end: ``katiee0`` to ``katiee9``.
    """
    if not username:
        return [username]
    runs = [(match[1], len(match[0])) for match in re.finditer(r"(.)\1*", username, flags=re.DOTALL)]
    names = [username]
    for index, (_, length) in enumerate(runs):
        for new_length in (length + 1, length - 1):
            if new_length < 1:
                continue
            counts = [new_length if i == index else count for i, (_, count) in enumerate(runs)]
            names.append("".join(char * count for (char, _), count in zip(runs, counts, strict=True)))

    places = [index for index, char in enumerate(username) if char in "iI"]
    names.extend(f"{username[:index]}1{username[index + 1:]}" for index in places)
    names.append(re.sub("[iI]", "1", username))

    names.extend(f"{username}{digit}" for digit in range(10))
    return list(dict.fromkeys(names))


def multiple_usernames(username):
    """replace the parameter with with symbols and return a list of usernames"""
    return [username.replace("{?}", symbol) for symbol in checksymbols]


def _scan(
    username: str,
    site_data: dict[str, dict[str, str]],
    query_notify: QueryNotify,
    dump_response: bool = False,
    proxy: str | None = None,
    timeout: int = 60,
    progress=None,
) -> dict[str, dict[str, str | QueryResult]]:
    """Run Shinichi Analysis.

    Checks for existence of username on various social media sites.

    Keyword Arguments:
    username               -- String indicating username that report
                              should be created against.
    site_data              -- Dictionary containing all of the site data.
    query_notify           -- Object with base type of QueryNotify().
                              This will be used to notify the caller about
                              query results.
    proxy                  -- String indicating the proxy URL
    timeout                -- Time in seconds to wait before timing out request.
                              Default is 60 seconds.
    progress               -- Function called as progress(done, total) each
                              time a site has answered. Results are then
                              processed only after every site has answered.

    Return Value:
    Dictionary containing results from report. Key of dictionary is the name
    of the social network site, and the value is another dictionary with
    the following keys:
        url_main:      URL of main site.
        url_user:      URL of user on site (if account exists).
        status:        QueryResult() object indicating results of test for
                       account existence.
        http_status:   HTTP status code of query which checked for existence on
                       site.
        response_text: Text that came back from request.  May be None if
                       there was an HTTP error when checking for existence.
    """

    # Notify caller that we are starting the query.
    query_notify.start(username)

    # Normal requests
    underlying_session = requests.session()

    # Limit number of workers to 20.
    # This is probably vastly overkill.
    # ThreadPoolExecutor requires at least one worker, even for an empty site list.
    max_workers = max(1, min(len(site_data), 20))

    # Create multi-threaded session for all requests.
    session = ShinichiFuturesSession(
        max_workers=max_workers, session=underlying_session
    )

    # Encode everything with a meaning in URLs, so "a/b?c" stays one name.
    # Payloads are sent as JSON and use the username as typed.
    encoded_username = quote(username, safe="")

    # Results from analysis of all sites
    results_total = {}

    # Sites checked with HEAD, mapped to what is needed to ask again with GET.
    head_fallbacks = {}

    # First create futures for all requests. This allows for the requests to run in parallel
    for social_network, net_info in site_data.items():
        # Results from analysis of this specific site
        results_site = {"url_main": net_info.get("urlMain")}

        # Record URL of main site

        # A user agent is needed because some sites don't return the correct
        # information since they think that we are bots (Which we actually are...)
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:129.0) Gecko/20100101 Firefox/129.0",
        }

        if "headers" in net_info:
            # Override/append any extra headers required by a given site.
            headers.update(net_info["headers"])

        # URL of user on site (if it exists)
        url = interpolate_string(net_info["url"], encoded_username)

        # Don't make request if username is invalid for the site
        regex_check = net_info.get("regexCheck")
        if (
            not username
            or (regex_check and re.search(regex_check, username) is None)
            or not _fits_in_host(net_info["url"], encoded_username)
            or not _fits_in_host(net_info.get("urlProbe"), encoded_username)
        ):
            # No need to do the check at the site: this username is not allowed.
            results_site["status"] = QueryResult(
                username, social_network, url, QueryStatus.ILLEGAL
            )
            results_site["url_user"] = ""
            results_site["http_status"] = ""
            results_site["response_text"] = ""
            query_notify.update(results_site["status"])
        else:
            # URL of user on site (if it exists)
            results_site["url_user"] = url
            url_probe = net_info.get("urlProbe")
            request_method = net_info.get("request_method")
            request_payload = net_info.get("request_payload")
            request = None

            # errorType is one detection method or a list of them.
            detection = net_info["errorType"]
            if isinstance(detection, str):
                detection = [detection]

            if request_method is not None:
                if request_method == "GET":
                    request = session.get
                elif request_method == "HEAD":
                    request = session.head
                elif request_method == "POST":
                    request = session.post
                elif request_method == "PUT":
                    request = session.put
                else:
                    raise RuntimeError(f"Unsupported request_method for {url}")

            if request_payload is not None:
                request_payload = interpolate_string(request_payload, username)

            if url_probe is None:
                # Probe URL is normal one seen by people out on the web.
                url_probe = url
            else:
                # There is a special URL for probing existence separate
                # from where the user profile normally can be found.
                url_probe = interpolate_string(url_probe, encoded_username)

            if request is None:
                if detection == ["status_code"]:
                    # In most cases when we are detecting by status code,
                    # it is not necessary to get the entire body:  we can
                    # detect fine with just the HEAD response.
                    request = session.head
                else:
                    # Either this detect method needs the content associated
                    # with the GET response, or this specific website will
                    # not respond properly unless we request the whole page.
                    request = session.get

            if "response_url" in detection:
                # Site forwards request to a different URL if username not
                # found.  Disallow the redirect so we can capture the
                # http status from the original URL request.
                allow_redirects = False
            else:
                # Allow whatever redirect that the site wants to do.
                # The final result of the request will be what is available.
                allow_redirects = True

            request_kwargs = {
                "headers": headers,
                "allow_redirects": allow_redirects,
                "timeout": timeout,
                "json": request_payload,
            }
            if proxy is not None:
                request_kwargs["proxies"] = {"http": proxy, "https": proxy}

            # This future starts running the request in a new thread, doesn't block the main thread
            future = request(url=url_probe, **request_kwargs)

            if request == session.head and request_method is None:
                # Some servers refuse HEAD but would answer GET.
                head_fallbacks[social_network] = (url_probe, request_kwargs)

            # Store future in data for access later
            net_info["request_future"] = future

        # Add this site's results into final dictionary with all the other results.
        results_total[social_network] = results_site

    if progress is not None:
        futures = [
            site_data[name]["request_future"]
            for name, results_site in results_total.items()
            if "status" not in results_site
        ]
        for done, _future in enumerate(as_completed(futures), start=1):
            progress(done, len(futures))

    # Open the file containing account links
    for social_network, net_info in site_data.items():
        # Retrieve results again
        results_site = results_total.get(social_network)

        # Retrieve other site information again
        url = results_site.get("url_user")
        status = results_site.get("status")
        if status is not None:
            # We have already determined the user doesn't exist here
            continue

        # Get the expected error type
        error_type = net_info["errorType"]
        if isinstance(error_type, str):
            error_type: list[str] = [error_type]

        # Retrieve future and ensure it has finished
        future = net_info["request_future"]
        r, error_text, _exception_text = get_response(
            request_future=future, error_type=error_type, social_network=social_network
        )

        if social_network in head_fallbacks and r is not None and r.status_code in (405, 501):
            # 405 Method Not Allowed and 501 Not Implemented say nothing about
            # the username: ask again with GET.
            url_probe, request_kwargs = head_fallbacks[social_network]
            r, error_text, _exception_text = get_response(
                request_future=session.get(url=url_probe, **request_kwargs),
                error_type=error_type,
                social_network=social_network,
            )

        # Get response time for response of our request.
        try:
            response_time = r.elapsed
        except AttributeError:
            response_time = None

        # Attempt to get request information
        # r is None when the request failed.
        http_status = r.status_code if r is not None else "?"
        try:
            response_text = r.text.encode(r.encoding or "UTF-8") if r is not None else ""
        except (LookupError, UnicodeError):
            # Unknown or wrong encoding reported by the site.
            response_text = ""

        query_status = QueryStatus.UNKNOWN
        error_context = None

        # As WAFs advance and evolve, they will occasionally block Shinichi and
        # lead to false positives and negatives. Fingerprints should be added
        # here to filter results that fail to bypass WAFs. Fingerprints should
        # be highly targetted. Comment at the end of each fingerprint to
        # indicate target and date fingerprinted.
        WAFHitMsgs = [
            r'.loading-spinner{visibility:hidden}body.no-js .challenge-running{display:none}body.dark{background-color:#222;color:#d9d9d9}body.dark a{color:#fff}body.dark a:hover{color:#ee730a;text-decoration:underline}body.dark .lds-ring div{border-color:#999 transparent transparent}body.dark .font-red{color:#b20f03}body.dark', # 2024-05-13 Cloudflare
            r'<span id="challenge-error-text">', # 2024-11-11 Cloudflare error page
            r'AwsWafIntegration.forceRefreshToken', # 2024-11-11 Cloudfront (AWS)
            r'{return l.onPageView}}),Object.defineProperty(r,"perimeterxIdentifiers",{enumerable:', # 2024-04-09 PerimeterX / Human Security
            r'name="jsc_token"', # 2026-11-08 Reddit JS challenge page
            r"fetch('/validate-captcha', {", # 2026-11-17 DDoS-Guard captcha page
            r'Client does not have access rights to the content so server is rejecting to give proper response.', # 2026-11-10 DDoS-Guard 403 page
            r'SlardarWAF', # 2025-05-17 TikTok SlardarWAF / ByteDance
            r'<title>Client Challenge</title>', # 2026-11-10 bot challenge page served with HTTP 200
            r'window.POW_CHALLENGE_DATA=', # 2026-12-21 proof-of-work page served with HTTP 202
            r'<h1>Just a moment...</h1>', # 2026-12-21 bot check page served with HTTP 200
            r'<title>Security Verification</title>', # 2026-12-21 bot check page served with HTTP 200
            r'onload="onCaptchaScriptLoaded()"', # 2026-12-21 Yandex SmartCaptcha page served with HTTP 200
        ]

        # Response headers that give a block away even when the page looks normal.
        WAFHitHeaders = {
            "cf-mitigated": "challenge", # 2026-04-05 Cloudflare challenge header, also on HEAD
        }

        if error_text is not None:
            error_context = error_text

        elif any(hitMsg in r.text for hitMsg in WAFHitMsgs) or any(
            r.headers.get(name, "").lower() == value for name, value in WAFHitHeaders.items()
        ):
            query_status = QueryStatus.WAF

        elif _is_inconclusive(r, net_info):
            error_context = f"Blocked or failed (HTTP {r.status_code})"

        else:
            if any(errtype not in ["message", "status_code", "response_url"] for errtype in error_type):
                error_context = f"Unknown error type '{error_type}' for {social_network}"
                query_status = QueryStatus.UNKNOWN
            else:
                if "message" in error_type:
                    # error_flag True denotes no error found in the HTML
                    # error_flag False denotes error found in the HTML
                    error_flag = True
                    errors = net_info.get("errorMsg")
                    # errors will hold the error message
                    # it can be string or list
                    # by isinstance method we can detect that
                    # and handle the case for strings as normal procedure
                    # and if its list we can iterate the errors
                    if isinstance(errors, str):
                        # Checks if the error message is in the HTML
                        # if error is present we will set flag to False
                        if errors in r.text:
                            error_flag = False
                    else:
                        # If it's list, it will iterate all the error message
                        for error in errors:
                            if error in r.text:
                                error_flag = False
                                break
                    if error_flag:
                        query_status = QueryStatus.CLAIMED
                    else:
                        query_status = QueryStatus.AVAILABLE

                if "status_code" in error_type and query_status is not QueryStatus.AVAILABLE:
                    error_codes = net_info.get("errorCode")
                    query_status = QueryStatus.CLAIMED

                    # Type consistency, allowing for both singlets and lists in manifest
                    if isinstance(error_codes, int):
                        error_codes = [error_codes]

                    if (
                        (error_codes is not None and r.status_code in error_codes)
                        or not 200 <= r.status_code < 300
                    ):
                        query_status = QueryStatus.AVAILABLE

                if "response_url" in error_type and query_status is not QueryStatus.AVAILABLE:
                    # For this detection method, we have turned off the redirect.
                    # So, there is no need to check the response URL: it will always
                    # match the request.  Instead, we will ensure that the response
                    # code indicates that the request was successful (i.e. no 404, or
                    # forward to some odd redirect).
                    if 200 <= r.status_code < 300:
                        query_status = QueryStatus.CLAIMED
                    else:
                        query_status = QueryStatus.AVAILABLE

        if dump_response:
            print("+++++++++++++++++++++")
            print(f"TARGET NAME   : {social_network}")
            print(f"USERNAME      : {username}")
            print(f"TARGET URL    : {url}")
            print(f"TEST METHOD   : {error_type}")
            if "errorCode" in net_info:
                print(f"STATUS CODES  : {net_info['errorCode']}")
            print("Results...")
            if r is not None:
                print(f"RESPONSE CODE : {r.status_code}")
            if "errorMsg" in net_info:
                print(f"ERROR TEXT    : {net_info['errorMsg']}")
            print(">>>>> BEGIN RESPONSE TEXT")
            if r is not None:
                print(r.text)
            print("<<<<< END RESPONSE TEXT")
            print("VERDICT       : " + str(query_status))
            print("+++++++++++++++++++++")

        # Notify caller about results of query.
        result: QueryResult = QueryResult(
            username=username,
            site_name=social_network,
            site_url_user=url,
            status=query_status,
            query_time=response_time,
            context=error_context,
        )
        query_notify.update(result)

        # Save status of request
        results_site["status"] = result

        # Save results from request
        results_site["http_status"] = http_status
        results_site["response_text"] = response_text

        # Add this site's results into final dictionary with all of the other results.
        results_total[social_network] = results_site

    return results_total


def _control_usernames() -> list[str]:
    """Return random usernames that almost certainly exist nowhere.

    The first one suits nearly every site: 12 letters are accepted by rules
    that limit the length, forbid digits or require a letter at the start.
    The second one is for sites that require an underscore.
    """
    letters = "".join(random.choices(string.ascii_lowercase, k=12))
    return [letters, f"{letters[:6]}_{letters[6:]}"]


def _group_by_control(site_data: dict[str, dict[str, str]]) -> dict[str, dict[str, dict[str, str]]]:
    """Map fresh control usernames to the sites whose naming rules accept them.

    Sites that accept none of them are left out.
    """
    candidates = _control_usernames()
    groups = {}
    for name, net_info in site_data.items():
        regex_check = net_info.get("regexCheck")
        for candidate in candidates:
            if not regex_check or re.search(regex_check, candidate):
                groups.setdefault(candidate, {})[name] = net_info
                break
    return groups


def shinichi(
    username: str,
    site_data: dict[str, dict[str, str]],
    query_notify: QueryNotify,
    dump_response: bool = False,
    proxy: str | None = None,
    timeout: int = 60,
    verify: bool = False,
) -> dict[str, dict[str, str | QueryResult]]:
    """Run Shinichi Analysis.

    Same as _scan(), with optional false-positive filtering.

    When ``verify`` is True, every site that reports the username as CLAIMED
    is probed a second time with a random username. A site that also reports
    that random username as CLAIMED cannot tell real accounts from missing
    ones, so its result is downgraded to UNKNOWN instead of being reported.
    Results are printed once verification has finished.
    """
    if not verify:
        return _scan(username, site_data, query_notify, dump_response, proxy, timeout)

    query_notify.start(username)
    quiet = QueryNotify()
    results = _scan(
        username, site_data, quiet, dump_response, proxy, timeout,
        progress=partial(query_notify.progress, "Checking sites"),
    )

    claimed = [
        name for name, res in results.items()
        if res["status"].status == QueryStatus.CLAIMED
    ]
    if claimed:
        reasons = {
            QueryStatus.CLAIMED: "a random username is also reported as found",
            QueryStatus.UNKNOWN: "could not verify with a random username",
            QueryStatus.WAF: "blocked by bot detection while verifying",
        }
        subset = {name: site_data[name] for name in claimed}
        failures: dict[str, str] = {}
        # Two independent random usernames: a flaky site must answer
        # "not found" for both before its positive result is trusted.
        for attempt in (1, 2):
            groups = _group_by_control(subset)
            total = sum(len(sites) for sites in groups.values())
            stage = f"Verifying hits, round {attempt} of 2"
            done_before = 0
            for control_name, sites in groups.items():
                def progress(done, _total, offset=done_before, total=total, stage=stage):
                    query_notify.progress(stage, offset + done, total)

                control = _scan(control_name, sites, quiet, False, proxy, timeout, progress=progress)
                done_before += len(sites)
                for name, result in control.items():
                    # AVAILABLE proves the site can tell real and missing
                    # accounts apart. A site whose naming rules reject every
                    # control name has nothing to compare, so its hit is kept.
                    reason = reasons.get(result["status"].status)
                    if reason is not None:
                        failures.setdefault(name, reason)
        for name, reason in failures.items():
            old = results[name]["status"]
            results[name]["status"] = QueryResult(
                username=old.username,
                site_name=old.site_name,
                site_url_user=old.site_url_user,
                status=QueryStatus.UNKNOWN,
                query_time=old.query_time,
                context=f"Unreliable: {reason}",
            )

    for res in results.values():
        query_notify.update(res["status"])
    return results
