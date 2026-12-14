# Converting a record to 8.0.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 7.6 is first converted to 7.6.0,
with `versions/7.6.0/converting.md`.

## From version 7.6

Record IDs take the `OR-` namespace:
`T-053` becomes `OR-T053`, `AC-020` becomes `OR-AC020`,
in entry file names, data directories,
and the text of entries, the index and the log,
old log lines included,
so that `grep OR-T053 log/*.md` still gives an entry's whole history.
The rest of the layout does not change.
`record next` and `record new` take the whole prefix, as `OR-T`,
and refuse the type letters alone;
`record check` reports an ID in any other form,
such as `T-053`, `OR-T53` or `OR-X012`.
Nothing in code, code commit messages or code comments
takes its meaning from the record,
by ID or otherwise (`entries.md`, "IDs").

Run the steps from the record's directory, `objectives/`,
with `record` the 8.0.0 helper.

1. Run 7.6.0's `record check` and fix what it reports,
   so that what 8.0.0's reports later comes from the conversion.
2. Rename and rewrite the IDs:

   ```sh
   python3 -I - <<'EOF'
   import os, re, sys

   OLD = re.compile(r"(?<![\w-])(AC|[OTDCA])-([0-9]{3,})\b")
   SHORT = re.compile(r"^(AC|[OTDCA])-[0-9]{1,2}(\.md)?$")
   folders = [f for f in ("entries", "data") if os.path.isdir(f)]
   short = [n for f in folders for n in os.listdir(f) if SHORT.match(n)]
   if short:
       sys.exit("IDs of fewer than three digits: " + " ".join(sorted(short)))
   new = lambda m: "OR-" + m.group(1) + m.group(2)
   for folder in folders:
       for name in sorted(os.listdir(folder)):
           if OLD.sub(new, name) != name:
               os.rename(os.path.join(folder, name),
                         os.path.join(folder, OLD.sub(new, name)))
   paths = ["OBJECTIVES.md"] + [
       os.path.join(root, name)
       for folder in ("entries", "log")
       for root, _, names in os.walk(folder)
       for name in names
   ]
   for path in paths:
       with open(path, encoding="utf-8") as file:
           text = file.read()
       if OLD.sub(new, text) != text:
           with open(path, "w", encoding="utf-8") as file:
               file.write(OLD.sub(new, text))
   EOF
   ```

   It changes only words of type letters, `-` and three digits or more,
   so a skill's decision such as `D-24` stays,
   and another record's ID such as `flipbot:D-040` is rewritten too,
   as `flipbot:OR-D040`, converted or not, so the record has one form.
   Files under `data/` keep their contents.
   It can run again after an interruption:
   converted IDs no longer match.
   If it stops on IDs of fewer than three digits,
   ask the user how to number them.
3. Review what the script rewrote that may not be this record's ID.
   A word that is not, such as a project's own ticket `A-123`,
   goes back to what it was.
   List the IDs that no entry defines, with where they are:

   ```sh
   python3 -I - <<'EOF'
   import glob, os, re

   ID = re.compile(r"(?<![\w:-])OR-(?:AC|[OTDCA])[0-9]{3,}\b")
   AC = re.compile(r"^- (OR-AC[0-9]+):", re.M)
   known = {os.path.basename(p)[:-3] for p in glob.glob("entries/*.md")}
   for path in glob.glob("entries/OR-O*.md"):
       with open(path, encoding="utf-8") as file:
           known.update(AC.findall(file.read()))
   paths = ["OBJECTIVES.md"] + glob.glob("entries/*.md") + glob.glob("log/*.md")
   for path in sorted(paths):
       with open(path, encoding="utf-8") as file:
           for number, line in enumerate(file, 1):
               for word in ID.findall(line):
                   if word not in known:
                       print("%s:%d: %s" % (path, number, word))
   EOF
   ```

   It lists words that are not IDs,
   and IDs of entries that no longer exist, which stay.
   It cannot see another record's ID,
   so where the record writes about the old form,
   as in "the old form, as `flipbot:D-040`",
   look at each with
   `grep -rnE '[[:alnum:]_]:OR-(AC|[OTDCA])[0-9]{3,}' OBJECTIVES.md entries log`,
   and give an example of the old form back its old form:
   `record check` accepts it after a project name.
4. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 8.0.0.`
5. Run `record check` and fix what it reports.
   Reword a word it reads as an ID but that is not one,
   such as a ticket restored in step 3,
   an example of the old form without a project name,
   or an ill-formed one such as `OR-T` with two digits,
   for example as `OR-Tnnn`, or by saying what it is made of.
6. Log the conversion in one line naming no ID,
   such as `record log "Converted to objectives-record 8.0.0: IDs now OR-."`,
   and commit, for example
   `Convert the record to objectives-record 8.0.0.`
7. Search the code for record IDs,
   old forms as well as new,
   such as with `git grep -nwE 'OR-(AC|[OTDCA])[0-9]{3,}|(AC|[OTDCA])-[0-9]{3,}'`
   from the code checkout.
   It finds other records' IDs too, such as `flipbot:D-040`:
   code points into no record.
   It also finds words that only look like IDs,
   such as a ticket `A-123` or examples of the format,
   so tell the user what it finds rather than changing it;
   removing them is code work, and history stays as it is.
