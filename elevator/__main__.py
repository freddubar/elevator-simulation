import sys
if sys.version_info < (3, 11):  # D6: macOS ships 3.9, which stops on the engine's 3.10+ type hints
    sys.exit(f"This needs Python 3.11 or later; this is Python {sys.version_info[0]}.{sys.version_info[1]}. "
             'See "How to run it" in the README.')
from elevator_tools.cli import main
main()
