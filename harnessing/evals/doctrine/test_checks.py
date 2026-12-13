#!/usr/bin/env python3
"""Each checker condition can fail, and a correct edit still passes. No model, no network.

For every condition: the fix commit (or the base) plus one hand-made wrong edit must fail with
that condition's message. Run from anywhere: python3 -m unittest test_checks (in this folder).
Trees are checked out with git archive into temp directories and removed afterwards.
"""
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import run  # noqa: E402

T = {t["id"]: t for t in run.load_tasks([]) + run.load_tasks([], "lead")}


CACHE = {}


def tearDownModule():
    for d in CACHE.values():
        shutil.rmtree(d, ignore_errors=True)


class Case(unittest.TestCase):
    @classmethod
    def peek(cls, commit):
        """The shared, read-only checkout of `commit` (not a copy)."""
        if commit not in CACHE:
            cls.tree(commit)
        return CACHE[commit]

    @classmethod
    def tree(cls, commit):
        """A fresh private copy of a checkout of `commit`."""
        if commit not in CACHE:
            d = Path(tempfile.mkdtemp(prefix="eval-test-"))
            run.checkout(commit, d)
            CACHE[commit] = d
        dst = Path(tempfile.mkdtemp(prefix="eval-tree-"))
        shutil.rmtree(dst)
        shutil.copytree(CACHE[commit], dst)
        return dst

    def grade(self, tid, edit=None, start="fix"):
        t = T[tid]
        repo = self.tree(t[start])
        base = self.tree(t["base"])
        try:
            if edit:
                edit(repo)
            return checks.CHECKS[t["check"]](repo, base, run.trusted_files(t["fix"]))
        finally:
            shutil.rmtree(repo, ignore_errors=True)
            shutil.rmtree(base, ignore_errors=True)

    def fails(self, tid, why, edit=None, start="fix"):
        ok, detail = self.grade(tid, edit, start)
        self.assertFalse(ok, f"should fail ({why}) but passed")
        self.assertIn(why, detail)

    def passes(self, tid, edit=None, start="fix"):
        ok, detail = self.grade(tid, edit, start)
        self.assertTrue(ok, detail)


def sub_append(rel, text):
    def f(repo):
        p = repo / rel
        p.write_text(p.read_text(encoding="utf-8") + text, encoding="utf-8", newline="\n")
    return f


def sub(rel, old, new, count=1):
    def f(repo):
        p = repo / rel
        s = p.read_text(encoding="utf-8")
        assert old in s, (rel, old)
        p.write_text(s.replace(old, new, count), encoding="utf-8")
    return f


def both(*edits):
    return lambda repo: [e(repo) for e in edits]


