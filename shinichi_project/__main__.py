"""
Shinichi: Find Usernames Across Social Networks Module

Lets ``python3 -m shinichi_project`` work the same as the ``shinichi`` command.
"""

import sys

if __name__ == "__main__":
    if sys.version_info < (3, 10):  # noqa: UP036 - friendly message on old Pythons
        python_version = sys.version.split()[0]
        print(f"Shinichi requires Python 3.10+\nYou are using Python {python_version}, which is not supported by Shinichi.")
        sys.exit(1)

    from shinichi_project import cli
    cli.main()
