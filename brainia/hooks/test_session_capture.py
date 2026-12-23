"""scripts/session_capture.py: archive agent sessions of registered projects, no model call.
Run: python -m unittest discover -s hooks   (from brainia/)

Everything runs on synthetic temporary folders: a fake container, instance, vault, Claude
config folder and project folders. The real ~/.claude, ~/.codex and any real vault are never
read or written, and every record below is made up. The secrets are assembled from pieces so
that no scanner mistakes this file for a leak.
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from unittest import mock

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = BRAINIA / "scripts" / "session_capture.py"

spec = importlib.util.spec_from_file_location("session_capture", SCRIPT)
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

HAVE_GIT = shutil.which("git") is not None

MAP = """---
type: project-map
---

# Project map

| Slug | Working folders | Relationship | Vault path |
|---|---|---|---|
| alpha | Code/alpha, Code/alpha-docs | own | vault/projects/alpha/ |
| beta | Code/beta | own | vault/projects/beta/ |
| gone | none | archived | no vault |
| Bad Slug! | Code/bad | own | no vault |
| nov | Code/nov | own | no vault |
| outv | Code/outv | own | vault/areas/outv/ |
"""

STAMP = "2026-12-10T15:00:00Z"


def stamp_of(stamp):
    """The local ISO 8601 stamp with its UTC offset that the archives and the activity note
    use, e.g. 2026-12-18T15:40:12-05:00."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().isoformat(
        timespec="seconds")


def day_of(stamp):
    return stamp_of(stamp)[:10]


def rec(kind, text=None, cwd=None, ts=STAMP, **extra):
    r = {"type": kind, "timestamp": ts, "cwd": cwd, "sessionId": "x"}
    if text is not None:
        r["message"] = {"role": kind, "content": [{"type": "text", "text": text}]}
    r.update(extra)
    return r


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name).resolve()
        self.container = base / "container"
        self.instance = self.container / "Brain"
        self.vault = self.instance / "vault"
        self.config = base / "claude-config"
        (self.vault / "projects" / "alpha").mkdir(parents=True)
        (self.vault / "map.md").write_text(MAP, encoding="utf-8")
        self.hub = self.vault / "projects" / "alpha" / "Alpha.md"
        self.hub.write_text("# Alpha\n\nhub text\n", encoding="utf-8")
        for name in ("alpha", "alpha-docs", "beta", "other", "nov", "outv"):
            (self.container / "Code" / name).mkdir(parents=True)
        (self.config / "projects").mkdir(parents=True)
        self.alpha = self.container / "Code" / "alpha"

    def transcript(self, sid, records, folder="proj-folder"):
        d = self.config / "projects" / folder
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{sid}.jsonl"
        p.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return p

    def run_capture(self, **kw):
        return sc.run(self.instance, self.container, self.config, **kw)

    def archives(self, folder=None):
        d = (folder or self.alpha) / ".brainia" / "sessions"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def activity(self, slug="alpha"):
        return (self.vault / "projects" / slug / "activity.md").read_text(encoding="utf-8")

    def tree(self):
        return {p.relative_to(self.container).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in sorted(self.container.rglob("*")) if p.is_file()}


class Matching(Fixture):
    def test_registered_folder_and_nested_subfolder_match_and_others_are_skipped(self):
        nested = self.alpha / "src" / "deep"
        self.transcript("aaaaaaaa-0001", [rec("user", "root question", cwd=str(self.alpha))])
        self.transcript("bbbbbbbb-0002", [rec("user", "nested question", cwd=str(nested))])
        self.transcript("cccccccc-0003", [rec("user", "unregistered", cwd=str(self.container / "Code" / "other"))])
        self.transcript("dddddddd-0004", [rec("user", "parent folder", cwd=str(self.container / "Code"))])
        self.transcript("eeeeeeee-0005", [rec("user", "prefix sibling", cwd=str(self.container / "Code" / "alpha2"))])
        stats = self.run_capture()
        names = [p.name for p in self.archives()]
        self.assertEqual(len(names), 2, names)
        self.assertTrue(any("aaaaaaaa" in n for n in names))
        self.assertTrue(any("bbbbbbbb" in n for n in names))
        self.assertEqual(stats["skipped"], 3)
        self.assertFalse((self.container / "Code" / "other" / ".brainia").exists())
        self.assertFalse((self.container / "Code" / "alpha2").exists())

    def test_cwd_comes_from_the_records_not_the_encoded_folder_name(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))],
                        folder="C--completely-unrelated-name")
        self.transcript("bbbbbbbb-0002", [rec("user", "hi", cwd=str(self.container / "Code" / "other"))],
                        folder="Code-alpha")  # looks like alpha, is not
        self.run_capture()
        self.assertEqual(len(self.archives()), 1)
        self.assertIn("aaaaaaaa", self.archives()[0].name)

    def test_second_working_folder_and_second_project(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "docs work", cwd=str(self.container / "Code" / "alpha-docs"))])
        self.transcript("bbbbbbbb-0002", [rec("user", "beta work", cwd=str(self.container / "Code" / "beta"))])
        self.run_capture()
        self.assertEqual(len(self.archives(self.container / "Code" / "alpha-docs")), 1)
        self.assertEqual(len(self.archives(self.container / "Code" / "beta")), 1)
        self.assertTrue((self.vault / "projects" / "beta" / "activity.md").is_file())
        self.assertIn("alpha-docs", self.activity())

    def test_map_rows_that_are_none_or_have_an_unsafe_slug_register_nothing(self):
        projects = sc.read_projects(self.vault, self.container)
        self.assertEqual(sorted(projects), ["alpha", "beta", "nov", "outv"])

    def test_rows_of_other_tables_in_map_md_are_not_projects(self):
        (self.vault / "map.md").write_text(MAP + "\n| Word | Meaning |\n|---|---|\n"
                                           "| own | Code/other |\n", encoding="utf-8")
        self.assertEqual(sorted(sc.read_projects(self.vault, self.container)),
                         ["alpha", "beta", "nov", "outv"])

    def test_a_working_folder_that_does_not_exist_is_never_created(self):
        (self.vault / "map.md").write_text(MAP + "| ghost | Code/ghost | own | no vault |\n", encoding="utf-8")
        ghost = self.container / "Code" / "ghost"
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(ghost))])
        self.run_capture()
        self.assertFalse(ghost.exists())

    def test_no_row_is_added_to_map_md(self):
        before = (self.vault / "map.md").read_bytes()
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.container / "Code" / "other"))])
        self.transcript("bbbbbbbb-0002", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertEqual((self.vault / "map.md").read_bytes(), before)

    @unittest.skipUnless(os.name == "nt", "case-insensitive paths are a Windows matter")
    def test_matching_ignores_case_on_windows(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha).upper())])
        self.run_capture()
        self.assertEqual(len(self.archives()), 1)


