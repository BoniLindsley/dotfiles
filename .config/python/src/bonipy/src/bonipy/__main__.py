#!/usr/bin/env python3

# Standard libraries.
import sys

from typing import List, Union

# External dependencies.
import bonipy35.runpy_ext


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and forward to a submodule."""
    return bonipy35.runpy_ext.subcommand_main(
        argv=argv,
        choices=[
            "cli_template",
            "logging_ext",
            "taskmd",
            "todo",
        ],
        package=__package__,
    )


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
