# responsibility: `pull` takes the agent's bundles into the user's repository,
# |- fast-forwarding sessions, and drops, keeps aside or leaves the rest.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import errno
import fcntl
import os
import stat
import subprocess
import unittest.mock

from typing import List, Tuple, Union

# Internal modules.
import repo_chat.files

from . import base

SESSION = base.SESSION
BRANCH = base.BRANCH
AGENT_REF = "refs/remotes/agent/" + BRANCH
# base.NOW, as pull names what it keeps aside.
STAMP = "20261219T233000Z"
# A sequence editor that makes a rebase stop at once.
BREAK_EDITOR = "#!/bin/sh\nprintf 'break\\n' >\"$1\"\n"


class PullTest(base.SessionTest):
    def setUp(self) -> None:
        super().setUp()
        self.incoming = os.path.join(
            self.user, ".git", "repo-chat", "incoming"
        )
        self.refused = os.path.join(self.user, ".git", "repo-chat", "refused")
        self.kept = os.path.join(
            self.refused, "{}.{}.bundle".format(SESSION, STAMP)
        )

    def send(self, text: str) -> str:
        """Send a message as the agent, returning its commit."""
        self.ok("send", SESSION, self.message(text))
        return self.tip()

    def user_commit(self, ref: str) -> Union[None, str]:
        """Return the commit that ref names in the user's repository,
        if any."""
        result = subprocess.run(
            ["git", "-C", self.user, "rev-parse", "-q", "--verify", ref],
            stdout=subprocess.PIPE,
            universal_newlines=True,
        )
        return result.stdout.strip() if result.returncode == 0 else None

    def user_refs(self) -> Tuple[Union[None, str], Union[None, str]]:
        """Return the session's branch in the user's repository,
        and pull's ref."""
        return (
            self.user_commit("refs/heads/" + BRANCH),
            self.user_commit(AGENT_REF),
        )

    def read_bytes(self, path: str) -> bytes:
        with open(path, "rb") as file:
            return file.read()

    def write_bundle(self, data: bytes) -> None:
        with open(self.bundle(), "wb") as file:
            file.write(data)

    def entries(self, path: str) -> List[str]:
        return sorted(os.listdir(path)) if os.path.isdir(path) else []

    def agent_output(self, data: bytes, *arguments: str) -> str:
        """Run git on the agent's repository with data as its input."""
        return (
            subprocess.check_output(
                ["git", "--git-dir=" + self.chat("agent")] + list(arguments),
                input=data,
                stderr=subprocess.DEVNULL,
            )
            .decode("utf-8")
            .strip()
        )

    def agent_bundle(self, *arguments: str) -> bytes:
        """Return a bundle made from the agent's repository."""
        path = self.path("made.bundle")
        self.agent_output(b"", "bundle", "create", path, *arguments)
        data = self.read_bytes(path)
        os.unlink(path)
        return data

    def stopping_editor(self) -> str:
        path = self.path("break-editor")
        with open(path, "w") as file:
            file.write(BREAK_EDITOR)
        os.chmod(path, 0o755)
        return path

    def interrupt(self, suffix: str) -> None:
        """Move the bundle into incoming/ under the session's name and suffix,
        as a pull stopped after taking it would have left it."""
        os.rename(self.bundle(), os.path.join(self.incoming, SESSION + suffix))

    def assert_pulled(self, tip: str) -> None:
        self.assertEqual(self.user_refs(), (tip, tip))
        self.assertEqual(self.entries(self.chat("bundles")), [])
        self.assertEqual(self.entries(self.incoming), [])

    def assert_refused(self, reason: str, data: bytes = b"") -> str:
        """Pull, and check that the bundle was refused for reason,
        kept aside as it was, and nothing moved; return the output."""
        out = self.ok("pull")
        self.assertTrue(
            out.startswith(
                "Refused the bundle of {}, kept as {}: {}".format(
                    SESSION, self.kept, reason
                )
            ),
            out,
        )
        if data:
            self.assertEqual(self.read_bytes(self.kept), data)
        self.assertEqual(self.user_refs(), (None, None))
        self.assertEqual(self.entries(self.chat("bundles")), [])
        self.assertEqual(self.entries(self.incoming), [])
        return out

    def test_pulls_a_new_session(self) -> None:
        tip = self.send("First.\n")
        out = self.ok("pull")
        self.assertEqual(
            out, "Pulled {}, at commit {}.\n".format(SESSION, tip[:12])
        )
        self.assert_pulled(tip)
        self.assertEqual(
            self.git(self.user, "show", BRANCH + ":chat.md"),
            "## Agent\n\nFirst.",
        )
        # The user's working tree is left alone.
        self.assertEqual(
            self.git(self.user, "symbolic-ref", "HEAD"), "refs/heads/main"
        )
        self.assertEqual(self.git(self.user, "status", "--porcelain"), "")
        self.assert_private_directory(self.incoming)

    def test_pulls_every_session(self) -> None:
        first = self.send("First.\n")
        self.ok("new", "second-question")
        other = base.TODAY + "-second-question"
        self.ok("send", other, self.message("Other.\n"))
        second = self.agent_git("rev-parse", "chat/" + other)
        self.assertEqual(
            self.ok("pull"),
            "Pulled {}, at commit {}.\nPulled {}, at commit {}.\n".format(
                SESSION, first[:12], other, second[:12]
            ),
        )
        self.assertEqual(self.user_commit("refs/heads/chat/" + other), second)
        self.assert_pulled(first)

    def test_fast_forwards_a_session_after_the_user_replies(self) -> None:
        self.send("First.\n")
        self.ok("pull")
        reply = self.reply("\n## User\n\nYes.\n")
        self.read_reply()
        second = self.send("Second.\n")
        self.assertEqual(
            self.ok("pull"),
            "Pulled {}, at commit {}.\n".format(SESSION, second[:12]),
        )
        self.assert_pulled(second)
        self.assertEqual(
            self.git(self.user, "rev-parse", second + "^"), reply
        )

    def test_moves_a_checked_out_branch_with_its_working_tree(self) -> None:
        self.send("First.\n")
        self.ok("pull")
        self.git(self.user, "checkout", "-q", BRANCH)
        # A change that the message leaves alone is carried over.
        with open(os.path.join(self.user, "notes.txt"), "w") as file:
            file.write("The user's.\n")
        second = self.send("Second.\n")
        self.ok("pull")
        self.assert_pulled(second)
        self.assertEqual(self.git(self.user, "rev-parse", "HEAD"), second)
        self.assertEqual(
            self.git(self.user, "symbolic-ref", "HEAD"),
            "refs/heads/" + BRANCH,
        )
        with open(os.path.join(self.user, "chat.md")) as file:
            self.assertEqual(
                file.read(), "## Agent\n\nFirst.\n\n## Agent\n\nSecond.\n"
            )
        self.assertEqual(
            self.git(self.user, "status", "--porcelain"), "?? notes.txt"
        )

    def test_moves_a_branch_checked_out_in_a_linked_worktree(self) -> None:
        self.send("First.\n")
        self.ok("pull")
        worktree = self.path("worktree")
        self.git(self.user, "worktree", "add", "-q", worktree, BRANCH)
        second = self.send("Second.\n")
        self.ok("pull")
        self.assert_pulled(second)
        self.assertEqual(self.git(worktree, "rev-parse", "HEAD"), second)
        self.assertEqual(self.git(worktree, "status", "--porcelain"), "")

    def test_leaves_a_session_whose_draft_the_message_would_overwrite(
        self,
    ) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        self.git(self.user, "checkout", "-q", BRANCH)
        chat = os.path.join(self.user, "chat.md")
        with open(chat, "a") as file:
            file.write("\n## User\n\nA draft.\n")
        second = self.send("Second.\n")
        data = self.read_bytes(self.bundle())
        out = self.ok("pull")
        self.assertTrue(
            out.startswith(
                "Left {} for the next pull: git merge --ff-only refused"
                " to move {} in {}, where it is checked out.\n  ".format(
                    SESSION, BRANCH, self.user
                )
            ),
            out,
        )
        # As git says it.
        self.assertIn("chat.md", out)
        self.assertEqual(self.user_refs(), (first, first))
        self.assertEqual(self.read_bytes(self.bundle()), data)
        self.assertEqual(self.entries(self.incoming), [])
        with open(chat) as file:
            self.assertTrue(file.read().endswith("A draft.\n"))
        # The draft set aside, the next pull moves the branch.
        self.git(self.user, "stash", "-q")
        self.ok("pull")
        self.assert_pulled(second)

    def test_leaves_a_branch_being_rebased(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        subprocess.run(
            ["git", "-C", self.user, "rebase", "-q", "-i", "main", BRANCH],
            env=dict(os.environ, GIT_SEQUENCE_EDITOR=self.stopping_editor()),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.assertTrue(
            os.path.exists(
                os.path.join(self.user, ".git", "rebase-merge", "head-name")
            )
        )
        self.send("Second.\n")
        self.assertEqual(
            self.ok("pull"),
            "Left {} for the next pull: {} is being rebased in {}.\n".format(
                SESSION, BRANCH, self.user
            ),
        )
        self.assertEqual(self.user_refs(), (first, first))
        self.assertTrue(os.path.exists(self.bundle()))

    def test_leaves_a_branch_being_rebased_in_a_linked_worktree(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        worktree = self.path("worktree")
        self.git(self.user, "worktree", "add", "-q", "--detach", worktree)
        subprocess.run(
            ["git", "-C", worktree, "rebase", "-q", "-i", "main", BRANCH],
            env=dict(os.environ, GIT_SEQUENCE_EDITOR=self.stopping_editor()),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.send("Second.\n")
        self.assertEqual(
            self.ok("pull"),
            "Left {} for the next pull: {} is being rebased in {}.\n".format(
                SESSION, BRANCH, worktree
            ),
        )
        self.assertEqual(self.user_refs(), (first, first))

    def test_leaves_a_branch_being_bisected(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        reply = self.reply("\n## User\n\nYes.\n")
        self.git(self.user, "checkout", "-q", BRANCH)
        self.git(self.user, "bisect", "start", BRANCH, "main")
        self.assertEqual(
            self.git(self.user, "rev-parse", "--abbrev-ref", "HEAD"), "HEAD"
        )
        self.read_reply()
        self.send("Second.\n")
        self.assertEqual(
            self.ok("pull"),
            "Left {} for the next pull: {} is being bisected in {}.\n".format(
                SESSION, BRANCH, self.user
            ),
        )
        self.assertEqual(self.user_refs(), (reply, first))

    def test_removes_a_bundle_not_building_on_the_branch(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        # The agent sends again as the user replies to its first message.
        self.send("Second.\n")
        reply = self.reply("\n## User\n\nYes.\n")
        self.assertEqual(
            self.ok("pull"),
            "Removed the bundle of {}: it does not build on {},"
            " which has moved since the agent sent it,"
            " so the agent's messages in it are not delivered.\n".format(
                SESSION, BRANCH
            ),
        )
        self.assertEqual(self.user_refs(), (reply, first))
        self.assertEqual(self.entries(self.chat("bundles")), [])
        self.assertEqual(self.entries(self.incoming), [])
        self.assertEqual(self.entries(self.refused), [])

    def test_removes_a_bundle_not_building_on_its_ref(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        # Moved by hand to a commit the agent's message does not build on.
        self.git(self.user, "update-ref", AGENT_REF, self.start)
        self.git(self.user, "commit", "-q", "--allow-empty", "-m", "Other")
        other = self.git(self.user, "rev-parse", "main")
        self.git(self.user, "update-ref", AGENT_REF, other)
        self.send("Second.\n")
        self.assertIn(
            "it does not build on agent/{}".format(BRANCH), self.ok("pull")
        )
        self.assertEqual(self.user_refs(), (first, other))

    def test_removes_a_bundle_holding_nothing_new(self) -> None:
        tip = self.send("First.\n")
        data = self.read_bytes(self.bundle())
        self.ok("pull")
        self.write_bundle(data)
        self.assertEqual(
            self.ok("pull"),
            "Removed the bundle of {}: it holds nothing new.\n".format(
                SESSION
            ),
        )
        self.assert_pulled(tip)

    def test_moves_the_ref_where_the_branch_holds_the_message(self) -> None:
        tip = self.send("First.\n")
        data = self.read_bytes(self.bundle())
        self.ok("pull")
        # As if a pull had stopped between moving the branch and the ref.
        self.git(self.user, "update-ref", "-d", AGENT_REF)
        self.write_bundle(data)
        self.assertEqual(
            self.ok("pull"),
            "Pulled {}, at commit {}.\n".format(SESSION, tip[:12]),
        )
        self.assert_pulled(tip)

    def test_keeps_aside_what_is_not_a_bundle(self) -> None:
        data = b"Not a bundle.\n"
        self.write_bundle(data)
        out = self.assert_refused("git bundle verify refused it.\n  ", data)
        self.assertIn("does not look like", out)
        self.assert_private_directory(self.refused)

    def test_keeps_aside_a_bundle_of_other_refs(self) -> None:
        self.send("First.\n")
        self.agent_git("branch", "other", BRANCH)
        data = self.agent_bundle(
            "refs/heads/" + BRANCH, "refs/heads/other", "--not", self.start
        )
        self.write_bundle(data)
        self.assert_refused(
            "it holds refs/heads/{0}, refs/heads/other,"
            " not refs/heads/{0} alone.\n".format(BRANCH),
            data,
        )

    def test_keeps_aside_a_bundle_lacking_commits_it_builds_on(self) -> None:
        tip = self.send("First.\n")
        tree = self.agent_git("rev-parse", tip + "^{tree}")
        unsent = self.agent_git("commit-tree", "-p", tip, "-m", "Unsent", tree)
        sent = self.agent_git("commit-tree", "-p", unsent, "-m", "Sent", tree)
        self.agent_git("update-ref", "refs/heads/" + BRANCH, sent)
        data = self.agent_bundle("refs/heads/" + BRANCH, "--not", unsent)
        self.write_bundle(data)
        out = self.assert_refused("git bundle verify refused it.\n  ", data)
        self.assertIn(unsent, out)

    def test_keeps_aside_a_bundle_failing_fsck(self) -> None:
        tree = self.agent_git("rev-parse", self.start + "^{tree}")
        broken = self.agent_output(
            "tree {}\nparent {}\n"
            "committer Agent <agent@repo-chat.invalid> 0 +0000\n\n"
            "No author.\n".format(tree, self.start).encode("utf-8"),
            "hash-object",
            "--literally",
            "-t",
            "commit",
            "-w",
            "--stdin",
        )
        self.agent_git("update-ref", "refs/heads/" + BRANCH, broken)
        data = self.agent_bundle("refs/heads/" + BRANCH, "--not", self.start)
        self.write_bundle(data)
        out = self.assert_refused(
            "git index-pack --strict refused its objects.\n  ", data
        )
        self.assertIn("missingAuthor", out)
        self.assertEqual(
            subprocess.run(
                ["git", "-C", self.user, "cat-file", "-e", broken],
                stderr=subprocess.DEVNULL,
            ).returncode,
            1,
        )

    def test_keeps_aside_a_bundle_whose_branch_is_not_at_a_commit(
        self,
    ) -> None:
        blob = self.agent_output(
            b"Not a commit.\n", "hash-object", "-w", "--stdin"
        )
        pack = subprocess.check_output(
            [
                "git",
                "--git-dir=" + self.chat("agent"),
                "pack-objects",
                "-q",
                "--stdout",
            ],
            input=(blob + "\n").encode("utf-8"),
        )
        header = "# v2 git bundle\n{} refs/heads/{}\n\n".format(blob, BRANCH)
        data = header.encode("utf-8") + pack
        self.write_bundle(data)
        self.assert_refused("its branch is at a blob, not a commit.\n", data)

    def test_keeps_aside_what_is_not_a_regular_file(self) -> None:
        os.mkdir(self.bundle())
        with open(os.path.join(self.bundle(), "inside"), "w") as file:
            file.write("Not walked.\n")
        self.assert_refused("it is not a regular file.\n")
        self.assertEqual(self.entries(self.kept), ["inside"])

    def test_keeps_aside_a_symlink_unfollowed(self) -> None:
        self.send("First.\n")
        target = self.path("elsewhere.bundle")
        os.rename(self.bundle(), target)
        os.symlink(target, self.bundle())
        self.assert_refused("it is not a regular file.\n")
        self.assertEqual(os.readlink(self.kept), target)
        self.assertTrue(os.path.isfile(target))

    def test_keeps_aside_a_fifo(self) -> None:
        os.mkfifo(self.bundle())
        self.assert_refused("it is not a regular file.\n")
        self.assertTrue(stat.S_ISFIFO(os.lstat(self.kept).st_mode))

    def test_keeps_aside_a_bundle_with_other_links(self) -> None:
        self.send("First.\n")
        data = self.read_bytes(self.bundle())
        os.link(self.bundle(), self.path("other-name"))
        self.assert_refused("it has 2 links.\n", data)

    def test_keeps_aside_a_bundle_over_the_cap(self) -> None:
        self.send("First.\n")
        data = self.read_bytes(self.bundle())
        with unittest.mock.patch("repo_chat.common.BUNDLE_LIMIT", 100):
            self.assert_refused("it is over 100 bytes.\n", data)

    def test_keeps_aside_a_bundle_growing_over_the_cap(self) -> None:
        self.send("First.\n")
        size = os.path.getsize(self.bundle())
        # As an agent keeping the bundle open may write to it.
        descriptor = os.open(self.bundle(), os.O_WRONLY | os.O_APPEND)
        self.addCleanup(os.close, descriptor)
        read_file = repo_chat.files.read_file

        def growing(*arguments: object) -> object:
            os.write(descriptor, b"x" * 100)
            return read_file(*arguments)  # type: ignore

        with unittest.mock.patch(
            "repo_chat.common.BUNDLE_LIMIT", size + 10
        ), unittest.mock.patch("repo_chat.files.read_file", growing):
            self.assert_refused("it is over {} bytes.\n".format(size + 10))

    def test_gives_git_a_copy_the_agent_cannot_change(self) -> None:
        tip = self.send("First.\n")
        # As an agent keeping the bundle open may write to it.
        descriptor = os.open(self.bundle(), os.O_WRONLY)
        self.addCleanup(os.close, descriptor)
        write_new_file = repo_chat.files.write_new_file

        def changing(*arguments: object) -> object:
            result = write_new_file(*arguments)  # type: ignore
            os.write(descriptor, b"Changed by the agent.\n" * 8)
            return result

        with unittest.mock.patch("repo_chat.files.write_new_file", changing):
            self.ok("pull")
        self.assert_pulled(tip)

    def test_names_what_it_keeps_apart(self) -> None:
        for data in (b"Not a bundle.\n", b"Nor this.\n"):
            self.write_bundle(data)
            self.ok("pull")
        self.assertEqual(
            self.entries(self.refused),
            [
                "{}.{}-2.bundle".format(SESSION, STAMP),
                "{}.{}.bundle".format(SESSION, STAMP),
            ],
        )
        self.assertEqual(self.read_bytes(self.kept), b"Not a bundle.\n")

    def test_leaves_and_reports_other_names(self) -> None:
        bundles = self.chat("bundles")
        for name in (
            "notes.txt",
            "first-question.bundle",
            ".{}.bundle.0123".format(SESSION),
            "red\x1b[31m",
        ):
            with open(os.path.join(bundles, name), "w") as file:
                file.write("Not for pull.\n")
        os.mkdir(os.path.join(bundles, base.TODAY + "-dir"))
        before = self.entries(bundles)
        out = self.ok("pull")
        self.assertEqual(
            out.splitlines(),
            [
                "Left .meta/repo-chat/bundles/{}: not a session's bundle,"
                " SESSION.bundle; remove it.".format(name)
                for name in (
                    base.TODAY + "-dir",
                    "first-question.bundle",
                    "notes.txt",
                    # As clean shows the escape character.
                    "red�[31m",
                )
            ],
        )
        self.assertEqual(self.entries(bundles), before)

    def test_reports_at_most_ten_other_names(self) -> None:
        bundles = self.chat("bundles")
        for number in range(12):
            name = "note-{:02}.txt".format(number)
            with open(os.path.join(bundles, name), "w") as file:
                file.write("Not for pull.\n")
        lines = self.ok("pull").splitlines()
        self.assertEqual(len(lines), 11)
        self.assertEqual(
            lines[9],
            "Left .meta/repo-chat/bundles/note-09.txt: not a session's"
            " bundle, SESSION.bundle; remove it.",
        )
        self.assertEqual(
            lines[10],
            "Left 2 more entries in .meta/repo-chat/bundles"
            " that are not sessions' bundles.",
        )

    def test_says_when_there_is_nothing_to_pull(self) -> None:
        self.assertEqual(self.ok("pull"), "No bundles to pull.\n")

    def test_takes_up_a_bundle_an_interrupted_pull_moved(self) -> None:
        tip = self.send("First.\n")
        self.ok("pull")
        second = self.send("Second.\n")
        self.interrupt(".bundle")
        self.assertEqual(
            self.ok("pull"),
            "Pulled {}, at commit {}.\n".format(SESSION, second[:12]),
        )
        self.assertNotEqual(tip, second)
        self.assert_pulled(second)

    def test_takes_up_a_copy_an_interrupted_pull_made(self) -> None:
        self.ok("pull")
        tip = self.send("First.\n")
        self.interrupt(".copy")
        self.ok("pull")
        self.assert_pulled(tip)

    def test_drops_a_copy_an_interrupted_pull_left_partial(self) -> None:
        self.ok("pull")
        tip = self.send("First.\n")
        data = self.read_bytes(self.bundle())
        self.interrupt(".bundle")
        copy = os.path.join(self.incoming, SESSION + ".copy")
        with open(copy, "wb") as file:
            file.write(data[:20])
        self.ok("pull")
        self.assert_pulled(tip)

    def test_leaves_a_bundle_an_interrupted_pull_took_once(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        self.git(self.user, "checkout", "-q", BRANCH)
        with open(os.path.join(self.user, "chat.md"), "a") as file:
            file.write("\n## User\n\nA draft.\n")
        self.send("Second.\n")
        data = self.read_bytes(self.bundle())
        self.interrupt(".bundle")
        out = self.ok("pull")
        self.assertEqual(out.count("Left {}".format(SESSION)), 1, out)
        self.assertEqual(self.read_bytes(self.bundle()), data)
        self.assertEqual(self.entries(self.incoming), [])
        self.assertEqual(self.user_refs(), (first, first))

    def test_takes_a_newer_bundle_after_one_an_interrupted_pull_left(
        self,
    ) -> None:
        self.ok("pull")
        first = self.send("First.\n")
        self.interrupt(".bundle")
        second = self.send("Second.\n")
        self.assertEqual(
            self.ok("pull"),
            "Pulled {}, at commit {}.\nPulled {}, at commit {}.\n".format(
                SESSION, first[:12], SESSION, second[:12]
            ),
        )
        self.assert_pulled(second)

    def test_leaves_the_newer_of_two_bundles_for_the_next_pull(self) -> None:
        first = self.send("First.\n")
        self.ok("pull")
        self.git(self.user, "checkout", "-q", BRANCH)
        with open(os.path.join(self.user, "chat.md"), "a") as file:
            file.write("\n## User\n\nA draft.\n")
        self.send("Second.\n")
        self.interrupt(".bundle")
        self.send("Third.\n")
        newer = self.read_bytes(self.bundle())
        out = self.ok("pull")
        left = "Left {} for the next pull".format(SESSION)
        self.assertEqual(out.count(left), 2)
        self.assertEqual(self.read_bytes(self.bundle()), newer)
        self.assertEqual(self.entries(self.incoming), [])
        self.assertEqual(self.user_refs(), (first, first))

    def test_runs_on_the_host_only(self) -> None:
        self.send("First.\n")
        self.container = True
        err = self.bad("pull")
        self.assertIn("pull runs on the host only", err)
        self.assertTrue(os.path.exists(self.bundle()))

    def test_refuses_while_another_is_at_work(self) -> None:
        self.send("First.\n")
        descriptor = os.open(
            os.path.join(self.repositories, ".lock"), os.O_RDWR | os.O_CREAT
        )
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        self.assertIn("another repo-chat is at work", self.bad("pull"))
        self.assertTrue(os.path.exists(self.bundle()))

    def test_needs_the_user_link(self) -> None:
        os.unlink(self.chat("user"))
        err = self.bad("pull")
        self.assertIn("run `repo-chat init` in the project", err)
        self.assertNotIn("ask the user", err)

    def test_refuses_bundles_on_another_filesystem(self) -> None:
        self.send("First.\n")
        with unittest.mock.patch(
            "os.rename",
            side_effect=OSError(errno.EXDEV, "Invalid cross-device link"),
        ):
            err = self.bad("pull")
        self.assertIn("on one filesystem", err)
        self.assertTrue(os.path.exists(self.bundle()))
        self.assertEqual(self.user_refs(), (None, None))

    def test_ignores_variables_naming_another_repository(self) -> None:
        tip = self.send("First.\n")
        patch = unittest.mock.patch.dict(
            os.environ, {"GIT_DIR": self.path("elsewhere")}
        )
        patch.start()
        self.addCleanup(patch.stop)
        self.ok("pull")
        os.environ.pop("GIT_DIR")
        self.assert_pulled(tip)