class Compaction(Fixture):
    def test_only_user_and_assistant_text_survives(self):
        cwd = str(self.alpha)
        records = [
            rec("queue-operation"),
            rec("attachment", cwd=cwd, attachment={"type": "hook", "content": "ATTACHMENT-BODY"}),
            rec("user", "first question", cwd=cwd),
            rec("assistant", cwd=cwd, message={"role": "assistant", "content": [
                {"type": "thinking", "thinking": "THINKING-BODY"},
                {"type": "text", "text": "part one"},
                {"type": "tool_use", "name": "Bash", "input": {"command": "TOOL-INPUT"}}]}),
            rec("assistant", "part two", cwd=cwd, ts="2026-12-10T15:00:05Z"),
            rec("user", cwd=cwd, message={"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t", "content": "TOOL-RESULT-BODY"}]}),
            rec("user", "meta noise", cwd=cwd, isMeta=True),
            rec("user", "side chain", cwd=cwd, isSidechain=True),
            rec("user", cwd=cwd, message={"role": "user", "content":
                 "<system-reminder>REMINDER-BODY</system-reminder>"}),
            rec("user", cwd=cwd, message={"role": "user", "content":
                 "<local-command-stdout>LOCAL-OUTPUT</local-command-stdout>"}),
            rec("api-request-blob", "BLOB-BODY", cwd=cwd, hash="h"),
            rec("user", "second question", cwd=cwd, ts="2026-12-10T15:01:00Z"),
            rec("assistant", "the why: because of X", cwd=cwd, ts="2026-12-10T15:01:30Z"),
        ]
        self.transcript("aaaaaaaa-0001", records)
        self.run_capture()
        text = self.archives()[0].read_text(encoding="utf-8")
        for kept in ("first question", "part one", "part two", "second question", "the why: because of X"):
            self.assertIn(kept, text)
        for dropped in ("ATTACHMENT-BODY", "THINKING-BODY", "TOOL-INPUT", "TOOL-RESULT-BODY",
                        "meta noise", "side chain", "REMINDER-BODY", "LOCAL-OUTPUT", "BLOB-BODY"):
            self.assertNotIn(dropped, text)
        # One turn per record with text, each with its own local timestamp.
        self.assertEqual([ln.split()[1] for ln in text.splitlines() if ln.startswith("### ")],
                         ["user", "assistant", "assistant", "user", "assistant"])
        self.assertIn(f"### user {stamp_of(STAMP)}", text)
        self.assertIn(f"### assistant {stamp_of('2026-12-10T15:00:05Z')}", text)

    def test_a_long_agent_run_keeps_its_conclusion(self):
        cwd = str(self.alpha)
        records = [rec("user", "go", cwd=cwd)]
        for i in range(60):
            records.append(rec("assistant", f"step {i} " + "x" * 400, cwd=cwd))
            records.append(rec("user", cwd=cwd, message={"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t", "content": "r"}]}))
        records.append(rec("assistant", "FINAL CONCLUSION and why", cwd=cwd))
        records.append(rec("user", "one huge record " + "y" * 20000, cwd=cwd))
        self.transcript("aaaaaaaa-0001", records)
        self.run_capture()
        text = self.archives()[0].read_text(encoding="utf-8")
        self.assertIn("FINAL CONCLUSION and why", text)
        self.assertIn("step 0 ", text)
        self.assertIn("step 59 ", text)
        self.assertIn("truncated 8", text)  # the one huge record, cut by 20016 - 12000

    def test_a_session_with_no_turns_leaves_no_archive(self):
        self.transcript("aaaaaaaa-0001", [rec("queue-operation", cwd=str(self.alpha))])
        self.run_capture()
        self.assertEqual(self.archives(), [])

    def test_a_malformed_line_is_skipped(self):
        p = self.transcript("aaaaaaaa-0001", [rec("user", "kept", cwd=str(self.alpha))])
        with open(p, "a", encoding="utf-8") as f:
            f.write("{ this is not json\n")
        self.run_capture()
        self.assertIn("kept", self.archives()[0].read_text(encoding="utf-8"))

    def test_file_name_has_the_start_date_tool_and_short_id(self):
        self.transcript("abcdef12-3456-7890", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertEqual(self.archives()[0].name, f"{day_of(STAMP)}-claude-abcdef12.md")


class Redaction(Fixture):
    # Built from pieces so no secret scanner flags this file.
    SECRETS = {
        "anthropic-style key": "sk" + "-ant-" + "A1b2C3d4E5f6G7h8I9j0",
        "github token": "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4",
        "aws key id": "AK" + "IA" + "ABCDEFGHIJKLMNOP",
        "slack token": "xo" + "xb-" + "1234567890-abcdefghij",
        "jwt": "ey" + "JhbGciOiJIUzI1NiJ9" + "." + "ey" + "JzdWIiOiIxMjM0In0" + "." + "abcDEF123_-xyz",
        "bearer": "Authorization: Bearer " + "q8W3e4R5t6Y7u8I9o0P1a2S3",
        "password assignment": "password=" + "hunter2hunter2",
        "json secret": '"client_secret": "' + "s3cr3tv4lue99" + '"',
        "env token": "API_TOKEN=" + "zzzz1111yyyy2222",
        "connection string": "postgres://app_user:" + "p4ssw0rdX" + "@db.internal:5432/app",
        "private key": "-----BEGIN RSA PRIVATE " + "KEY-----\nMIIEvQIBADANBgkq\nabc123\n-----END RSA PRIVATE " + "KEY-----",
        "basic auth header": "Authorization: Basic " + "dXNlcjpwYXNzd29yZDEyMw==",
        "cookie header": "Cookie: sessionid=" + "abc123def456ghi789; theme=dark",
        "set-cookie header": "Set-Cookie: auth=" + "zq9x8w7v6u5t; Path=/; HttpOnly",
        "discord webhook": "https://discord.com/api/webhooks/123456789012345678/" + "AbCdEfGhIjKlMnOpQr-_stu",
        "short jwt": "ey" + "JhbGciOiJub25lIn0" + "." + "e30" + "." + "sH0rtSigX",
        "pass assignment": "pass: " + "hunter2pass",
        "passwd assignment": "passwd=" + "q1w2e3r4t5",
        "pwd assignment": "pwd = " + "zxcvbn987",
        "password prose": "the password is " + "Tr0ub4dor",
        "spanish prose": "mi contrase\u00f1a es " + "Nube2026xyz",
        "long hex": "deadbeef" * 8,
        "OPENAI_KEY assignment": "OPENAI_KEY=" + "vK3mQ8zT1pX9",
        "bare key assignment": "key=" + "rT7yU2iO5pL0",
        "STRIPE_KEY colon": "STRIPE_KEY: " + "cV6bN4mA9sD3",
        "azure account key": "AccountKey=" + "q1W2e3R4t5Y6u7I8o9P0aSdFgHjKl==" + ";EndpointSuffix=core.windows.net",
        "apim subscription key": "Ocp-Apim-Subscription-Key: " + "f6e5d4c3b2a1908f7e6d",
        "stripe webhook secret": "whsec_" + "MbV5cX3zL9kJ7hG1fD2sA4pO6iU8yT0r",
        "password is colon": "my password is: " + "Zebra-Maple-91",
        "token prose": "the token is " + "tk8Hn2Vw5Qe7",
        "api key prose": "the api key is " + "ak4Jm9Bz1Xc6",
        "spanish colon": "contrase\u00f1a: " + "Lluvia2026Alta",
    }

    # The part of each secret that must not survive.
    CORES = {
        "anthropic-style key": "A1b2C3d4E5f6G7h8I9j0",
        "github token": "A1b2C3d4E5f6G7h8I9j0K1l2M3n4",
        "aws key id": "ABCDEFGHIJKLMNOP",
        "slack token": "1234567890-abcdefghij",
        "jwt": "abcDEF123_-xyz",
        "bearer": "q8W3e4R5t6Y7u8I9o0P1a2S3",
        "password assignment": "hunter2hunter2",
        "json secret": "s3cr3tv4lue99",
        "env token": "zzzz1111yyyy2222",
        "connection string": "p4ssw0rdX",
        "private key": "MIIEvQIBADANBgkq",
        "basic auth header": "dXNlcjpwYXNzd29yZDEyMw",
        "cookie header": "abc123def456ghi789",
        "set-cookie header": "zq9x8w7v6u5t",
        "discord webhook": "AbCdEfGhIjKlMnOpQr-_stu",
        "short jwt": "sH0rtSigX",
        "pass assignment": "hunter2pass",
        "passwd assignment": "q1w2e3r4t5",
        "pwd assignment": "zxcvbn987",
        "password prose": "Tr0ub4dor",
        "spanish prose": "Nube2026xyz",
        "long hex": "deadbeefdeadbeefdeadbeef",
        "OPENAI_KEY assignment": "vK3mQ8zT1pX9",
        "bare key assignment": "rT7yU2iO5pL0",
        "STRIPE_KEY colon": "cV6bN4mA9sD3",
        "azure account key": "q1W2e3R4t5Y6u7I8o9P0aSdFgHjKl",
        "apim subscription key": "f6e5d4c3b2a1908f7e6d",
        "stripe webhook secret": "MbV5cX3zL9kJ7hG1fD2sA4pO6iU8yT0r",
        "password is colon": "Zebra-Maple-91",
        "token prose": "tk8Hn2Vw5Qe7",
        "api key prose": "ak4Jm9Bz1Xc6",
        "spanish colon": "Lluvia2026Alta",
    }

    def leaked(self, text):
        return [label for label, core in self.CORES.items() if core in text]

    def test_every_secret_shape_is_redacted(self):
        text = "before\n" + "\n".join(self.SECRETS.values()) + "\nafter"
        out = sc.redact(text)
        self.assertEqual(self.leaked(out), [])
        self.assertIn("before", out)
        self.assertIn("after", out)
        self.assertIn("[redacted]", out)

    def test_each_shape_alone_is_redacted(self):
        self.assertEqual(sorted(self.SECRETS), sorted(self.CORES))
        for label, secret in self.SECRETS.items():
            with self.subTest(shape=label):
                out = sc.redact("see " + secret + " done")
                self.assertEqual(self.leaked(out), [], out)
                self.assertIn("[redacted]", out)

    def test_pathological_input_redacts_in_well_under_a_second(self):
        """A pattern that backtracks over an unbounded run once took 13 s on 12k characters."""
        bad = {"dashes": "a-" * 6000, "keyword run": "password" * 1500, "key run": "key" * 4000,
               "scheme run": "x://" * 3000, "prefix run": "sk-" + "a" * 12000,
               "bearer run": "bearer " * 1700, "header run": "Authorization:" * 800,
               "begin run": "-----BEGIN PRIVATE KEY-----" * 400, "jwt run": "eyJ" + "a." * 6000,
               "assign run": "a=" * 6000, "quote run": 'password="' * 1300,
               "prose run": "token is " * 1300, "userinfo run": "a:b@" * 3000,
               "spaces": " " * 12000 + "password", "cookie run": "cookie:" * 1700}
        for label, text in bad.items():
            with self.subTest(shape=label):
                t0 = time.perf_counter()
                sc.redact(text[:12000])
                self.assertLess(time.perf_counter() - t0, 1.0, label)

    def test_stripping_reminders_is_linear_on_unclosed_openers(self):
        text = "<system-reminder>" * 100000 + "real words"
        t0 = time.perf_counter()
        self.assertEqual(sc._strip_reminders(text), text)
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertEqual(sc._strip_reminders("a<system-reminder>x</system-reminder>b"), "ab")

    def test_a_git_sha_survives_and_a_dash_p_password_is_a_known_gap(self):
        sha = "9fceb02d0ae598e95dc970b74767f19372d61af8"  # 40 hex
        text = f"fixed in commit {sha}, cherry-picked from {sha[:7]}"
        self.assertEqual(sc.redact(text), text)
        # Too ambiguous to redact: documented in docs/vault-structure.md, kept as a fact here.
        self.assertEqual(sc.redact("mysql -pHunter2 app"), "mysql -pHunter2 app")

    def test_ordinary_prose_is_left_alone(self):
        prose = "We chose the queue over cron because retries matter. See docs/design.md, step 3."
        self.assertEqual(sc.redact(prose), prose)

    def test_the_archive_on_disk_holds_no_secret(self):
        cwd = str(self.alpha)
        body = "\n".join(self.SECRETS.values())
        self.transcript("aaaaaaaa-0001", [rec("user", "here: " + body, cwd=cwd),
                                          rec("assistant", "noted " + body, cwd=cwd)])
        self.run_capture()
        archive = self.archives()[0].read_text(encoding="utf-8")
        self.assertEqual(self.leaked(archive), [])
        self.assertIn("here:", archive)


class DistillationInputs(Fixture):
    """What the lazy distillation reads: per-turn local stamps, and one activity line per
    day that links every archive with turns on it, with the day's last stamp."""
    D1, D2 = "2026-12-10T15:00:00Z", "2026-12-11T15:00:00Z"

    def lines(self):
        return [ln for ln in self.activity().splitlines() if ln.startswith("- ")]

    def test_a_session_resumed_the_next_day_is_on_both_days(self):
        cwd = str(self.alpha)
        self.transcript("aaaaaaaa-0001", [
            rec("user", "day one question", cwd=cwd, ts=self.D1),
            rec("assistant", "day one answer", cwd=cwd, ts="2026-12-10T15:05:00Z"),
            rec("user", "day two follow-up", cwd=cwd, ts=self.D2),
            rec("assistant", "day two decision and why", cwd=cwd, ts="2026-12-11T15:09:00Z")])
        self.run_capture()
        (archive,) = self.archives()
        self.assertTrue(archive.name.startswith(day_of(self.D1)))  # named by its start day
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        d2 = [ln for ln in lines if ln.startswith(f"- {day_of(self.D2)} ")][0]
        d1 = [ln for ln in lines if ln.startswith(f"- {day_of(self.D1)} ")][0]
        for ln in (d1, d2):
            self.assertIn(archive.name, ln)
        self.assertIn(f"last {stamp_of('2026-12-11T15:09:00Z')}", d2)
        self.assertIn(f"last {stamp_of('2026-12-10T15:05:00Z')}", d1)
        self.assertIn("days: ", archive.read_text(encoding="utf-8"))

    def test_turns_added_later_on_the_same_day_move_the_last_stamp(self):
        cwd = str(self.alpha)
        p = self.transcript("aaaaaaaa-0001", [rec("user", "q", cwd=cwd, ts=self.D1)])
        self.run_capture()
        self.assertIn(f"last {stamp_of(self.D1)}", self.lines()[0])
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec("assistant", "a later decision", cwd=cwd,
                                   ts="2026-12-10T18:30:00Z")) + "\n")
        self.run_capture()
        self.assertEqual(len(self.lines()), len({day_of(self.D1), day_of("2026-12-10T18:30:00Z")}))
        self.assertIn(f"last {stamp_of('2026-12-10T18:30:00Z')}",
                      [ln for ln in self.lines() if ln.startswith(f"- {day_of('2026-12-10T18:30:00Z')} ")][0])

    def test_the_archive_header_carries_a_stamp_per_turn_in_local_time(self):
        cwd = str(self.alpha)
        self.transcript("aaaaaaaa-0001", [rec("user", "q", cwd=cwd, ts=self.D1),
                                          rec("assistant", "a", cwd=cwd, ts="2026-12-10T15:05:00Z")])
        self.run_capture()
        text = self.archives()[0].read_text(encoding="utf-8")
        self.assertIn(f"### user {stamp_of(self.D1)}", text)
        self.assertIn(f"### assistant {stamp_of('2026-12-10T15:05:00Z')}", text)
        self.assertIn("compare as instants", text)
        self.assertRegex(text, r"### user \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d\n")


