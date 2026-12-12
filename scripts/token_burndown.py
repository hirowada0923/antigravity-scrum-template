#!/usr/bin/env python3
"""Antigravity token burndown tracker, hook handler, and SVG dashboard renderer."""

from __future__ import annotations

import argparse
import fcntl
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

JST = timezone(timedelta(hours=9))
REPO_DIR = Path(__file__).resolve().parents[1]
DEFAULT_STATE_DIR = REPO_DIR / ".agy-scrum"
DEFAULT_JSONL = DEFAULT_STATE_DIR / "token_burndown.jsonl"
DEFAULT_HTML = DEFAULT_STATE_DIR / "burndown.html"

CYCLE_DAYS = 7
CYCLE_SECONDS = CYCLE_DAYS * 86400
STOP_DEBOUNCE_SECONDS = 1800

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
QUOTA_LINE_RE = re.compile(
    r"^\s*(Gemini Models|Claude and GPT models)\s+"
    r"(Weekly|Five Hour)\s+Limit\s+Remaining\s+"
    r"(\d{1,3})%"
    r"(?:\s+(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}\s+JST|T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))))?\s*$",
    re.IGNORECASE,
)

PACE_LABELS_JA = {
    "surplus": "余裕",
    "on_track": "順調",
    "warning": "消費先行・軽量設定推奨",
}

PACE_SHORT_JA = {
    "surplus": "余裕",
    "on_track": "順調",
    "warning": "消費先行",
}

SCOPE_COLORS = {
    "in_repo": "#0a6a74",
    "external": "#d97706",
    "automation": "#7c3aed",
    "session_start": "#64748b",
    "manual": "#64748b",
}


def resolve_project_name(
    repo_dir: Path = REPO_DIR,
    project_name: Optional[str] = None,
) -> str:
    """Resolve human-readable project name from CLI arg, env var, or repo directory."""
    if project_name and project_name.strip():
        return project_name.strip()
    env_name = os.environ.get("AGY_SCRUM_PROJECT_NAME", "").strip()
    if env_name:
        return env_name
    dir_name = Path(repo_dir).resolve().name.strip()
    return dir_name if dir_name else "Antigravity Scrum"


def find_agy_bin() -> Optional[str]:
    """Locate the agy CLI binary across PATH and standard install locations."""
    found = shutil.which("agy")
    if found:
        return found
    candidates = [
        Path.home() / ".local" / "bin" / "agy",
        Path("/opt/homebrew/bin/agy"),
        Path("/usr/local/bin/agy"),
    ]
    for candidate in candidates:
        if candidate.is_file() and os.access(str(candidate), os.X_OK):
            return str(candidate)
    return None


