import json
import os
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts import generate

REPLY = json.dumps({
    "post": "Hook <b>line</b>\n\n#DevOps #AIOps",
    "theme": "aiops",
    "image_title": "Alerts that matter",
    "image_points": ["One", "Two", "Three", "Four"],
})


class GenerateTests(TestCase):
    def test_parse_response_handles_fences_and_bad_theme(self):
        post = generate.parse_response("```json\n" + REPLY.replace("aiops", "evil") + "\n```")
        self.assertEqual(post["theme"], "devops")
        self.assertEqual(len(post["image"]["points"]), 3)
        with self.assertRaises(ValueError):
            generate.parse_response('{"post": ""}')

    def test_plan_mixes_news_and_topics_or_uses_override(self):
        article = SimpleNamespace(title="T", feed_host="h", summary="s", link="https://x/y")
        jobs = generate.plan_jobs(5, "", ["a", "b", "c", "d"], [article] * 3)
        self.assertEqual([j[0] for j in jobs], ["news", "news", "topic", "topic", "topic"])
        jobs = generate.plan_jobs(5, "FinOps", ["a"], [])
        self.assertEqual(len({j[1] for j in jobs}), 5)

    def test_main_writes_escaped_page(self):
        with tempfile.TemporaryDirectory() as out, patch.dict(
            os.environ, {"AI_API_KEY": "FAKE-KEY", "AI_ENDPOINT": "https://example.openai.azure.com/openai/v1/chat/completions",
             "MODEL": "gpt-4o-mini", "COUNT": "5", "OUTPUT_DIR": out, "TOPIC": ""}
        ), patch.object(generate, "collect_fresh_articles", return_value=[]), patch.object(
            generate, "generate_text", return_value=REPLY
        ):
            self.assertEqual(generate.main(), 0)
            html = open(os.path.join(out, "index.html"), encoding="utf-8").read()
            self.assertEqual(html.count('class="post"'), 5)
            self.assertNotIn("<b>line</b>", html)

    def test_azure_endpoint_uses_api_key_header(self):
        from scripts import draft
        reply = {"choices": [{"message": {"content": "ok"}}]}
        with patch("scripts.draft.request_json", return_value=(200, reply, {})) as req:
            draft.generate_text("s", "u", "FAKE-KEY", url="https://x.openai.azure.com/openai/v1/chat/completions")
        self.assertEqual(req.call_args.kwargs["headers"]["api-key"], "FAKE-KEY")
        self.assertNotIn("Authorization", req.call_args.kwargs["headers"])
