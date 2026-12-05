import unittest
from datetime import datetime, timedelta, timezone

from bountyvet.scoring import (
    Facts,
    assess,
    detect_ai_policy,
    parse_reward,
)

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def iso(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def facts(**over) -> Facts:
    base = dict(
        url="https://github.com/acme/tool/issues/7",
        owner="acme",
        repo="tool",
        number=7,
        title="Crash when parsing empty CSV",
        state="open",
        body="Fixing this pays via Opire escrow. Reward: $200. Steps to reproduce inside.",
        created_at=iso(1),
        updated_at=iso(0.5),
        labels=["bounty"],
        claimed_pulls=0,
        repo_stars=420,
        repo_created_at=iso(900),
        repo_archived=False,
        repo_description="A CSV parser",
        readme_text="# tool\nA CSV parser.",
        contributing_text="PRs welcome. Please run the tests.",
    )
    base.update(over)
    return Facts(**base)


class RewardTests(unittest.TestCase):
    def test_picks_largest_amount(self):
        self.assertEqual(parse_reward("$50 for triage, $300 on merge", []), 300.0)

    def test_reads_labels(self):
        self.assertEqual(parse_reward("bounty", ["$75"]), 75.0)

    def test_none_when_absent(self):
        self.assertIsNone(parse_reward("no money here", ["bug"]))


class AiPolicyTests(unittest.TestCase):
    def test_ban(self):
        self.assertEqual(
            detect_ai_policy("We do not accept AI-generated pull requests"), "ban"
        )

    def test_rules(self):
        self.assertEqual(detect_ai_policy("Disclose any AI assistance in the PR body"), "rules")

    def test_none(self):
        self.assertEqual(detect_ai_policy("Just send a patch"), "none")


class AssessTests(unittest.TestCase):
    def test_good_bounty_is_go(self):
        a = assess(facts(), now=NOW)
        self.assertEqual(a.hard_stops, [])
        self.assertEqual(a.verdict, "GO")
        self.assertGreaterEqual(a.score, 70)
        self.assertEqual(a.reward_usd, 200.0)

    def test_honeypot_repo_is_skip(self):
        a = assess(facts(repo="oss-bot-trap-benchmark"), now=NOW)
        self.assertEqual(a.verdict, "SKIP")
        self.assertTrue(a.hard_stops)

    def test_digest_post_is_skip(self):
        a = assess(facts(title="Bounty Alert: 16 new opportunities found"), now=NOW)
        self.assertEqual(a.verdict, "SKIP")

    def test_closed_issue_is_skip(self):
        a = assess(facts(state="closed"), now=NOW)
        self.assertEqual(a.verdict, "SKIP")

    def test_stale_and_farmed_scores_low(self):
        a = assess(facts(created_at=iso(200), claimed_pulls=40, body="bounty"), now=NOW)
        self.assertEqual(a.verdict, "SKIP")
        self.assertLess(a.score, 40)

    def test_ai_ban_blocks_good_bounty(self):
        a = assess(facts(contributing_text="We do not accept AI-generated code."), now=NOW)
        self.assertNotEqual(a.verdict, "GO")

    def test_small_reward_and_new_repo_is_watch_or_skip(self):
        a = assess(
            facts(body="quick fix, $5", repo_stars=2, repo_created_at=iso(3), claimed_pulls=3),
            now=NOW,
        )
        self.assertIn(a.verdict, {"WATCH", "SKIP"})
        self.assertLess(a.score, 70)

    def test_score_is_clamped(self):
        a = assess(
            facts(
                body="Opire escrow $5000",
                repo_stars=5000,
                created_at=iso(0.1),
                claimed_pulls=0,
            ),
            now=NOW,
        )
        self.assertLessEqual(a.score, 100)
        self.assertGreaterEqual(a.score, 0)


if __name__ == "__main__":
    unittest.main()