def fetch_agy_usage(timeout: int = 12) -> Optional[str]:
    """Run `agy usage` and return combined output, or None on failure."""
    agy_bin = find_agy_bin()
    if not agy_bin:
        return None

    extra_paths = [
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ]
    env = os.environ.copy()
    current_path = env.get("PATH", "")
    env["PATH"] = ":".join(extra_paths + ([current_path] if current_path else []))

    try:
        proc = subprocess.run(
            [agy_bin, "usage"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    if proc.returncode != 0:
        return None

    parts = [p for p in (proc.stdout or "", proc.stderr or "") if p]
    combined = "\n".join(parts)
    return combined if combined.strip() else None


def _format_reset_jst(reset_raw: str) -> Optional[str]:
    """Normalize TTY JST or non-TTY ISO-8601 timestamp into `YYYY-MM-DD HH:MM JST`."""
    cleaned = re.sub(r"\s+", " ", reset_raw.strip())
    if re.search(r"\dT\d", cleaned):
        dt = _parse_iso_jst(cleaned)
        if dt is None:
            return None
        return dt.strftime("%Y-%m-%d %H:%M JST")
    return cleaned


def parse_agy_usage(raw_text: str) -> Optional[dict[str, Any]]:
    """Parse `agy usage` CLI output into structured quota metrics."""
    if not raw_text:
        return None

    cleaned = ANSI_RE.sub("", raw_text)
    result: dict[str, Any] = {
        "gemini_weekly_pct": None,
        "gemini_weekly_reset": None,
        "gemini_5h_pct": None,
        "gemini_5h_reset": None,
        "claude_weekly_pct": None,
        "claude_weekly_reset": None,
        "claude_5h_pct": None,
        "claude_5h_reset": None,
    }

    for line in re.split(r"[\r\n]+", cleaned):
        match = QUOTA_LINE_RE.match(line)
        if not match:
            continue
        model_raw, window_raw, pct_raw, reset_raw = match.groups()
        pct = int(pct_raw)
        if pct < 0 or pct > 100:
            continue
        reset_str = _format_reset_jst(reset_raw) if reset_raw else None
        if reset_raw and not reset_str:
            continue
        is_gemini = model_raw.lower().startswith("gemini")
        is_weekly = window_raw.lower() == "weekly"

        if is_gemini and is_weekly:
            result["gemini_weekly_pct"] = pct
            result["gemini_weekly_reset"] = reset_str
        elif is_gemini and not is_weekly:
            result["gemini_5h_pct"] = pct
            result["gemini_5h_reset"] = reset_str
        elif not is_gemini and is_weekly:
            result["claude_weekly_pct"] = pct
            result["claude_weekly_reset"] = reset_str
        else:
            result["claude_5h_pct"] = pct
            result["claude_5h_reset"] = reset_str

    if result["gemini_weekly_pct"] is None or not result["gemini_weekly_reset"]:
        return None

    return result


def _parse_reset_jst(reset_str: str) -> datetime:
    """Parse `YYYY-MM-DD HH:MM JST` into a timezone-aware JST datetime."""
    normalized = re.sub(r"\s+", " ", reset_str.strip())
    if normalized.upper().endswith(" JST"):
        normalized = normalized[:-4].strip()
    return datetime.strptime(normalized, "%Y-%m-%d %H:%M").replace(tzinfo=JST)


def _normalize_jst(dt: Optional[datetime]) -> datetime:
    """Return a timezone-aware JST datetime."""
    if dt is None:
        return datetime.now(JST)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=JST)
    return dt.astimezone(JST)


def _parse_iso_jst(ts_str: str) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into JST."""
    if not ts_str:
        return None
    text = ts_str.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return _normalize_jst(dt)


def compute_cycle_metrics(
    usage: dict[str, Any],
    now_jst: Optional[datetime] = None,
) -> dict[str, Any]:
    """Compute 7-day cycle ideal remaining %, pace diff, remaining days, and status."""
    now_dt = _normalize_jst(now_jst)
    cycle_end = _parse_reset_jst(str(usage["gemini_weekly_reset"]))
    cycle_start = cycle_end - timedelta(days=CYCLE_DAYS)

    seconds_remaining = (cycle_end - now_dt).total_seconds()
    ideal_remaining_pct = round(
        max(0.0, min(100.0, seconds_remaining / CYCLE_SECONDS * 100.0)),
        1,
    )
    pace_diff_pt = round(float(usage["gemini_weekly_pct"]) - ideal_remaining_pct, 1)
    remaining_days = round(max(0.0, seconds_remaining / 86400.0), 1)

    h5_raw = usage.get("gemini_5h_pct")
    h5_val = 100 if h5_raw is None else int(h5_raw)

    if pace_diff_pt <= -15.0 or h5_val <= 20:
        pace_status = "warning"
    elif pace_diff_pt >= 5.0:
        pace_status = "surplus"
    else:
        pace_status = "on_track"

    return {
        "cycle_start": cycle_start.isoformat(),
        "cycle_end": cycle_end.isoformat(),
        "ideal_remaining_pct": ideal_remaining_pct,
        "pace_diff_pt": pace_diff_pt,
        "remaining_days": remaining_days,
        "pace_status": pace_status,
    }


def get_git_branch(repo_dir: Path) -> str:
    """Return current git branch name for repo_dir, or 'unknown' on failure."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"

    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return "unknown"


def load_events(jsonl_path: Path) -> list[dict[str, Any]]:
    """Load valid JSON objects from a JSONL file."""
    if not jsonl_path.exists():
        return []
    events: list[dict[str, Any]] = []
    try:
        content = jsonl_path.read_text(encoding="utf-8")
    except OSError:
        return []

    for line in content.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def _extract_payload_fields(payload: Optional[dict[str, Any]]) -> tuple[str, str]:
    """Extract conversation_id and model_name safely from hook payloads."""
    data = payload or {}
    conversation_id = str(
        data.get("conversation_id")
        or data.get("conversationId")
        or data.get("session_id")
        or data.get("sessionId")
        or ""
    )
    model_name = str(
        data.get("model_name")
        or data.get("modelName")
        or data.get("model")
        or ""
    )
    return conversation_id, model_name


def record_snapshot(
    event_type: str,
    payload: Optional[dict[str, Any]] = None,
    jsonl_path: Path = DEFAULT_JSONL,
    html_path: Path = DEFAULT_HTML,
    repo_dir: Path = REPO_DIR,
    usage_fetcher: Callable[[], Optional[str]] = fetch_agy_usage,
    now_jst: Optional[datetime] = None,
    project_name: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Fetch usage, attribute scope/delta, append JSONL under flock, and render HTML."""
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = jsonl_path.parent / f".{jsonl_path.stem}.lock"
    resolved_project = resolve_project_name(repo_dir, project_name)

    with lock_path.open("w", encoding="utf-8") as lock_fp:
        fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX)
        try:
            events = load_events(jsonl_path)
            raw_usage = usage_fetcher()
            usage = parse_agy_usage(raw_usage) if raw_usage else None
            if usage is None:
                if not html_path.exists():
                    render_burndown_html(events, html_path, project_name=resolved_project)
                return None

            now_dt = _normalize_jst(now_jst)
            metrics = compute_cycle_metrics(usage, now_jst=now_dt)
            prev = events[-1] if events else None
            same_cycle = bool(
                prev and prev.get("gemini_weekly_reset") == usage["gemini_weekly_reset"]
            )

            if same_cycle and prev is not None:
                delta_weekly = int(prev["gemini_weekly_pct"]) - int(usage["gemini_weekly_pct"])
                prev_5h = prev.get("gemini_5h_pct")
                cur_5h = usage.get("gemini_5h_pct")
                delta_5h = (
                    int(prev_5h) - int(cur_5h)
                    if prev_5h is not None and cur_5h is not None
                    else 0
                )
            else:
                delta_weekly = 0
                delta_5h = 0

            if event_type == "session_start":
                scope = "external" if (same_cycle and delta_weekly > 0) else "session_start"
            elif event_type == "stop":
                scope = "in_repo"
            elif event_type == "automation":
                scope = "automation"
            else:
                scope = event_type

            if event_type == "stop" and same_cycle and prev is not None:
                same_pcts = (
                    prev.get("gemini_weekly_pct") == usage["gemini_weekly_pct"]
                    and prev.get("gemini_5h_pct") == usage["gemini_5h_pct"]
                    and prev.get("claude_weekly_pct") == usage["claude_weekly_pct"]
                )
                prev_dt = _parse_iso_jst(str(prev.get("timestamp", "")))
                if (
                    same_pcts
                    and prev_dt is not None
                    and (now_dt - prev_dt).total_seconds() < STOP_DEBOUNCE_SECONDS
                ):
                    debounced = dict(prev)
                    debounced["skipped"] = True
                    return debounced

            conversation_id, model_name = _extract_payload_fields(payload)
            record: dict[str, Any] = {
                "timestamp": now_dt.isoformat(timespec="seconds"),
                "event_type": event_type,
                "scope": scope,
                "git_branch": get_git_branch(repo_dir),
                "conversation_id": conversation_id,
                "model_name": model_name,
                "gemini_weekly_pct": usage["gemini_weekly_pct"],
                "gemini_weekly_reset": usage["gemini_weekly_reset"],
                "gemini_5h_pct": usage["gemini_5h_pct"],
                "gemini_5h_reset": usage["gemini_5h_reset"],
                "claude_weekly_pct": usage["claude_weekly_pct"],
                "claude_5h_pct": usage["claude_5h_pct"],
                "ideal_remaining_pct": metrics["ideal_remaining_pct"],
                "pace_diff_pt": metrics["pace_diff_pt"],
                "remaining_days": metrics["remaining_days"],
                "pace_status": metrics["pace_status"],
                "delta_weekly": delta_weekly,
                "delta_5h": delta_5h,
                "cycle_id": str(usage["gemini_weekly_reset"])[:10],
            }

            with jsonl_path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(record, ensure_ascii=False) + "\n")

            render_burndown_html(events + [record], html_path, project_name=resolved_project)
            return record
        finally:
            fcntl.flock(lock_fp.fileno(), fcntl.LOCK_UN)


def _scope_color(scope: str) -> str:
    """Return hex color for an attribution scope."""
    return SCOPE_COLORS.get(scope, "#64748b")


def _cycle_relative_x(
    event: dict[str, Any],
    cycle_start: datetime,
    plot_left: float,
    plot_width: float,
) -> Optional[float]:
    """Map an event timestamp onto SVG X coordinate within a 7-day cycle."""
    ts_dt = _parse_iso_jst(str(event.get("timestamp", "")))
    if ts_dt is None:
        return None
    frac = max(0.0, min(1.0, (ts_dt - cycle_start).total_seconds() / CYCLE_SECONDS))
    return plot_left + frac * plot_width


def _build_burndown_svg(
    current_events: list[dict[str, Any]],
    prev_events: list[dict[str, Any]],
) -> str:
    """Render an inline responsive 7-day SVG burndown chart."""
    width, height = 760, 310
    left, right, top, bottom = 54.0, 736.0, 22.0, 248.0
    plot_w = right - left
    plot_h = bottom - top

    cycle_end: Optional[datetime] = None
    if current_events:
        reset_raw = str(current_events[-1].get("gemini_weekly_reset", ""))
        if reset_raw:
            try:
                cycle_end = _parse_reset_jst(reset_raw)
            except ValueError:
                cycle_end = None
    if cycle_end is None:
        now_dt = datetime.now(JST)
        cycle_end = now_dt + timedelta(days=CYCLE_DAYS)
    cycle_start = cycle_end - timedelta(days=CYCLE_DAYS)

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        'aria-label="7日トークンバーンダウンチャート" class="burndown-svg">',
        '<rect x="0" y="0" width="760" height="310" fill="none" />',
    ]

    for pct in (0, 25, 50, 75, 100):
        y = bottom - (pct / 100.0) * plot_h
        parts.append(
            f'<line x1="{left:.1f}" y1="{y:.1f}" x2="{right:.1f}" y2="{y:.1f}" '
            'stroke="var(--line)" stroke-width="1" />'
        )
        parts.append(
            f'<text x="{left - 8:.1f}" y="{y + 4:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-size="11">{pct}%</text>'
        )

    for day in range(CYCLE_DAYS + 1):
        x = left + (day / float(CYCLE_DAYS)) * plot_w
        tick_dt = cycle_start + timedelta(days=day)
        parts.append(
            f'<line x1="{x:.1f}" y1="{top:.1f}" x2="{x:.1f}" y2="{bottom:.1f}" '
            'stroke="var(--line)" stroke-width="0.7" stroke-dasharray="2 3" />'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{bottom + 18:.1f}" text-anchor="middle" '
            f'fill="var(--muted)" font-size="11">{tick_dt.strftime("%m/%d")}</text>'
        )

    # Ideal burndown dashed line (100% -> 0%)
    parts.append(
        f'<line x1="{left:.1f}" y1="{top:.1f}" x2="{right:.1f}" y2="{bottom:.1f}" '
        'stroke="var(--muted)" stroke-width="1.6" stroke-dasharray="6 4" />'
    )

    # Previous cycle overlay (if available)
    prev_cycle_id = ""
    if prev_events:
        prev_cycle_id = str(prev_events[-1].get("cycle_id", "prev"))
        prev_reset = str(prev_events[-1].get("gemini_weekly_reset", ""))
        try:
            prev_end = _parse_reset_jst(prev_reset)
            prev_start = prev_end - timedelta(days=CYCLE_DAYS)
        except ValueError:
            prev_start = None

        if prev_start is not None:
            prev_pts: list[str] = []
            for ev in prev_events:
                x = _cycle_relative_x(ev, prev_start, left, plot_w)
                pct = ev.get("gemini_weekly_pct")
                if x is None or pct is None:
                    continue
                y = bottom - (max(0.0, min(100.0, float(pct))) / 100.0) * plot_h
                prev_pts.append(f"{x:.1f},{y:.1f}")
            if len(prev_pts) >= 2:
                parts.append(
                    f'<polyline fill="none" stroke="var(--muted)" stroke-width="1.5" '
                    f'stroke-opacity="0.45" stroke-dasharray="3 3" points="{" ".join(prev_pts)}" />'
                )
            elif len(prev_pts) == 1:
                px, py = prev_pts[0].split(",")
                parts.append(
                    f'<circle cx="{px}" cy="{py}" r="3" fill="var(--muted)" fill-opacity="0.45" />'
                )

    # Current cycle solid line and scope-colored dots
    cur_coords: list[tuple[float, float, dict[str, Any]]] = []
    for ev in current_events:
        x = _cycle_relative_x(ev, cycle_start, left, plot_w)
        pct = ev.get("gemini_weekly_pct")
        if x is None or pct is None:
            continue
        y = bottom - (max(0.0, min(100.0, float(pct))) / 100.0) * plot_h
        cur_coords.append((x, y, ev))

    if len(cur_coords) >= 2:
        pts_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in cur_coords)
        parts.append(
            f'<polyline fill="none" stroke="var(--accent)" stroke-width="2.5" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{pts_str}" />'
        )

    for x, y, ev in cur_coords:
        scope = str(ev.get("scope", "manual"))
        color = _scope_color(scope)
        tip = html.escape(
            f"{ev.get('timestamp', '')} | {scope} | {ev.get('gemini_weekly_pct', '')}% "
            f"(delta {ev.get('delta_weekly', 0):+d}%)",
            quote=True,
        )
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}" '
            f'stroke="var(--surface)" stroke-width="1.5"><title>{tip}</title></circle>'
        )

    # Inline legend
    legend_y = height - 16
    legend_items = [
        ("理想線", "var(--muted)", True),
        ("今週期実測", "var(--accent)", False),
    ]
    if prev_cycle_id:
        legend_items.append((f"前週実測 ({prev_cycle_id})", "var(--muted)", True))

    lx = left
    for label, stroke_color, dashed in legend_items:
        dash_attr = ' stroke-dasharray="5 3"' if dashed else ""
        parts.append(
            f'<line x1="{lx:.1f}" y1="{legend_y - 4:.1f}" x2="{lx + 18:.1f}" '
            f'y2="{legend_y - 4:.1f}" stroke="{stroke_color}" stroke-width="2"{dash_attr} />'
        )
        lx += 24
        parts.append(
            f'<text x="{lx:.1f}" y="{legend_y:.1f}" fill="var(--muted)" font-size="11">'
            f"{html.escape(label)}</text>"
        )
        lx += len(label) * 10 + 18

    dot_items = [
        ("in_repo", "#0a6a74"),
        ("external", "#d97706"),
        ("automation", "#7c3aed"),
        ("session_start/manual", "#64748b"),
    ]
    for label, color in dot_items:
        parts.append(
            f'<circle cx="{lx + 4:.1f}" cy="{legend_y - 4:.1f}" r="4" fill="{color}" />'
        )
        lx += 12
        parts.append(
            f'<text x="{lx:.1f}" y="{legend_y:.1f}" fill="var(--muted)" font-size="11">'
            f"{html.escape(label)}</text>"
        )
        lx += len(label) * 6.5 + 14

    parts.append("</svg>")
    return "\n".join(parts)


def _safe_cycle_id(raw: Any, fallback_reset: Any = "") -> str:
    """Validate and normalize cycle_id to safe filename characters only."""
    candidate = str(raw or "").strip()
    if not candidate:
        candidate = str(fallback_reset or "").strip()[:10]
    if not candidate or not re.fullmatch(r"[A-Za-z0-9_-]+", candidate):
        return ""
    return candidate


def _write_text_atomic(path: Path, content: str) -> None:
    """Write UTF-8 text to path atomically via a same-directory temp file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.tmp"
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(str(tmp_path), str(path))


def _cycle_option_label(
    cid: str,
    cycle_events: list[dict[str, Any]],
    *,
    is_latest: bool,
) -> str:
    """Build compact human-readable label for a cycle <option> entry."""
    last_ev = cycle_events[-1] if cycle_events else None
    tags: list[str] = []
    if is_latest:
        tags.append("最新")
    if last_ev is not None:
        gw = last_ev.get("gemini_weekly_pct")
        if gw is not None:
            tags.append(f"残{gw}%")
        ps = str(last_ev.get("pace_status", ""))
        short_ps = PACE_SHORT_JA.get(ps)
        if short_ps:
            tags.append(short_ps)
    return f"{cid}（{'・'.join(tags)}）" if tags else cid


def _cycle_month_group(cid: str) -> str:
    """Return Japanese year-month label for YYYY-MM-DD cycle IDs, else 'その他'."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cid):
        return f"{cid[:4]}年{int(cid[5:7])}月"
    return "その他"


def _build_cycle_nav(
    ordered_cycles: list[str],
    events_by_cycle: dict[str, list[dict[str, Any]]],
    *,
    current_cycle_id: str,
    latest_name: str,
    archive_dir_name: str,
    is_archive: bool,
) -> str:
    """Build relative HTML navigation bar with prev/next steppers and month-grouped dropdown."""
    if not ordered_cycles:
        return ""

    latest_cid = ordered_cycles[-1]
    cur_idx = (
        ordered_cycles.index(current_cycle_id)
        if current_cycle_id in ordered_cycles
        else len(ordered_cycles) - 1
    )
    escaped_latest = html.escape(latest_name, quote=True)
    escaped_archive_dir = html.escape(archive_dir_name, quote=True)

    def href_for(cid: str) -> str:
        if cid == latest_cid:
            return f"../{escaped_latest}" if is_archive else escaped_latest
        escaped_cid = html.escape(cid, quote=True)
        return f"{escaped_cid}.html" if is_archive else f"{escaped_archive_dir}/{escaped_cid}.html"

    prev_btn = (
        f'<a href="{href_for(ordered_cycles[cur_idx - 1])}" class="cycle-btn">← 前週</a>'
        if cur_idx > 0
        else '<span class="cycle-btn disabled" aria-disabled="true">← 前週</span>'
    )
    next_btn = (
        f'<a href="{href_for(ordered_cycles[cur_idx + 1])}" class="cycle-btn">次週 →</a>'
        if cur_idx + 1 < len(ordered_cycles)
        else '<span class="cycle-btn disabled" aria-disabled="true">次週 →</span>'
    )

    groups: list[tuple[str, list[str]]] = []
    for cid in reversed(ordered_cycles):
        group_label = _cycle_month_group(cid)
        if not groups or groups[-1][0] != group_label:
            groups.append((group_label, [cid]))
        else:
            groups[-1][1].append(cid)

    optgroup_parts: list[str] = []
    for group_label, cids in groups:
        options_html: list[str] = []
        for cid in cids:
            label = _cycle_option_label(
                cid,
                events_by_cycle.get(cid, []),
                is_latest=(cid == latest_cid),
            )
            selected_attr = " selected" if cid == current_cycle_id else ""
            options_html.append(
                f'<option value="{href_for(cid)}"{selected_attr}>{html.escape(label)}</option>'
            )
        optgroup_parts.append(
            f'<optgroup label="{html.escape(group_label, quote=True)}">{"".join(options_html)}</optgroup>'
        )

    select_html = (
        '<select id="cycle-select" class="cycle-select" aria-label="サイクル選択" '
        'onchange="if(this.value)location.href=this.value">'
        f'{"".join(optgroup_parts)}'
        "</select>"
    )
    latest_btn = (
        f'<a href="{href_for(latest_cid)}" class="cycle-btn cycle-btn-latest">最新へ</a>'
        if current_cycle_id != latest_cid
        else ""
    )

    return (
        '<nav class="cycle-nav" aria-label="サイクル切替">\n'
        '    <label for="cycle-select" class="cycle-nav-label">サイクル切替</label>\n'
        f'    <div class="cycle-controls">{prev_btn}{select_html}{next_btn}{latest_btn}</div>\n'
        "  </nav>"
    )


def _render_dashboard_document(
    current_events: list[dict[str, Any]],
    prev_events: list[dict[str, Any]],
    history_events: list[dict[str, Any]],
    *,
    project_name: str,
    cycle_nav_html: str,
    page_title: str,
    cycle_label: str,
) -> str:
    """Render a self-contained Teal & Slate HTML burndown dashboard document."""
    latest = current_events[-1] if current_events else None
    svg_chart = _build_burndown_svg(current_events, prev_events)

    has_5h = any(ev.get("gemini_5h_pct") is not None for ev in current_events)
    has_claude = any(
        ev.get("claude_weekly_pct") is not None or ev.get("claude_5h_pct") is not None
        for ev in current_events
    )
    recent_history = history_events[-30:]
    show_history_5h = any(ev.get("gemini_5h_pct") is not None for ev in recent_history)

    if latest:
        pace_status = str(latest.get("pace_status", "on_track"))
        status_label = PACE_LABELS_JA.get(pace_status, pace_status)
        badge_cls = "badge-warn" if pace_status == "warning" else (
            "badge-surplus" if pace_status == "surplus" else "badge-ok"
        )
        last_ts = html.escape(str(latest.get("timestamp", "--")))
        branch = html.escape(str(latest.get("git_branch", "unknown")))
        reset_target = html.escape(str(latest.get("gemini_weekly_reset", "--")))

        gw = latest.get("gemini_weekly_pct")
        ideal = latest.get("ideal_remaining_pct")
        diff = latest.get("pace_diff_pt")
        rem_days = latest.get("remaining_days")
        g5 = latest.get("gemini_5h_pct")
        g5_reset = html.escape(str(latest.get("gemini_5h_reset") or "--"))
        cw = latest.get("claude_weekly_pct")
        c5 = latest.get("claude_5h_pct")

        gw_text = f"{gw}%" if gw is not None else "--"
        ideal_text = f"{ideal}%" if ideal is not None else "--"
        diff_text = f"{float(diff):+0.1f}pt" if diff is not None else "--"
        rem_text = f"残 {rem_days} 日" if rem_days is not None else "--"
        g5_text = f"{g5}%" if g5 is not None else "--"
        cw_text = f"{cw}%" if cw is not None else "--"
        c5_text = f"{c5}%" if c5 is not None else "--"
        total_consumed = (100 - int(gw)) if gw is not None else 0
    else:
        status_label = "未計測"
        badge_cls = "badge-ok"
        last_ts = "--"
        branch = "--"
        reset_target = "--"
        gw_text = "--"
        ideal_text = "--"
        diff_text = "--"
        rem_text = "--"
        g5_text = "--"
        g5_reset = "--"
        cw_text = "--"
        c5_text = "--"
        total_consumed = 0

    scope_sums = {"in_repo": 0, "automation": 0, "external": 0}
    other_consumed = 0
    grouped: dict[tuple[str, str], dict[str, int]] = {}
    for ev in current_events:
        sc = str(ev.get("scope", "manual"))
        br = str(ev.get("git_branch", "unknown"))
        dw = int(ev.get("delta_weekly", 0) or 0)
        if sc in scope_sums:
            scope_sums[sc] += dw
        elif dw > 0:
            other_consumed += dw
        bucket = grouped.setdefault((br, sc), {"delta": 0, "count": 0})
        bucket["delta"] += dw
        bucket["count"] += 1

    scope_breakdown_parts = [
        f"本リポ内(in_repo): {scope_sums['in_repo']}%",
        f"自動化(automation): {scope_sums['automation']}%",
        f"外部(external): {scope_sums['external']}%",
    ]
    if other_consumed:
        scope_breakdown_parts.append(f"その他: {other_consumed}%")
    scope_breakdown_text = " / ".join(scope_breakdown_parts)

    summary_rows: list[str] = []
    for (br, sc), stats in sorted(
        grouped.items(),
        key=lambda item: (-item[1]["delta"], item[0][0], item[0][1]),
    ):
        color = _scope_color(sc)
        summary_rows.append(
            "<tr>"
            f"<td><code>{html.escape(br)}</code></td>"
            f'<td><span class="dot" style="background:{color}"></span>{html.escape(sc)}</td>'
            f'<td class="num">{stats["delta"]}%</td>'
            f'<td class="num">{stats["count"]}</td>'
            "</tr>"
        )
    if not summary_rows:
        summary_rows.append('<tr><td colspan="4" class="empty">今週期の計測データはまだありません。</td></tr>')

    history_rows: list[str] = []
    for ev in reversed(recent_history):
        sc = str(ev.get("scope", "manual"))
        color = _scope_color(sc)
        diff_v = ev.get("pace_diff_pt")
        diff_s = f"{float(diff_v):+0.1f}pt" if diff_v is not None else "--"
        dw_v = int(ev.get("delta_weekly", 0) or 0)
        gw_v = ev.get("gemini_weekly_pct")
        gw_cell = f"{gw_v}%" if gw_v is not None else "--"
        h5_cell = ""
        if show_history_5h:
            h5_v = ev.get("gemini_5h_pct")
            h5_str = f"{h5_v}%" if h5_v is not None else "--"
            h5_cell = f'<td class="num">{h5_str}</td>'
        history_rows.append(
            "<tr>"
            f"<td>{html.escape(str(ev.get('timestamp', '')))}</td>"
            f"<td>{html.escape(str(ev.get('event_type', '')))}</td>"
            f'<td><span class="dot" style="background:{color}"></span>{html.escape(sc)}</td>'
            f"<td><code>{html.escape(str(ev.get('git_branch', 'unknown')))}</code></td>"
            f'<td class="num">{gw_cell}</td>'
            f'<td class="num">{dw_v:+d}%</td>'
            f"{h5_cell}"
            f'<td class="num">{diff_s}</td>'
            f"<td>{html.escape(str(ev.get('model_name', '') or '--'))}</td>"
            "</tr>"
        )
    if not history_rows:
        colspan = 9 if show_history_5h else 8
        history_rows.append(f'<tr><td colspan="{colspan}" class="empty">履歴はまだありません。</td></tr>')

    kpi_cards = [
        (
            '    <div class="card">\n'
            '      <h2>Gemini Weekly Remaining</h2>\n'
            f'      <div class="kpi-main">{gw_text}</div>\n'
            f'      <div class="kpi-sub">理想残量: {ideal_text} / 差分: <strong>{diff_text}</strong></div>\n'
            '    </div>'
        )
    ]
    if has_5h:
        kpi_cards.append(
            '    <div class="card">\n'
            '      <h2>Gemini 5h Limit</h2>\n'
            f'      <div class="kpi-main">{g5_text}</div>\n'
            f'      <div class="kpi-sub">リセット: {g5_reset}</div>\n'
            '    </div>'
        )
    if has_claude:
        kpi_cards.append(
            '    <div class="card">\n'
            '      <h2>Claude &amp; GPT Buffer</h2>\n'
            f'      <div class="kpi-main">{cw_text}</div>\n'
            f'      <div class="kpi-sub">5h Limit Remaining: {c5_text}</div>\n'
            '    </div>'
        )
    kpi_cards.append(
        '    <div class="card">\n'
        '      <h2>今週期の内訳</h2>\n'
        f'      <div class="kpi-main">消費 {total_consumed}%</div>\n'
        '      <div class="kpi-sub">\n'
        f'        {html.escape(scope_breakdown_text)}\n'
        '      </div>\n'
        '    </div>'
    )
    kpi_cards_html = "\n".join(kpi_cards)
    history_5h_th = '<th class="num">5h</th>' if show_history_5h else ""

    cycle_meta = (
        f"<span>サイクル: <strong>{html.escape(cycle_label)}</strong></span>"
        if cycle_label
        else ""
    )
    nav_block = f"\n  {cycle_nav_html}" if cycle_nav_html else ""
    escaped_project = html.escape(project_name)

    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
<style>
:root {{
  --bg: #f5f7f8; --surface: #ffffff; --fg: #16212a; --muted: #55646f; --line: #d5dde2;
  --accent: #0a6a74; --accent-soft: #dcefef; --warn: #a8480a; --warn-soft: #fbe9db;
  --font-display: "Zen Kaku Gothic New", "Hiragino Sans", "Yu Gothic", sans-serif;
  --font-body: "Noto Sans JP", "Hiragino Sans", "Yu Gothic", "Meiryo", sans-serif;
  color-scheme: light;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0f171d; --surface: #17222b; --fg: #e6edf1; --muted: #98a8b3; --line: #2c3b46;
    --accent: #5cc4cc; --accent-soft: #15353a; --warn: #f0a164; --warn-soft: #3a2616;
    color-scheme: dark;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; background: var(--bg); color: var(--fg);
  font-family: var(--font-body); font-size: 14px; line-height: 1.6;
  padding: 24px 16px 48px;
}}
.wrap {{ max-width: 1024px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }}
header {{
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  padding: 20px 24px; display: flex; flex-wrap: wrap; justify-content: space-between;
  align-items: center; gap: 12px;
}}
.eyebrow {{ font-size: 12px; color: var(--muted); letter-spacing: .05em; text-transform: uppercase; }}
h1 {{ font-family: var(--font-display); font-size: 22px; margin: 2px 0 6px; }}
.meta-row {{ display: flex; flex-wrap: wrap; gap: 14px; color: var(--muted); font-size: 13px; }}
.cycle-nav {{
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  padding: 10px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
}}
.cycle-nav-label {{ font-size: 12px; color: var(--muted); font-weight: 600; white-space: nowrap; }}
.cycle-controls {{
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px; flex: 1 1 auto;
}}
.cycle-btn {{
  display: inline-flex; align-items: center; padding: 5px 11px; border-radius: 8px;
  font-size: 12px; font-weight: 600; text-decoration: none; color: var(--fg);
  border: 1px solid var(--line); background: var(--bg); white-space: nowrap;
}}
.cycle-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
.cycle-btn.disabled {{
  color: var(--muted); opacity: 0.45; cursor: default; pointer-events: none;
}}
.cycle-btn-latest {{
  background: var(--accent-soft); border-color: var(--accent); color: var(--accent);
}}
.cycle-select {{
  font-family: var(--font-body); font-size: 12px; font-weight: 600;
  color: var(--fg); background: var(--bg); border: 1px solid var(--line);
  border-radius: 8px; padding: 5px 10px; min-width: 240px; max-width: 100%;
  cursor: pointer;
}}
.cycle-select:focus {{ outline: 2px solid var(--accent); outline-offset: 1px; border-color: var(--accent); }}
.badge {{
  display: inline-block; padding: 6px 12px; border-radius: 999px; font-weight: 700; font-size: 13px;
}}
.badge-surplus {{ background: var(--accent-soft); color: var(--accent); }}
.badge-ok {{ background: var(--accent-soft); color: var(--fg); }}
.badge-warn {{ background: var(--warn-soft); color: var(--warn); }}
.kpi-grid {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px;
}}
.card {{
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px;
}}
.card h2 {{ font-size: 13px; color: var(--muted); margin: 0 0 8px; font-weight: 600; }}
.kpi-main {{ font-size: 26px; font-weight: 800; line-height: 1.2; color: var(--fg); }}
.kpi-sub {{ margin-top: 6px; font-size: 12px; color: var(--muted); }}
.section-title {{ font-family: var(--font-display); font-size: 16px; margin: 0 0 12px; }}
.burndown-svg {{ display: block; width: 100%; height: auto; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; }}
th {{ color: var(--muted); font-weight: 600; font-size: 12px; }}
td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }}
.table-wrap {{ overflow-x: auto; }}
.empty {{ color: var(--muted); text-align: center; padding: 16px; }}
code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="eyebrow">{escaped_project} / Local Quota Telemetry</div>
      <h1>{escaped_project} Token Burndown</h1>
      <div class="meta-row">
        {cycle_meta}
        <span>最終更新: <strong>{last_ts}</strong></span>
        <span>ブランチ: <code>{branch}</code></span>
        <span>リセット予定: <strong>{reset_target}</strong> ({rem_text})</span>
      </div>
    </div>
    <div class="badge {badge_cls}">{html.escape(status_label)}</div>
  </header>{nav_block}

  <section class="kpi-grid">
{kpi_cards_html}
  </section>

  <section class="card">
    <h2 class="section-title">7日バーンダウンチャート</h2>
    {svg_chart}
  </section>

  <section class="card">
    <h2 class="section-title">今週期のブランチ別・スコープ別消費サマリー</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>git_branch</th><th>scope</th><th class="num">合計 delta_weekly</th><th class="num">イベント数</th></tr>
        </thead>
        <tbody>
          {"".join(summary_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2 class="section-title">直近イベント履歴（最新30件）</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>timestamp</th><th>event_type</th><th>scope</th><th>git_branch</th>
            <th class="num">Weekly</th><th class="num">delta</th>{history_5h_th}
            <th class="num">pace_diff</th><th>model</th>
          </tr>
        </thead>
        <tbody>
          {"".join(history_rows)}
        </tbody>
      </table>
    </div>
  </section>
</div>
</body>
</html>
"""


def render_burndown_html(
    events: list[dict[str, Any]],
    html_path: Path,
    project_name: Optional[str] = None,
) -> None:
    """Render latest burndown HTML and per-cycle archive HTML files atomically."""
    resolved_project = resolve_project_name(REPO_DIR, project_name)
    events_by_cycle: dict[str, list[dict[str, Any]]] = {}
    for ev in events:
        cid = _safe_cycle_id(ev.get("cycle_id", ""), ev.get("gemini_weekly_reset", ""))
        if not cid:
            continue
        events_by_cycle.setdefault(cid, []).append(ev)

    ordered_cycles = sorted(events_by_cycle.keys())
    if not ordered_cycles:
        doc = _render_dashboard_document(
            [],
            [],
            [],
            project_name=resolved_project,
            cycle_nav_html="",
            page_title=f"{resolved_project} Token Burndown",
            cycle_label="",
        )
        _write_text_atomic(html_path, doc)
        return

    archive_dir = html_path.parent / html_path.stem
    latest_name = html_path.name
    archive_dir_name = html_path.stem
    latest_cid = ordered_cycles[-1]

    for idx, cid in enumerate(ordered_cycles):
        cycle_events = events_by_cycle[cid]
        prev_events = events_by_cycle[ordered_cycles[idx - 1]] if idx > 0 else []
        cycle_nav_html = _build_cycle_nav(
            ordered_cycles,
            events_by_cycle,
            current_cycle_id=cid,
            latest_name=latest_name,
            archive_dir_name=archive_dir_name,
            is_archive=True,
        )
        cycle_label = f"{cid} (最新)" if cid == latest_cid else f"{cid} (アーカイブ)"
        archive_doc = _render_dashboard_document(
            cycle_events,
            prev_events,
            cycle_events[-30:],
            project_name=resolved_project,
            cycle_nav_html=cycle_nav_html,
            page_title=f"{resolved_project} Token Burndown ({cid})",
            cycle_label=cycle_label,
        )
        _write_text_atomic(archive_dir / f"{cid}.html", archive_doc)

    latest_events = events_by_cycle[latest_cid]
    prev_latest_events = events_by_cycle[ordered_cycles[-2]] if len(ordered_cycles) >= 2 else []
    root_nav_html = _build_cycle_nav(
        ordered_cycles,
        events_by_cycle,
        current_cycle_id=latest_cid,
        latest_name=latest_name,
        archive_dir_name=archive_dir_name,
        is_archive=False,
    )
    root_doc = _render_dashboard_document(
        latest_events,
        prev_latest_events,
        events[-30:],
        project_name=resolved_project,
        cycle_nav_html=root_nav_html,
        page_title=f"{resolved_project} Token Burndown",
        cycle_label=f"{latest_cid} (最新)",
    )
    _write_text_atomic(html_path, root_doc)


def _safe_parse_json_dict(raw: str) -> dict[str, Any]:
    """Parse a JSON string into a dict, returning {} on invalid/non-dict input."""
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def parse_sprint_backlog_summary(repo_dir: Path) -> dict[str, Any]:
    """Extract current sprint summary and Doing items from docs/SPRINT_BACKLOG.md."""
    backlog_path = repo_dir / "docs" / "SPRINT_BACKLOG.md"
    try:
        content = backlog_path.read_text(encoding="utf-8")
    except OSError:
        return {}

    summary: dict[str, Any] = {}
    doing_items: list[str] = []
    in_doing = False

    for line in content.splitlines():
        stripped = line.strip()

        if in_doing:
            if stripped.startswith("### ") or stripped.startswith("## ") or stripped.startswith("---"):
                in_doing = False
            elif stripped.startswith("- "):
                cleaned = re.sub(r"^\s*-\s+", "", stripped).replace("**", "").replace("`", "").strip()
                if cleaned and len(doing_items) < 5:
                    doing_items.append(cleaned)
                continue

        if stripped.startswith("## 1. 現在のスプリント:"):
            title = stripped.split("## 1. 現在のスプリント:", 1)[1].strip()
            if title:
                summary["sprint_title"] = title
        elif stripped.startswith("- **期間**:"):
            period = stripped.split("- **期間**:", 1)[1].replace("`", "").strip()
            if period:
                summary["period"] = period
                m_date = re.search(r"[〜~]\s*(\d{4}-\d{2}-\d{2})", period)
                if m_date:
                    summary["sprint_end_date"] = m_date.group(1)
                    m_time = re.search(r"(\d{2}:\d{2})", period[m_date.end():])
                    summary["sprint_end_time"] = m_time.group(1) if m_time else "06:57"
        elif stripped.startswith("- **Sprint Goal**:"):
            goal = stripped.split("- **Sprint Goal**:", 1)[1].strip()
            if goal:
                summary["sprint_goal"] = goal
        elif stripped == "### Doing" or stripped.startswith("### Doing "):
            in_doing = True

    if doing_items:
        summary["doing_items"] = doing_items

    return summary if summary else {}


def detect_new_sprint_due(
    backlog: dict[str, Any],
    usage: Optional[dict[str, Any]],
    now_jst: Optional[datetime] = None,
) -> bool:
    """Return True if the current sprint end has passed or weekly reset advanced beyond it."""
    end_date = backlog.get("sprint_end_date")
    if not end_date:
        return False

    if isinstance(usage, dict) and usage.get("gemini_weekly_reset"):
        if str(usage["gemini_weekly_reset"])[:10] > str(end_date):
            return True

    end_time = str(backlog.get("sprint_end_time") or "06:57")
    try:
        end_dt = datetime.strptime(f"{end_date} {end_time}", "%Y-%m-%d %H:%M").replace(tzinfo=JST)
    except ValueError:
        return False

    return _normalize_jst(now_jst) >= end_dt


def handle_session_start(
    jsonl_path: Path,
    html_path: Path,
    repo_dir: Path,
    stdin_text: Optional[str] = None,
    usage_fetcher: Callable[[], Optional[str]] = fetch_agy_usage,
    now_jst: Optional[datetime] = None,
    project_name: Optional[str] = None,
) -> dict[str, Any]:
    """Handle Antigravity SessionStart hook (fail-open, camelCase injectSteps)."""
    try:
        resolved_project = resolve_project_name(repo_dir, project_name)
        raw_in = sys.stdin.read() if stdin_text is None else stdin_text
        payload = _safe_parse_json_dict(raw_in)
        rec = record_snapshot(
            event_type="session_start",
            payload=payload,
            jsonl_path=jsonl_path,
            html_path=html_path,
            repo_dir=repo_dir,
            usage_fetcher=usage_fetcher,
            now_jst=now_jst,
            project_name=resolved_project,
        )
        backlog = parse_sprint_backlog_summary(repo_dir)
        if rec is None and not backlog:
            return {}

        new_sprint_due = detect_new_sprint_due(backlog, rec, now_jst=now_jst)
        model_parts: list[str] = []
        md_lines: list[str] = []

        if rec is not None:
            status_ja = PACE_LABELS_JA.get(str(rec["pace_status"]), str(rec["pace_status"]))
            branch = rec.get("git_branch") or get_git_branch(repo_dir)
            w = rec["gemini_weekly_pct"]
            ideal = rec["ideal_remaining_pct"]
            diff = float(rec["pace_diff_pt"])
            reset = rec["gemini_weekly_reset"]
            h5 = rec.get("gemini_5h_pct")
            cw_val = rec.get("claude_weekly_pct")
            model_line = (
                f"[Token Burndown] Gemini Weekly: {w}%（理想 {ideal}% / {diff:+0.1f}pt "
                f"{status_ja}・リセット {reset}）"
            )
            md_line = (
                f"- **トークン残枠**: Gemini Weekly **{w}%**（理想 {ideal}% / {diff:+0.1f}pt "
                f"{status_ja}・リセット {reset}）"
            )
            if h5 is not None:
                model_line += f" | 5h: {h5}%"
                md_line += f"｜5h **{h5}%**"
            if cw_val is not None:
                model_line += f" | Claude/GPT: {cw_val}%"
                md_line += f"｜Claude/GPT **{cw_val}%**"
            model_line += f" | Branch: {branch}"
            model_parts.append(model_line)
            md_lines.append(md_line)

        sprint_title = backlog.get("sprint_title")
        sprint_goal = backlog.get("sprint_goal")
        period = backlog.get("period")
        if sprint_title:
            model_parts.append(f"Sprint: {sprint_title}")
            if period:
                md_lines.append(f"- **スプリント**: {sprint_title}（{period}）")
            else:
                md_lines.append(f"- **スプリント**: {sprint_title}")
        if sprint_goal:
            model_parts.append(f"Goal: {sprint_goal}")
            md_lines.append(f"- **Goal**: {sprint_goal}")

        doing_items = backlog.get("doing_items")
        if doing_items:
            md_lines.append("- **進行中**: " + " / ".join(doing_items[:3]))

        if new_sprint_due:
            model_parts.append(
                "NEW_SPRINT_DUE=true（前週スプリント期間終了済み。親セッションならレビュー→レトロ→次週計画を能動的に提案）"
            )
            md_lines.append(
                "> 🆕 **新しい週次サイクルに入りました** — そのまま話しかければ、親エージェントがスプリントレビュー・レトロ・次週計画を案内します。"
            )

        user_md = f"**{resolved_project} 現在地**\n" + "\n".join(md_lines)
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": " | ".join(model_parts),
                        "metadata": {"user_markdown": user_md},
                    }
                }
            ]
        }
    except Exception:
        return {}


