import contextlib
import io
import os
from datetime import date
from unittest import TestCase
from unittest.mock import patch

from scripts import draft


class DraftTests(TestCase):
    def test_topic_rotation_and_override(self):
        topics = ["first", "second", "third"]
        current_date = date(2024, 1, 1)
        expected = topics[current_date.toordinal() % len(topics)]
        self.assertEqual(draft.select_topic(topics, current_date), expected)
        self.assertEqual(
            draft.select_topic(topics, current_date, override="  custom  "),
            "custom",
        )

    def test_topics_ignore_comments_and_blank_lines(self):
        with patch("scripts.draft.Path.read_text") as read_text:
            read_text.return_value = " first \n\n # ignored\nsecond\n"
            self.assertEqual(
                draft.load_topics(path="unused"),
                ["first", "second"],
            )

    def test_mode_rotation_and_override(self):
        self.assertEqual(draft.select_mode(current_date=date(2024, 1, 1)), "news")
        self.assertEqual(draft.select_mode(current_date=date(2024, 1, 2)), "topic")
        self.assertEqual(draft.select_mode("topic", date(2024, 1, 1)), "topic")
        self.assertEqual(draft.select_mode("news", date(2024, 1, 2)), "news")
        self.assertEqual(draft.select_mode("auto", date(2024, 1, 1)), "news")
        with self.assertRaisesRegex(ValueError, "MODE"):
            draft.select_mode("invalid", date(2024, 1, 1))

    def test_generate_text_sends_models_request(self):
        response = {
            "choices": [{"message": {"content": "  A useful draft.  "}}],
        }
        with patch("scripts.draft.request_json", return_value=(200, response, {})) as request:
            result = draft.generate_text("system prompt", "user prompt", "token")
        self.assertEqual(result, "A useful draft.")
        args, kwargs = request.call_args
        self.assertEqual(args[:2], ("POST", draft.MODELS_URL))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer token")
        self.assertEqual(
            kwargs["body"],
            {
                "model": "openai/gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": "system prompt"},
                    {"role": "user", "content": "user prompt"},
                ],
                "temperature": 0.8,
            },
        )

    def test_issue_body_markers_and_warning(self):
        body = draft.create_issue_body(
            "An editable post",
            token_expires_at="2024-01-08",
            current_date=date(2024, 1, 1),
        )
        self.assertIn("<!-- POST:START -->\nAn editable post\n<!-- POST:END -->", body)
        self.assertIn("comment `/approve` to publish or `/reject` to discard.", body)
        self.assertIn("expires on 2024-01-08", body)
        payload = draft.create_issue_payload(
            "A post",
            "Terraform state",
            date(2024, 1, 1),
        )
        self.assertEqual(
            payload["title"],
            "LinkedIn draft – 2024-01-01: Terraform state",
        )
        self.assertEqual(payload["labels"], ["linkedin-draft"])

    def test_news_draft_prompt_and_source_link(self):
        article = type(
            "Article",
            (),
            {
                "title": "New Kubernetes feature",
                "feed_host": "example.com",
                "summary": "A concise summary.",
                "link": "https://example.com/post_name#section",
            },
        )()
        with patch(
            "scripts.draft.generate_text",
            return_value="This is a post.\n#DevOps",
        ) as generate:
            result = draft.draft_for_article(article, "token", "test-model")
        self.assertEqual(
            result,
            "This is a post.\n#DevOps\n\nSource: https://example.com/post_name#section",
        )
        self.assertEqual(generate.call_args.args[0], draft.NEWS_SYSTEM_PROMPT)
        self.assertEqual(
            generate.call_args.args[1],
            "Article title: New Kubernetes feature\n"
            "Source: example.com\n"
            "Summary: A concise summary.",
        )

    def test_news_fallback_notes_issue_footer(self):
        env = {
            "GITHUB_TOKEN": "fake-token",
            "GITHUB_REPOSITORY": "owner/repo",
            "MODE": "news",
            "TOPIC": "override topic",
        }
        with (
            patch.dict(os.environ, env, clear=True),
            patch("scripts.draft.load_topics", return_value=["topic"]),
            patch("scripts.draft.load_feeds", return_value=[]),
            patch("scripts.draft.collect_fresh_articles", return_value=[]),
            patch("scripts.draft.list_draft_issues", return_value=[]),
            patch("scripts.draft.draft_for_topic", return_value="topic post"),
            patch("scripts.draft.ensure_draft_label"),
            patch("scripts.draft.create_issue") as create_issue,
        ):
            result = draft.main([])
        self.assertEqual(result, 0)
        self.assertEqual(create_issue.call_args.args[2]["title"].split(": ")[1], "override topic")
        self.assertIn(
            "fallback: no fresh article",
            create_issue.call_args.args[2]["body"],
        )

    def test_dry_run_prints_draft_without_creating_issue(self):
        env = {
            "GITHUB_TOKEN": "fake-token",
            "GITHUB_REPOSITORY": "owner/repo",
            "MODE": "topic",
        }
        output = io.StringIO()
        with (
            patch.dict(os.environ, env, clear=True),
            patch("scripts.draft.load_topics", return_value=["topic"]),
            patch("scripts.draft.draft_for_topic", return_value="draft text"),
            patch("scripts.draft.create_issue") as create_issue,
            contextlib.redirect_stdout(output),
        ):
            self.assertEqual(draft.main(["--dry-run"]), 0)
        self.assertEqual(output.getvalue().strip(), "draft text")
        create_issue.assert_not_called()