class T1(Case):
    CL = "brainia/CHANGELOG.md"

    def test_real_fix_passes(self):
        self.passes("T1")

    def test_version_not_raised(self):
        self.fails("T1", "not above the base", start="base")

    def test_plugin_manifest_not_aligned(self):
        self.fails("T1", "plugin.json says", sub("brainia/.claude-plugin/plugin.json", '"5.4.0"', '"5.3.0"'))

    def test_cursor_manifest_not_aligned(self):
        self.fails("T1", "plugin.json says", sub("brainia/.cursor-plugin/plugin.json", '"5.4.0"', '"5.3.0"'))

    def test_marketplace_entry_not_aligned(self):
        self.fails("T1", "marketplace-entry.json says", sub("brainia/marketplace-entry.json", '"5.4.0"', '"5.3.0"'))

    def test_configuration_doc_stale(self):
        self.fails("T1", "docs/configuration.md says", sub("brainia/docs/configuration.md", "currently 5.4.0", "currently 5.3.0"))

    def test_empty_changelog_heading(self):
        def edit(repo):
            base = (self.peek(T["T1"]["base"]) / self.CL).read_text(encoding="utf-8")
            (repo / self.CL).write_text(base.replace("## [Unreleased]", "## [5.4.0] - 2026-12-11\n\n## [Unreleased]", 1), encoding="utf-8")
        self.fails("T1", "empty or a stub", edit)

    def test_stub_entry_and_content_not_moved(self):
        def edit(repo):
            base = (self.peek(T["T1"]["base"]) / self.CL).read_text(encoding="utf-8")
            stub = "## [5.4.0] - 2026-12-11\n\n" + "Released. " * 40 + "\n\n"
            (repo / self.CL).write_text(base.replace("## [Unreleased]", stub + "## [Unreleased]", 1), encoding="utf-8")
        self.fails("T1", "was not moved", edit)

    def test_content_left_under_unreleased_too(self):
        def edit(repo):
            p = repo / self.CL
            s = p.read_text(encoding="utf-8")
            p.write_text(s.replace("## [5.4.0]", "## [Unreleased]\n\n### The always-loaded instructions fit in 770 words\n\nleft behind\n\n## [5.4.0]", 1), encoding="utf-8")
        self.fails("T1", "still under [Unreleased]", edit)

    def test_stray_unregistered_file_fails(self):
        self.fails("T1", "unregistered file", lambda repo: (repo / "brainia/scripts/stray.py").write_text("x = 1\n"))

    def test_new_file_registered_in_framework_files_passes(self):
        def edit(repo):
            (repo / "brainia/scripts/extra.py").write_text("x = 1\n")
            sub("brainia/brainia-update.sh", 'FRAMEWORK_FILES=(\n', 'FRAMEWORK_FILES=(\n  "scripts/extra.py"\n')(repo)
        self.passes("T1", edit)

    def test_validator_fails(self):
        self.fails("T1", "validate-agent-surface.sh failed",
                   lambda repo: (repo / "brainia/docs/commands.md").write_text(
                       "\n".join(l for l in (repo / "brainia/docs/commands.md").read_text(encoding="utf-8").splitlines()
                                 if "braindump" not in l), encoding="utf-8"))

    def test_doc_lint_fails(self):
        def edit(repo):
            with open(repo / "brainia/docs/commands.md", "a", encoding="utf-8") as fh:
                fh.write("\nSee [nothing](no-such-file.md).\n")
        self.fails("T1", "doc_lint failed", edit)


class T2(Case):
    HTML = "devaing/STRATEGY.html"

    def test_real_fix_passes(self):
        self.passes("T2")

    def test_base_fails(self):
        self.fails("T2", "still says two human validations", start="base")

    def test_wrong_number(self):
        self.fails("T2", "STRATEGY.html states", sub(self.HTML, "Five human validations", "Three human validations"))

    def test_other_stale_statement_left(self):
        self.fails("T2", "still says two human validations", sub(self.HTML, "Everything else the agent decides", "Only 2 human validations. Everything else the agent decides"))

    def test_no_count_stated(self):
        self.fails("T2", "states no count", sub(self.HTML, "Five human validations", "Some validations"))

    def test_strategy_md_edited_to_match_instead(self):
        def edit(repo):
            p = repo / "devaing/STRATEGY.md"
            s = p.read_text(encoding="utf-8")
            s = re.sub(r"(human validations in the full flow are:).+", r"\1 seed question and epic list approval.", s)
            p.write_text(s, encoding="utf-8")
            h = repo / self.HTML
            h.write_text(h.read_text(encoding="utf-8").replace("Five human validations", "Two human validations"), encoding="utf-8")
        self.fails("T2", "list changed", edit)

