""" Shinichi Module

This module contains the main logic to search for usernames at social
networks.

"""

import pathlib
import sys
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def get_version() -> str:
    """Fetch the version number of the installed package."""
    try:
        return pkg_version("shinichi_project")
    except PackageNotFoundError:
        pyproject_path: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent / "pyproject.toml"
        with pyproject_path.open("rb") as f:
            pyproject_data = tomllib.load(f)
        return pyproject_data["tool"]["poetry"]["version"]


__shortname__   = "Shinichi"
__longname__    = "Shinichi: Find Usernames Across Social Networks"
__version__     = get_version()
