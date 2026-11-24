#!/usr/bin/env python3

# Internal modules.
from bonipy35.taskmd.model import TaskFile


class TestTaskFile:
    def test_heading_levels_default_to_empty(self) -> None:
        assert TaskFile(path=None).heading_levels == {}

    def test_heading_levels_are_kept(self) -> None:
        heading_levels = {1: 1, 4: 2}
        task_file = TaskFile(path=None, heading_levels=heading_levels)
        assert task_file.heading_levels == {1: 1, 4: 2}
