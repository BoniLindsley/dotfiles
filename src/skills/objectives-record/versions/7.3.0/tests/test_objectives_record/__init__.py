# responsibility: Tests of the record helper, run from this release's
# directory with `python3 -B -m unittest discover -s tests`.

# Standard libraries.
import os
import sys

# Before importing objectives_record:
# installing a draft would copy __pycache__.
sys.dont_write_bytecode = True
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ),
        "src",
    ),
)
