# bounty-vet

[![tests](https://github.com/Firasbaganda69/bounty-vet/actions/workflows/tests.yml/badge.svg)](https://github.com/Firasbaganda69/bounty-vet/actions/workflows/tests.yml)

**Score a GitHub bounty before you spend an hour on it.**

`bounty-vet` is a zero-dependency Python CLI that rates an open GitHub issue on the
things that actually decide whether you get paid: freshness, competition, who pays,
reward size, repo health, and whether the repo's rules ban what you were about to
submit.

```
$ bountyvet score https://github.com/paraspell/xcm-tools/issues/2760
paraspell/xcm-tools#2760  [Bug bounty] SDK Core: Builder().transact(...) crashes
score  41/100   verdict WATCH   age 0.1d   reward unstated
------------------------------------------------------------------------------
 + 25  freshness    posted within 2 days: the farming waves have not arrived yet
 + 20  competition  no claiming pull request found
 -  5  payout       no escrow or payout rail named: who pays is unclear
    0  reward       no dollar amount stated
 +  6  repo         66 stars
 -  5  ai_policy    repo mentions AI rules: read them before submitting
------------------------------------------------------------------------------
 WATCH   - worth watching; check the rules and the competition first.
```

## Why this exists

The public `bounty` label is not a market, it is a queue of stale and synthetic
issues. A read-only sample of the GitHub search API on 2026-12-05 found:

| Observation (live sample) | Number |
|---|---|
| Open issues matching `label:bounty` | 5,397 |
| Open issues matching `label:bounty` created after 2026-10-01 | 1,196 |
| Issues in the sample that were bot digests (`BountyScout`, `bounty-watch`, ...) | 13 / 178 |
| Issues in repos named `*trap*`, `*honeypot*`, `*benchmark*` | 6 / 178 |
| Open issues from Algora's commenter account (`commenter:algora-pbc`) | 32, newest 2026-04-12 |

A large share of what looks like paid work is either already farmed, already
merged, a bot-trap, or paid through a rail the issue never names. Five minutes of
checking beats an hour of coding, and that check is mechanical — so it is a script.

## Install

Python 3.10+ and nothing else (standard library only).

```bash
git clone https://github.com/Firasbaganda69/bounty-vet
cd bounty-vet
python -m bountyvet score https://github.com/owner/repo/issues/123
```

Optional: `export GITHUB_TOKEN=...` to raise the rate limits from 10 search and
60 core requests per hour. The tool works without a token; it is just slower.

## Usage

```bash
# score one issue
python -m bountyvet score https://github.com/owner/repo/issues/123

# machine-readable
python -m bountyvet score https://github.com/owner/repo/issues/123 --json

# rank the results of any GitHub issue search
python -m bountyvet scan 'label:bounty state:open created:>2026-11-01' -n 5

# markdown table, handy for a triage doc
python -m bountyvet scan 'label:"💎 Bounty" state:open' -n 10
```

### Verdicts

| Verdict | Meaning |
|---|---|
| **GO** | fresh, uncontested, payout rail named, reward stated. Claim it now. |
| **WATCH** | plausible but something is missing (usually the payout rail or a recent date). |
| **SKIP** | stale, farmed, closed, archived, a digest post, or a bot-trap. Stop. |

### What the score rewards

| Signal | Effect |
|---|---|
| Posted ≤ 2 days ago | +25 (≤ 7d +18, ≤ 14d +10, > 90d −25) |
| No claiming PR found | +20 (≥ 10 claiming PRs −20) |
| Escrow/payout rail named in the issue | +15; no rail −5 |
| Reward stated | up to +12; under $20 −8 |
| Repo stars | up to +10 |
| Repository younger than 14 days | −12 |
| Repo rules mention AI | −5 (a clear ban −25) |
| Repo named `*trap*`/`*honeypot*`/`*benchmark*` or a digest title | hard stop |
| Closed issue / archived repo | hard stop |

Scores are clamped to 0–100. **GO ≥ 70, WATCH ≥ 40, otherwise SKIP.** A hard stop
always forces SKIP regardless of score.

## Limitations (read these)

- It scores **cues**, not truth. An escrow link in a body is not escrow.
- The competition count is a search for `"claim #N"` PRs; repos that use another
  convention (e.g. `/attempt`) will be undercounted.
- Reward parsing reads `$` amounts from the body and labels. Issues that say
  "see BOUNTIES.md" will score as *unstated*.
- Only GitHub is queried. Platform-hosted bounties (Algora, Opire, Polar) are
  visible only through the issues that link to them.
- It never logs in, never writes to GitHub, and never needs a token beyond a
  read-only one.

## Tests

```bash
python -m unittest discover -s tests -v
```

19 tests cover reward parsing, AI-policy detection, every hard stop, score
clamping, and the HTTP client against a fake transport (no network in tests).

## License

MIT. See [LICENSE](LICENSE).

## Funding

If this saved you an hour, [FUNDING.yml](.github/FUNDING.yml) is where the Owner
of this repository can put a Sponsors or Ko-fi link. It ships as a placeholder on
purpose: no payout details are hard-coded in a public repo.
