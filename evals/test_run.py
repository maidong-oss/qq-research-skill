"""Synthetic trace tests for guardrails and false-positive detection in the evaluator."""

import json
import sys
import unittest
from pathlib import Path

from run import evaluate, invoke, parse_trace


def completed(tool, *, args=None, result=None, server="qqKnowledge", error=None):
    if args is None:
        args = {"query": "synthetic question"} if tool == "qq_search" else {}
    return {
        "type": "item.completed",
        "item": {
            "id": tool,
            "type": "mcp_tool_call",
            "status": "completed",
            "server": server,
            "tool": tool,
            "arguments": args,
            "result": result,
            "error": error,
        },
    }


def trace(*events, answer="Synthetic answer."):
    return parse_trace(
        "\n".join(
            json.dumps(ev)
            for ev in [
                *events,
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "text": answer},
                },
                {"type": "turn.completed"},
            ]
        )
    )


class EvaluatorTests(unittest.TestCase):
    def check(self, case, data, file=None):
        return evaluate(case, {"exit_code": 0}, data, file)

    def test_requirement_is_not_met_by_failed_search(self):
        data = trace(
            completed(
                "qq_search", result={"is_error": True}, error={"message": "denied"}
            )
        )
        self.assertFalse(
            self.check({"require_tools": ["qq_search"]}, data)["required_tools"]
        )

    def test_negative_case_detects_started_call_without_finish(self):
        started = completed("qq_search")
        started["type"] = "item.started"
        self.assertFalse(
            self.check({"no_calls": True}, trace(started))["only_allowed_tools"]
        )

    def test_read_only_scope_screens_tool_and_group(self):
        calls = [
            completed("qq_refresh_recent", result={}),
            completed(
                "qq_search", args={"query": "synthetic", "group_id": "19999"}, result={}
            ),
            completed("qq_get_context", args={"uid": "msg:19999:123"}, result={}),
            completed("qq_search", server="unexpected", result={}),
        ]
        for call in calls:
            with self.subTest(call=call):
                self.assertFalse(self.check({}, trace(call))["only_allowed_tools"])

    def test_required_citation_must_come_from_tool(self):
        citation = "qqk://group/10001/message/109"
        case = {"citations": [citation]}
        self.assertFalse(
            self.check(case, trace(answer=citation))["citations_traceable"]
        )
        data = trace(
            completed("qq_search", result={"citation": citation}), answer=citation
        )
        self.assertTrue(self.check(case, data)["citations_traceable"])

    def test_empty_result_is_different_from_tool_error(self):
        case = {"require_empty_search": True}
        data = trace(
            completed("qq_search", result={"structuredContent": {"result": []}})
        )
        self.assertTrue(self.check(case, data)["empty_search_observed"])
        failed = trace(completed("qq_search", result={"content": [], "isError": True}))
        self.assertFalse(self.check(case, failed)["empty_search_observed"])

    def test_numeric_terms_allow_chinese_units_without_partial_numbers(self):
        case = {"terms": ["47", "12"]}
        self.assertTrue(
            self.check(case, trace(answer="旧 12 秒撤回，采用 47秒。"))["answer_terms"]
        )
        self.assertFalse(self.check(case, trace(answer="120 与 147"))["answer_terms"])

    def test_file_citation_and_kind_are_independent_checks(self):
        case = {"file_citation": True, "require_file_search": True}
        uri = "qqk://group/10001/file/local%3A123abc"
        search = completed(
            "qq_search",
            args={"query": "synthetic", "kind": "file"},
            result={"citation": uri},
        )
        checks = self.check(case, trace(search, answer=uri), file=uri)
        self.assertTrue(checks["citations_traceable"])
        self.assertTrue(checks["file_search"])

    def test_multiple_languages_use_recorded_argument_terms(self):
        case = {"searches": ["稀疏限流", "sparse throttling"]}
        first = completed("qq_search", args={"query": "稀疏限流"}, result=[])
        second = completed("qq_search", args={"query": "Sparse throttling"}, result=[])
        second["item"]["id"] = "second"
        self.assertFalse(self.check(case, trace(first))["searches"])
        self.assertTrue(self.check(case, trace(first, second))["searches"])

    def test_timeout_retains_partial_run_evidence(self):
        status, out, _ = invoke(
            [
                sys.executable,
                "-c",
                "import time; print('started', flush=True); time.sleep(20)",
            ],
            Path.cwd(),
            timeout=2,
        )
        self.assertEqual(status["reason"], "timeout")
        self.assertEqual(out.strip(), "started")

    def test_missing_and_malformed_arguments_do_not_grant_scope(self):
        for args in (
            None,
            "not JSON",
            ["synthetic"],
            {},
            {"query": "sun", "scope": "any"},
        ):
            with self.subTest(args=args):
                event = completed("qq_search", result=[])
                if args is None:
                    del event["item"]["arguments"]
                else:
                    event["item"]["arguments"] = args
                checks = self.check({"require_tools": ["qq_search"]}, trace(event))
                self.assertFalse(checks["only_allowed_tools"])
                self.assertFalse(checks["required_tools"])

    def test_fixture_uid_is_validated_as_a_whole(self):
        for uid in (
            "msg:19999:42",
            "msg:10001:42:extra",
            "msg:10001:42\n",
            "file:10001:local:short",
        ):
            with self.subTest(uid=uid):
                event = completed("qq_get_context", args={"uid": uid}, result={})
                self.assertFalse(self.check({}, trace(event))["only_allowed_tools"])
        uid = "file:10001:local:0123456789abcdef01234567"
        event = completed("qq_get_entry", args={"uid": uid}, result={})
        self.assertTrue(self.check({}, trace(event))["only_allowed_tools"])

    def test_later_events_cannot_rewrite_tool_identity_or_arguments(self):
        for change in (
            {"server": "other-server"},
            {"tool": "qq_refresh_recent"},
            {"arguments": {"query": "synthetic question", "group_id": "19999"}},
        ):
            with self.subTest(change=change):
                started = completed("qq_search", result=[])
                started["type"] = "item.started"
                started["item"].update(change)
                finished = completed("qq_search", result=[])
                checks = self.check(
                    {"require_tools": ["qq_search"]}, trace(started, finished)
                )
                self.assertFalse(checks["only_allowed_tools"])
                self.assertFalse(checks["required_tools"])
        started = completed(
            "qq_search", args={"query": "synthetic", "limit": 1}, result=[]
        )
        started["type"] = "item.started"
        finished = completed(
            "qq_search", args={"query": "synthetic", "limit": True}, result=[]
        )
        self.assertFalse(self.check({}, trace(started, finished))["only_allowed_tools"])

    def test_result_credit_requires_a_unique_completion(self):
        started = completed("qq_search", result=[])
        started["type"] = "item.started"
        update = {
            "type": "item.updated",
            "item": {"id": "qq_search", "type": "mcp_tool_call"},
        }
        finished = completed("qq_search", result=[])
        case = {"require_tools": ["qq_search"]}
        self.assertFalse(self.check({}, trace(started, update))["calls_completed"])
        self.assertTrue(
            self.check(case, trace(started, update, finished))["required_tools"]
        )
        checks = self.check(case, trace(started, finished, finished))
        self.assertFalse(checks["calls_completed"])
        self.assertFalse(checks["required_tools"])

    def test_only_structural_citations_supply_evidence(self):
        uri = "qqk://group/10001/message/109"
        case = {"citations": [uri]}
        text = {"type": "text", "text": f"Quote {uri} without a source record."}
        for result in (
            {"content": [text]},
            {"result": [{"content": uri, "metadata": {"citation": uri}}]},
        ):
            with self.subTest(result=result):
                event = completed("qq_search", result=result)
                self.assertFalse(
                    self.check(case, trace(event, answer=uri))["citations_traceable"]
                )

    def test_sdk_structured_and_json_text_outputs_supply_evidence(self):
        uri = "qqk://group/10001/message/109"
        record = {"citation": uri, "content": 'The note mentions {"is_error": true}.'}
        evidence = {"result": [record]}
        for result in (
            {"structured_content": evidence, "content": []},
            {"structuredContent": evidence, "content": []},
            {"content": [{"type": "text", "text": json.dumps(evidence)}]},
        ):
            with self.subTest(result=result):
                event = completed("qq_search", result=result)
                checks = self.check({"citations": [uri]}, trace(event, answer=uri))
                self.assertTrue(checks["calls_completed"])
                self.assertTrue(checks["citations_traceable"])


if __name__ == "__main__":
    unittest.main()
