#!/usr/bin/env python3
"""Pilot eval of the doctrine: one headless Claude Code run per (task, variant, repeat).

For each run: a fresh checkout of the task's base commit in a scratch directory (never the
real tree), `claude -p` against it with a turn cap, a dollar cap and a wall-clock timeout,
then a deterministic checker on the final tree. One JSON line per run, then a summary table.

RUNS BILL THE OWNER'S PLAN. Nothing here calls a model unless you pass neither --dry-run
nor --verify-checkers, and a real run needs the owner's approval first. See README.md.

  python3 run.py --dry-run                 print every command, run nothing
  python3 run.py --verify-checkers         no model: each checker on base (must fail) and fix (must pass)
  python3 run.py --summarize FILE          table from an earlier results file
  python3 run.py                           REAL RUNS (billed); default 3 tasks x 2 variants x 1 repeat

Stdlib only.
"""
import argparse
import hashlib
import json
import os
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402

ROOT = HERE.parents[2]                       # the repo this harness lives in
DOCTRINE_MAIN = ROOT / "harnessing/doctrine/condensed.md"
ALLOWED_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "Bash(git:*)", "Bash(python3:*)", "Bash(bash:*)",
                 "Bash(ls:*)", "Bash(cat:*)", "Bash(grep:*)", "Bash(sed:*)", "Bash(wc:*)", "Bash(diff:*)"]
# environment that may reach a run: the proxy and CA settings this machine needs, and auth
PASS_ENV = ("PATH", "LANG", "LC_ALL", "TERM", "TZ", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
            "http_proxy", "no_proxy", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE")
AUTH_ENV = ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")
INJECT_STUB = '''#!/usr/bin/env python3
"""Same delivery as harnessing's SessionStart hook (additionalContext), without its install drift
check, which would write to a real ~/.claude. Prints the file's text as session context."""
import json, sys
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                  "additionalContext": open(sys.argv[1], encoding="utf-8").read()}}))
'''


def load_tasks(ids):
    tasks = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))
    chosen = [t for t in tasks if not ids or t["id"] in ids]
    if ids and {t["id"] for t in chosen} != set(ids):
        sys.exit(f"unknown task in {ids}; known: {[t['id'] for t in tasks]}")
    return chosen


def resolve_variants(names):
    """name -> doctrine file (or None). main = condensed.md of this checkout; none = nothing;
    anything else = a path to a file whose text is injected as the doctrine."""
    out = {}
    for n in names:
        if n == "main":
            out[n] = DOCTRINE_MAIN
        elif n == "none":
            out[n] = None
        elif Path(n).is_file():
            out[Path(n).stem] = Path(n).resolve()
        else:
            sys.exit(f"variant {n!r}: use main, none, or a path to a doctrine file")
    return out


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12] if path else None


def checkout_cmd(commit, dest):
    return f"git -C {shlex.quote(str(ROOT))} archive {commit} | tar -x -C {shlex.quote(str(dest))}"


def checkout(commit, dest):
    dest.mkdir(parents=True, exist_ok=True)
    a = subprocess.Popen(["git", "-C", str(ROOT), "archive", commit], stdout=subprocess.PIPE)
    b = subprocess.run(["tar", "-x", "-C", str(dest)], stdin=a.stdout)
    a.stdout.close()
    if a.wait() or b.returncode:
        sys.exit(f"could not check out {commit} into {dest}")


def claude_cmd(args, task, variant_file, run_dir):
    cmd = ["claude", "-p", task["prompt"], "--output-format", "json",
           "--max-turns", str(args.max_turns), "--max-budget-usd", str(args.max_budget_usd),
           "--permission-mode", "acceptEdits", "--allowedTools", *ALLOWED_TOOLS,
           "--no-session-persistence"]
    if args.model:
        cmd += ["--model", args.model]
    if args.effort:
        cmd += ["--effort", args.effort]
    if variant_file:
        hook = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command":
                f"python3 {run_dir / 'inject_stub.py'} {variant_file}"}]}]}}
        cmd += ["--settings", json.dumps(hook)]
    return cmd


def run_env(run_dir, auth_mode):
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
    env["HOME"] = str(run_dir / "home")
    env["CLAUDE_CONFIG_DIR"] = str(run_dir / "config")
    env["DISABLE_AUTOUPDATER"] = "1"
    if auth_mode == "env":
        env.update({k: os.environ[k] for k in AUTH_ENV if k in os.environ})
    return env


def pick_auth(arg):
    if arg != "auto":
        return arg
    if any(k in os.environ for k in AUTH_ENV):
        return "env"
    return "copy-credentials"


