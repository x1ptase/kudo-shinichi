import os

from shinichi_interactives import Interactives

import shinichi_project


def test_versioning() -> None:
    # Ensure __version__ matches version presented to the user
    assert shinichi_project.__version__ in Interactives.run_cli("--version")
    # Ensure __init__ is single source of truth for __version__ in package
    # Temporarily allows shinichi.py so as to not trigger early upgrades
    found:list = Interactives.walk_shinichi_for_files_with(r'__version__ *= *')
    expected:list = [
        # Normalization is REQUIRED for Windows ( / vs \ )
        os.path.normpath("shinichi_project/__init__.py"),
    ]
    # Sorting is REQUIRED for Mac
    assert sorted(found) == sorted(expected)
