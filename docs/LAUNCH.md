# Launch post (draft) — post once, where it is welcome

## Show HN

**Title:** Show HN: bounty-vet – score a GitHub bounty before you waste an hour

**Body:**

I kept opening "bounty" issues, reading them for 20 minutes, and only then noticing
they were posted in 2024, already had 30 claiming PRs, or were written by a bot that
posts digests.

So I sampled the live GitHub search API: `label:bounty` returns ~5,400 open issues.
Of a 178-issue sample, 13 were automated digest posts and 6 lived in repos with
`trap`, `honeypot` or `benchmark` in the name. Algora's own commenter account has 32
open issues, the newest from April. Opire's front page reports 0 available bounties.

bounty-vet is a small stdlib-only Python CLI that fetches one issue, checks freshness,
claiming PRs, whether the issue names a payer or escrow, the reward, repo health and
the repo's AI policy, then prints a score and a GO / WATCH / SKIP verdict. It also
has a `scan` mode that ranks a whole search query and prints a markdown table.

It scores cues, not truth: an escrow link is not escrow, and repos using `/attempt`
instead of `claim #N` are undercounted. It reads only; it cannot and does not claim
anything for you.

19 unit tests, no dependencies, MIT.

Repo: https://github.com/Firasbaganda69/bounty-vet

---

## r/opensource (optional, different wording — do not paste the same text)

"I built a tiny CLI that triages GitHub bounty issues so I stop reading stale ones.
Feedback welcome, especially on the scoring weights."

Rules to respect: no cross-posting the same text, no vote manipulation, read each
subreddit's self-promotion rules first.
