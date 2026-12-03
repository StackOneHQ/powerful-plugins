#!/usr/bin/env python3
"""Mine local Claude Code (~/.claude) and Pi (~/.pi/agent/sessions) history into a unified Wrapped stats JSON.

Usage:
  python3 collect_stats.py [--year 2026] [--claude-dir ~/.claude] [--pi-dir ~/.pi/agent/sessions] [--out stats.json]

Reads local files only. Prompt text is summarised, never copied wholesale.
"""
import argparse, collections, datetime as dt, glob, json, os, re, sys

C = collections.Counter
STOP = set(
    "the a an to and of in for is it this that on with be i you me my we can we're it's i'm "
    "are do not at as so if or but what how from by have just all should there its your will make use".split()
)
IGNORED_SLASH = {"/usage", "/rate-limit-options"}


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


def from_epoch_ms(ms):
    try:
        return dt.datetime.fromtimestamp(ms / 1000).astimezone() if isinstance(ms, (int, float)) else None
    except (OverflowError, OSError, ValueError):
        return None


def proj_name(cwd):
    return os.path.basename((cwd or "").rstrip("/")) or "unknown"


def compute_style(prompts):
    texts = [t for _, t in prompts if not t.startswith("/")]
    words = [w.lower() for t in texts for w in re.findall(r"[A-Za-z']+", t)]
    top_words = [w for w, _ in C(w for w in words if w not in STOP and 2 < len(w) <= 20).most_common(25)]
    def count(rx): return sum(1 for t in texts if re.search(rx, t, re.I))
    lens = sorted(len(t) for t in texts) or [0]
    # Only keep repeated short alphabetic phrases (count >= 3) so one-off secrets/tokens never leak.
    short_counts = C(
        t.strip().lower() for t in texts
        if 1 <= len(t.strip()) <= 12 and re.fullmatch(r"[A-Za-z '?!]+", t.strip())
    )
    shortest_safe = [(k, v) for k, v in short_counts.most_common(6) if v >= 3]
    return {
        "prompts_typed": len(texts),
        "avg_prompt_chars": round(sum(lens) / len(lens)),
        "median_prompt_chars": lens[len(lens) // 2],
        "longest_prompt_chars": lens[-1],
        "one_word_prompts": sum(1 for t in texts if len(t.split()) == 1),
        "please": count(r"\bplease\b|\bpls\b|\bplz\b"),
        "thanks": count(r"\bthank|\bthanks\b|\bty\b|\bcheers\b"),
        "sorry": count(r"\bsorry\b"),
        "swears": count(r"\b(fuck|shit|damn|wtf|ffs|bloody|crap|hell)\b"),
        "question_marks": count(r"\?"),
        "exclamations": count(r"!"),
        "all_caps_shouts": sum(1 for t in texts if re.search(r"\b[A-Z]{4,}\b", t)),
        "no_wait_stop": count(r"^(no|nope|wait|stop|hold on|actually)\b"),
        "still_broken": count(r"still (not|doesn|broken|fail|the same)|doesn't work|not working"),
        "emoji": sum(1 for t in texts if re.search("[\U0001F300-\U0001FAFF]", t)),
        "lol": count(r"\b(lol|lmao|haha)\b"),
        "top_words": top_words,
        "shortest_prompts": shortest_safe,
    }


def collect_claude(claude_dir, year_str):
    if not os.path.isdir(claude_dir):
        return None
    tok = C(); models = C(); tools = C(); skills = C(); slash = C(); projects = C()
    agents = C(); hours = C(); weekdays = C(); days = C(); mcp_servers = C()
    sessions = {}; seen_msg = set(); transcript_days = set(); cost = {}; titles = {}
    lines_added = lines_removed = interrupts = subagent_files = errors = filtered_spam = 0
    years = tuple(str(int(year_str) + d) for d in (-1, 0, 1))

    for f in glob.glob(os.path.join(claude_dir, "projects", "**", "*.jsonl"), recursive=True):
        is_sub = "/subagents/" in f
        if is_sub:
            subagent_files += 1
        try:
            fh = open(f, encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in fh:
            # Cheap prefilter before parsing. The timestamp sits after the message body, so search
            # the whole line, and accept the neighbouring years: a UTC timestamp on 31 December or
            # 1 January can fall in the requested year in the user's local time.
            if not any(y in line for y in years) and '"cost-state"' not in line[:60] and '"ai-title"' not in line[:60]:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("type"); sid = d.get("sessionId")
            if t == "cost-state":
                # cost-state lines carry startTime (epoch ms), not timestamp. Keep a record we
                # cannot date rather than drop the whole year's cost.
                when = parse_ts(d.get("timestamp", "")) or from_epoch_ms(d.get("startTime"))
                if when is None or str(when.year) == year_str:
                    cost[sid] = d
                continue
            if t == "ai-title":
                titles[sid] = d.get("aiTitle"); continue
            if t not in ("user", "assistant"):
                continue
            when = parse_ts(d.get("timestamp", ""))
            if not when or str(when.year) != year_str:
                continue
            msg = d.get("message") or {}
            if t == "assistant":
                key = (msg.get("id"), d.get("requestId"))
                for c in (msg.get("content") or []) if isinstance(msg.get("content"), list) else []:
                    if not isinstance(c, dict) or c.get("type") != "tool_use":
                        continue
                    n = c.get("name", "?"); inp = c.get("input") or {}
                    if n.startswith("mcp__"):
                        srv = n.split("__")[1]
                        mcp_servers[srv] += 1
                        n = "mcp:" + srv
                    tools[n] += 1
                    if n == "Skill" and inp.get("skill"):
                        skills[inp["skill"]] += 1
                    if n in ("Agent", "Task"):
                        agents[inp.get("subagent_type") or "general-purpose"] += 1
                if key in seen_msg or not msg.get("usage"):
                    continue
                seen_msg.add(key)
                u = msg["usage"]
                for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
                    tok[k] += u.get(k) or 0
                m = msg.get("model") or "?"
                if not m.startswith("<"):
                    models[m] += 1
                continue
            if is_sub or d.get("isSidechain"):
                continue
            content = msg.get("content")
            if isinstance(content, list):
                if any(isinstance(c, dict) and c.get("type") == "text" and "[Request interrupted by user" in c.get("text", "") for c in content):
                    interrupts += 1
                if any(isinstance(c, dict) and c.get("type") == "tool_result" and c.get("is_error") for c in content):
                    errors += 1
                continue
            if not isinstance(content, str) or (d.get("origin") or {}).get("kind", "human") != "human" or content.startswith("<"):
                continue
            s = sessions.setdefault(sid, {"first": when, "last": when, "project": proj_name(d.get("cwd", "")), "prompts": 0})
            s["first"] = min(s["first"], when); s["last"] = max(s["last"], when); s["prompts"] += 1
            projects[s["project"]] += 1
            hours[when.hour] += 1; weekdays[when.strftime("%A")] += 1; days[when.date().isoformat()] += 1
            transcript_days.add(when.date().isoformat())

    prompts = []
    hist_sessions = C(); hist_projects = C(); h_hours = C(); h_weekdays = C(); h_days = C()
    hist = os.path.join(claude_dir, "history.jsonl")
    if os.path.exists(hist):
        for line in open(hist, encoding="utf-8", errors="ignore"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            w = dt.datetime.fromtimestamp(d.get("timestamp", 0) / 1000)
            if str(w.year) != year_str:
                continue
            txt = (d.get("display") or "").strip()
            if not txt:
                continue
            if txt.startswith("/") and txt.split()[0] in IGNORED_SLASH:
                filtered_spam += 1
                continue
            if txt.startswith("/"):
                slash[txt.split()[0]] += 1
            prompts.append((w, txt))
            hist_sessions[d.get("sessionId")] += 1
            hist_projects[proj_name(d.get("project", ""))] += 1
            h_hours[w.hour] += 1; h_weekdays[w.strftime("%A")] += 1; h_days[w.date().isoformat()] += 1

    if h_days:
        hours, weekdays, days, projects = h_hours, h_weekdays, h_days, hist_projects

    backfill = 0; backfill_models = C()
    sc = os.path.join(claude_dir, "stats-cache.json")
    oldest = min(transcript_days, default="9999")
    try:
        with open(sc, encoding="utf-8") as fh:
            rows = json.load(fh).get("dailyModelTokens", [])
    except (OSError, ValueError, AttributeError):
        rows = []  # missing, mid-write or a newer format: skip the backfill
    for row in rows if isinstance(rows, list) else []:
        date = row.get("date") if isinstance(row, dict) else None
        by_model = row.get("tokensByModel") if isinstance(row, dict) else None
        if isinstance(date, str) and isinstance(by_model, dict) and date.startswith(year_str) and date < oldest:
            for m, n in by_model.items():
                if isinstance(n, (int, float)):
                    backfill += n; backfill_models[m] += n

    for c in cost.values():
        lines_added += c.get("totalLinesAdded") or 0
        lines_removed += c.get("totalLinesRemoved") or 0
    total_cost = sum((c.get("totalCostUSD") or 0) for c in cost.values())

    if not prompts and not seen_msg:
        return None
    busiest_day = days.most_common(1)[0] if days else None
    months = C(d[:7] for d in days.elements())
    return {
        "totals": {
            "sessions": max(len(sessions), len(hist_sessions)),
            "prompts": len(prompts) or sum(s["prompts"] for s in sessions.values()),
            "filtered_automation_hits": filtered_spam,
            "active_days": len(days),
            "assistant_messages": len(seen_msg),
            "tool_calls": sum(tools.values()),
            "subagents_spawned": sum(agents.values()),
            "interrupts": interrupts,
            "tool_errors": errors,
            "lines_added": lines_added,
            "lines_removed": lines_removed,
            "cost_usd_estimate": round(total_cost, 2),
        },
        "tokens": {**tok, "backfilled": backfill, "total": sum(tok.values()) + backfill,
                   "fresh": tok["input_tokens"] + tok["output_tokens"] + tok["cache_creation_input_tokens"] + backfill,
                   "transcripts_since": oldest if oldest != "9999" else None},
        "models": models.most_common(8),
        "backfill_models": backfill_models.most_common(6),
        "top_tools": tools.most_common(12),
        "top_skills": skills.most_common(10),
        "top_slash_commands": slash.most_common(10),
        "top_agents": agents.most_common(8),
        "top_mcp_servers": mcp_servers.most_common(8),
        "top_projects": projects.most_common(8),
        "hours": [hours.get(h, 0) for h in range(24)],
        "weekdays": dict(weekdays),
        "months": dict(sorted(months.items())),
        "busiest_day": {"date": busiest_day[0], "prompts": busiest_day[1]} if busiest_day else None,
        "first_prompt_date": min(prompts)[0].date().isoformat() if prompts else None,
        "style": compute_style(prompts),
        "_raw_prompts": prompts,
    }


def is_synthetic_pi(txt):
    t = txt.strip()
    if not t or t.startswith("<"):
        return True
    return any(t.startswith(p) for p in ("[Background task", "[AgentGraph", "[Agent ", "The user is currently in plan mode"))


def collect_pi(pi_dir, year_str):
    if not os.path.isdir(pi_dir):
        return None
    tok = C(); models = C(); tools = C(); projects = C(); agents = C()
    hours = C(); weekdays = C(); days = C(); mcp_servers = C(); slash = C()
    sessions = {}; session_names = []; prompts = []
    total_cost = 0.0; assistant_msgs = errors = 0

    files = glob.glob(os.path.join(pi_dir, "**", "*.jsonl"), recursive=True)
    for f in files:
        sid = os.path.basename(f); cwd = ""
        try:
            fh = open(f, encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            typ = d.get("type")
            if typ == "session":
                cwd = d.get("cwd", ""); sid = d.get("id") or sid; continue
            when = parse_ts(d.get("timestamp", ""))
            if not when or str(when.year) != year_str:
                continue
            if typ == "session_info" and d.get("name"):
                session_names.append(d["name"]); continue
            if typ != "message":
                continue
            m = d.get("message") or {}; role = m.get("role")
            if role == "assistant":
                assistant_msgs += 1
                model = m.get("model") or "?"
                if model and not model.startswith("<"):
                    models[model] += 1
                u = m.get("usage") or {}
                tok["input_tokens"] += u.get("input") or 0
                tok["output_tokens"] += u.get("output") or 0
                tok["cache_read_input_tokens"] += u.get("cacheRead") or 0
                tok["cache_creation_input_tokens"] += u.get("cacheWrite") or 0
                total_cost += (u.get("cost") or {}).get("total") or 0
                for c in m.get("content") or []:
                    if not isinstance(c, dict) or c.get("type") not in ("toolCall", "tool_use"):
                        continue
                    n = c.get("name", "?"); inp = c.get("arguments") or c.get("input") or {}
                    if n.startswith("mcp__"):
                        parts = n.split("__")
                        if len(parts) >= 2:
                            mcp_servers[parts[1]] += 1
                            n = "mcp:" + parts[1]
                    tools[n] += 1
                    if n in ("Agent", "Task"):
                        agents[inp.get("agent") or inp.get("subagent_type") or "general-purpose"] += 1
                    elif n == "AgentGraph" and inp.get("action") == "run":
                        agents["graph:" + (inp.get("name") or "custom")] += 1
            elif role == "toolResult":
                if m.get("isError"):
                    errors += 1
            elif role == "user":
                content = m.get("content")
                if isinstance(content, list):
                    txt = "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text").strip()
                elif isinstance(content, str):
                    txt = content.strip()
                else:
                    txt = ""
                if is_synthetic_pi(txt):
                    continue
                if txt.startswith("/"):
                    slash[txt.split()[0]] += 1
                prompts.append((when, txt))
                s = sessions.setdefault(sid, {"first": when, "last": when, "project": proj_name(cwd), "prompts": 0})
                s["first"] = min(s["first"], when); s["last"] = max(s["last"], when); s["prompts"] += 1
                projects[s["project"]] += 1
                hours[when.hour] += 1; weekdays[when.strftime("%A")] += 1; days[when.date().isoformat()] += 1

    if not prompts and not assistant_msgs:
        return None
    sess_list = list(sessions.values())
    longest = max(sess_list, key=lambda s: (s["last"] - s["first"]).total_seconds(), default=None)
    busiest_day = days.most_common(1)[0] if days else None
    months = C(d[:7] for d in days.elements())
    return {
        "totals": {
            "sessions": len(sessions),
            "prompts": len(prompts),
            "active_days": len(days),
            "assistant_messages": assistant_msgs,
            "tool_calls": sum(tools.values()),
            "subagents_spawned": sum(agents.values()),
            "tool_errors": errors,
            "cost_usd_estimate": round(total_cost, 2),
        },
        "tokens": {**tok, "total": sum(tok.values()),
                   "fresh": tok["input_tokens"] + tok["output_tokens"] + tok["cache_creation_input_tokens"],
                   "transcripts_since": min(days.keys(), default=None)},
        "models": models.most_common(10),
        "top_tools": tools.most_common(15),
        "top_slash_commands": slash.most_common(10),
        "top_agents": agents.most_common(10),
        "top_mcp_servers": mcp_servers.most_common(8),
        "top_projects": projects.most_common(10),
        "hours": [hours.get(h, 0) for h in range(24)],
        "weekdays": dict(weekdays),
        "months": dict(sorted(months.items())),
        "busiest_day": {"date": busiest_day[0], "prompts": busiest_day[1]} if busiest_day else None,
        "longest_session": {
            "hours": round((longest["last"] - longest["first"]).total_seconds() / 3600, 1),
            "project": longest["project"], "prompts": longest["prompts"], "date": longest["first"].date().isoformat(),
        } if longest else None,
        "first_prompt_date": min(prompts)[0].date().isoformat() if prompts else None,
        "style": compute_style(prompts),
        "_raw_prompts": prompts,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, default=dt.date.today().year)
    p.add_argument("--claude-dir", default=os.path.expanduser("~/.claude"))
    p.add_argument("--pi-dir", default=os.path.expanduser("~/.pi/agent/sessions"))
    p.add_argument("--out", default="-")
    a = p.parse_args()
    Y = str(a.year)

    cl = collect_claude(a.claude_dir, Y)
    pi = collect_pi(a.pi_dir, Y)

    raw_prompts = []
    if cl: raw_prompts.extend(cl.pop("_raw_prompts"))
    if pi: raw_prompts.extend(pi.pop("_raw_prompts"))

    hours = [0] * 24
    weekdays = C()
    months = {}
    for src, key in ((cl, "claude"), (pi, "pi")):
        if not src: continue
        for h in range(24): hours[h] += src["hours"][h]
        for d, n in src["weekdays"].items(): weekdays[d] += n
        for m, n in src["months"].items():
            months.setdefault(m, {"claude": 0, "pi": 0, "total": 0})
            months[m][key] = n; months[m]["total"] += n

    combined = {
        "harnesses_detected": [k for k, v in (("claude-code", cl), ("pi", pi)) if v],
        "prompts": (cl["totals"]["prompts"] if cl else 0) + (pi["totals"]["prompts"] if pi else 0),
        "sessions": (cl["totals"]["sessions"] if cl else 0) + (pi["totals"]["sessions"] if pi else 0),
        "tokens_total": (cl["tokens"]["total"] if cl else 0) + (pi["tokens"]["total"] if pi else 0),
        # headline number: input, output and cache writes; cache reads re-count the same prefix every turn
        "tokens_fresh": (cl["tokens"]["fresh"] if cl else 0) + (pi["tokens"]["fresh"] if pi else 0),
        "subagents_spawned": (cl["totals"]["subagents_spawned"] if cl else 0) + (pi["totals"]["subagents_spawned"] if pi else 0),
        "hours": hours,
        "peak_hour": max(range(24), key=lambda h: hours[h]) if any(hours) else None,
        "weekdays": dict(weekdays),
        "months": dict(sorted(months.items())),
        "style": compute_style(raw_prompts) if raw_prompts else {},
    }

    out = {
        "year": a.year,
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "combined": combined,
        "claude": cl,
        "pi": pi,
    }
    s = json.dumps(out, indent=1, default=str)
    if a.out == "-":
        print(s)
    else:
        out_dir = os.path.dirname(os.path.abspath(a.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(s)
        print(f"wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
