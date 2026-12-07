#!/usr/bin/env python3
"""Show a tray icon while a notifications directory has entries.

The icon is a symlink in the tray directory to the notifications directory,
so that a file browser opened on the tray can enter it.
Its target is relative, so that it follows the two directories when moved.
"""

# Standard libraries.
import contextlib
import logging
import os
import pathlib

# Internal modules.
from .. import fsmonitor

_logger = logging.getLogger(__name__)

DEFAULT_ICON = "200-notifications_N.bonipy.tray"


class Notifier:
    """Keep a symlink in a tray while a directory has entries."""

    def __init__(
        self,
        *,
        directory: pathlib.Path,
        link: pathlib.Path,
        observer: fsmonitor.Observer
    ) -> None:
        self._directory = directory
        self._link = link
        self._observer = observer
        # Real paths, so that the link works when either path has links.
        self._target = os.path.relpath(
            os.path.realpath(str(directory)),
            os.path.realpath(str(link.parent)),
        )
        # Whether another entry in place of the link was reported.
        self._warned = False

    async def run(self) -> None:
        """Keep the link until cancelled, then remove it.

        Also ends when the directory is removed.
        """
        self._observer.schedule(str(self._directory))
        directory = os.path.abspath(str(self._directory))
        try:
            self._update()
            async for event in self._observer:
                if (
                    event.event_type == "deleted"
                    and event.src_path == directory
                ):
                    _logger.info("Notifications removed: %s", directory)
                    return
                self._update()
        finally:
            self._remove()

    def _update(self) -> None:
        try:
            has_entries = bool(os.listdir(str(self._directory)))
        except FileNotFoundError:
            # Its removal is reported next.
            has_entries = False
        if has_entries:
            self._add()
        else:
            self._remove()

    def _is_link(self) -> bool:
        try:
            return os.readlink(str(self._link)) == self._target
        except OSError:
            # Missing, or not a symlink.
            return False

    def _add(self) -> None:
        try:
            os.symlink(self._target, str(self._link))
        except FileExistsError:
            if self._is_link() or self._warned:
                return
            _logger.warning("Not replacing %s", self._link)
            self._warned = True
        else:
            self._warned = False

    def _remove(self) -> None:
        if self._is_link():
            # Removed by others since.
            with contextlib.suppress(FileNotFoundError):
                self._link.unlink()