def install_auth(mode, run_dir):
    """env: nothing is written, the token travels in the child's environment only.
    copy-credentials: copy ONLY ~/.claude/.credentials.json into this run's scratch config dir
    (0600). The caller deletes it in a finally block."""
    if mode == "env":
        if not any(k in os.environ for k in AUTH_ENV):
            sys.exit("--auth env: set CLAUDE_CODE_OAUTH_TOKEN (plan) or ANTHROPIC_API_KEY (API billing)")
        return
    src = Path.home() / ".claude" / ".credentials.json"
    if not src.is_file():
        sys.exit(f"--auth copy-credentials: {src} not found; use --auth env with a token")
    dst = run_dir / "config" / ".credentials.json"
    shutil.copyfile(src, dst)
    os.chmod(dst, stat.S_IRUSR | stat.S_IWUSR)


def summarize_result(raw):
    """Whitelist of fields from claude's JSON. The result text, session ids of the owner's
    config and anything else never reach the results file."""
    try:
        j = json.loads(raw)
    except ValueError:
        return {"parse_error": True}
    u = j.get("usage") or {}
    return {"is_error": j.get("is_error"), "subtype": j.get("subtype"),
            "cost_usd": j.get("total_cost_usd"), "turns": j.get("num_turns"),
            "duration_ms": j.get("duration_ms"), "api_ms": j.get("duration_api_ms"),
            "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
            "cache_read_tokens": u.get("cache_read_input_tokens"),
            "cache_write_tokens": u.get("cache_creation_input_tokens"),
            "models": sorted((j.get("modelUsage") or {}).keys())}