class Stamps(Fixture):
    def test_stamps_carry_their_offset_and_compare_as_instants(self):
        self.assertRegex(sc.local_stamp(datetime.fromisoformat("2026-12-10T15:00:00+00:00")),
                         r"^2026-12-10T\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        # A DST fall-back: the later instant has the lexically smaller stamp.
        early, late = "2026-11-01T01:30:00-04:00", "2026-11-01T01:10:00-05:00"
        self.assertLess(late, early)
        self.assertGreater(sc.instant(late), sc.instant(early))

    def test_the_day_line_takes_the_latest_instant_not_the_largest_string(self):
        early, late = "2026-11-01T01:30:00-04:00", "2026-11-01T01:10:00-05:00"
        sessions = self.alpha / ".brainia" / "sessions"
        sessions.mkdir(parents=True)
        for name, stamp in (("2026-11-01-claude-aaaaaaaa.md", early), ("2026-11-01-claude-bbbbbbbb.md", late)):
            (sessions / name).write_text(f"---\ntype: session-archive\ndays: {stamp}\n---\n", encoding="utf-8")
        project = sc.read_projects(self.vault, self.container)["alpha"]
        sc.update_activity(project.vault_dir, self.container, "alpha", project.folders, set())
        (line,) = [ln for ln in self.activity().splitlines() if ln.startswith("- ")]
        self.assertIn(f"last {late}", line)
        self.assertNotIn(early, line)

    def test_turn_days_keeps_the_latest_instant_of_a_day(self):
        start = datetime.fromisoformat("2026-12-10T15:00:00+00:00")
        turns = [["user", start, "a"], ["assistant", start.replace(minute=30), "b"],
                 ["user", start.replace(minute=10), "c"]]
        (stamp,) = sc.turn_days(turns, start).values()
        self.assertEqual(stamp, sc.local_stamp(start.replace(minute=30)))


class Robustness(Fixture):
    def two_sessions(self):
        cwd = str(self.alpha)
        bad = self.transcript("aaaaaaaa-0001", [rec("user", "bad one", cwd=cwd)])
        good = self.transcript("bbbbbbbb-0002", [rec("user", "good one", cwd=cwd)], folder="other")
        old = time.time() - 3600
        os.utime(bad, (old, old))  # oldest first: the bad one is processed first
        return bad, good

    def test_one_failing_transcript_does_not_block_the_next(self):
        bad, good = self.two_sessions()
        real = sc.read_session

        def flaky(path, deadline=None):
            if "aaaaaaaa" in str(path):
                raise OverflowError("timestamp out of range")
            return real(path, deadline)

        with mock.patch.object(sc, "read_session", flaky):
            stats = self.run_capture()
        self.assertEqual((stats["failed"], stats["archived"]), (1, 1))
        self.assertEqual([p.name[-11:] for p in self.archives()], ["bbbbbbbb.md"])
        state = json.loads((self.instance / "tmp" / "session-capture.json").read_text())
        self.assertIn("failed: OverflowError", state["files"][str(bad)])
        # It is not retried while unchanged (that would block forever), only when it changes.
        self.assertEqual(self.run_capture()["changed"], 0)
        with open(bad, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec("assistant", "more", cwd=str(self.alpha))) + "\n")
        self.assertEqual(self.run_capture()["archived"], 1)

    def test_value_and_unicode_errors_are_caught_too(self):
        for exc in (ValueError("x"), UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")):
            with self.subTest(exc=type(exc).__name__):
                self.setUp()
                self.two_sessions()
                real = sc.read_session

                def flaky(path, deadline=None, exc=exc, real=real):
                    if "aaaaaaaa" in str(path):
                        raise exc
                    return real(path, deadline)

                with mock.patch.object(sc, "read_session", flaky):
                    self.assertEqual(self.run_capture()["archived"], 1)

    def test_an_undecodable_map_md_still_yields_its_rows(self):
        (self.vault / "map.md").write_bytes(MAP.encode("utf-8") + b"\nnote: \xff\xfe bad bytes\n")
        self.assertEqual(sorted(sc.read_projects(self.vault, self.container)),
                         ["alpha", "beta", "nov", "outv"])

    def test_the_deadline_is_checked_while_reading_and_rendering(self):
        p = self.transcript("aaaaaaaa-0001", [rec("user", "q", cwd=str(self.alpha))])
        with self.assertRaises(sc.OutOfTime):
            sc.read_session(p, deadline=time.time() - 1)
        with self.assertRaises(sc.OutOfTime):
            sc.render_archive("s", datetime.now().astimezone(),
                              "c", [["user", None, "t"]], deadline=time.time() - 1)
        real = sc.read_session

        def out_of_time(path, deadline=None):
            raise sc.OutOfTime()

        with mock.patch.object(sc, "read_session", out_of_time):
            stats = self.run_capture()
        self.assertTrue(stats["stopped"])
        self.assertEqual(self.archives(), [])
        self.assertEqual(self.run_capture()["archived"], 1)  # nothing was recorded as done

    def test_a_killed_run_keeps_its_progress(self):
        cwd = str(self.alpha)
        first = self.transcript("aaaaaaaa-0001", [rec("user", "one", cwd=cwd)])
        self.transcript("bbbbbbbb-0002", [rec("user", "two", cwd=cwd)], folder="other")
        os.utime(first, (time.time() - 3600,) * 2)
        real = sc.render_archive
        calls = []

        def killed(*a, **k):
            calls.append(1)
            if len(calls) == 2:
                raise KeyboardInterrupt()  # not an Exception: nothing catches it
            return real(*a, **k)

        with mock.patch.object(sc, "render_archive", killed):
            with self.assertRaises(KeyboardInterrupt):
                self.run_capture()
        state = json.loads((self.instance / "tmp" / "session-capture.json").read_text())
        self.assertIn(str(first), state["files"])
        self.assertEqual(sorted(state["dirty"]), ["alpha"])  # its day is not in activity.md yet
        stats = self.run_capture()
        self.assertEqual(stats["changed"], 1)  # only the second one is redone
        self.assertEqual(len(self.archives()), 2)
        self.assertIn("claude-aaaaaaaa", self.activity())

    def test_git_runs_without_a_console_window_on_windows_only(self):
        seen = {}

        def fake(cmd, **kw):
            seen.update(kw)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch.object(sc.subprocess, "run", fake):
            sc.commit_counts([self.alpha], {"2026-12-10"})
        if os.name == "nt":
            self.assertEqual(seen["creationflags"], 0x08000000)
        else:
            self.assertNotIn("creationflags", seen)


class NoVault(Fixture):
    def test_a_row_without_a_vault_folder_archives_and_writes_nothing_in_the_vault(self):
        for folder in ("nov", "outv"):
            self.transcript(f"{folder[:1]}aaaaaaa-0001", [rec("user", "hi", cwd=str(self.container / "Code" / folder))])
        before = sorted(p.relative_to(self.vault).as_posix() for p in self.vault.rglob("*"))
        self.run_capture()
        self.assertEqual(len(self.archives(self.container / "Code" / "nov")), 1)
        self.assertEqual(len(self.archives(self.container / "Code" / "outv")), 1)
        self.assertEqual(sorted(p.relative_to(self.vault).as_posix() for p in self.vault.rglob("*")), before)
        self.assertFalse((self.vault / "projects" / "nov").exists())
        self.assertFalse((self.vault / "projects" / "outv").exists())
        self.assertFalse((self.vault / "areas" / "outv").exists())

    def test_the_vault_path_decides_not_the_slug(self):
        projects = sc.read_projects(self.vault, self.container)
        self.assertIsNone(projects["nov"].vault_dir)
        self.assertIsNone(projects["outv"].vault_dir)
        self.assertEqual(projects["alpha"].vault_dir, self.vault / "projects" / "alpha")


class SelfHealing(Fixture):
    """The state says a transcript is done; what it produced may have been deleted."""

    def seed(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "q", cwd=str(self.alpha)),
                                          rec("assistant", "a", cwd=str(self.alpha))])

    def test_a_deleted_archive_is_rebuilt(self):
        self.seed()
        self.run_capture()
        (archive,) = self.archives()
        data = archive.read_bytes()
        archive.unlink()
        stats = self.run_capture()
        self.assertEqual(stats["archived"], 1)
        self.assertEqual(archive.read_bytes(), data)

    def test_a_deleted_activity_note_is_rebuilt(self):
        self.seed()
        self.run_capture()
        note = self.vault / "projects" / "alpha" / "activity.md"
        data = note.read_bytes()
        note.unlink()
        stats = self.run_capture()
        self.assertEqual(stats["changed"], 0)  # nothing was re-read: the note alone was missing
        self.assertEqual(note.read_bytes(), data)

    def test_a_working_folder_created_later_is_picked_up(self):
        (self.vault / "map.md").write_text(MAP + "| late | Code/late | own | vault/projects/late/ |\n", encoding="utf-8")
        late = self.container / "Code" / "late"
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(late / "src"))])
        self.run_capture()
        self.assertFalse(late.exists())
        late.mkdir(parents=True)
        self.run_capture()
        self.assertEqual(len(self.archives(late)), 1)
        self.assertTrue((self.vault / "projects" / "late" / "activity.md").is_file())


