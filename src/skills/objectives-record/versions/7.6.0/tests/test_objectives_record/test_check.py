# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Internal modules.
from . import base


class TestCheck(base.RecordTest):
    def check(self) -> list:
        status, stdout, _ = self.main("check")
        if status == 0:
            self.assertEqual(stdout, "No problems found.\n")
            return []
        self.assertEqual(status, 1)
        return self.lines(stdout)

    def test_good_record(self) -> None:
        self.assertEqual(self.check(), [])

    def test_fixed_lines(self) -> None:
        self.write(
            "entries/T-003.md",
            "---\nid: T-004\nstatus: bogus\nsummary: \nobjective: none\n---\n",
        )
        self.assertEqual(
            self.check(),
            [
                "entries/T-003.md:2: id: T-004",
                "entries/T-003.md:3: status: bogus",
                "entries/T-003.md:4: summary: ",
                "entries/T-003.md:5: objective: none",
                "entries: objective none has no file",
            ],
        )

    def test_log_id_without_entry(self) -> None:
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n"
            "- T-009 done: no such entry.\n"
            "- T-008 renamed: now T-002.\n"
            "- T-008 named again, as renamed; flipbot:D-040; D-27.\n",
        )
        self.assertEqual(
            self.check(),
            ["log/2026-12-02.md:3:T-009  (no entry has this ID)"],
        )

    def test_objective_without_file(self) -> None:
        self.write(
            "entries/T-003.md",
            "---\nid: T-003\nstatus: todo\nsummary: Serve.\n"
            "objective: O-009\n---\n",
        )
        self.assertEqual(
            self.check(), ["entries: objective O-009 has no file"]
        )

    def test_id_range(self) -> None:
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- T-001 to T-002 done.\n",
        )
        self.assertEqual(
            self.check(),
            ["log/2026-12-02.md:3:- T-001 to T-002 done.  (ID range)"],
        )

    def test_log_line_format(self) -> None:
        self.write("log/2026-12-02.md", "# Log: 2026-12-02\n\nT-001 done.\n")
        self.assertEqual(
            self.check(),
            ["log/2026-12-02.md:3:T-001 done.  (log line format)"],
        )

    def test_version(self) -> None:
        self.write(
            "OBJECTIVES.md",
            self.read("OBJECTIVES.md").replace("version ", "version 0."),
        )
        (problem,) = self.check()
        self.assertRegex(
            problem,
            r"^OBJECTIVES\.md: version 0\.[0-9.]+, record [0-9.]+"
            r"  \(versions differ\)$",
        )

    def test_index_size(self) -> None:
        self.write(
            "OBJECTIVES.md",
            self.read("OBJECTIVES.md").replace(
                "- Position: flipping.", "- Position: " + "x" * 4000
            ),
        )
        (problem,) = self.check()
        self.assertRegex(
            problem, r"^OBJECTIVES\.md: Status to Handoff has 4[0-9]{3} "
        )

    def test_handoff_item_naming_only_finished_entries(self) -> None:
        self.write(
            "OBJECTIVES.md",
            self.read("OBJECTIVES.md").replace(
                "- T-002 needs the pan hot.",
                "- T-002 needs the pan hot.\n"
                "- T-001 heated it,\n  in O-001's AC-001.",
            ),
        )
        self.assertEqual(self.check(), [])
        self.write(
            "OBJECTIVES.md",
            self.read("OBJECTIVES.md").replace("in O-001's ", ""),
        )
        self.assertEqual(
            self.check(),
            [
                "OBJECTIVES.md:21: - T-001 heated it,   AC-001....  "
                "(Handoff item names only finished entries)"
            ],
        )

    def test_cited_commit_without_note(self) -> None:
        self.init_meta_branch()
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- T-001: commit_kkkkkkkkkkkkkkkk.\n",
        )
        self.assertEqual(
            self.check(),
            [
                "git: notes.rewriteRef lacks refs/notes/stable-id"
                " (record cite sets it)",
                "log/2026-12-02.md:3:commit_kkkkkkkkkkkkkkkk"
                "  (no commit on a code branch has this ID)",
            ],
        )

    def test_commit_id_of_the_wrong_length(self) -> None:
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- T-001: commit_kkkkkkkkkkkkkkkkz.\n",
        )
        self.assertEqual(
            self.check(),
            [
                "log/2026-12-02.md:3:commit_kkkkkkkkkkkkkkkkz"
                "  (not a stable ID: commit_ and 16 letters k to z)"
            ],
        )

    def test_cited_commit_marked_dropped(self) -> None:
        self.init_meta_branch()
        self.git("config", "--add", "notes.rewriteRef", "refs/notes/stable-id")
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n"
            "- T-001 done: commit_kkkkkkkkkkkkkkkk.\n"
            "- commit_kkkkkkkkkkkkkkkk dropped: rebased away.\n",
        )
        self.assertEqual(self.check(), [])

    def test_commit_marked_dropped_still_on_a_branch(self) -> None:
        self.init_meta_branch()
        _, stdout, _ = self.main("cite", "HEAD")
        stable_id = stdout.strip()
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- %s dropped: by mistake.\n" % stable_id,
        )
        self.assertEqual(
            self.check(),
            [
                "log/2026-12-02.md:3:%s" % stable_id
                + "  (marked dropped, but a code branch has it)"
            ],
        )