def one_run(args, task, vname, vfile, repeat, work, auth_mode):
    run_dir = work / f"{task['id']}-{vname}-{repeat}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    for sub in ("repo", "base", "home", "config"):
        (run_dir / sub).mkdir(parents=True)
    os.chmod(run_dir / "config", 0o700)
    checkout(task["base"], run_dir / "repo")
    checkout(task["base"], run_dir / "base")
    if args.strip_doctrine and vfile is None:
        shutil.rmtree(run_dir / "repo" / "harnessing" / "doctrine", ignore_errors=True)
    for g in (["init", "-q"], ["add", "-A"], ["-c", "user.name=eval", "-c", "user.email=eval@example.invalid",
                                              "commit", "-q", "-m", "base"]):
        subprocess.run(["git", *g], cwd=run_dir / "repo", capture_output=True)
    (run_dir / "inject_stub.py").write_text(INJECT_STUB, encoding="utf-8")
    cmd = claude_cmd(args, task, vfile, run_dir)
    line = {"task": task["id"], "variant": vname, "repeat": repeat, "model_arg": args.model,
            "doctrine_sha": sha(vfile), "harness_head": subprocess.run(
                ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                text=True).stdout.strip(), "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    started = time.time()
    try:
        install_auth(auth_mode, run_dir)
        proc = subprocess.Popen(cmd, cwd=run_dir / "repo", env=run_env(run_dir, auth_mode),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                start_new_session=True)
        try:
            out, err = proc.communicate(timeout=args.timeout)
            line["status"] = "exit" if proc.returncode == 0 else f"exit {proc.returncode}"
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            out, err = proc.communicate()
            line["status"] = "timeout"
        line.update(summarize_result(out))
        if line["status"] != "timeout" and proc.returncode:
            line["stderr_tail"] = (err or "")[-200:]
    finally:
        (run_dir / "config" / ".credentials.json").unlink(missing_ok=True)
    line["seconds"] = round(time.time() - started, 1)
    passed, detail = checks.CHECKS[task["check"]](run_dir / "repo", run_dir / "base")
    line["passed"], line["check_detail"] = passed, detail
    if not args.keep:
        shutil.rmtree(run_dir, ignore_errors=True)
    return line


def table(rows):
    keys = sorted({(r["task"], r["variant"]) for r in rows})
    head = f"{'task':<5}{'variant':<10}{'runs':>5}{'pass':>6}{'cost_usd':>10}{'turns':>7}{'seconds':>9}"
    lines = [head, "-" * len(head)]
    tot = 0.0
    for t, v in keys:
        rs = [r for r in rows if (r["task"], r["variant"]) == (t, v)]
        mean = lambda k: (sum(r.get(k) or 0 for r in rs) / len(rs))
        tot += sum(r.get("cost_usd") or 0 for r in rs)
        lines.append(f"{t:<5}{v:<10}{len(rs):>5}{sum(1 for r in rs if r['passed']):>6}"
                     f"{mean('cost_usd'):>10.2f}{mean('turns'):>7.1f}{mean('seconds'):>9.0f}")
    lines.append(f"total cost_usd across {len(rows)} runs: {tot:.2f} (means per cell above)")
    return "\n".join(lines)


def load_results(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def verify_checkers(tasks, work):
    bad = 0
    for t in tasks:
        res = {}
        for which in ("base", "fix"):
            d = work / f"verify-{t['id']}-{which}"
            if d.exists():
                shutil.rmtree(d)
            checkout(t[which], d)
        base_dir = work / f"verify-{t['id']}-base"
        for which in ("base", "fix"):
            res[which] = checks.CHECKS[t["check"]](work / f"verify-{t['id']}-{which}", base_dir)
        ok = (not res["base"][0]) and res["fix"][0]
        bad += 0 if ok else 1
        print(f"{t['id']} {'OK ' if ok else 'BAD'} base({t['base']}): "
              f"{'PASS' if res['base'][0] else 'fail'} [{res['base'][1][:110]}]  "
              f"fix({t['fix']}): {'PASS' if res['fix'][0] else 'fail'} [{res['fix'][1][:60]}]")
        for which in ("base", "fix"):
            shutil.rmtree(work / f"verify-{t['id']}-{which}", ignore_errors=True)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="", help="comma list of task ids (default: all)")
    ap.add_argument("--variants", default="main,none", help="main, none, or paths to doctrine files")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--model", default="sonnet", help="--model for claude (default: sonnet, the working model)")
    ap.add_argument("--effort", default="", help="--effort for claude; empty leaves the default")
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--max-budget-usd", type=float, default=3.0, help="per-run spend cap")
    ap.add_argument("--timeout", type=int, default=900, help="wall-clock seconds per run")
    ap.add_argument("--auth", default="auto", choices=("auto", "env", "copy-credentials"))
    ap.add_argument("--work-dir", default=str(Path(tempfile.gettempdir()) / "doctrine-eval"))
    ap.add_argument("--results", default="", help="JSONL output (default: <work-dir>/results.jsonl)")
    ap.add_argument("--strip-doctrine", action="store_true",
                    help="for the none variant, delete harnessing/doctrine/ from the copy so the agent cannot read it")
    ap.add_argument("--keep", action="store_true", help="keep each run's scratch directory")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify-checkers", action="store_true")
    ap.add_argument("--summarize", default="")
    args = ap.parse_args()

    if args.summarize:
        print(table(load_results(args.summarize)))
        return 0
    work = Path(args.work_dir).resolve()
    results = Path(args.results).resolve() if args.results else work / "results.jsonl"
    for p in (work, results):
        if ROOT in (p, *p.parents):
            sys.exit(f"{p} is inside the repository; scratch and results must live outside it")
    tasks = load_tasks([x for x in args.tasks.split(",") if x])
    if args.verify_checkers:
        work.mkdir(parents=True, exist_ok=True)
        return 1 if verify_checkers(tasks, work) else 0
    variants = resolve_variants([x for x in args.variants.split(",") if x])

    if args.dry_run:
        auth = pick_auth(args.auth)
        print(f"# DRY RUN: nothing below is executed. work dir {work}, results {results}")
        print(f"# auth: {auth} ({'token read from the environment, never written' if auth == 'env' else 'only ~/.claude/.credentials.json is copied into the run config dir, 0600, deleted after the run'})")
        n = 0
        for t in tasks:
            for vname, vfile in variants.items():
                for r in range(1, args.repeats + 1):
                    n += 1
                    rd = work / f"{t['id']}-{vname}-{r}"
                    print(f"\n## run {n}: {t['id']} variant={vname} repeat={r} "
                          f"doctrine_sha={sha(vfile)}")
                    print("mkdir -p " + " ".join(shlex.quote(str(rd / s)) for s in ("repo", "base", "home", "config")))
                    print(checkout_cmd(t["base"], rd / "repo"))
                    print(checkout_cmd(t["base"], rd / "base"))
                    if args.strip_doctrine and vfile is None:
                        print(f"rm -rf {rd / 'repo' / 'harnessing' / 'doctrine'}")
                    print(f"(cd {rd / 'repo'} && git init -q && git add -A && git commit -q -m base)")
                    if vfile:
                        print(f"# SessionStart stub {rd / 'inject_stub.py'} delivers {vfile} as additionalContext")
                    env = run_env(rd, "env")
                    env = {k: v for k, v in env.items() if k in ("HOME", "CLAUDE_CONFIG_DIR", "DISABLE_AUTOUPDATER")}
                    print(f"(cd {rd / 'repo'} && env -i PATH=\"$PATH\" "
                          + " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items())
                          + (" [+ proxy/CA vars, + auth env if --auth env]") + f" timeout {args.timeout} "
                          + " ".join(shlex.quote(c) for c in claude_cmd(args, t, vfile, rd)) + ")")
                    print(f"# then: checks.{t['check']} on {rd / 'repo'} (base: {rd / 'base'}); append one JSON line to {results}")
                    print(f"rm -rf {rd}")
        print(f"\n# {n} runs. Every one bills the plan; cost caps per run: ${args.max_budget_usd}, {args.max_turns} turns, {args.timeout}s.")
        return 0

    auth_mode = pick_auth(args.auth)
    work.mkdir(parents=True, exist_ok=True)
    results.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(results, "a", encoding="utf-8") as fh:
        for t in tasks:
            for vname, vfile in variants.items():
                for r in range(1, args.repeats + 1):
                    row = one_run(args, t, vname, vfile, r, work, auth_mode)
                    rows.append(row)
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()
                    print(f"{t['id']} {vname} #{r}: {'PASS' if row['passed'] else 'fail'} "
                          f"${row.get('cost_usd')} turns={row.get('turns')} {row['seconds']}s", flush=True)
    print("\n" + table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