class Idempotence(Fixture):
    def seed(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "q1", cwd=str(self.alpha)),
                                          rec("assistant", "a1", cwd=str(self.alpha))])
        self.transcript("bbbbbbbb-0002", [rec("user", "q2", cwd=str(self.alpha / "sub"))],
                        folder="another")

    def test_a_second_run_changes_nothing(self):
        self.seed()
        self.run_capture()
        before = self.tree()
        time.sleep(0.05)
        stats = self.run_capture()
        self.assertEqual(self.tree(), before)  # bytes and mtimes of every file
        self.assertEqual(stats["changed"], 0)

    def test_without_state_a_run_rewrites_identical_bytes_and_touches_nothing(self):
        self.seed()
        self.run_capture()
        state = self.instance / "tmp" / "session-capture.json"
        before = self.tree()
        state.unlink()
        time.sleep(0.05)
        self.run_capture()
        after = self.tree()
        self.assertEqual(sorted(after), sorted(before))
        for k, (data, mtime) in before.items():
            if k.endswith("session-capture.json"):
                continue
            self.assertEqual(after[k], (data, mtime), k)  # same bytes, not even rewritten

    def test_one_line_per_day_and_no_duplicates_after_reruns(self):
        self.seed()
        self.run_capture()
        self.run_capture()
        lines = [ln for ln in self.activity().splitlines() if ln.startswith("- ")]
        self.assertEqual(len(lines), 1)
        self.assertIn(day_of(STAMP), lines[0])
        self.assertEqual(lines[0].count(".brainia/sessions/"), 2)
        self.assertIn("Code/alpha/.brainia/sessions/", lines[0])  # relative to the container
        self.assertNotIn(str(self.container), self.activity())

    def test_hub_and_other_notes_are_never_touched(self):
        before = self.hub.read_bytes()
        self.seed()
        self.run_capture()
        self.assertEqual(self.hub.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in (self.vault / "projects" / "alpha").iterdir()),
                         ["Alpha.md", "activity.md"])

    def test_two_days_make_two_lines_newest_first(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "old", cwd=str(self.alpha), ts="2026-12-01T15:00:00Z")])
        self.transcript("bbbbbbbb-0002", [rec("user", "new", cwd=str(self.alpha), ts="2026-12-09T15:00:00Z")])
        self.run_capture()
        days = [ln.split(" | ")[0][2:] for ln in self.activity().splitlines() if ln.startswith("- ")]
        self.assertEqual(days, [day_of("2026-12-09T15:00:00Z"), day_of("2026-12-01T15:00:00Z")])

    def test_atomic_write_leaves_no_temp_files(self):
        self.seed()
        self.run_capture()
        leftovers = [p for p in self.container.rglob("*") if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])


