"""Entry point for "python -m silentwii": hands the command line over to cli.main."""

import sys

from .cli import main

# main() returns an exit code (0 = success). sys.exit hands it to the shell, so a script or the
# Makefile can tell whether the conversion worked.
sys.exit(main())
