"""Generate N LinkedIn post options with image cards into one HTML page."""

from datetime import datetime, timezone
from pathlib import Path
import json
import os
import random
import sys

try:
    from .draft import (
        NEWS_SYSTEM_PROMPT, TOPIC_SYSTEM_PROMPT,
        generate_text, load_feeds, load_topics,
    )
    from .common import APIError
    from .feeds import collect_fresh_articles
    from .render import THEMES, render_page
except ImportError:
    from draft import (
        NEWS_SYSTEM_PROMPT, TOPIC_SYSTEM_PROMPT,
        generate_text, load_feeds, load_topics,
    )
    from common import APIError
    from feeds import collect_fresh_articles
    from render import THEMES, render_page

JSON_INSTRUCTIONS = (
    " You write about DevOps, AIOps and cloud. Respond with only a JSON object "
    'with keys: "post" (the post text as described above), "theme" (one of '
    + ", ".join(THEMES)
    + '), "image_title" (a punchy headline of at most 8 words) and '
    '"image_points" (exactly 3 takeaways from the post, at most 7 words each).'
)
ANGLES = [
    "a practical how-to",
    "a common mistake and how to avoid it",
    "a lesson learned from a production incident",
    "a short checklist",
    "a contrarian but defensible take",
]


def parse_response(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("model response is not a JSON object")
    text, title, points = data.get("post"), data.get("image_title"), data.get("image_points")
    if not isinstance(text, str) or not text.strip() or not isinstance(title, str):
        raise ValueError("model response is missing post or image_title")
    if not isinstance(points, list) or not all(isinstance(p, str) for p in points):
        raise ValueError("model response has invalid image_points")
    theme = data.get("theme") if data.get("theme") in THEMES else "devops"
    return {
        "theme": theme,
        "text": text.strip()[:2900],
        "image": {"title": title.strip()[:80], "points": [p.strip()[:60] for p in points[:3]]},
    }


def plan_jobs(count, topic_override, topics, articles):
    if topic_override:
        return [
            ("topic", f"Topic: {topic_override}\nAngle: {ANGLES[i % len(ANGLES)]}", topic_override, None)
            for i in range(count)
        ]
    news = [
        ("news", f"Article title: {a.title}\nSource: {a.feed_host}\nSummary: {a.summary}", a.title, a.link)
        for a in articles[: count // 2]
    ]
    picked = random.sample(topics, min(count - len(news), len(topics)))
    return news + [("topic", f"Topic: {t}", t, None) for t in picked]


def main():
    token = os.environ.get("AI_API_KEY", "").strip()
    endpoint = os.environ.get("AI_ENDPOINT", "").strip()
    model = os.environ.get("MODEL", "").strip()
    if not token or not model or not endpoint.startswith("https://"):
        print("AI_API_KEY secret, MODEL variable and an https:// AI_ENDPOINT variable are required", file=sys.stderr)
        return 1
    count = int(os.environ.get("COUNT") or 5)
    if not 1 <= count <= 10:
        print("COUNT must be between 1 and 10", file=sys.stderr)
        return 1
    topic_override = (os.environ.get("TOPIC") or "").strip()[:200]
    articles = [] if topic_override else collect_fresh_articles(load_feeds())

    posts = []
    for kind, prompt, topic, source in plan_jobs(count, topic_override, load_topics(), articles):
        system = (NEWS_SYSTEM_PROMPT if kind == "news" else TOPIC_SYSTEM_PROMPT) + JSON_INSTRUCTIONS
        try:
            post = parse_response(generate_text(system, prompt, token, model=model, url=endpoint))
        except APIError as exc:
            print(f"Warning: skipping '{topic[:60]}': {exc}: {exc.body[:300]}", file=sys.stderr)
            continue
        except Exception as exc:
            print(f"Warning: skipping '{topic[:60]}': {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        posts.append({**post, "kind": kind, "topic": topic, "source": source})
    if not posts:
        print("No posts were generated", file=sys.stderr)
        return 1

    out = Path(os.environ.get("OUTPUT_DIR") or "site")
    out.mkdir(parents=True, exist_ok=True)
    data = {
        "author": os.environ.get("AUTHOR_NAME") or "Rakesh Kumar",
        "role": os.environ.get("AUTHOR_ROLE") or "Lead DevOps & Cloud Architect",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "posts": posts,
    }
    (out / "posts.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    html = render_page(posts, data["author"], data["role"], data["generated_at"])
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"Wrote {len(posts)} post options to {out / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