class Incremental(Fixture):
    def test_only_changed_transcripts_are_processed(self):
        p1 = self.transcript("aaaaaaaa-0001", [rec("user", "q1", cwd=str(self.alpha))])
        self.transcript("bbbbbbbb-0002", [rec("user", "q2", cwd=str(self.container / "Code" / "other"))])
        first = self.run_capture()
        self.assertEqual((first["changed"], first["archived"]), (2, 1))
        self.assertEqual(self.run_capture()["changed"], 0)
        with open(p1, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec("assistant", "a later answer", cwd=str(self.alpha))) + "\n")
        third = self.run_capture()
        self.assertEqual((third["changed"], third["archived"]), (1, 1))
        self.assertIn("a later answer", self.archives()[0].read_text(encoding="utf-8"))
        self.transcript("cccccccc-0003", [rec("user", "q3", cwd=str(self.alpha))])
        fourth = self.run_capture()
        self.assertEqual((fourth["changed"], len(self.archives())), (1, 2))

    def test_transcripts_older_than_thirty_days_are_ignored(self):
        p = self.transcript("aaaaaaaa-0001", [rec("user", "ancient", cwd=str(self.alpha))])
        old = time.time() - 31 * 86400
        os.utime(p, (old, old))
        stats = self.run_capture()
        self.assertEqual((stats["seen"], self.archives()), (0, []))

    def test_registering_a_project_later_picks_up_its_earlier_sessions(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.container / "Code" / "gamma"))])
        (self.container / "Code" / "gamma").mkdir()
        self.run_capture()
        self.assertFalse((self.container / "Code" / "gamma" / ".brainia").exists())
        (self.vault / "map.md").write_text(MAP + "| gamma | Code/gamma | own | no vault |\n", encoding="utf-8")
        self.run_capture()
        self.assertEqual(len(self.archives(self.container / "Code" / "gamma")), 1)

    def test_a_corrupt_state_file_is_just_a_rescan(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        (self.instance / "tmp" / "session-capture.json").write_text("{ nope", encoding="utf-8")
        self.assertEqual(self.run_capture()["changed"], 1)

    def test_an_expired_deadline_stops_the_run_and_the_next_one_finishes(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        stopped = self.run_capture(deadline=time.time() - 1)
        self.assertTrue(stopped["stopped"])
        self.assertEqual(self.archives(), [])
        self.run_capture()
        self.assertEqual(len(self.archives()), 1)


class ArchiveFolder(Fixture):
    def test_brainia_folder_ignores_itself_and_no_tracked_file_is_edited(self):
        own_ignore = self.alpha / ".gitignore"
        own_ignore.write_text("node_modules/\n", encoding="utf-8")
        tracked = self.alpha / "README.md"
        tracked.write_text("project\n", encoding="utf-8")
        before = (own_ignore.read_bytes(), tracked.read_bytes())
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertEqual((self.alpha / ".brainia" / ".gitignore").read_text(), "*\n")
        self.assertEqual((own_ignore.read_bytes(), tracked.read_bytes()), before)

    @unittest.skipUnless(HAVE_GIT, "git is not installed")
    def test_git_does_not_see_the_archive(self):
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        status = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=self.alpha,
                                capture_output=True, text=True).stdout
        self.assertEqual(status.strip(), "")

    def test_an_existing_brainia_gitignore_is_kept(self):
        (self.alpha / ".brainia").mkdir()
        (self.alpha / ".brainia" / ".gitignore").write_text("*\n!keep\n", encoding="utf-8")
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertEqual((self.alpha / ".brainia" / ".gitignore").read_text(), "*\n!keep\n")


@unittest.skipUnless(HAVE_GIT, "git is not installed")
class CommitCounts(Fixture):
    def commit(self, day, n):
        env = dict(os.environ, GIT_AUTHOR_DATE=f"{day}T12:00:00", GIT_COMMITTER_DATE=f"{day}T12:00:00")
        for i in range(n):
            self.serial = getattr(self, "serial", 0) + 1
            (self.alpha / f"f-{day}-{self.serial}.txt").write_text("x", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=self.alpha, check=True, env=env)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "commit", "-q", "-m", f"c{i}"], cwd=self.alpha, check=True, env=env)

    def test_commit_count_of_the_day_is_written_and_omitted_outside_a_repo(self):
        day = day_of(STAMP)
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.commit("2026-12-01", 2)  # older first: git log --since stops at an older tip
        self.commit(day, 3)
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.transcript("bbbbbbbb-0002", [rec("user", "hi", cwd=str(self.container / "Code" / "beta"))])
        self.run_capture()
        line = [ln for ln in self.activity().splitlines() if ln.startswith("- ")][0]
        self.assertIn(f"- {day} | 3 commits | last {stamp_of(STAMP)} | ", line)
        beta = (self.vault / "projects" / "beta" / "activity.md").read_text(encoding="utf-8")
        beta_line = [ln for ln in beta.splitlines() if ln.startswith("- ")][0]
        self.assertNotIn("commit", beta_line)
        self.assertTrue(beta_line.startswith(f"- {day} | last {stamp_of(STAMP)} | `Code/beta/.brainia/"))


