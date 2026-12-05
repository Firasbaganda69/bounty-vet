"""Pure scoring logic for a GitHub bounty issue.

No network here: everything takes plain data so the rules are unit-testable and
the CLI can run against fixtures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

AGGREGATOR_RE = re.compile(r"bounty[-_ ]?(scout|hunter|watch|digest|alerts?)|digest", re.I)
HONEYPOT_RE = re.compile(r"trap|honeypot|benchmark|datasets?-?only", re.I)
ESCROW_RE = re.compile(r"algora|opire|polar\.sh|bountysource|gitcoin|escrow|usdc|stripe", re.I)
MONEY_RE = re.compile(r"(?:US)?\$\s?([0-9][0-9,]*(?:\.[0-9]+)?)")
AI_BAN_RE = re.compile(
    r"(no|not?|don'?t)\s+(accept|allow|accepting)?\s*(ai[- ]?generated|ai[- ]written|llm|chatgpt)",
    re.I,
)
AI_RULES_RE = re.compile(r"ai[- ]?(generated|assisted|assistance|written)|llm|chatgpt|copilot", re.I)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass
class Facts:
    url: str
    owner: str
    repo: str
    number: int
    title: str
    state: str
    body: str
    created_at: str
    updated_at: str
    labels: list[str]
    claimed_pulls: int = 0
    repo_stars: int = 0
    repo_created_at: str = ""
    repo_archived: bool = False
    repo_description: str = ""
    readme_text: str = ""
    contributing_text: str = ""


@dataclass
class Signal:
    key: str
    points: int
    detail: str


@dataclass
class Assessment:
    score: int = 0
    verdict: str = "SKIP"
    reward_usd: float | None = None
    age_days: float = 0.0
    signals: list[Signal] = field(default_factory=list)
    hard_stops: list[str] = field(default_factory=list)

    def add(self, key: str, points: int, detail: str) -> None:
        self.signals.append(Signal(key, points, detail))
        self.score += points


def parse_reward(body: str, labels: list[str]) -> float | None:
    text = " ".join([body or "", " ".join(labels or [])])
    amounts = []
    for m in MONEY_RE.finditer(text):
        try:
            amounts.append(float(m.group(1).replace(",", "")))
        except ValueError:
            continue
    return max(amounts) if amounts else None


def detect_ai_policy(*texts: str) -> str:
    blob = "\n".join(t for t in texts if t)
    if not blob:
        return "unknown"
    if AI_BAN_RE.search(blob):
        return "ban"
    if AI_RULES_RE.search(blob):
        return "rules"
    return "none"


def assess(f: Facts, now: datetime | None = None) -> Assessment:
    now = now or now_utc()
    a = Assessment()
    a.reward_usd = parse_reward(f.body, f.labels)

    try:
        a.age_days = (now - parse_iso(f.created_at)).total_seconds() / 86400
    except ValueError:
        a.age_days = 9999.0

    # --- hard stops -------------------------------------------------------
    if f.state != "open":
        a.hard_stops.append(f"issue is {f.state}, not open")
    if f.repo_archived:
        a.hard_stops.append("repository is archived")
    if HONEYPOT_RE.search(f.repo) or HONEYPOT_RE.search(f.repo_description or ""):
        a.hard_stops.append("repository looks like a bot-trap/benchmark, not payable work")
    if AGGREGATOR_RE.search(f.repo) or AGGREGATOR_RE.search(f.title):
        a.hard_stops.append("this is an aggregator/digest post, not a bounty")

    # --- freshness --------------------------------------------------------
    if a.age_days <= 2:
        a.add("freshness", 25, "posted within 2 days: the farming waves have not arrived yet")
    elif a.age_days <= 7:
        a.add("freshness", 18, "posted within a week")
    elif a.age_days <= 14:
        a.add("freshness", 10, "posted within two weeks")
    elif a.age_days <= 30:
        a.add("freshness", 4, "posted within a month")
    elif a.age_days <= 90:
        a.add("freshness", -10, "over a month old: likely already contested")
    else:
        a.add("freshness", -25, "stale: over three months old")

    # --- competition ------------------------------------------------------
    if f.claimed_pulls == 0:
        a.add("competition", 20, "no claiming pull request found")
    elif f.claimed_pulls <= 2:
        a.add("competition", 10, f"{f.claimed_pulls} claiming PR(s)")
    elif f.claimed_pulls <= 9:
        a.add("competition", 0, f"{f.claimed_pulls} claiming PRs: crowded")
    else:
        a.add("competition", -20, f"{f.claimed_pulls} claiming PRs: heavily farmed")

    # --- payout -----------------------------------------------------------
    if ESCROW_RE.search(f.body or ""):
        a.add("payout", 15, "escrow/payout rail named in the issue")
    else:
        a.add("payout", -5, "no escrow or payout rail named: who pays is unclear")

    if a.reward_usd is None:
        a.add("reward", 0, "no dollar amount stated")
    elif a.reward_usd >= 100:
        a.add("reward", 12, f"${a.reward_usd:,.0f} stated")
    elif a.reward_usd >= 50:
        a.add("reward", 8, f"${a.reward_usd:,.0f} stated")
    elif a.reward_usd >= 20:
        a.add("reward", 3, f"${a.reward_usd:,.0f} stated")
    else:
        a.add("reward", -8, f"only ${a.reward_usd:,.0f} stated")

    # --- repo health ------------------------------------------------------
    if f.repo_stars >= 500:
        a.add("repo", 10, f"{f.repo_stars} stars: established project")
    elif f.repo_stars >= 50:
        a.add("repo", 6, f"{f.repo_stars} stars")
    elif f.repo_stars >= 10:
        a.add("repo", 3, f"{f.repo_stars} stars")
    else:
        a.add("repo", 0, f"{f.repo_stars} stars: young or unknown project")

    if f.repo_created_at:
        try:
            repo_age = (now - parse_iso(f.repo_created_at)).days
            if repo_age < 14:
                a.add("repo_age", -12, f"repository is only {repo_age} days old")
        except ValueError:
            pass

    # --- rules ------------------------------------------------------------
    policy = detect_ai_policy(f.contributing_text, f.readme_text, f.body)
    if policy == "ban":
        a.add("ai_policy", -25, "repo rules appear to ban AI-generated work")
    elif policy == "rules":
        a.add("ai_policy", -5, "repo mentions AI rules: read them before submitting")
    else:
        a.add("ai_policy", 0, "no AI policy found: ask before submitting")

    if len((f.body or "").strip()) < 40:
        a.add("detail", -10, "issue body is nearly empty: scope is unclear")

    a.score = max(0, min(100, a.score))
    if a.hard_stops:
        a.verdict = "SKIP"
    elif a.score >= 70:
        a.verdict = "GO"
    elif a.score >= 40:
        a.verdict = "WATCH"
    else:
        a.verdict = "SKIP"
    return a