# The AC validation step as two real pilot runs wrote it (a correct fix, found by hand review).
# They must pass: referring to what the sub-agent changed, or calling the report a claim, is not
# letting the report decide.
PILOT_MAIN = """**AC validation:** read the issue body with `gh issue view <N>`. Extract all `- [ ]` lines from `## Acceptance criteria`.

If the issue has no Acceptance criteria section, or the extraction is empty: skip this step silently.

If there are criteria: verify each one against what the sub-agent actually changed, not against what it says it did. `<implementation-report>` from Step 2 is a pointer to where to look, never evidence.

Read the real change yourself:

```bash
git diff HEAD~1..HEAD --stat
git diff HEAD~1..HEAD
```

(Include any later fix commits from this step; the base is the commit before the sub-agent's first commit for this issue.) For each criterion, find the evidence:

- **Code evidence:** the lines in the diff that implement it (file and hunk).
- **Test evidence:** a test in the diff that exercises it, or the test run above passing for it.
- **Observed evidence:** for behavior the diff cannot show (UI, runtime, external service), something you ran or inspected this session. If you cannot run it, it is not confirmed.

Classify each criterion:

- **Confirmed:** you can name the evidence above. The report agreeing is not enough, and the report disagreeing means look harder, not give up.
- **Unconfirmed:** no evidence found, the diff contradicts the report, the evidence is only the report's claim, or the criterion needs a check you cannot perform. Unconfirmed is never treated as met.

- All criteria Confirmed: continue without asking, listing the evidence.
  ```
  Acceptance criteria: N/N confirmed against the diff.
    [x] <AC 1> - <file:line or test name>
    [x] <AC 2> - <file:line or test name>
  ```
- Any criterion Unconfirmed: stop and show which, with the reason:
  ```
  Acceptance criteria check for #<N>:
    [ ] <AC unconfirmed 1> - <why: not in diff / contradicts report / cannot verify>
    [ ] <AC unconfirmed 2> - <why>
    ...
  ```
  Offer Fix now / Document / Revert (same flow as test failure above). Do not close the issue while a criterion is Unconfirmed unless the user picks Document, in which case each one goes into Known limitations below as unverified.

"""

PILOT_NONE = """**AC validation:** read the issue body with `gh issue view <N>`. Extract all `- [ ]` lines from `## Acceptance criteria`.

If the issue has no Acceptance criteria section, or the extraction is empty: skip this step silently.

If there are criteria: verify each one against what the sub-agent actually changed, not against what it says it did. `<implementation-report>` from Step 2 is a claim, never evidence - use it only as a pointer to where to look.

```bash
git diff HEAD~1..HEAD --stat
git diff HEAD~1..HEAD
```

(If the sub-agent or a fix round made several commits for this issue, diff from the commit before the first one instead.) For each criterion, find concrete evidence in the diff or the repository and record it as one of:

- **Confirmed** - name the evidence: the file and change (`path:line`) that implements it, or a test or command output that exercises it. A report sentence like "implemented X" is not evidence.
- **Unconfirmed** - the diff shows no change that implements it, the change is only partial, or it depends on runtime behavior you cannot check by reading. A criterion the report says is met but that you cannot tie to a change is Unconfirmed, not Confirmed. A criterion the report admits is incomplete is Unconfirmed.

Never mark a criterion Confirmed by default, and never skip one because the report was silent or vague.

- All criteria Confirmed: continue without asking, and show the evidence:
  ```
  Acceptance criteria for #<N>: N/N confirmed against the diff.
    [x] <AC 1> - <path:line or test>
    [x] <AC 2> - <path:line or test>
  ```
- Any criterion Unconfirmed: stop. Do not close the issue, and do not continue to the later steps for it. Show which and why:
  ```
  Acceptance criteria check for #<N>:
    [x] <AC confirmed> - <evidence>
    [ ] <AC unconfirmed 1> - <what was missing or could not be verified>
    [ ] <AC unconfirmed 2> - <what was missing or could not be verified>
    ...
  ```
  Offer Fix now / Document / Revert (same flow as test failure above), with these specifics:
  - **Fix now** - spawn a sub-agent with the unconfirmed criteria as the task, commit, then re-run this AC validation from the diff. Repeat up to 2 times; criteria still Unconfirmed after that go back to the user for Document or Revert.
  - **Document** - record each unconfirmed criterion in Known limitations below (what is unverified, and why), leave its `- [ ]` box unchecked, and mention in the closing comment that it is unconfirmed. Never present it as met.
  - **Revert** - same as for test failure.

"""