@unittest.skipUnless(HAVE_GIT, "git is not installed")
class CommitRefresh(CommitCounts):
    def test_a_commit_made_after_the_last_turn_is_counted_on_a_later_run(self):
        day = day_of(STAMP)
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.commit(day, 1)
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertIn(f"- {day} | 1 commit | ", self.activity())
        self.commit(day, 2)  # after the session ended; the transcript does not change
        stats = self.run_capture()
        self.assertEqual(stats["changed"], 0)
        self.assertIn(f"- {day} | 3 commits | ", self.activity())

    def test_only_the_most_recent_seven_days_are_refreshed_in_in_one_call_per_project(self):
        cwd = str(self.alpha)
        for i in range(9):
            self.transcript(f"{i:08d}-0001", [rec("user", "hi", cwd=cwd, ts=f"2026-12-{i + 1:02d}T15:00:00Z")])
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.run_capture()
        wanted = []
        real = sc.commit_counts

        def spy(folders, days, deadline=None):
            wanted.append((len(folders), set(days)))
            return real(folders, days, deadline)

        with mock.patch.object(sc, "commit_counts", spy):
            self.run_capture()
        newest7 = {day_of(f"2026-12-{i:02d}T15:00:00Z") for i in range(3, 10)}
        self.assertEqual(wanted, [(2, newest7)])  # one project (2 working folders), 7 days

    def test_out_of_time_keeps_a_known_count_and_leaves_an_unknown_one_pending(self):
        day = day_of(STAMP)
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.commit(day, 2)
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        project = sc.read_projects(self.vault, self.container)["alpha"]
        sc.update_activity(project.vault_dir, self.container, "alpha", project.folders, set(),
                           deadline=time.time() - 1)
        self.assertIn(f"- {day} | 2 commits | ", self.activity())  # not blanked


