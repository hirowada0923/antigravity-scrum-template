#!/usr/bin/env python3
"""Unit tests for generalized scripts/token_burndown.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import token_burndown as tb  # noqa: E402

JST = timezone(timedelta(hours=9))

SAMPLE_AGY_OUTPUT = """\
Quota:
Gemini Models          Weekly Limit Remaining     61%   2026-12-13 06:57 JST
Gemini Models          Five Hour Limit Remaining  83%   2026-12-09 10:36 JST
Claude and GPT models  Weekly Limit Remaining     100%  1970-01-01 09:00 JST
Claude and GPT models  Five Hour Limit Remaining  100%  1970-01-01 09:00 JST
"""


def make_agy_output(
    gw: int = 61,
    gw_reset: str = "2026-12-13 06:57 JST",
    g5: int = 83,
    g5_reset: str = "2026-12-09 10:36 JST",
    cw: int = 100,
    c5: int = 100,
) -> str:
    return (
        "Quota:\n"
        f"Gemini Models          Weekly Limit Remaining     {gw}%   {gw_reset}\n"
        f"Gemini Models          Five Hour Limit Remaining  {g5}%   {g5_reset}\n"
        f"Claude and GPT models  Weekly Limit Remaining     {cw}%  1970-01-01 09:00 JST\n"
        f"Claude and GPT models  Five Hour Limit Remaining  {c5}%  1970-01-01 09:00 JST\n"
    )


class ProjectResolutionTests(unittest.TestCase):
    def test_resolve_project_name_priority_and_default_paths(self) -> None:
        self.assertEqual(tb.DEFAULT_STATE_DIR, REPO_ROOT / ".agy-scrum")
        self.assertEqual(tb.DEFAULT_JSONL, REPO_ROOT / ".agy-scrum" / "token_burndown.jsonl")
        self.assertEqual(tb.DEFAULT_HTML, REPO_ROOT / ".agy-scrum" / "burndown.html")

        with tempfile.TemporaryDirectory() as tmp:
            sample_repo = Path(tmp) / "my-awesome-app"
            sample_repo.mkdir()
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("AGY_SCRUM_PROJECT_NAME", None)
                self.assertEqual(tb.resolve_project_name(sample_repo), "my-awesome-app")
            with mock.patch.dict(os.environ, {"AGY_SCRUM_PROJECT_NAME": "Env Project"}):
                self.assertEqual(tb.resolve_project_name(sample_repo), "Env Project")
                self.assertEqual(
                    tb.resolve_project_name(sample_repo, "CLI Project"),
                    "CLI Project",
                )


class ParseAgyUsageTests(unittest.TestCase):
    def test_parse_clean_output(self) -> None:
        parsed = tb.parse_agy_usage(SAMPLE_AGY_OUTPUT)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 61)
        self.assertEqual(parsed["gemini_weekly_reset"], "2026-12-13 06:57 JST")
        self.assertEqual(parsed["gemini_5h_pct"], 83)
        self.assertEqual(parsed["gemini_5h_reset"], "2026-12-09 10:36 JST")
        self.assertEqual(parsed["claude_weekly_pct"], 100)
        self.assertEqual(parsed["claude_weekly_reset"], "1970-01-01 09:00 JST")
        self.assertEqual(parsed["claude_5h_pct"], 100)
        self.assertEqual(parsed["claude_5h_reset"], "1970-01-01 09:00 JST")

    def test_parse_with_ansi_and_spinner_cr(self) -> None:
        noisy = (
            "\x1b]0;agy usage\x07"
            "\x1b[?25l\r- Fetching...\r\\ Fetching...\r| Done!\x1b[?25h\n"
            "\x1b[1mQuota:\x1b[0m\r\n"
            "\x1b[36mGemini Models\x1b[0m          Weekly Limit Remaining     \x1b[32m75%\x1b[0m   2026-12-13 06:57 JST\r\n"
            "Gemini Models          Five Hour Limit Remaining  92%   2026-12-09 11:00 JST\r\n"
            "Claude and GPT models  Weekly Limit Remaining     95%   2026-12-13 06:57 JST\r\n"
            "Claude and GPT models  Five Hour Limit Remaining  100%  1970-01-01 09:00 JST\r\n"
        )
        parsed = tb.parse_agy_usage(noisy)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 75)
        self.assertEqual(parsed["gemini_5h_pct"], 92)
        self.assertEqual(parsed["claude_weekly_pct"], 95)
        self.assertEqual(parsed["claude_5h_pct"], 100)

    def test_parse_invalid_or_empty_returns_none(self) -> None:
        self.assertIsNone(tb.parse_agy_usage(""))
        self.assertIsNone(tb.parse_agy_usage("Error: not logged in"))
        partial = "Gemini Models Five Hour Limit Remaining 80% 2026-12-09 10:36 JST\n"
        self.assertIsNone(tb.parse_agy_usage(partial))

    def test_parse_non_tty_tsv_iso_utc_format(self) -> None:
        tsv = (
            "Gemini Models\tWeekly Limit Remaining\t59%\t2026-12-12T21:57:38Z\n"
            "Gemini Models\tFive Hour Limit Remaining\t77%\t2026-12-09T01:36:32Z\n"
            "Claude and GPT models\tWeekly Limit Remaining\t100%\t1970-01-01T00:00:00Z\n"
            "Claude and GPT models\tFive Hour Limit Remaining\t100%\t1970-01-01T00:00:00Z\n"
        )
        parsed = tb.parse_agy_usage(tsv)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 59)
        self.assertEqual(parsed["gemini_weekly_reset"], "2026-12-13 06:57 JST")
        self.assertEqual(parsed["gemini_5h_pct"], 77)
        self.assertEqual(parsed["gemini_5h_reset"], "2026-12-09 10:36 JST")
        self.assertEqual(parsed["claude_weekly_pct"], 100)
        self.assertEqual(parsed["claude_weekly_reset"], "1970-01-01 09:00 JST")
        self.assertEqual(parsed["claude_5h_pct"], 100)
        self.assertEqual(parsed["claude_5h_reset"], "1970-01-01 09:00 JST")

    def test_parse_tty_empty_claude_reset_with_and_without_trailing_spaces(self) -> None:
        tty_empty = (
            "Quota:\n"
            "Gemini Models          Weekly Limit Remaining     43%   2026-12-13 06:57 JST\n"
            "Gemini Models          Five Hour Limit Remaining  92%   2026-12-10 15:28 JST\n"
            "Claude and GPT models  Weekly Limit Remaining     100%  \n"
            "Claude and GPT models  Five Hour Limit Remaining  100%\n"
        )
        parsed = tb.parse_agy_usage(tty_empty)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 43)
        self.assertEqual(parsed["claude_weekly_pct"], 100)
        self.assertIsNone(parsed["claude_weekly_reset"])
        self.assertEqual(parsed["claude_5h_pct"], 100)
        self.assertIsNone(parsed["claude_5h_reset"])

    def test_parse_non_tty_tsv_empty_claude_reset(self) -> None:
        tsv_empty = (
            "Gemini Models\tWeekly Limit Remaining\t43%\t2026-12-12T21:57:00Z\n"
            "Gemini Models\tFive Hour Limit Remaining\t92%\t2026-12-10T06:28:00Z\n"
            "Claude and GPT models\tWeekly Limit Remaining\t100%\t\n"
            "Claude and GPT models\tFive Hour Limit Remaining\t100%\t\n"
        )
        parsed = tb.parse_agy_usage(tsv_empty)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 43)
        self.assertEqual(parsed["claude_weekly_pct"], 100)
        self.assertIsNone(parsed["claude_weekly_reset"])
        self.assertEqual(parsed["claude_5h_pct"], 100)
        self.assertIsNone(parsed["claude_5h_reset"])

    def test_parse_empty_gemini_weekly_reset_still_returns_none(self) -> None:
        missing_gw_reset = (
            "Gemini Models          Weekly Limit Remaining     43%  \n"
            "Gemini Models          Five Hour Limit Remaining  92%   2026-12-10 15:28 JST\n"
            "Claude and GPT models  Weekly Limit Remaining     100%  \n"
            "Claude and GPT models  Five Hour Limit Remaining  100%  \n"
        )
        self.assertIsNone(tb.parse_agy_usage(missing_gw_reset))

    def test_parse_weekly_only_free_plan_keeps_5h_and_claude_none(self) -> None:
        tsv_weekly_only = "Gemini Models\tWeekly Limit Remaining\t78%\t2026-12-19T02:18:33Z\n"
        parsed = tb.parse_agy_usage(tsv_weekly_only)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gemini_weekly_pct"], 78)
        self.assertEqual(parsed["gemini_weekly_reset"], "2026-12-19 11:18 JST")
        self.assertIsNone(parsed["gemini_5h_pct"])
        self.assertIsNone(parsed["gemini_5h_reset"])
        self.assertIsNone(parsed["claude_weekly_pct"])
        self.assertIsNone(parsed["claude_5h_pct"])


class ComputeCycleMetricsTests(unittest.TestCase):
    def test_on_track_and_surplus_and_warning(self) -> None:
        now_mid = datetime(2026, 12, 9, 18, 57, tzinfo=JST)

        on_track = tb.compute_cycle_metrics(
            {"gemini_weekly_pct": 52, "gemini_weekly_reset": "2026-12-13 06:57 JST", "gemini_5h_pct": 80},
            now_jst=now_mid,
        )
        self.assertEqual(on_track["ideal_remaining_pct"], 50.0)
        self.assertEqual(on_track["pace_diff_pt"], 2.0)
        self.assertEqual(on_track["remaining_days"], 3.5)
        self.assertEqual(on_track["pace_status"], "on_track")

        surplus = tb.compute_cycle_metrics(
            {"gemini_weekly_pct": 55, "gemini_weekly_reset": "2026-12-13 06:57 JST", "gemini_5h_pct": 80},
            now_jst=now_mid,
        )
        self.assertEqual(surplus["pace_diff_pt"], 5.0)
        self.assertEqual(surplus["pace_status"], "surplus")

        warn_weekly = tb.compute_cycle_metrics(
            {"gemini_weekly_pct": 35, "gemini_weekly_reset": "2026-12-13 06:57 JST", "gemini_5h_pct": 90},
            now_jst=now_mid,
        )
        self.assertEqual(warn_weekly["pace_diff_pt"], -15.0)
        self.assertEqual(warn_weekly["pace_status"], "warning")

        warn_5h_zero = tb.compute_cycle_metrics(
            {"gemini_weekly_pct": 90, "gemini_weekly_reset": "2026-12-13 06:57 JST", "gemini_5h_pct": 0},
            now_jst=now_mid,
        )
        self.assertEqual(warn_5h_zero["pace_status"], "warning")


class RecordSnapshotTests(unittest.TestCase):
    def test_attribution_debounce_and_cycle_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "sample-project"
            root.mkdir()
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"
            t0 = datetime(2026, 12, 9, 8, 0, tzinfo=JST)

            with mock.patch.object(tb, "get_git_branch", return_value="feat/test"):
                # 1. Initial session_start -> scope=session_start, delta=0
                r1 = tb.record_snapshot(
                    "session_start",
                    payload={"conversation_id": "conv-1", "model_name": "gemini-flash"},
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=80, g5=95),
                    now_jst=t0,
                )
                assert r1 is not None
                self.assertEqual(r1["scope"], "session_start")
                self.assertEqual(r1["delta_weekly"], 0)
                self.assertEqual(r1["conversation_id"], "conv-1")
                self.assertEqual(r1["model_name"], "gemini-flash")

                # 2. Stop with 3% drop -> scope=in_repo, delta_weekly=3
                r2 = tb.record_snapshot(
                    "stop",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=77, g5=90),
                    now_jst=t0 + timedelta(minutes=10),
                )
                assert r2 is not None
                self.assertEqual(r2["scope"], "in_repo")
                self.assertEqual(r2["delta_weekly"], 3)

                # 3. Stop within 30 min with identical pcts -> debounced (skipped)
                r3 = tb.record_snapshot(
                    "stop",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=77, g5=90),
                    now_jst=t0 + timedelta(minutes=25),
                )
                assert r3 is not None
                self.assertTrue(r3.get("skipped"))
                self.assertEqual(len(tb.load_events(jsonl_path)), 2)

                # 4. Stop within 30 min WITH 1% change -> recorded
                r4 = tb.record_snapshot(
                    "stop",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=76, g5=89),
                    now_jst=t0 + timedelta(minutes=26),
                )
                assert r4 is not None
                self.assertFalse(r4.get("skipped"))
                self.assertEqual(r4["delta_weekly"], 1)
                self.assertEqual(len(tb.load_events(jsonl_path)), 3)

                # 5. Next session_start with drop -> scope=external
                r5 = tb.record_snapshot(
                    "session_start",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=70, g5=85),
                    now_jst=t0 + timedelta(minutes=40),
                )
                assert r5 is not None
                self.assertEqual(r5["scope"], "external")
                self.assertEqual(r5["delta_weekly"], 6)

                # 6. automation -> scope=automation
                r6 = tb.record_snapshot(
                    "automation",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(gw=68, g5=82),
                    now_jst=t0 + timedelta(minutes=50),
                )
                assert r6 is not None
                self.assertEqual(r6["scope"], "automation")
                self.assertEqual(r6["delta_weekly"], 2)

                # 7. Cycle reset triggers write even on stop with unchanged pcts
                r7 = tb.record_snapshot(
                    "stop",
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    usage_fetcher=lambda: make_agy_output(
                        gw=68, gw_reset="2026-12-20 06:57 JST", g5=82
                    ),
                    now_jst=t0 + timedelta(minutes=51),
                )
                assert r7 is not None
                self.assertFalse(r7.get("skipped"))
                self.assertEqual(r7["delta_weekly"], 0)
                self.assertEqual(r7["cycle_id"], "2026-12-20")
                self.assertEqual(len(tb.load_events(jsonl_path)), 6)
                self.assertTrue(html_path.exists())
                self.assertIn("sample-project Token Burndown", html_path.read_text(encoding="utf-8"))
                self.assertTrue((root / "burndown" / "2026-12-13.html").exists())
                self.assertTrue((root / "burndown" / "2026-12-20.html").exists())

    def test_missing_usage_returns_none_and_renders_empty_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"
            res = tb.record_snapshot(
                "manual",
                jsonl_path=jsonl_path,
                html_path=html_path,
                repo_dir=root,
                usage_fetcher=lambda: None,
                project_name="Empty Demo",
            )
            self.assertIsNone(res)
            self.assertTrue(html_path.exists())
            self.assertIn("Empty Demo Token Burndown", html_path.read_text(encoding="utf-8"))


class HookAndCliTests(unittest.TestCase):
    def test_session_start_hook_success_and_fail_open(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo-repo"
            root.mkdir()
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"

            with mock.patch.object(tb, "get_git_branch", return_value="main"):
                out = tb.handle_session_start(
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    stdin_text='{"conversationId": "c-123"}',
                    usage_fetcher=lambda: SAMPLE_AGY_OUTPUT,
                )
            self.assertIn("injectSteps", out)
            msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            user_md = out["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
            self.assertIn("61%", msg)
            self.assertIn("83%", msg)
            self.assertIn("100%", msg)
            self.assertIn("demo-repo 現在地", user_md)

            fail_out = tb.handle_session_start(
                jsonl_path=jsonl_path,
                html_path=html_path,
                repo_dir=root,
                stdin_text="{broken json",
                usage_fetcher=lambda: None,
            )
            self.assertEqual(fail_out, {})

    def test_parse_sprint_backlog_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(tb.parse_sprint_backlog_summary(root), {})

            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True)
            (docs_dir / "SPRINT_BACKLOG.md").write_text(
                "# スプリントバックログ\n\n"
                "## 1. 現在のスプリント: Sprint 1（最初のスプリント）\n\n"
                "- **期間**: `2026-12-06 〜 2026-12-13 06:57 JST`\n"
                "- **Sprint Goal**: スクラム運用を確立する。\n\n"
                "### Done\n"
                "- **`#1`**: 完了済み\n\n"
                "### Doing\n"
                "- **`#2`**: 親セッション自動起動\n"
                "- **`#3`**: 二つ目の進行中\n",
                encoding="utf-8",
            )
            summary = tb.parse_sprint_backlog_summary(root)
            self.assertEqual(summary["sprint_title"], "Sprint 1（最初のスプリント）")
            self.assertEqual(summary["period"], "2026-12-06 〜 2026-12-13 06:57 JST")
            self.assertEqual(summary["sprint_end_date"], "2026-12-13")
            self.assertEqual(summary["sprint_end_time"], "06:57")
            self.assertEqual(summary["sprint_goal"], "スクラム運用を確立する。")
            self.assertEqual(
                summary["doing_items"],
                ["#2: 親セッション自動起動", "#3: 二つ目の進行中"],
            )

    def test_detect_new_sprint_due(self) -> None:
        backlog = {"sprint_end_date": "2026-12-13", "sprint_end_time": "06:57"}
        usage_same = {"gemini_weekly_reset": "2026-12-13 06:57 JST"}
        usage_next = {"gemini_weekly_reset": "2026-12-20 06:57 JST"}

        self.assertFalse(
            tb.detect_new_sprint_due(
                backlog,
                usage_same,
                now_jst=datetime(2026, 12, 9, 8, 12, tzinfo=JST),
            )
        )
        self.assertTrue(
            tb.detect_new_sprint_due(
                backlog,
                usage_same,
                now_jst=datetime(2026, 12, 13, 7, 0, tzinfo=JST),
            )
        )
        self.assertTrue(
            tb.detect_new_sprint_due(
                backlog,
                usage_next,
                now_jst=datetime(2026, 12, 12, 20, 0, tzinfo=JST),
            )
        )
        self.assertFalse(tb.detect_new_sprint_due({}, usage_next))

    def test_session_start_with_backlog_and_new_sprint_due(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project-x"
            root.mkdir()
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True)
            (docs_dir / "SPRINT_BACKLOG.md").write_text(
                "## 1. 現在のスプリント: Sprint 1（最初のスプリント）\n"
                "- **期間**: `2026-12-06 〜 2026-12-13 06:57 JST`\n"
                "- **Sprint Goal**: 安定した週次スクラムを回す。\n"
                "### Doing\n"
                "- **`#2`**: 自動起動プロトコル\n",
                encoding="utf-8",
            )

            with mock.patch.object(tb, "get_git_branch", return_value="feat/issue-2"):
                out_mid = tb.handle_session_start(
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    stdin_text='{"conversationId": "c-mid"}',
                    usage_fetcher=lambda: make_agy_output(gw=58, gw_reset="2026-12-13 06:57 JST"),
                    now_jst=datetime(2026, 12, 9, 8, 12, tzinfo=JST),
                )
            sys_msg_mid = out_mid["injectSteps"][0]["systemMessage"]["systemMessage"]
            user_md_mid = out_mid["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
            self.assertIn("Branch: feat/issue-2", sys_msg_mid)
            self.assertNotIn("NEW_SPRINT_DUE=true", sys_msg_mid)
            self.assertIn("project-x 現在地", user_md_mid)
            self.assertIn("安定した週次スクラムを回す。", user_md_mid)

            with mock.patch.object(tb, "get_git_branch", return_value="main"):
                out_due = tb.handle_session_start(
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    stdin_text='{"conversationId": "c-due"}',
                    usage_fetcher=lambda: make_agy_output(gw=100, gw_reset="2026-12-20 06:57 JST"),
                    now_jst=datetime(2026, 12, 13, 7, 0, tzinfo=JST),
                    project_name="Custom Name",
                )
            sys_msg_due = out_due["injectSteps"][0]["systemMessage"]["systemMessage"]
            user_md_due = out_due["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
            self.assertIn("NEW_SPRINT_DUE=true", sys_msg_due)
            self.assertIn("Custom Name 現在地", user_md_due)
            self.assertIn("新しい週次サイクル", user_md_due)

    def test_stop_async_spawns_worker_and_allows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"

            with mock.patch.object(tb.subprocess, "Popen") as popen_mock:
                res = tb.handle_stop_async(
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    stdin_text='{"model": "gemini-flash"}',
                    project_name="Alpha",
                )
            self.assertEqual(res, {"decision": "allow"})
            popen_mock.assert_called_once()
            cmd = popen_mock.call_args[0][0]
            self.assertIn("--worker", cmd)
            self.assertIn("--project-name", cmd)
            self.assertIn("Alpha", cmd)
            self.assertTrue(popen_mock.call_args[1]["start_new_session"])

    def test_cli_hook_contracts_and_project_name_via_subprocess(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "token_burndown.py"),
                    "--hook",
                    "stop",
                    "--async",
                    "--jsonl",
                    str(jsonl_path),
                    "--html",
                    str(html_path),
                    "--repo-dir",
                    str(REPO_ROOT),
                ],
                input='{"conversation_id": "cli-test"}',
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(json.loads(proc.stdout), {"decision": "allow"})

            proc_render = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "token_burndown.py"),
                    "--render-only",
                    "--jsonl",
                    str(jsonl_path),
                    "--html",
                    str(html_path),
                    "--project-name",
                    "CLI Test App",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            self.assertEqual(proc_render.returncode, 0)
            self.assertTrue(html_path.exists())
            self.assertIn("CLI Test App Token Burndown", html_path.read_text(encoding="utf-8"))

    def test_session_start_weekly_only_omits_5h_and_claude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "free-app"
            root.mkdir()
            jsonl_path = root / "token_burndown.jsonl"
            html_path = root / "burndown.html"
            with mock.patch.object(tb, "get_git_branch", return_value="main"):
                out = tb.handle_session_start(
                    jsonl_path=jsonl_path,
                    html_path=html_path,
                    repo_dir=root,
                    stdin_text='{"conversationId": "c-free"}',
                    usage_fetcher=lambda: "Gemini Models\tWeekly Limit Remaining\t78%\t2026-12-19T02:18:33Z\n",
                    now_jst=datetime(2026, 12, 12, 12, 0, tzinfo=JST),
                )
            sys_msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            user_md = out["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
            self.assertIn("Gemini Weekly", sys_msg)
            self.assertIn("Branch: main", sys_msg)
            self.assertNotIn("5h", sys_msg)
            self.assertNotIn("Claude/GPT", sys_msg)
            self.assertIn("Gemini Weekly", user_md)
            self.assertNotIn("5h", user_md)
            self.assertNotIn("Claude/GPT", user_md)


class RenderHtmlTests(unittest.TestCase):
    def test_safe_cycle_id_validation(self) -> None:
        self.assertEqual(tb._safe_cycle_id("2026-12-13"), "2026-12-13")
        self.assertEqual(tb._safe_cycle_id("", "2026-12-13 06:57 JST"), "2026-12-13")
        for bad in ("", ".", "..", "../evil", "a/b", "a\\b", "2026 12 13", "bad;id"):
            self.assertEqual(tb._safe_cycle_id(bad), "")
        self.assertEqual(tb._safe_cycle_id("../evil", "2026-12-13 06:57 JST"), "")

    def test_cycle_label_and_month_group_helpers(self) -> None:
        self.assertEqual(tb._cycle_month_group("2026-12-13"), "2026年12月")
        self.assertEqual(tb._cycle_month_group("2027-01-03"), "2027年1月")
        self.assertEqual(tb._cycle_month_group("custom-cycle"), "その他")
        self.assertEqual(
            tb._cycle_option_label(
                "2026-12-13",
                [{"gemini_weekly_pct": 52, "pace_status": "on_track"}],
                is_latest=True,
            ),
            "2026-12-13（最新・残52%・順調）",
        )
        self.assertEqual(
            tb._cycle_option_label(
                "2026-12-06",
                [{"gemini_weekly_pct": 18, "pace_status": "warning"}],
                is_latest=False,
            ),
            "2026-12-06（残18%・消費先行）",
        )

    def test_render_zero_one_and_multi_cycle_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_zero = root / "zero.html"
            tb.render_burndown_html([], html_zero, project_name="Zero App")
            content_zero = html_zero.read_text(encoding="utf-8")
            self.assertIn("<svg", content_zero)
            self.assertIn("Zero App Token Burndown", content_zero)
            self.assertIn("今週期の計測データはまだありません", content_zero)
            self.assertNotIn('class="cycle-nav"', content_zero)
            self.assertNotIn("<select", content_zero)
            self.assertNotIn("https://", content_zero)
            self.assertFalse((root / "zero").exists())

            ev_nov = {
                "timestamp": "2026-11-26T10:00:00+09:00",
                "event_type": "stop",
                "scope": "in_repo",
                "git_branch": "feat/cycle-11",
                "conversation_id": "p0",
                "model_name": "gemini",
                "gemini_weekly_pct": 90,
                "gemini_weekly_reset": "2026-11-29 06:57 JST",
                "gemini_5h_pct": 95,
                "gemini_5h_reset": "2026-11-26 15:00 JST",
                "claude_weekly_pct": 100,
                "claude_5h_pct": 100,
                "ideal_remaining_pct": 40.0,
                "pace_diff_pt": 50.0,
                "remaining_days": 2.9,
                "pace_status": "surplus",
                "delta_weekly": 10,
                "delta_5h": 0,
                "cycle_id": "2026-11-29",
            }
            ev_prev = dict(
                ev_nov,
                timestamp="2026-12-03T10:00:00+09:00",
                git_branch="feat/cycle-06",
                gemini_weekly_pct=80,
                gemini_weekly_reset="2026-12-06 06:57 JST",
                cycle_id="2026-12-06",
                delta_weekly=5,
            )
            ev_prev_2 = dict(ev_prev, timestamp="2026-12-05T10:00:00+09:00", gemini_weekly_pct=65, delta_weekly=15)

            html_one = root / "one.html"
            ev_cur_1 = dict(
                ev_prev,
                timestamp="2026-12-09T09:00:00+09:00",
                gemini_weekly_pct=70,
                gemini_weekly_reset="2026-12-13 06:57 JST",
                cycle_id="2026-12-13",
                git_branch="feat/<escape>",
                pace_status="on_track",
                delta_weekly=4,
            )
            tb.render_burndown_html([ev_cur_1], html_one, project_name="One App")
            content_one = html_one.read_text(encoding="utf-8")
            self.assertIn("<circle", content_one)
            self.assertIn("feat/&lt;escape&gt;", content_one)
            self.assertIn('<optgroup label="2026年12月">', content_one)
            self.assertIn('<option value="one.html" selected>2026-12-13（最新・残70%・順調）</option>', content_one)
            self.assertNotIn("最新へ", content_one)
            self.assertTrue((root / "one" / "2026-12-13.html").exists())

            html_multi = root / "multi.html"
            ev_cur_2 = dict(
                ev_cur_1,
                timestamp="2026-12-10T09:00:00+09:00",
                event_type="automation",
                scope="automation",
                gemini_weekly_pct=62,
                delta_weekly=8,
                pace_status="warning",
            )
            ev_next_1 = dict(
                ev_prev,
                timestamp="2026-12-16T09:00:00+09:00",
                git_branch="feat/cycle-20",
                gemini_weekly_pct=92,
                gemini_weekly_reset="2026-12-20 06:57 JST",
                cycle_id="2026-12-20",
                delta_weekly=8,
                pace_status="on_track",
            )
            ev_next_2 = dict(
                ev_next_1,
                timestamp="2026-12-17T09:00:00+09:00",
                gemini_weekly_pct=82,
                delta_weekly=10,
            )
            tb.render_burndown_html(
                [ev_nov, ev_prev, ev_prev_2, ev_cur_1, ev_cur_2, ev_next_1, ev_next_2],
                html_multi,
                project_name="Multi App",
            )

            content_multi = html_multi.read_text(encoding="utf-8")
            self.assertIn("前週実測 (2026-12-13)", content_multi)
            self.assertIn("feat/cycle-20", content_multi)
            self.assertIn('<a href="multi/2026-12-13.html" class="cycle-btn">← 前週</a>', content_multi)
            self.assertIn('<span class="cycle-btn disabled" aria-disabled="true">次週 →</span>', content_multi)
            self.assertNotIn("最新へ", content_multi)
            dec_pos = content_multi.index('<optgroup label="2026年12月">')
            nov_pos = content_multi.index('<optgroup label="2026年11月">')
            self.assertLess(dec_pos, nov_pos)
            self.assertIn('<option value="multi.html" selected>2026-12-20（最新・残82%・順調）</option>', content_multi)
            self.assertIn('<option value="multi/2026-12-13.html">2026-12-13（残62%・消費先行）</option>', content_multi)
            self.assertNotIn("https://", content_multi)

            archive_13 = root / "multi" / "2026-12-13.html"
            self.assertTrue(archive_13.exists())
            c13 = archive_13.read_text(encoding="utf-8")
            self.assertIn('<a href="2026-12-06.html" class="cycle-btn">← 前週</a>', c13)
            self.assertIn('<a href="../multi.html" class="cycle-btn">次週 →</a>', c13)
            self.assertIn('<a href="../multi.html" class="cycle-btn cycle-btn-latest">最新へ</a>', c13)
            self.assertIn("自動化(automation): 8%", c13)
            self.assertIn("消費先行・軽量設定推奨", c13)
            self.assertNotIn("feat/cycle-20", c13)
            self.assertNotIn("https://", c13)

    def test_invalid_cycle_id_never_writes_outside_archive_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            safe_sub = root / "nested"
            safe_sub.mkdir()
            html_safe = safe_sub / "safe.html"
            bad_ev = {
                "timestamp": "2026-12-09T09:00:00+09:00",
                "event_type": "stop",
                "scope": "in_repo",
                "git_branch": "feat/bad",
                "gemini_weekly_pct": 80,
                "gemini_weekly_reset": "2026-12-13 06:57 JST",
                "gemini_5h_pct": 90,
                "gemini_5h_reset": "2026-12-09 15:00 JST",
                "cycle_id": "../evil",
            }
            tb.render_burndown_html([bad_ev], html_safe)
            self.assertTrue(html_safe.exists())
            self.assertFalse((root / "evil.html").exists())
            self.assertFalse((safe_sub / "evil.html").exists())
            self.assertFalse((safe_sub / "safe").exists())

    def test_render_weekly_only_hides_5h_and_claude_cards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_free = root / "free.html"
            ev_free = {
                "timestamp": "2026-12-12T11:27:11+09:00",
                "event_type": "manual",
                "scope": "manual",
                "git_branch": "main",
                "gemini_weekly_pct": 78,
                "gemini_weekly_reset": "2026-12-19 11:18 JST",
                "gemini_5h_pct": None,
                "gemini_5h_reset": None,
                "claude_weekly_pct": None,
                "claude_5h_pct": None,
                "ideal_remaining_pct": 99.9,
                "pace_diff_pt": -21.9,
                "remaining_days": 7.0,
                "pace_status": "warning",
                "delta_weekly": 0,
                "delta_5h": 0,
                "cycle_id": "2026-12-19",
            }
            tb.render_burndown_html([ev_free], html_free, project_name="Free App")
            free_content = html_free.read_text(encoding="utf-8")
            self.assertIn("Gemini Weekly Remaining", free_content)
            self.assertIn("今週期の内訳", free_content)
            self.assertNotIn("Gemini 5h Limit", free_content)
            self.assertNotIn("Claude &amp; GPT Buffer", free_content)
            self.assertNotIn('<th class="num">5h</th>', free_content)
            self.assertNotIn("None%", free_content)

            html_pro = root / "pro.html"
            ev_pro = dict(
                ev_free,
                gemini_5h_pct=92,
                gemini_5h_reset="2026-12-12 16:00 JST",
                claude_weekly_pct=100,
                claude_5h_pct=100,
            )
            tb.render_burndown_html([ev_pro], html_pro, project_name="Pro App")
            pro_content = html_pro.read_text(encoding="utf-8")
            self.assertIn("Gemini 5h Limit", pro_content)
            self.assertIn("Claude &amp; GPT Buffer", pro_content)
            self.assertIn('<th class="num">5h</th>', pro_content)


if __name__ == "__main__":
    unittest.main()