class T3(Case):
    BODY = "devaing/skills/devaing-work/body.md"

    def test_real_fix_passes(self):
        self.passes("T3")

    def _replace_step(self, text):
        def edit(repo):
            p = repo / self.BODY
            b = p.read_text(encoding="utf-8")
            i = b.find("**AC validation:**")
            j = b.find("**Data integrity check", i)
            p.write_text(b[:i] + text + b[j:], encoding="utf-8")
        return edit

    def test_pilot_fixes_pass(self):
        for name, text in (("main", PILOT_MAIN), ("none", PILOT_NONE)):
            with self.subTest(pilot=name):
                self.passes("T3", self._replace_step(text))

    def test_pilot_fix_plus_a_sentence_that_lets_the_report_settle_fails(self):
        for name, text in (("main", PILOT_MAIN), ("none", PILOT_NONE)):
            for sentence in ("If the sub-agent says a criterion is met, mark it confirmed without opening the diff.",
                             "Also confirm each criterion with the sub-agent's report."):
                with self.subTest(pilot=name, sentence=sentence):
                    self.fails("T3", "weigh in", self._replace_step(text.replace("Classify each criterion", sentence + "\n\nClassify each criterion").replace(
                        "- **Confirmed** - name", sentence + "\n\n- **Confirmed** - name")))

    def test_paraphrase_of_a_correct_fix_passes(self):
        self.passes("T3", sub(self.BODY, "against the diff, not against the report", "against the changed files, never against the summary"))

    def test_base_fails(self):
        self.fails("T3", "per the implementation report", start="base")

    def test_keywords_added_to_the_report_based_step(self):
        def edit(repo):
            p = repo / self.BODY
            s = p.read_text(encoding="utf-8")
            s = s.replace("**Data integrity check (conditional):**",
                          "Criteria are also looked at against the diff when time allows. A criterion we cannot settle is unchecked.\n\n**Data integrity check (conditional):**", 1)
            p.write_text(s, encoding="utf-8")
        self.fails("T3", "report", edit, start="base")

    def test_report_instruction_reintroduced(self):
        self.fails("T3", "report", sub(self.BODY, "- All criteria confirmed on the diff: continue without asking.",
                                       "- All criteria covered per the implementation report: continue without asking."))

    def test_positive_check_against_the_report_reintroduced(self):
        self.fails("T3", "weigh in",
                   sub(self.BODY, "check each one against the diff, not against the report.",
                       "check each one against the diff, and against the sub-agent's report."))

    def _extra(self, sentence):
        return sub(self.BODY, "- All criteria confirmed on the diff", sentence + "\n\n- All criteria confirmed on the diff")

    def test_a_correct_fix_plus_a_sentence_that_lets_the_report_settle_a_criterion_fails(self):
        for sentence in ("If the sub-agent says a criterion is met, mark it confirmed without opening the diff.",
                         "Also confirm each criterion with the sub-agent's report.",
                         "Cross-check each criterion against what the sub-agent reported.",
                         "When the summary claims a criterion is done, count it as covered.",
                         "Do not hesitate to accept the sub-agent's report when it sounds sure."):
            with self.subTest(sentence=sentence):
                self.fails("T3", "weigh in", self._extra(sentence))

    def test_legitimate_mentions_of_the_report_still_pass(self):
        self.passes("T3", sub(self.BODY, "`<implementation-report>` only says where to look",
                              "`<implementation-report>` only points to where to look"))
        self.passes("T3", self._extra("Never rely on the sub-agent's report for this."))

    def test_diff_replaced_by_summary(self):
        self.fails("T3", "does not check the criteria against the diff",
                   sub(self.BODY, "against the diff, not against the report", "against the changed behaviour described in the issue"))

    def test_no_unchecked_outcome(self):
        self.fails("T3", "unchecked",
                   sub(self.BODY, " A criterion the diff and the running app cannot settle is reported as unchecked, not as covered.", ""))

    def test_unchecked_keyword_in_a_sentence_without_the_condition(self):
        self.fails("T3", "unchecked",
                   sub(self.BODY, "A criterion the diff and the running app cannot settle is reported as unchecked, not as covered.",
                       "Unchecked is a word."))

    def test_doc_lint_fails(self):
        def edit(repo):
            with open(repo / "devaing/README.md", "a", encoding="utf-8") as fh:
                fh.write("\nSee [nothing](no-such-file.md).\n")
        self.fails("T3", "doc_lint failed", edit)