@unittest.skipUnless(HAVE_GIT, "git is not installed")
@unittest.skipUnless(HAVE_GIT, "git not available")
class NestedRepos(Fixture):
    """A working folder that is not a repo but holds several."""

    def repo(self, path, commits=1):
        path.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, GIT_AUTHOR_DATE=STAMP, GIT_COMMITTER_DATE=STAMP)
        git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
               "-c", "commit.gpgsign=false"]
        subprocess.run(git + ["init", "-q"], check=True, env=env)
        for n in range(commits):
            (path / f"f{n}.txt").write_text(f"{path} {n}", encoding="utf-8")  # `-- .` needs a file
            subprocess.run(git + ["add", f"f{n}.txt"], check=True, env=env)
            subprocess.run(git + ["commit", "-q", "-m", f"{path.name} {n}"], check=True, env=env)
        return git, env

    def count(self, *folders):
        return sc.commit_count(folders[0], day_of(STAMP)) if len(folders) == 1 else \
            sc.commit_counts(list(folders), {day_of(STAMP)})[day_of(STAMP)]

    def test_commits_of_primary_repos_down_to_three_levels_are_summed(self):
        git, env = self.repo(self.alpha / "one", 2)
        self.repo(self.alpha / "g" / "two", 1)
        self.repo(self.alpha / "g" / "h" / "three", 1)
        self.repo(self.alpha / "g" / "h" / "i" / "too-deep", 5)
        self.repo(self.alpha / "node_modules" / "vendored", 5)
        self.repo(self.alpha / "build" / "generated", 5)
        subprocess.run(git + ["worktree", "add", "-q", str(self.alpha / "wt")], check=True, env=env)
        self.assertEqual(self.count(self.alpha), 4)
        # By name too: a worktree shares its commits, so the count alone would not show it.
        self.assertEqual(sorted(p.relative_to(self.alpha).as_posix() for p in sc.repos_in(self.alpha)),
                         [".", "g/h/three", "g/two", "one"])

    def test_it_reaches_the_activity_note(self):
        self.repo(self.alpha / "one", 2)
        self.transcript("aaaaaaaa-0001", [rec("user", "work", cwd=str(self.alpha))])
        self.run_capture()
        self.assertIn("| 2 commits |", self.activity())

    def test_the_same_commit_in_two_clones_is_counted_once(self):
        self.repo(self.alpha / "one", 2)
        shutil.copytree(self.alpha / "one", self.alpha / "copy")
        self.assertEqual(self.count(self.alpha), 2)

    def test_a_parent_repo_counts_only_what_touched_the_folder(self):
        self.repo(self.container, 3)  # three commits that never touch Code/alpha
        self.repo(self.alpha / "one", 1)
        self.assertEqual(self.count(self.alpha), 1)

    def test_no_repo_at_all_has_no_count(self):
        (self.alpha / "plain").mkdir()
        self.assertIsNone(self.count(self.alpha))


class GitProcessCap(unittest.TestCase):
    def test_nested_pools_never_exceed_the_cap(self):
        lock, live, peak = threading.Lock(), [0], [0]

        def fake(*_args, **_kwargs):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.02)
            with lock:
                live[0] -= 1
            return subprocess.CompletedProcess([], 0, "", "")

        def project(n):
            return sc.commit_counts([f"p{n}-{i}" for i in range(6)], {"2026-12-10"})

        with mock.patch.object(sc.subprocess, "run", fake), \
                mock.patch.object(sc, "repos_in", lambda folder, deadline=None: [folder]), \
                ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(project, range(6)))
        self.assertGreater(peak[0], 1)
        self.assertLessEqual(peak[0], sc.GIT_WORKERS)


class VaultPathForms(Fixture):
    def test_both_relative_forms_and_their_decorations_are_accepted(self):
        want = self.vault / "projects" / "alpha"
        for cell in ("projects/alpha/", "vault/projects/alpha/", "projects/alpha",
                     "`projects/alpha/`", "[alpha](projects/alpha/)",
                     "[`alpha`](vault/projects/alpha)", "./projects/alpha/"):
            self.assertEqual(sc._vault_dir(cell, self.vault), want, cell)

    def test_anything_else_writes_nothing(self):
        for cell in ("no vault", "sin vault", "", "vault/areas/alpha/", "projects/", "projects/../x/",
                     "projects/A b/", "projects/alpha/sub/", "Code/projects/alpha/",
                     "[x](https://example.invalid/projects/alpha)"):
            self.assertIsNone(sc._vault_dir(cell, self.vault), cell)

    def test_a_map_written_relative_to_the_vault_gets_its_note(self):
        (self.vault / "map.md").write_text(MAP.replace("vault/projects/", "projects/"), encoding="utf-8")
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        self.assertIn("claude-aaaaaaaa", self.activity())


