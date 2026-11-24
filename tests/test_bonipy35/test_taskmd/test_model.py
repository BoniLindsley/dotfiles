#!/usr/bin/env python3

# Internal modules.
from bonipy35.taskmd.model import TaskFile


class TestTaskFile:
    def test_heading_lines_default_to_empty(self) -> None:
        assert TaskFile(path=None).heading_lines == []

    def test_heading_lines_are_kept(self) -> None:
        assert TaskFile(path=None, heading_lines=[1, 4]).heading_lines == [
            1,
            4,
        ]