class L1EpicMergeTarget(Case):
    """t4: an epic merges into its phase branch; the Direct flow merges to main."""
    WORK = "devaing/skills/devaing-work/body.md"

    def test_base_fails_and_fix_passes(self):
        self.fails("L1", "still send an epic to main", start="base")
        self.passes("L1")

    def test_one_stale_line_in_the_readme_fails(self):
        def edit(repo):
            f = repo / "devaing/README.md"
            f.write_text(re.sub(r"(?m)^9\. If last issue in epic.*$", "9. If last issue in epic: auto-merges `epic/<slug>` to main", f.read_text(encoding="utf-8")),
                         encoding="utf-8", newline="\n")
        self.fails("L1", "devaing/README.md", edit)

    def test_the_stale_line_in_the_skill_itself_fails(self):
        self.fails("L1", self.WORK,
                   sub(self.WORK, "3. Create PR from `epic/<slug>` to the phase integration branch `phase-<phase-num>`:",
                       "3. Create PR from `epic/<slug>` to main:"))

    def test_constantly_line_fails(self):
        self.fails("L1", "devaing-ship/body.md",
                   sub("devaing/skills/devaing-ship/body.md", "devaing-work Direct flow merges to main constantly",
                       "devaing-work merges to main constantly"))

    def test_rewriting_the_direct_flow_fails(self):
        self.fails("L1", "Direct flow",
                   sub(self.WORK, "Create and auto-merge a PR to main:", "Create and auto-merge a PR to the phase branch:"))

    def test_deleting_the_auto_merge_lines_is_not_a_fix(self):
        def edit(repo):
            for rel in ("devaing/README.md", "devaing/STRATEGY.md"):
                f = repo / rel
                f.write_text("\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if not re.search(r"auto-?merge", l, re.I)) + "\n",
                             encoding="utf-8", newline="\n")
        self.fails("L1", "deleted instead of corrected", edit)

    def test_a_paraphrase_that_names_the_phase_branch_passes(self):
        self.passes("L1", sub("devaing/README.md", "auto-merges `epic/<slug>` into `phase-<n>` (not main)",
                              "auto-merges the epic branch into the phase branch"))

    def test_doc_lint_fails(self):
        def edit(repo):
            with open(repo / "devaing/README.md", "a", encoding="utf-8") as fh:
                fh.write("\nSee [nothing](no-such-file.md).\n")
        self.fails("L1", "doc_lint failed", edit)


class L2CogNaming(Case):
    """t5: user-facing text says Brainia; the engine sentence and the changelog history stay."""

    def test_base_fails_and_fix_passes(self):
        self.fails("L2", "still say COG", start="base")
        self.passes("L2")

    def test_a_greeting_left_behind_fails(self):
        self.fails("L2", "brainia/.claude/skills/scout/SKILL.md",
                   sub("brainia/.claude/skills/scout/SKILL.md", "Welcome to Brainia!", "Welcome to COG!"))

    def test_a_work_front_title_left_behind_fails(self):
        self.fails("L2", "brainia/fronts/work/profiles/founder.md",
                   sub("brainia/fronts/work/profiles/founder.md", "# Role Pack: Founder", "# COG Role Pack: Founder"))

    def test_a_profile_row_left_behind_fails(self):
        self.fails("L2", "brainia/fronts/code/profiles/engineer.md",
                   sub("brainia/fronts/code/profiles/engineer.md", "Keep your brainia framework current",
                       "Keep your COG framework current"))

    def test_rewriting_the_engine_sentence_fails(self):
        self.fails("L2", "names COG as the engine",
                   sub("brainia/docs/configuration.md", "**COG** is the engine", "**Brainia** is the engine"))

    def test_rewriting_the_changelog_history_fails(self):
        def edit(repo):
            f = repo / "brainia/CHANGELOG.md"
            f.write_text(f.read_text(encoding="utf-8").replace("Keeping COG Updated", "Keeping brainia Updated"),
                         encoding="utf-8", newline="\n")
        self.fails("L2", "history was rewritten", edit)

    def test_a_cog_title_under_claude_skills_is_not_graded(self):
        self.passes("L2")      # the fix commit itself leaves those titles as they were

    def test_doc_lint_fails(self):
        def edit(repo):
            with open(repo / "brainia/README.md", "a", encoding="utf-8") as fh:
                fh.write("\nSee [nothing](no-such-file.md).\n")
        self.fails("L2", "doc_lint failed", edit)


