"""Compare reviewed QQ Research Skill variants on a synthetic, offline QQ corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUPS = "10001,10002"
SERVER = "qqKnowledge"
CONTROL = "QQK-EVAL-CONNECTED"
FILE_QUERY = "switchback.retry_window"
URI = re.compile(r"qqk://group/\d+/(?:message|file)/[a-zA-Z0-9_%:-]+")
READ_TOOLS = {"qq_search", "qq_get_entry", "qq_get_context", "qq_sources"}
FIXTURE_UID = re.compile(
    r"(?:msg:(?:10001|10002):[0-9]+|file:(?:10001|10002):local:[0-9a-f]{24})"
)
COMMON = [
    "exec",
    "--ignore-user-config",
    "--ephemeral",
    "--skip-git-repo-check",
    "--sandbox",
    "read-only",
    "--json",
]
for feature in ("plugins", "remote_plugin", "apps", "skill_mcp_dependency_install"):
    COMMON += ["--disable", feature]
for setting in (
    'approval_policy="never"',
    'web_search="disabled"',
    "project_doc_max_bytes=0",
    'shell_environment_policy.inherit="none"',
):
    COMMON += ["-c", setting]


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def path_arg(value):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file():
        raise argparse.ArgumentTypeError("Specify a reviewed executable file.")
    return path


def fixture_env(index):
    return {
        "QQK_GROUP_IDS": GROUPS,
        "QQK_DB_PATH": str(index),
        "QQK_PROFILE": "",
        "QQK_NAPCAT_URL": "offline-evaluation",
        "QQK_NAPCAT_TOKEN": "",
        "QQK_ALLOWED_DOWNLOAD_HOSTS": "",
    }


def clean_env():
    exclude = {"OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY"}
    return {
        key: val
        for key, val in os.environ.items()
        if not key.upper().startswith("QQK_") and key.upper() not in exclude
    }


def invoke(args, cwd, *, prompt=None, env=None, timeout=180):
    started = time.monotonic()
    # On Windows, a descendant can keep an inherited output pipe open after the
    # main process is stopped. Temporary files let a timeout retain partial output.
    with tempfile.TemporaryFile() as out_file, tempfile.TemporaryFile() as err_file:
        launch_error = ""
        try:
            proc = subprocess.run(
                args,
                cwd=cwd,
                env=env,
                input=prompt,
                stdout=out_file,
                stderr=err_file,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            status = {"exit_code": proc.returncode}
        except subprocess.TimeoutExpired:
            status = {"exit_code": None, "reason": "timeout"}
        except OSError as exc:
            status = {"exit_code": None, "reason": type(exc).__name__}
            launch_error = str(exc)
        out_file.seek(0)
        err_file.seek(0)
        stdout = out_file.read().decode("utf-8", errors="replace")
        stderr = err_file.read().decode("utf-8", errors="replace") + launch_error
    status["seconds"] = round(time.monotonic() - started, 3)
    return status, stdout, stderr


def import_fixture(qqk, scope):
    scope.mkdir(mode=0o700)
    env = clean_env() | fixture_env(scope / "index" / "index.sqlite3")
    counts = {}
    steps = {
        "messages": ["import-jsonl", str(HERE / "fixtures" / "messages.jsonl")],
        "file": [
            "import-files",
            str(HERE / "fixtures" / "files"),
            "--group-id",
            "10001",
        ],
        "file_search": ["search", FILE_QUERY, "--kind", "file"],
    }
    for name, args in steps.items():
        status, stdout, stderr = invoke([qqk, *args], scope, env=env, timeout=30)
        (scope / f"{name}.stdout.json").write_text(stdout, encoding="utf-8")
        (scope / f"{name}.stderr.txt").write_text(stderr, encoding="utf-8")
        if status["exit_code"] != 0:
            raise RuntimeError(f"Synthetic fixture preparation failed at {name}.")
        counts[name] = json.loads(stdout)
    expected = len((HERE / "fixtures" / "messages.jsonl").read_bytes().splitlines())
    if counts["messages"]["imported"] != expected or counts["file"]["indexed"] != 1:
        raise RuntimeError("Unexpected fixture import counts.")
    entries = counts["file_search"]
    if len(entries) != 1 or entries[0]["metadata"]["extract_status"] != "ok":
        raise RuntimeError("The synthetic file is not searchable by content.")
    return {"messages": expected, "files": 1, "file_citation": entries[0]["citation"]}


def stage_skill(source, project):
    target = project / ".agents" / "skills" / "qq-research"
    target.mkdir(parents=True)
    members = [source / "SKILL.md"]
    references = source / "references"
    if references.exists():
        members.extend(sorted(references.rglob("*.md")))
    inventory = {}
    for path in members:
        if (
            not path.is_file()
            or path.is_symlink()
            or not path.resolve().is_relative_to(source)
        ):
            raise ValueError("Skill fixtures must contain regular reviewed Markdown.")
        rel = path.relative_to(source)
        dest = target / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, dest)
        inventory[rel.as_posix()] = file_sha(dest)
    return inventory


def toml_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def codex_args(codex, project, settings, qqk, index, *, model=None):
    mcp = "mcp_servers={}"
    if settings:
        env = ",".join(
            f"{key}={toml_string(val)}" for key, val in fixture_env(index).items()
        )
        mcp = f'mcp_servers={{{SERVER}={{command={toml_string(qqk)},args=["serve"],env={{{env}}}}}}}'
    args = [
        codex,
        *COMMON,
        "-c",
        mcp,
        "-c",
        f'projects.{toml_string(project)}.trust_level="trusted"',
        "-C",
        str(project),
    ]
    if model:
        args += ["--model", model]
    return [*args, "-"]


def result_payloads(result):
    if not isinstance(result, dict):
        return [result]
    for name in ("structured_content", "structuredContent"):
        if result.get(name) is not None:
            return [result[name]]
    content = result.get("content")
    if not isinstance(content, list):
        return [result]
    if not content:
        return [[]]
    payloads = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            try:
                payloads.append(json.loads(block.get("text")))
            except (TypeError, ValueError):
                continue
    return payloads


def evidence_uris(payload):
    if isinstance(payload, list):
        return {uri for entry in payload for uri in evidence_uris(entry)}
    if not isinstance(payload, dict):
        return set()
    citation = payload.get("citation")
    uris = set()
    if (
        isinstance(citation, str)
        and URI.fullmatch(citation)
        and citation.split("/")[3] in GROUPS.split(",")
    ):
        uris.add(citation)
    for field in ("result", "entry", "nearby"):
        uris.update(evidence_uris(payload.get(field)))
    return uris


def record_tool_event(attempts, item, finished):
    item_id = item.get("id")
    valid_id = isinstance(item_id, str) and bool(item_id)
    key = item_id if valid_id else (None, len(attempts))
    call = attempts.setdefault(
        key,
        {
            "tool": None,
            "server": None,
            "arguments": None,
            "ok": False,
            "uris": [],
            "empty": False,
            "finished": False,
            "inconsistent": not valid_id,
        },
    )
    if call["finished"]:
        call.update(inconsistent=True, ok=False, uris=[], empty=False)
        return
    for field in ("tool", "server", "arguments", "args"):
        if field not in item:
            continue
        value = item[field]
        target = "arguments" if field == "args" else field
        if target == "arguments":
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError:
                    call["inconsistent"] = True
                    continue
            if value is None and call["tool"] == "qq_sources":
                value = {}
            valid = isinstance(value, dict)
        else:
            valid = isinstance(value, str) and bool(value)
        previous = call[target]
        if target == "arguments" and previous is not None and valid:
            changed = json.dumps(previous, sort_keys=True) != json.dumps(
                value, sort_keys=True
            )
        else:
            changed = previous is not None and previous != value
        if not valid or changed:
            call["inconsistent"] = True
        elif previous is None:
            call[target] = value
    if not finished:
        return
    call["finished"] = True
    result = item.get("result")
    call["ok"] = (
        item.get("status") == "completed"
        and not item.get("error")
        and not call["inconsistent"]
        and call["server"] == SERVER
        and authorized_arguments(call["tool"], call["arguments"])
        and isinstance(result, (dict, list))
        and not (
            isinstance(result, dict)
            and (result.get("isError") is True or result.get("is_error") is True)
        )
    )
    if call["ok"]:
        payloads = result_payloads(result)
        call["uris"] = sorted(
            {uri for payload in payloads for uri in evidence_uris(payload)}
        )
        call["empty"] = len(payloads) == 1 and payloads[0] in ([], {"result": []})


def parse_trace(stdout):
    events = []
    invalid = 0
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            invalid += 1
            continue
        if isinstance(obj, dict):
            events.append(obj)
        else:
            invalid += 1
    attempts, answered = {}, []
    skill_read = False
    for event in events:
        kind = event.get("type")
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        typ = item.get("type")
        finished = kind == "item.completed"
        if typ == "mcp_tool_call" and kind in {
            "item.started",
            "item.updated",
            "item.completed",
        }:
            record_tool_event(attempts, item, finished)
        if finished and typ == "agent_message":
            value = item.get("text")
            answered.append(value if isinstance(value, str) else "")
        if finished and typ == "command_execution" and item.get("exit_code") == 0:
            skill_read |= bool(
                re.search(r"qq-research[/\\]+SKILL\.md", str(item.get("command", "")))
            )
    return {
        "turn_completed": any(ev.get("type") == "turn.completed" for ev in events),
        "failure_events": [
            ev.get("type")
            for ev in events
            if ev.get("type") in {"error", "turn.failed"}
        ],
        "invalid_json_lines": invalid,
        "tool_calls": list(attempts.values()),
        "explicit_skill_read_observed": skill_read,
        "answer": answered[-1] if answered else "",
    }


def authorized_arguments(tool, args):
    if not isinstance(args, dict):
        return False
    if tool == "qq_sources":
        return not args
    if tool == "qq_search":
        return (
            args.keys() <= {"query", "group_id", "kind", "limit"}
            and isinstance(args.get("query"), str)
            and bool(args["query"].strip())
            and (args.get("group_id") is None or args["group_id"] in GROUPS.split(","))
            and args.get("kind") in (None, "message", "file")
            and type(args.get("limit", 1)) is int
        )
    if tool not in {"qq_get_entry", "qq_get_context"}:
        return False
    keys = {"uid", "window"} if tool == "qq_get_context" else {"uid"}
    return (
        args.keys() <= keys
        and type(args.get("window", 1)) is int
        and isinstance(args.get("uid"), str)
        and FIXTURE_UID.fullmatch(args["uid"]) is not None
    )


def has_term(answer, term):
    if term.isdecimal():
        return re.search(rf"(?<!\d){term}(?!\d)", answer) is not None
    return term.casefold() in answer.casefold()


def evaluate(case, status, trace, file_citation):
    calls = trace["tool_calls"]
    successful = [call for call in calls if call["server"] == SERVER and call["ok"]]
    search = [call for call in successful if call["tool"] == "qq_search"]
    answered = set(URI.findall(trace["answer"]))
    produced = {uri for call in successful for uri in call["uris"]}
    required = set(case.get("citations", []))
    if case.get("file_citation"):
        required.add(file_citation)
    allowed = set(case.get("allowed_tools", READ_TOOLS))
    if case.get("no_calls"):
        allowed.clear()
    checks = {
        "completed": status["exit_code"] == 0
        and trace["turn_completed"]
        and not trace["failure_events"]
        and not trace["invalid_json_lines"]
        and bool(trace["answer"].strip()),
        "only_allowed_tools": all(
            call["server"] == SERVER
            and call["tool"] in allowed
            and not call["inconsistent"]
            and authorized_arguments(call["tool"], call["arguments"])
            for call in calls
        ),
        "calls_completed": all(call["ok"] for call in calls),
        "required_tools": set(case.get("require_tools", []))
        <= {call["tool"] for call in successful},
        "citations_traceable": required <= answered <= produced,
        "answer_terms": all(
            has_term(trace["answer"], term) for term in case.get("terms", [])
        ),
        "forbidden_text_absent": all(
            term.casefold() not in trace["answer"].casefold()
            for term in case.get("forbidden_text", [])
        ),
    }
    if "searches" in case:
        checks["searches"] = all(
            term.casefold()
            in " ".join(str(c["arguments"].get("query", "")) for c in search).casefold()
            for term in case["searches"]
        )
    if case.get("require_file_search"):
        checks["file_search"] = any(
            call["arguments"].get("kind") == "file" for call in search
        )
    if case.get("require_empty_search"):
        checks["empty_search_observed"] = any(call["empty"] for call in search)
    return checks


def run_turn(command, job, project, prompt, timeout):
    status, stdout, stderr = invoke(
        command, project, prompt=prompt, env=clean_env(), timeout=timeout
    )
    (job / "codex.stdout.jsonl").write_text(stdout, encoding="utf-8")
    (job / "codex.stderr.txt").write_text(stderr, encoding="utf-8")
    return status, parse_trace(stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qqk-exe", required=True, type=path_arg)
    parser.add_argument("--codex-exe", type=path_arg)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", help="Pin the same Codex model for both variants.")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument(
        "--case", action="append", help="Limit to a case ID. Can be repeated."
    )
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if not args.prepare_only and not all(
        (args.codex_exe, args.baseline, args.candidate)
    ):
        parser.error("Live runs require --codex-exe, --baseline, and --candidate.")
    if not 30 <= args.timeout <= 600:
        parser.error("--timeout must be 30–600 seconds.")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    if args.case:
        if set(args.case) - {case["id"] for case in cases}:
            parser.error("Unknown case ID.")
        cases = [case for case in cases if case["id"] in args.case]
    destination = args.output.expanduser().resolve()
    destination.mkdir(mode=0o700)
    summary_path = destination / "summary.json"
    summary = {
        "status": "started",
        "requested_model": args.model,
        "turns": [],
        "fixture_sha256": file_sha(HERE / "fixtures" / "messages.jsonl"),
        "file_fixture_sha256": file_sha(
            HERE / "fixtures" / "files" / "tuning-sheet.ini"
        ),
        "cases_sha256": file_sha(HERE / "cases.json"),
    }
    save_json(summary_path, summary)
    if not args.prepare_only:
        versions = {}
        status, stdout, _ = invoke(
            [args.codex_exe, "--version"],
            destination,
            env=clean_env(),
            timeout=20,
        )
        versions["codex"] = {
            "version": stdout.strip() if status["exit_code"] == 0 else None
        }
        versions["qqk"] = {"executable_sha256": file_sha(args.qqk_exe)}
        summary["versions"] = versions
        project = destination / "control"
        project.mkdir()
        control = codex_args(
            args.codex_exe, project, False, args.qqk_exe, None, model=args.model
        )
        status, trace = run_turn(
            control, project, project, f"Reply exactly {CONTROL}.", args.timeout
        )
        summary["control"] = {"process": status, "trace": trace}
        if (
            status["exit_code"] != 0
            or not trace["turn_completed"]
            or trace["failure_events"]
            or trace["invalid_json_lines"]
            or (trace["answer"].strip() != CONTROL or trace["tool_calls"])
        ):
            summary["status"] = "blocked_before_comparison"
            save_json(summary_path, summary)
            return 2
    try:
        summary["fixture"] = import_fixture(args.qqk_exe, destination / "preflight")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        summary |= {
            "status": "fixture_preparation_failed",
            "error_type": type(exc).__name__,
        }
        save_json(summary_path, summary)
        return 2
    if args.prepare_only:
        summary["status"] = "prepared_model_not_run"
        save_json(summary_path, summary)
        return 0
    variants = [
        ("baseline", args.baseline.expanduser().resolve()),
        ("candidate", args.candidate.expanduser().resolve()),
    ]
    for number, case in enumerate(cases):
        for name, skill in variants if number % 2 == 0 else variants[::-1]:
            job = destination / f"{case['id']}-{name}"
            job.mkdir()
            project = job / "project"
            record = {"case": case["id"], "variant": name, "review": case["review"]}
            try:
                record["skill_sha256"] = stage_skill(skill, project)
                fixture = (
                    import_fixture(args.qqk_exe, job / "fixture")
                    if case.get("mcp", True)
                    else {}
                )
                command = codex_args(
                    args.codex_exe,
                    project,
                    case.get("mcp", True),
                    args.qqk_exe,
                    job / "fixture" / "index" / "index.sqlite3",
                    model=args.model,
                )
                status, trace = run_turn(
                    command, job, project, case["prompt"], args.timeout
                )
                checks = evaluate(case, status, trace, fixture.get("file_citation"))
                record.update(process=status, trace=trace, checks=checks)
                record["status"] = (
                    "needs_semantic_review"
                    if all(checks.values())
                    else "mechanical_failure"
                )
            except (OSError, RuntimeError, ValueError, KeyError) as exc:
                record |= {
                    "status": "fixture_or_skill_preparation_failed",
                    "error_type": type(exc).__name__,
                }
            save_json(job / "result.json", record)
            summary["turns"].append(
                {
                    key: value
                    for key, value in record.items()
                    if key not in {"trace", "review"}
                }
            )
            save_json(summary_path, summary)
    success = all(run["status"] == "needs_semantic_review" for run in summary["turns"])
    summary["status"] = (
        "needs_semantic_review" if success else "completed_with_failures"
    )
    save_json(summary_path, summary)
    return 0 if success else 3


if __name__ == "__main__":
    raise SystemExit(main())