def handle_stop_async(
    jsonl_path: Path,
    html_path: Path,
    repo_dir: Path,
    stdin_text: Optional[str] = None,
    project_name: Optional[str] = None,
) -> dict[str, Any]:
    """Spawn detached background worker for Stop hook and return allow immediately."""
    try:
        raw_in = sys.stdin.read() if stdin_text is None else stdin_text
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--hook",
            "stop",
            "--worker",
            "--payload-json",
            raw_in,
            "--jsonl",
            str(jsonl_path),
            "--html",
            str(html_path),
            "--repo-dir",
            str(repo_dir),
        ]
        if project_name:
            cmd.extend(["--project-name", project_name])
        subprocess.Popen(
            cmd,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    return {"decision": "allow"}


def build_arg_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(description="Antigravity token burndown tracker")
    parser.add_argument("--hook", choices=["session_start", "stop"], default=None)
    parser.add_argument("--async", dest="is_async", action="store_true")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--payload-json", default="")
    parser.add_argument("--manual", action="store_true")
    parser.add_argument("--event", default=None)
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML)
    parser.add_argument("--repo-dir", type=Path, default=REPO_DIR)
    parser.add_argument("--project-name", default=None)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint."""
    args = build_arg_parser().parse_args(argv)
    resolved_project = resolve_project_name(args.repo_dir, args.project_name)

    if args.hook == "session_start":
        out = handle_session_start(
            args.jsonl,
            args.html,
            args.repo_dir,
            project_name=resolved_project,
        )
        print(json.dumps(out, ensure_ascii=False))
        return 0

    if args.hook == "stop":
        if args.is_async and not args.worker:
            out = handle_stop_async(
                args.jsonl,
                args.html,
                args.repo_dir,
                project_name=resolved_project,
            )
            print(json.dumps(out, ensure_ascii=False))
            return 0
        try:
            raw_payload = args.payload_json if args.worker else sys.stdin.read()
            payload = _safe_parse_json_dict(raw_payload)
            record_snapshot(
                event_type="stop",
                payload=payload,
                jsonl_path=args.jsonl,
                html_path=args.html,
                repo_dir=args.repo_dir,
                project_name=resolved_project,
            )
        except Exception:
            pass
        if not args.worker:
            print(json.dumps({"decision": "allow"}, ensure_ascii=False))
        return 0

    if args.render_only:
        events = load_events(args.jsonl)
        render_burndown_html(events, args.html, project_name=resolved_project)
        print(f"Rendered {len(events)} events -> {args.html}")
        return 0

    event_type = args.event or "manual"
    rec = record_snapshot(
        event_type=event_type,
        jsonl_path=args.jsonl,
        html_path=args.html,
        repo_dir=args.repo_dir,
        project_name=resolved_project,
    )
    if rec is None:
        print("agy usage could not be fetched or parsed.", file=sys.stderr)
        return 1 if args.strict else 0

    status_ja = PACE_LABELS_JA.get(str(rec["pace_status"]), str(rec["pace_status"]))
    print(
        f"[{rec['scope']}] Gemini Weekly {rec['gemini_weekly_pct']}% "
        f"(ideal {rec['ideal_remaining_pct']}%, diff {float(rec['pace_diff_pt']):+0.1f}pt {status_ja}) "
        f"-> {args.html}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