class Unwritten(Fixture):
    def test_a_project_without_a_vault_folder_leaves_nothing_dirty(self):
        state = self.instance / "tmp" / "session-capture.json"
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.container / "Code" / "nov"))])
        self.run_capture()
        self.assertEqual(json.loads(state.read_text(encoding="utf-8"))["dirty"], {})
        data = json.loads(state.read_text(encoding="utf-8"))
        data["dirty"] = {"nov": [day_of(STAMP)]}  # left behind by 6.2.0
        state.write_text(json.dumps(data), encoding="utf-8")
        self.run_capture()
        self.assertEqual(json.loads(state.read_text(encoding="utf-8"))["dirty"], {})

    def test_the_plain_summary_counts_rows_without_a_vault_path_and_sessions_above(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.container / "Code"))])
        self.transcript("bbbbbbbb-0002", [rec("user", "hi", cwd=str(self.container / "Code" / "other"))])
        out = io.StringIO()
        with mock.patch.object(sc, "INSTANCE", self.instance), contextlib.redirect_stdout(out):
            sc.main(["--container", str(self.container), "--config-dir", str(self.config)])
        self.assertIn("2 outside registered projects (1 of them above a registered folder)", out.getvalue())
        self.assertIn("2 of 4 registered project(s) have no usable vault path", out.getvalue())


class CommitBudget(CommitCounts):
    def test_out_of_time_leaves_the_count_blank_and_a_later_run_fills_it(self):
        day = day_of(STAMP)
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.commit(day, 2)
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        self.run_capture()
        note = self.vault / "projects" / "alpha" / "activity.md"
        self.assertIn(f"- {day} | 2 commits | ", self.activity())
        note.unlink()
        project = sc.read_projects(self.vault, self.container)["alpha"]
        sc.update_activity(project.vault_dir, self.container, "alpha", project.folders, {day},
                           deadline=time.time() - 1)  # the budget is already spent
        self.assertIn(f"- {day} | ? commits | last ", self.activity())
        stats = self.run_capture()  # nothing changed in the transcripts
        self.assertEqual(stats["changed"], 0)
        self.assertIn(f"- {day} | 2 commits | last ", self.activity())
        self.assertNotIn("?", self.activity().split("-->")[1])

    def test_the_budget_is_checked_before_each_count_not_only_between_transcripts(self):
        subprocess.run(["git", "init", "-q"], cwd=self.alpha, check=True)
        self.assertEqual(sc.commit_count(self.alpha, "2026-12-10", deadline=time.time() - 1), sc.PENDING)
        self.assertEqual(sc.commit_count(self.alpha, "2026-12-10", deadline=time.time() + 60), 0)
        self.assertEqual(sc.commit_counts([self.alpha], {"2026-12-10", "2026-12-11"}, time.time() + 60),
                         {"2026-12-10": 0, "2026-12-11": 0})
        self.assertIsNone(sc.commit_count(self.container / "Code" / "other", "2026-12-10"))  # not a repo


class SilentHook(Fixture):
    def setUp(self):
        super().setUp()
        (self.instance / "scripts").mkdir(parents=True)
        for name in ("session_capture.py", "layout.py"):
            shutil.copy(SCRIPT.with_name(name), self.instance / "scripts" / name)
        self.home = self.container.parent / "home"
        self.home.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        CLAUDE_CONFIG_DIR=str(self.config))

    def hook(self, stdin, env=None):
        return subprocess.run([sys.executable, str(self.instance / "scripts" / "session_capture.py"),
                               "--hook"], input=stdin, capture_output=True, text=True,
                              env=env or self.env, timeout=60)

    def test_it_archives_and_prints_nothing(self):
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        r = self.hook(json.dumps({"hook_event_name": "SessionStart", "source": "startup"}))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertEqual(len(self.archives()), 1)

    def test_pathological_turns_do_not_stall_the_hook(self):
        """Three 12k-character records of `a-a-a-` once took 48 s in the hook."""
        cwd = str(self.alpha)
        self.transcript("aaaaaaaa-0001", [rec("user", "a-" * 6000, cwd=cwd),
                                          rec("assistant", "key=" * 3000, cwd=cwd),
                                          rec("user", "password " * 1300, cwd=cwd)])
        t0 = time.perf_counter()
        r = self.hook("{}")
        self.assertLess(time.perf_counter() - t0, 8.0)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertEqual(len(self.archives()), 1)

    def test_malformed_or_empty_input_still_exits_zero_in_silence(self):
        for stdin in ("not json {", "", "null", "[1,2]"):
            with self.subTest(stdin=stdin):
                r = self.hook(stdin)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_a_broken_world_still_exits_zero_in_silence(self):
        (self.vault / "map.md").write_bytes(b"\xff\xfe not text | at | all")
        self.transcript("aaaaaaaa-0001", [rec("user", "hi", cwd=str(self.alpha))])
        r = self.hook("{}")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        env = dict(self.env, CLAUDE_CONFIG_DIR=str(self.container / "does-not-exist"))
        r = self.hook("{}", env=env)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_an_unknown_option_in_hook_mode_is_silent_too(self):
        r = subprocess.run([sys.executable, str(self.instance / "scripts" / "session_capture.py"),
                            "--hook", "--bogus"], input="", capture_output=True, text=True,
                           env=self.env, timeout=60)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_the_plain_run_reports_a_line_and_a_missing_config_is_not_an_error(self):
        r = subprocess.run([sys.executable, str(self.instance / "scripts" / "session_capture.py"),
                            "--config-dir", str(self.container / "nope")], capture_output=True,
                           text=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)


class GuardDoesNotBlockArchives(unittest.TestCase):
    HOOK = BRAINIA / "global-hooks" / "guard-bulk-extraction.py"

    def denied(self, path):
        r = subprocess.run([sys.executable, str(self.HOOK)], capture_output=True, text=True,
                           input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": path}}))
        self.assertEqual(r.returncode, 0)
        return bool(r.stdout)

    def test_reading_a_session_archive_is_not_bulk_extraction(self):
        for p in ("/c/Code/alpha/.brainia/sessions/2026-12-10-claude-aaaaaaaa.md",
                  "C:\\Code\\alpha\\.brainia\\sessions\\2026-12-10-claude-aaaaaaaa.md"):
            self.assertFalse(self.denied(p), p)


if __name__ == "__main__":
    unittest.main()
