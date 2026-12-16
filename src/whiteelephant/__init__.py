"""White Elephant gift exchange coordinator."""

import sys
from pathlib import Path


def main() -> None:
    """Launch the Streamlit app (extra arguments are passed through to ``streamlit run``)."""
    from streamlit.web import cli as stcli

    script = Path(__file__).resolve().parents[1] / "main.py"
    sys.argv = ["streamlit", "run", str(script), *sys.argv[1:]]
    sys.exit(stcli.main())