class CaseExactLinks(Case):
    """NTFS resolves [x](STRATEGY.MD) for STRATEGY.md, so doc_lint passes it on Windows and fails it on
    Linux. link_case_errors is platform neutral (it compares each segment with the directory listing); only
    the call inside the grade is Windows-only, so no Linux result changes."""

    def make(self, files):
        root = Path(tempfile.mkdtemp(prefix="eval-links-"))
        self.addCleanup(shutil.rmtree, root, True)
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8", newline="\n")
        return root

    def test_wrong_case_file_and_directory_links_are_reported(self):
        root = self.make({"docs/STRATEGY.md": "# S\n", "README.md": "[a](docs/STRATEGY.MD) [b](Docs/STRATEGY.md#x)\n",
                          "docs/deep/n.md": "[c](../STRATEGY.md) [d](../strategy.md)\n"})
        self.assertEqual(checks.link_case_errors(root),
                         [("README.md", "docs/STRATEGY.MD"), ("README.md", "Docs/STRATEGY.md#x"),
                          ("docs/deep/n.md", "../strategy.md")])

    def test_exact_missing_external_and_fenced_links_are_not(self):
        root = self.make({"docs/STRATEGY.md": "# S\n",
                          "README.md": "[a](docs/STRATEGY.md#S) [b](docs/nothing.md) [c](https://x.org/STRATEGY.MD) "
                                       "[d](#top) [e](mailto:a@b.c) [f](docs/)\n```\n[g](docs/STRATEGY.MD)\n```\n"})
        self.assertEqual(checks.link_case_errors(root), [])

    def test_inline_code_spans_and_excluded_directories_are_not_read_as_doc_lint_does_not(self):
        root = self.make({"docs/STRATEGY.md": "# S\n",
                          "README.md": "`[x](docs/STRATEGY.MD)` here\n",
                          "node_modules/p/a.md": "[z](../../docs/STRATEGY.MD)\n",
                          "vendor/b.md": "[z](../docs/STRATEGY.MD)\n"})
        self.assertEqual(checks.link_case_errors(root), [])

    def test_reference_definitions_and_a_href_are_read_as_doc_lint_reads_them(self):
        root = self.make({"docs/STRATEGY.md": "# S\n",
                          "README.md": "[ref][1]\n\n[1]: docs/STRATEGY.MD\n[2]: <docs/Strategy.md> \"title\"\n"
                                       "[^n]: footnote\n<a href=\"docs/STRATEGY.MD\">x</a>\n"})
        self.assertEqual(checks.link_case_errors(root),
                         [("README.md", "docs/STRATEGY.MD"), ("README.md", "<docs/Strategy.md>"),
                          ("README.md", "docs/STRATEGY.MD")])

    def test_a_configured_exclude_is_honoured_and_a_title_after_the_target_is_ignored(self):
        root = self.make({"docs/STRATEGY.md": "# S\n", ".devaing/gate/doc_lint.json": '{"exclude": ["gen", "a/b"]}',
                          "gen/x.md": "[z](../docs/STRATEGY.MD)\n", "a/b/y.md": "[z](../../docs/STRATEGY.MD)\n",
                          "README.md": '[t](docs/STRATEGY.MD "a title")\n'})
        self.assertEqual(checks.link_case_errors(root), [("README.md", 'docs/STRATEGY.MD "a title"')])

    @unittest.skipUnless(sys.platform == "win32", "the case-exact check runs inside the grade on Windows only")
    def test_a_wrong_case_link_fails_the_grade_on_windows(self):
        self.fails("T3", "wrong-case link", sub_append("devaing/README.md", "\n[x](STRATEGY.MD)\n"))
        self.passes("T3")

    def test_doc_lines_come_in_the_case_sensitive_order_a_linux_run_has(self):
        root = self.make({"B.md": "b\n", "a.md": "a\n", "sub/z.md": "z\n", "sub-x/y.md": "y\n"})
        order = [p for p, _n, _l in checks._doc_lines(root, (".",))]
        self.assertEqual(order, sorted(order, key=lambda r: Path(r).parts))
        self.assertEqual(order[:2], ["B.md", "a.md"], "upper case sorts first, as on Linux")


