"""Run the TT-01 research qualification from a CryptoSwarmArena checkout."""
from pathlib import Path
import sys


def main(argv=None):
    checkout = Path(__file__).resolve().parents[2]
    if not (checkout / 'research' / 'tt01' / 'qualify.py').is_file():
        raise SystemExit('TT-01 requires the research/tt01 sources in a CryptoSwarmArena checkout.')
    sys.path.insert(0, str(checkout))
    try:
        from research.tt01.qualify import main as qualify_main
        return qualify_main(argv)
    finally:
        sys.path.remove(str(checkout))


if __name__ == '__main__':
    raise SystemExit(main())
