# responsibility: `sync`, in the user's clone and in the project's root.
# |- In the clone, each run commits what is staged on a session's branch,
#    then takes in what is new, or else pushes;
#    git never runs in a clone in a chat's project.
# |- With --wait, where a run took nothing in, it waits for the agent.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import shutil
import subprocess
import unittest.mock

from typing import Callable, Iterator, List

# Internal modules.
import repo_chat.sync

from . import base

SESSION = base.SESSION
BRANCH = base.BRANCH
# A second session, as the agent may start.
OTHER = "second-question-" + base.TODAY
SENT = (
    "Sent {}, at commit {}: an agent waiting reads it;"
    " else ask the agent to read it.\n"
)
WAITING = (
    "Waiting for the agent's next message, in any session; Ctrl-C stops.\n"
)


class SyncTest(base.SessionTest):
    def send(self, text: str, session: str = SESSION) -> str:
        """Send a message as the agent, returning its commit."""
        self.ok("send", session, self.message(text))
        return self.agent_git("rev-parse", "chat/" + session)

    def sync(self, directory: str = "") -> str:
        """Sync in the clone, or in directory, and return the output."""
        return self.ok("sync", project=directory or self.clone)

    def sync_to(self, part: str) -> str:
        """Sync in the clone, giving part of a session's name."""
        return self.ok("sync", part, project=self.clone)

    def deliver(self) -> None:
        """Take the agent's bundles into the user's repository."""
        self.ok("sync")

    @contextlib.contextmanager
    def dated(self, seconds: int) -> Iterator[None]:
        """Date the commits made meanwhile, as git takes their dates."""
        date = "@{} +0000".format(seconds)
        with unittest.mock.patch.dict(
            os.environ, {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        ):
            yield

    def sleeps(self, *steps: Callable[[], object]) -> None:
        """Have each sleep do the next step, in place of sleeping,
        failing if there is one sleep more."""
        left = list(steps)  # type: List[Callable[[], object]]

        def sleep(seconds: float) -> None:
            self.assertEqual(seconds, repo_chat.sync.WAIT_INTERVAL)
            if not left:
                self.fail("sync slept once more than expected")
            left.pop(0)()

        patch = unittest.mock.patch("time.sleep", side_effect=sleep)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(lambda: self.assertEqual(left, []))

    def sync_wait(self, *steps: Callable[[], object]) -> str:
        """Sync in the clone with --wait, doing each step in turn
        in place of a sleep, and return the output."""
        self.sleeps(*steps)
        return self.ok("sync", "--wait", project=self.clone)

    def refused(self, directory: str = "") -> str:
        """Sync in the clone, or in directory, expecting a refusal
        before any output, and return the error."""
        return self.bad("sync", project=directory or self.clone)

    def clone_git(self, *arguments: str) -> str:
        return self.git(self.clone, *arguments)

    def write(self, name: str, text: str) -> None:
        """Add text to the end of a file in the clone."""
        path = os.path.join(self.clone, name)
        with open(path, "a", encoding="utf-8") as file:
            file.write(text)

    def user_branch(self, branch: str = BRANCH) -> str:
        return self.git(self.user, "rev-parse", branch)

    def head(self) -> str:
        return self.clone_git("rev-parse", "HEAD")

    def begin(self) -> str:
        """Have the agent send a first message, and the user take it in
        and switch to the session's branch; return the message's commit."""
        tip = self.send("First.\n")
        self.sync()
        self.clone_git("switch", "-q", BRANCH)
        return tip

    def trap(self, directory: str) -> str:
        """Plant a hook in the repository at directory that leaves a file
        whenever git there moves a ref, as a commit or a fetch does,
        and stage a change for a commit;
        return the path of the file it leaves."""
        marker = self.path("hook-ran")
        hook = os.path.join(
            directory, ".git", "hooks", "reference-transaction"
        )
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as file:
            file.write("#!/bin/sh\ntouch '{}'\n".format(marker))
        os.chmod(hook, 0o755)
        with open(os.path.join(directory, "staged.md"), "w") as file:
            file.write("Staged.\n")
        self.git(directory, "add", "staged.md")
        return marker

    def assert_trap_unsprung(self, directory: str, marker: str) -> None:
        """Check that git did not run in directory, then that it would
        have left the trap's file if it had."""
        self.assertFalse(os.path.exists(marker))
        self.git(directory, "commit", "-q", "-m", "Trap")
        self.assertTrue(os.path.exists(marker))

    def test_switches_from_main_to_a_new_session(self) -> None:
        tip = self.send("First.\n")
        self.assertEqual(
            self.sync(),
            "Delivered {0}, at commit {1}.\n"
            "Switched to {2}.\n".format(SESSION, tip[:12], BRANCH),
        )
        self.assertEqual(self.clone_git("rev-parse", "origin/" + BRANCH), tip)
        self.assertEqual(self.head(), tip)
        self.assertEqual(self.clone_git("branch", "--show-current"), BRANCH)

    def test_switches_from_main_to_the_agents_newest_message(self) -> None:
        self.ok("new", "second-question")
        with self.dated(1000):
            self.send("First.\n")
        with self.dated(2000):
            self.send("Other.\n", session=OTHER)
        with self.dated(3000):
            self.send("Again.\n")
        self.deliver()
        # The user's reply in the other session, newer still,
        # is not the agent's.
        other = "chat/" + OTHER
        self.clone_git("fetch", "-q")
        self.clone_git("switch", "-q", "-c", other, "origin/" + other)
        self.write("chat.md", "\nYes.\n")
        with self.dated(4000):
            self.clone_git("commit", "-q", "-a", "-m", "Reply")
        self.clone_git("push", "-q", "origin", other)
        fresh = self.path("fresh")
        self.git(self.root, "clone", "-q", self.user, fresh)
        self.assertEqual(self.sync(fresh), "Switched to {}.\n".format(BRANCH))
        self.assertEqual(self.git(fresh, "branch", "--show-current"), BRANCH)

    def test_stays_on_main_without_sessions(self) -> None:
        self.assertEqual(
            self.sync(),
            "On main, not a session's branch:"
            " nothing committed or sent.\n",
        )

    def test_switches_between_sessions(self) -> None:
        self.begin()
        self.write("chat.md", "\nMine.\n")
        self.clone_git("commit", "-q", "-a", "-m", "By hand")
        mine = self.head()
        self.ok("new", "second-question")
        other = self.send("Other.\n", session=OTHER)
        self.assertEqual(
            self.sync_to("second"),
            "Delivered {0}, at commit {1}.\n"
            "Switched to chat/{0}.\n"
            "Not sent from {2}: a commit;"
            " `repo-chat sync {3}` sends it.\n".format(
                OTHER, other[:12], BRANCH, SESSION
            ),
        )
        self.assertEqual(self.head(), other)
        self.assertEqual(self.user_branch(), self.tip())
        # Back by the branch's whole name, sending what was left.
        self.assertEqual(
            self.sync_to(BRANCH),
            "Switched to {0}.\n".format(BRANCH)
            + SENT.format(BRANCH, mine[:12]),
        )
        self.assertEqual(self.user_branch(), mine)
        # To a branch the clone has, taking in what is new there.
        newer = self.send("Again.\n", session=OTHER)
        self.assertEqual(
            self.sync_to("second"),
            "Delivered {0}, at commit {1}.\n"
            "Switched to chat/{0}.\n"
            "Took in what is new on chat/{0}.\n".format(OTHER, newer[:12]),
        )
        self.assertEqual(self.head(), newer)

    def test_switches_to_a_session_named_in_full(self) -> None:
        self.begin()
        # A name that holds the first session's whole name.
        again = "re-" + SESSION
        self.assertEqual(self.ok("new", "re-first-question"), again + "\n")
        self.send("Again.\n", session=again)
        self.clone_git("switch", "-q", "main")
        self.assertIn("Switched to {}.".format(BRANCH), self.sync_to(SESSION))
        self.assertIn(
            "Switched to chat/{}.".format(again), self.sync_to(again)
        )

    def test_syncs_the_session_it_is_on_when_named(self) -> None:
        first = self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        out = self.sync_to("first")
        head = self.head()
        self.assertEqual(
            out,
            "Committed what was staged on {0}.\n".format(BRANCH)
            + SENT.format(BRANCH, head[:12]),
        )
        self.assertEqual(self.clone_git("rev-parse", "HEAD^"), first)

    def test_refuses_a_part_of_several_sessions_names(self) -> None:
        self.begin()
        self.ok("new", "second-question")
        self.send("Other.\n", session=OTHER)
        self.deliver()
        self.clone_git("fetch", "-q")
        err = self.bad("sync", "question", project=self.clone)
        self.assertIn(
            "'question' is in the names of several sessions, {}, {}:"
            " give more of the name".format(SESSION, OTHER),
            err,
        )
        self.assertEqual(self.clone_git("branch", "--show-current"), BRANCH)

    def test_refuses_a_part_of_no_sessions_name(self) -> None:
        self.begin()
        err = self.bad("sync", "third", project=self.clone)
        self.assertIn(
            "'third' is in no session's name; the sessions are {}".format(
                SESSION
            ),
            err,
        )
        err = self.bad("sync", "chat/", project=self.clone)
        self.assertIn("'chat/' names no session", err)

    def test_refuses_to_switch_with_changes_not_committed(self) -> None:
        first = self.begin()
        self.ok("new", "second-question")
        self.send("Other.\n", session=OTHER)
        self.deliver()
        self.clone_git("fetch", "-q")
        self.write("chat.md", "\nYes.\n")
        self.write("notes.md", "Mine.\n")
        self.clone_git("add", "notes.md")
        err = self.bad("sync", "second", project=self.clone)
        self.assertIn(
            "not switching to chat/{} with changes not committed in {},"
            " to chat.md, notes.md".format(OTHER, self.clone),
            err,
        )
        self.assertIn("then run `repo-chat sync second` again", err)
        self.assertEqual(self.head(), first)
        self.assertEqual(self.clone_git("branch", "--show-current"), BRANCH)
        self.assertEqual(
            self.clone_git("diff", "--cached", "--name-only"), "notes.md"
        )

    def test_refuses_a_session_in_the_project_root(self) -> None:
        err = self.bad("sync", "first")
        self.assertIn(
            "in a project's root, sync delivers, taking no session's name:"
            " run `repo-chat sync first` in your clone instead",
            err,
        )

    def test_sends_what_is_staged(self) -> None:
        first = self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        out = self.sync()
        head = self.head()
        self.assertEqual(
            out,
            "Committed what was staged on {0}.\n".format(BRANCH)
            + SENT.format(BRANCH, head[:12]),
        )
        self.assertEqual(self.user_branch(), head)
        self.assertEqual(self.clone_git("rev-parse", "HEAD^"), first)
        self.assertEqual(
            self.clone_git("log", "-1", "--format=%s%n%an"),
            "user: reply\nTester",
        )
        self.assertIn("+ Yes.", self.ok("read", SESSION))

    def test_sends_commits_made_by_hand(self) -> None:
        self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("commit", "-q", "-am", "In my own words")
        self.write("notes.md", "Mine.\n")
        out = self.sync()
        head = self.head()
        self.assertEqual(
            out,
            SENT.format(BRANCH, head[:12])
            + "Not staged, so not sent: notes.md.\n",
        )
        self.assertEqual(self.user_branch(), head)
        self.assertEqual(
            self.clone_git("log", "-1", "--format=%s"), "In my own words"
        )

    def test_says_what_is_not_staged(self) -> None:
        first = self.begin()
        self.write("chat.md", "\nYes.\n")
        self.write("notes.md", "Mine.\n")
        os.mkdir(os.path.join(self.clone, "drafts"))
        self.write(os.path.join("drafts", "a.md"), "Draft.\n")
        self.assertEqual(
            self.sync(),
            "Nothing to send on {}. Not staged: chat.md, drafts/, notes.md;"
            " `git add` what is to go, then sync again.\n".format(BRANCH),
        )
        self.assertEqual(self.user_branch(), first)

    def test_says_when_nothing_is_new(self) -> None:
        self.begin()
        self.assertEqual(
            self.sync(),
            "Nothing to send on {}, and nothing new on it.\n".format(BRANCH),
        )

    def test_takes_in_news_first_then_sends(self) -> None:
        self.begin()
        # The user stages a reply as the agent sends again.
        self.write("answer.md", "Mine.\n")
        self.clone_git("add", "answer.md")
        second = self.send("Second.\n")
        self.assertEqual(
            self.sync(),
            "Delivered {1}, at commit {2}.\n"
            "Committed what was staged on {0}.\n"
            "Took in what is new on {0}, rebasing on it your commit"
            " not yet sent: look, then sync again to send it.\n".format(
                BRANCH, SESSION, second[:12]
            ),
        )
        self.assertEqual(self.clone_git("rev-parse", "HEAD^"), second)
        # Nothing was pushed: each run goes one way.
        self.assertEqual(self.user_branch(), second)
        head = self.head()
        self.assertEqual(
            self.sync(),
            SENT.format(BRANCH, head[:12]),
        )
        self.assertEqual(self.user_branch(), head)

    def test_keeps_edits_not_staged_across_news(self) -> None:
        tip = self.send("First.\n")
        self.ok(
            "send",
            SESSION,
            self.message("Asked.\n"),
            self.document("question.md", "# Which?\n"),
        )
        self.sync()
        self.clone_git("switch", "-q", BRANCH)
        self.write("question.md", "\nThis one.\n")
        second = self.send("Second.\n")
        self.assertNotEqual(tip, second)
        out = self.sync()
        self.assertEqual(
            out,
            "Delivered {}, at commit {}.\n"
            "Took in what is new on {}.\n".format(
                SESSION, second[:12], BRANCH
            ),
        )
        self.assertEqual(self.head(), second)
        self.assertEqual(
            self.clone_git("diff", "--name-only"), "question.md"
        )
        self.assertEqual(self.clone_git("stash", "list"), "")

    def test_leaves_a_conflict_with_a_reply_to_resolve(self) -> None:
        self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        second = self.send("Second.\n")
        code, out, err = self.command("sync", project=self.clone)
        self.assertEqual(code, 2)
        self.assertIn("Delivered {}".format(SESSION), out)
        self.assertIn(
            "your commits on {} conflict with what is new there,"
            " in chat.md".format(BRANCH),
            err,
        )
        self.assertIn("git rebase --continue", err)
        self.assertEqual(self.user_branch(), second)
        self.assertIn(
            "is in the middle of a rebase: finish it or abort it",
            self.refused(),
        )
        with open(os.path.join(self.clone, "chat.md"), "w") as file:
            file.write(
                "## Agent\n\nFirst.\n\n## User\n\nYes.\n\n"
                "## Agent\n\nSecond.\n\n## User\n"
            )
        self.clone_git("add", "chat.md")
        subprocess.check_call(
            ["git", "-C", self.clone, "rebase", "--continue"],
            env=dict(os.environ, GIT_EDITOR="true"),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        head = self.head()
        self.assertEqual(
            self.sync(),
            SENT.format(BRANCH, head[:12]),
        )

    def test_leaves_a_conflict_with_edits_not_staged(self) -> None:
        self.begin()
        self.write("chat.md", "\nYes.\n")
        second = self.send("Second.\n")
        code, out, err = self.command("sync", project=self.clone)
        self.assertEqual(code, 2)
        self.assertEqual(
            out, "Delivered {}, at commit {}.\n".format(SESSION, second[:12])
        )
        self.assertIn(
            "took in what is new on {}, but your edits not yet staged"
            " conflict with it, in chat.md".format(BRANCH),
            err,
        )
        self.assertIn("`git stash drop`", err)
        self.assertEqual(self.head(), second)
        self.assertIn("autostash", self.clone_git("stash", "list"))
        self.assertIn(
            "conflicts are left in chat.md in {}".format(self.clone),
            self.refused(),
        )
        with open(os.path.join(self.clone, "chat.md"), "w") as file:
            file.write(
                "## Agent\n\nFirst.\n\n## User\n\nYes.\n\n"
                "## Agent\n\nSecond.\n\n## User\n"
            )
        self.clone_git("add", "chat.md")
        out = self.sync()
        self.assertTrue(out.startswith("Committed what was staged"), out)
        self.assertEqual(self.user_branch(), self.head())

    def test_takes_in_what_was_delivered_in_the_project(self) -> None:
        self.begin()
        second = self.send("Second.\n")
        self.assertEqual(
            self.ok("sync"),
            "Delivered {}, at commit {}.\n".format(SESSION, second[:12]),
        )
        self.assertEqual(
            self.sync(), "Took in what is new on {}.\n".format(BRANCH)
        )
        self.assertEqual(self.head(), second)

    def test_delivers_in_the_project_root(self) -> None:
        self.assertEqual(self.ok("sync"), "No bundles to deliver.\n")

    def test_names_news_on_other_sessions(self) -> None:
        self.begin()
        self.ok("new", "second-question")
        other = self.send("Other.\n", session=OTHER)
        self.assertEqual(
            self.sync(),
            "Delivered {0}, at commit {1}.\n"
            "New on chat/{0}: `repo-chat sync {0}`.\n"
            "Nothing to send on {2}, and nothing new on it.\n".format(
                OTHER, other[:12], BRANCH
            ),
        )

    def test_only_takes_in_off_a_session(self) -> None:
        self.write("notes.md", "Mine.\n")
        self.clone_git("add", "notes.md")
        out = self.sync()
        self.assertEqual(
            out,
            "On main, not a session's branch: nothing committed or sent.\n",
        )
        self.assertEqual(
            self.clone_git("diff", "--cached", "--name-only"), "notes.md"
        )
        self.assertEqual(self.user_branch("main"), self.start)

    def test_only_takes_in_on_a_detached_head(self) -> None:
        first = self.begin()
        self.clone_git("switch", "-q", "--detach")
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        second = self.send("Second.\n")
        self.assertEqual(
            self.sync(),
            "Delivered {0}, at commit {1}.\n"
            "New on {2}: `repo-chat sync {3}`.\n"
            "On a detached HEAD, not a session's branch:"
            " nothing committed or sent.\n".format(
                SESSION, second[:12], BRANCH, SESSION
            ),
        )
        self.assertEqual(self.head(), first)

    def test_fetches_every_session_in_a_clone_of_one_branch(self) -> None:
        single = self.path("single")
        self.git(
            self.root,
            "clone",
            "-q",
            "--single-branch",
            "--branch",
            "main",
            self.user,
            single,
        )
        tip = self.send("First.\n")
        self.assertIn("Switched to {}".format(BRANCH), self.sync(single))
        self.assertEqual(
            self.git(single, "rev-parse", "origin/" + BRANCH), tip
        )
        self.assertEqual(self.git(single, "rev-parse", "HEAD"), tip)

    def test_works_in_a_directory_below_the_top(self) -> None:
        self.begin()
        notes = os.path.join(self.clone, "notes")
        os.mkdir(notes)
        self.write(os.path.join("notes", "a.md"), "Mine.\n")
        self.clone_git("add", "notes")
        self.assertIn("Sent {}".format(BRANCH), self.sync(notes))
        self.assertEqual(self.user_branch(), self.head())

    def test_refuses_to_send_a_session_the_user_lacks(self) -> None:
        self.begin()
        self.clone_git("switch", "-q", "-c", "chat/by-hand-2026-12-19")
        self.write("chat.md", "\nYes.\n")
        self.clone_git("commit", "-q", "-am", "Mine")
        self.assertIn(
            "the user's repository has no branch chat/by-hand-2026-12-19",
            self.refused(),
        )
        self.assertNotIn(
            "by-hand", self.git(self.user, "branch", "--list", "chat/*")
        )

    def test_refuses_a_clone_in_the_project(self) -> None:
        inside = self.meta("clone")
        self.git(self.root, "clone", "-q", self.user, inside)
        marker = self.trap(inside)
        self.assertIn(
            "{} is in the chat's project {}, which agents can write,"
            " so sync runs no git there".format(inside, self.project),
            self.refused(inside),
        )
        self.assert_trap_unsprung(inside, marker)

    def test_refuses_the_project_posing_as_a_clone(self) -> None:
        # As an agent could leave it: without .meta/repo-chat/,
        # and with an origin naming the user's repository.
        shutil.rmtree(self.chat())
        self.git(self.project, "remote", "add", "origin", self.user)
        marker = self.trap(self.project)
        self.assertIn(
            "{} is a chat's project, which agents can write".format(
                self.project
            ),
            self.refused(self.project),
        )
        self.assert_trap_unsprung(self.project, marker)

    def test_refuses_another_chats_project_posing_as_a_clone(self) -> None:
        other = self.make_project("other")
        self.ok("init", project=other)
        shutil.rmtree(self.chat(project=other))
        self.git(other, "remote", "add", "origin", self.user)
        marker = self.trap(other)
        self.assertIn(
            "{} is a chat's project, which agents can write".format(other),
            self.refused(other),
        )
        self.assert_trap_unsprung(other, marker)

    def test_refuses_an_origin_of_another_form(self) -> None:
        self.clone_git("remote", "set-url", "origin", self.user + "/")
        err = self.refused()
        self.assertIn(
            "{} is not a clone of a chat's repository: its origin is".format(
                self.clone
            ),
            err,
        )
        self.assertIn("`git remote set-url origin`", err)

    def test_refuses_outside_any_checkout(self) -> None:
        elsewhere = self.path("elsewhere")
        os.mkdir(elsewhere)
        self.assertIn(
            "is neither a project's root, with .meta/repo-chat/,"
            " nor in a clone of a chat's repository",
            self.refused(elsewhere),
        )

    def test_refuses_a_worktree_of_the_clone(self) -> None:
        worktree = self.path("worktree")
        self.clone_git("worktree", "add", "-q", "--detach", worktree)
        self.assertIn("whose .git is a directory", self.refused(worktree))

    def test_refuses_a_repository_no_longer_the_projects(self) -> None:
        self.ok("init", "renamed")
        self.assertIn(
            "is no longer the repository of the chat of {}, which is {}:"
            " clone that one".format(
                self.project, self.repository_path("renamed")
            ),
            self.refused(),
        )

    def test_needs_the_project_link(self) -> None:
        os.unlink(self.chat("user"))
        self.assertIn(
            "run `repo-chat init` in {}".format(self.project), self.refused()
        )

    def test_waits_after_sending_and_takes_the_answer_in(self) -> None:
        self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        answers = []  # type: List[str]

        def read_and_answer() -> None:
            self.ok("read", SESSION)
            answers.append(self.send("Thanks.\n"))

        out = self.sync_wait(read_and_answer)
        self.assertEqual(
            out,
            "Committed what was staged on {0}.\n".format(BRANCH)
            # The reply, which the answer builds on.
            + SENT.format(BRANCH, self.clone_git("rev-parse", "HEAD^")[:12])
            + WAITING
            + "Delivered {}, at commit {}.\n"
            "Took in what is new on {}.\n".format(
                SESSION, answers[0][:12], BRANCH
            ),
        )
        self.assertEqual(self.head(), answers[0])

    def test_does_not_wait_where_it_took_something_in(self) -> None:
        self.begin()
        second = self.send("Second.\n")
        self.assertEqual(
            self.sync_wait(),
            "Delivered {}, at commit {}.\n"
            "Took in what is new on {}.\n".format(
                SESSION, second[:12], BRANCH
            ),
        )

    def test_waits_on_main_for_a_first_message(self) -> None:
        tips = []  # type: List[str]
        out = self.sync_wait(lambda: tips.append(self.send("First.\n")))
        self.assertEqual(
            out,
            "On main, not a session's branch: nothing committed or sent.\n"
            + WAITING
            + "Delivered {}, at commit {}.\n"
            "Switched to {}.\n".format(SESSION, tips[0][:12], BRANCH),
        )
        self.assertEqual(self.head(), tips[0])

    def test_waits_for_news_in_any_session(self) -> None:
        self.begin()
        self.ok("new", "second-question")
        others = []  # type: List[str]
        out = self.sync_wait(
            lambda: others.append(self.send("Other.\n", session=OTHER))
        )
        self.assertEqual(
            out,
            "Nothing to send on {}, and nothing new on it.\n".format(BRANCH)
            + WAITING
            + "Delivered {1}, at commit {2}.\n"
            "New on chat/{1}: `repo-chat sync {1}`.\n"
            "Nothing to send on {0}, and nothing new on it.\n".format(
                BRANCH, OTHER, others[0][:12]
            ),
        )

    def test_waits_for_what_is_delivered_in_the_project(self) -> None:
        self.begin()
        seconds = []  # type: List[str]

        def send_and_deliver() -> None:
            seconds.append(self.send("Second.\n"))
            # Taking the lock, which the wait does not hold.
            self.deliver()

        out = self.sync_wait(send_and_deliver)
        self.assertEqual(
            out,
            "Nothing to send on {0}, and nothing new on it.\n".format(BRANCH)
            + WAITING
            + "Took in what is new on {}.\n".format(BRANCH),
        )
        self.assertEqual(self.head(), seconds[0])

    def test_waits_past_what_is_not_a_sessions_bundle(self) -> None:
        self.begin()
        seconds = []  # type: List[str]

        def stray() -> None:
            with open(self.chat("bundles", "notes.txt"), "w") as file:
                file.write("Not a bundle.\n")

        out = self.sync_wait(
            stray, lambda: seconds.append(self.send("Second.\n"))
        )
        self.assertEqual(
            out,
            "Nothing to send on {0}, and nothing new on it.\n".format(BRANCH)
            + WAITING
            + "Delivered {}, at commit {}.\n".format(SESSION, seconds[0][:12])
            + "Left .meta/repo-chat/bundles/notes.txt: not a session's"
            " bundle, SESSION.bundle; remove it.\n"
            "Took in what is new on {}.\n".format(BRANCH),
        )

    def test_stops_quietly_when_interrupted(self) -> None:
        self.begin()

        def interrupt() -> None:
            raise KeyboardInterrupt

        self.sleeps(interrupt)
        self.assertEqual(
            self.command("sync", "--wait", project=self.clone),
            (
                130,
                "Nothing to send on {}, and nothing new on it.\n".format(
                    BRANCH
                )
                + WAITING,
                "",
            ),
        )

    def test_never_waits_in_the_project_root(self) -> None:
        self.assertIn(
            "in a project's root, sync delivers, never waiting:"
            " run `repo-chat sync --wait` in your clone instead",
            self.bad("sync", "--wait"),
        )

    def test_runs_on_the_host_only(self) -> None:
        self.container = True
        self.assertIn("sync runs on the host only", self.refused())

    def test_refuses_while_another_is_at_work(self) -> None:
        self.begin()
        self.write("chat.md", "\nYes.\n")
        self.clone_git("add", "chat.md")
        descriptor = os.open(
            os.path.join(self.repositories, ".lock"), os.O_RDWR | os.O_CREAT
        )
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        self.assertIn("another repo-chat is at work", self.refused())
        self.assertEqual(
            self.clone_git("diff", "--cached", "--name-only"), "chat.md"
        )
