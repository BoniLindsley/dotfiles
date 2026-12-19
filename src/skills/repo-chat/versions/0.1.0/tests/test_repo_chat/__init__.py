# responsibility: Tests of this version of repo-chat, run from its directory
# with `python3 -B -m unittest discover -s tests`.

# Standard libraries.
import os
import sys

# Before importing repo_chat: the skill is not to hold bytecode.
sys.dont_write_bytecode = True
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        ),
        "src",
    ),
)
