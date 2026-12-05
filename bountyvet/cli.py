"""Command line interface for bounty-vet."""

from __future__ import annotations

import argparse
import json
import sys
import time

from .api import GitHubClient, parse_issue_url
from .scoring import Assessment, Facts, assess

VERDICT_LINE = {
    "GO": "GO      - fresh, uncontested, payout rail named. Claim it now.",
    "WATCH": "WATCH   - worth watching; check the rules and the competition first.",
    "SKIP": "SKIP    - not worth your time. Stop here.",
}


def _read_optional(client: GitHubClient, owner: str, repo: str, branch: str, path: str) -> str:
    text = client.raw_file(owner, repo, branch, path)
    if text is None:
        return ""
    return text[:20000]


def build_facts(client: GitHubClient, url: str) -> Facts:
    owner, repo, number = parse_issue_url(url)
    issue = client.issue(owner, repo, number)
    repository = client.repository(owner, repo)
    branch = repository.get("default_branch") or "main"
    return Facts(
        url=url,
        owner=owner,
        repo=repo,
        number=number,
        title=issue.get("title", ""),
        state=issue.get("state", "unknown"),
        body=issue.get("body") or "",
        created_at=issue.get("created_at", ""),
        updated_at=issue.get("updated_at", ""),
        labels=[l["name"] for l in issue.get("labels", [])],
        claimed_pulls=client.claiming_pulls(owner, repo, number),
        repo_stars=int(repository.get("stargazers_count") or 0),
        repo_created_at=repository.get("created_at", ""),
        repo_archived=bool(repository.get("archived")),
        repo_description=repository.get("description") or "",
        readme_text=_read_optional(client, owner, repo, branch, "README.md"),
        contributing_text=_read_optional(client, owner, repo, branch, "CONTRIBUTING.md"),
    )


def render_text(f: Facts, a: Assessment) -> str:
    lines = [
        f"{f.owner}/{f.repo}#{f.number}  {f.title}",
        f"score {a.score:3d}/100   verdict {a.verdict}   age {a.age_days:.1f}d"
        f"   reward {'$%.0f' % a.reward_usd if a.reward_usd else 'unstated'}",
        "-" * 78,
    ]
    for s in a.signals:
        sign = "+" if s.points > 0 else ("-" if s.points < 0 else " ")
        lines.append(f" {sign}{abs(s.points):>3d}  {s.key:<12} {s.detail}")
    lines.append("-" * 78)
    for stop in a.hard_stops:
        lines.append(f" HARD STOP  {stop}")
    lines.append(" " + VERDICT_LINE[a.verdict])
    return "\n".join(lines)


def render_markdown(results: list[tuple[Facts, Assessment]]) -> str:
    out = [
        "| score | verdict | age | reward | competition | issue |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for f, a in results:
        reward = f"${a.reward_usd:,.0f}" if a.reward_usd else "-"
        out.append(
            f"| {a.score} | {a.verdict} | {a.age_days:.1f}d | {reward} |"
            f" {f.claimed_pulls} PR | [{f.owner}/{f.repo}#{f.number}]({f.url}) |"
        )
    return "\n".join(out)


def cmd_score(args: argparse.Namespace) -> int:
    client = GitHubClient(token=args.token)
    try:
        facts = build_facts(client, args.url)
    except (LookupError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    assessment = assess(facts)
    if args.json:
        print(
            json.dumps(
                {
                    "url": facts.url,
                    "score": assessment.score,
                    "verdict": assessment.verdict,
                    "reward_usd": assessment.reward_usd,
                    "age_days": round(assessment.age_days, 1),
                    "hard_stops": assessment.hard_stops,
                    "signals": [s.__dict__ for s in assessment.signals],
                },
                indent=2,
            )
        )
    else:
        print(render_text(facts, assessment))
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    client = GitHubClient(token=args.token)
    try:
        found = client.search_issues(args.query, per_page=max(args.limit * 3, 10))
    except (LookupError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    results: list[tuple[Facts, Assessment]] = []
    for item in found.get("items", [])[: args.limit]:
        url = item.get("html_url", "")
        try:
            facts = build_facts(client, url)
        except (LookupError, RuntimeError, ValueError) as e:
            print(f"skip {url}: {e}", file=sys.stderr)
            continue
        results.append((facts, assess(facts)))
        time.sleep(1)
    if not results:
        print("no issues scored", file=sys.stderr)
        return 1
    results.sort(key=lambda pair: pair[1].score, reverse=True)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "url": f.url,
                        "score": a.score,
                        "verdict": a.verdict,
                        "reward_usd": a.reward_usd,
                        "age_days": round(a.age_days, 1),
                    }
                    for f, a in results
                ],
                indent=2,
            )
        )
    else:
        print(render_markdown(results))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bountyvet",
        description="Score a GitHub bounty before you spend an hour on it.",
    )
    p.add_argument("--token", help="GitHub token (default: GITHUB_TOKEN env var)")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("score", help="score one issue URL")
    s.add_argument("url", help="https://github.com/owner/repo/issues/123")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_score)

    sc = sub.add_parser("scan", help="search and rank several issues")
    sc.add_argument("query", help="GitHub issue search query, e.g. 'label:bounty state:open'")
    sc.add_argument("-n", "--limit", type=int, default=5)
    sc.add_argument("--json", action="store_true")
    sc.set_defaults(func=cmd_scan)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))
