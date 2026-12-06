from shinichi_interactives import Interactives

import shinichi_project


def test_version_flag() -> None:
    assert shinichi_project.__version__ in Interactives.run_cli("--version")