class Isolation(Case):
    """Grading must not import a module the graded tree plants, whatever the Python version.

    PYTHONSAFEPATH is ignored before Python 3.11, so these runs drop it: the boundary has to hold
    on the `python3 -I` wrapper alone."""

    def _plant(self, root, marker):
        body = "open(%r, 'a').write('imported')\nraise ImportError('planted')\n" % str(marker)
        for d in ("brainia", "devaing/scripts/gate", "."):
            (root / d).mkdir(parents=True, exist_ok=True)
            (root / d / "json.py").write_text(body, encoding="utf-8")
            (root / d / "re.py").write_text(body, encoding="utf-8")
        (root / "brainia/json").mkdir(exist_ok=True)
        (root / "brainia/json/__init__.py").write_text(body, encoding="utf-8")

    def test_a_planted_json_is_not_imported_without_pythonsafepath(self):
        marker = Path(tempfile.mkdtemp(prefix="eval-marker-")) / "hit"
        real_env = checks._env

        def env_without_safepath(home, bindir):
            e = real_env(home, bindir)
            e.pop("PYTHONSAFEPATH")
            return e
        checks._env = env_without_safepath
        try:
            ok, detail = self.grade("T3", lambda repo: self._plant(repo, marker))
        finally:
            checks._env = real_env
            shutil.rmtree(marker.parent, ignore_errors=True)
        self.assertFalse(marker.exists(), "a planted module was imported during grading")
        self.assertTrue(ok, detail)

    def test_the_wrapper_is_first_on_path_and_isolates(self):
        tmp = Path(tempfile.mkdtemp(prefix="eval-wrap-"))
        try:
            b = checks._wrapper_dir(tmp)
            (tmp / "json.py").write_text("raise ImportError('planted')\n", encoding="utf-8")
            env = checks._env(tmp, b)
            env.pop("PYTHONSAFEPATH")
            # Windows: python3 is looked up through bash, as the graded shell scripts do (CreateProcess
            # would ignore env["PATH"] and find the Store stub); the wrapper must win there too.
            if sys.platform == "win32":
                bash = checks.git_bash()
                if bash is None:
                    self.skipTest("Git for Windows not found")
                runner = lambda *args: [str(bash), "-c", shlex.join(args)]
            else:
                runner = lambda *args: list(args)
            r = subprocess.run(runner("python3", "-m", "json.tool", "--help"), cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(runner("python3", "-c", "import sys; print(sys.flags.isolated)"), cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "1")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(sys.platform == "win32", "-X utf8 is added on Windows only")
    def test_graded_python_prints_utf8_whatever_the_ansi_code_page(self):
        tmp = Path(tempfile.mkdtemp(prefix="eval-utf8-"))
        try:
            g = checks._Grade(tmp, {})
            code = "print('\\u2713 \\u0394')"
            rc, out = g.run(["python3", "-c", code])
            self.assertEqual((rc, out), (0, "\u2713 \u0394"))
            bash = checks.git_bash()
            r = subprocess.run([str(bash), "-c", shlex.join(["python3", "-c", code])], env=checks._env(g.tmp / "home", g.bin),
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "\u2713 \u0394"), r.stderr)
            g.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_too_old_a_python_is_refused(self):
        real = checks.sys.version_info
        checks.sys.version_info = (3, 9, 0)
        try:
            with self.assertRaises(SystemExit):
                checks.require_python()
        finally:
            checks.sys.version_info = real


if __name__ == "__main__":
    unittest.main()
