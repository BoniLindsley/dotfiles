# Decisions: cpp-style

Why this skill is as it is,
and changes that were rejected.
Read before proposing a change to it; not needed to use it.
Records start on 2026-11-15; earlier reasons were not kept.

- **D-1** `[accepted]` 1.0.0: No "passive" wording;
  no behaviour for invocation without paths.
  - Change: "Passive by default — no action needed on load
    unless file paths are provided." removed from the description;
    "Behaviour on Load" replaced by one paragraph
    for invocation with file paths; version 1.0.0 added.
  - Reason: in the description, the phrase led an agent
    to skip loading semantic-line-breaks, which had the same wording.
  - Reason: user, 2026-11-15, asked whether to keep load-behaviour clauses
    for invocation without paths:
    "Leave them out."
    And: "I have not noticed issues with random styling edits
    outside existing edit scope."
    A skill with nothing to apply to is passive already,
    and agents keep to the scope of their task without it.
    Invoked bare after writing files, "no immediate action"
    could stop an agent applying the skill to what it just wrote.
- **D-2** `[accepted]` 1.1.0: Functions and methods in `snake_case`.
  - Change: a "Naming" section:
    functions and methods in `snake_case`,
    where the codebase has no opposing convention;
    "naming" added to the description.
  - Reason: user, 2026-11-11, on reviewing a branch
    whose one camelCase function stood out in a snake_case codebase:
    "Prefer `snake_case` for function and method names."
    User, 2026-11-28, agreed to the change.
- **D-4** `[accepted]` 1.2.0: One statement that the codebase's conventions win.
  - Change: the opening paragraph replaced by one
    saying that these are preferences for code without a convention,
    that the codebase's own convention wins,
    and in a mixed codebase, the code nearest to the change;
    a review of given files says where it kept the codebase's convention,
    instead of flagging conflicts;
    the per-section conditions removed,
    including the stricter one in "Logical Operators",
    which a few opposing examples were enough to block;
    "Header Guards" now under the same condition.
  - Reason: user, 2026-12-18, on the condition repeated in each section:
    "Is the 'apply this only when the codebase has no opposing convention'
    needed to be repeated everywhere?"
    Agreed to one statement covering every section,
    and to merging it with the opening paragraph,
    which a review found could be read as contradicting it.
