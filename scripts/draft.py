"""Generate a LinkedIn post draft and open a GitHub issue for approval."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import argparse
import json
import os
import sys
from urllib.parse import urlencode, urlsplit

try:
    from .common import APIError, github_headers, request_json
    from .feeds import choose_unused_article, collect_fresh_articles
except ImportError:
    from common import APIError, github_headers, request_json
    from feeds import choose_unused_article, collect_fresh_articles


MODELS_URL = "https://models.github.ai/inference/chat/completions"
GITHUB_API = "https://api.github.com"
DEFAULT_MODEL = "openai/gpt-4o-mini"
LABEL_NAME = "linkedin-draft"
TOPIC_SYSTEM_PROMPT = (
    "You are a senior DevOps engineer writing a short LinkedIn post in first "
    "person. Write one practical, specific insight that a working engineer "
    "can apply this week. Structure: a one-line hook, 3-5 short lines or "
    "bullets with concrete detail (commands, config names, metrics, or a "
    "real-world pitfall), and a closing question to invite comments. 120-220 "
    "words. Plain text only: no markdown headings, no bold, no code fences. "
    "Avoid buzzwords, hype, and emojis except at most one. Do not invent "
    "statistics, company names, or personal anecdotes. End with 3-5 relevant "
    "hashtags on the last line."
)
NEWS_SYSTEM_PROMPT = (
    "You are a senior DevOps engineer writing a short LinkedIn post in first "
    "person about a recent article. Summarize the key point in your own words "
    "(never copy sentences from the article), then add your practical take: "
    "why it matters for working engineers and one concrete thing to try or "
    "watch out for. End with a question to invite comments. 120-220 words. "
    "Plain text only: no markdown headings, no bold, no code fences. Avoid "
    "buzzwords, hype, and emojis except at most one. Do not invent facts "
    "beyond the provided title and summary; if details are unclear, stay "
    "general. Do not include the URL; it will be appended. End with 3-5 "
    "relevant hashtags on the last line."
)


def utc_today():
    return datetime.now(timezone.utc).date()


def load_lines(path):
    return [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def load_topics(path=None):
    path = path or Path(__file__).resolve().parent.parent / "topics.txt"
    topics = load_lines(path)
    if not topics:
        raise ValueError("topics.txt has no usable topics")
    return topics


def load_feeds(path=None):
    path = path or Path(__file__).resolve().parent.parent / "feeds.txt"
    return load_lines(path)


def select_topic(topics, current_date=None, override=None):
    override = (override or "").strip()
    if override:
        return override
    if not topics:
        raise ValueError("At least one topic is required")
    current_date = current_date or utc_today()
    return topics[current_date.toordinal() % len(topics)]


def select_mode(override=None, current_date=None):
    override = (override or "").strip().lower()
    if override in {"news", "topic"}:
        return override
    if override not in {"", "auto"}:
        raise ValueError("MODE must be 'news', 'topic', or 'auto'")
    current_date = current_date or utc_today()
    return "news" if current_date.toordinal() % 2 == 0 else "topic"


def generate_text(system_prompt, user_prompt, token, model=DEFAULT_MODEL, url=MODELS_URL):
    # Azure OpenAI / AI Foundry keys go in "api-key"; OpenAI-compatible APIs use a bearer token.
    if (urlsplit(url).hostname or "").endswith(".azure.com"):
        auth = {"api-key": token}
    else:
        auth = {"Authorization": f"Bearer {token}"}
    _, response, _ = request_json(
        "POST",
        url,
        headers={**auth, "Content-Type": "application/json"},
        body={
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.8,
        },
    )
    try:
        text = response["choices"][0]["message"]["content"].strip()
    except (TypeError, KeyError, IndexError, AttributeError):
        raise ValueError("GitHub Models returned no draft text") from None
    if not text:
        raise ValueError("GitHub Models returned an empty draft")
    return text


def create_issue_body(text, token_expires_at=None, current_date=None, footer_note=None):
    body = (
        "<!-- POST:START -->\n"
        f"{text.strip()}\n"
        "<!-- POST:END -->\n\n"
        "---\n"
        "Edit the text between the markers if you want, then comment "
        "`/approve` to publish or `/reject` to discard."
    )
    if footer_note:
        body += f"\n\n{footer_note}"
    if token_expires_at:
        expires = date.fromisoformat(token_expires_at)
        current_date = current_date or utc_today()
        if expires <= current_date + timedelta(days=7):
            body += (
                "\n\nWarning: LinkedIn access token expires on "
                f"{expires.isoformat()} — renew it soon."
            )
    return body


def create_issue_payload(text, topic, current_date, token_expires_at=None):
    return {
        "title": f"LinkedIn draft – {current_date.isoformat()}: {topic}",
        "labels": [LABEL_NAME],
        "body": create_issue_body(
            text,
            token_expires_at=token_expires_at,
            current_date=current_date,
        ),
    }


def _repo_url(repository, endpoint):
    return f"{GITHUB_API}/repos/{repository}/{endpoint}"


def ensure_draft_label(token, repository):
    try:
        request_json(
            "POST",
            _repo_url(repository, "labels"),
            headers=github_headers(token),
            body={
                "name": LABEL_NAME,
                "color": "1d76db",
                "description": "LinkedIn post awaiting approval",
            },
        )
    except APIError as exc:
        if exc.status != 422:
            raise


def create_issue(token, repository, payload):
    _, issue, _ = request_json(
        "POST",
        _repo_url(repository, "issues"),
        headers=github_headers(token),
        body=payload,
    )
    return issue


def list_draft_issues(token, repository):
    query = urlencode(
        {
            "labels": LABEL_NAME,
            "state": "all",
            "per_page": 100,
            "sort": "created",
            "direction": "desc",
        }
    )
    _, issues, _ = request_json(
        "GET",
        f"{_repo_url(repository, 'issues')}?{query}",
        headers=github_headers(token),
    )
    if not isinstance(issues, list):
        raise ValueError("GitHub returned an invalid issues list")
    return issues


def draft_for_topic(topic, token, model):
    return generate_text(
        TOPIC_SYSTEM_PROMPT,
        f"Topic: {topic}",
        token,
        model=model,
    )


def draft_for_article(article, token, model):
    text = generate_text(
        NEWS_SYSTEM_PROMPT,
        (
            f"Article title: {article.title}\n"
            f"Source: {article.feed_host}\n"
            f"Summary: {article.summary}"
        ),
        token,
        model=model,
    )
    return f"{text}\n\nSource: {article.link}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        token = os.environ.get("GITHUB_TOKEN", "")
        if not token:
            raise ValueError("GITHUB_TOKEN is required")
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        if not repository:
            raise ValueError("GITHUB_REPOSITORY is required")
        current_date = utc_today()
        mode = select_mode(os.environ.get("MODE"), current_date)
        topics = load_topics()
        model = os.environ.get("MODEL") or DEFAULT_MODEL
        fallback_note = None

        if mode == "news":
            feeds = load_feeds()
            articles = collect_fresh_articles(feeds)
            issues = list_draft_issues(token, repository)
            article = choose_unused_article(articles, issues)
        else:
            article = None

        if mode == "news" and article is not None:
            post_text = draft_for_article(article, token, model)
            title = (
                f"LinkedIn draft – {current_date.isoformat()} (news): "
                f"{article.title[:80]}"
            )
        else:
            if mode == "news":
                fallback_note = "fallback: no fresh article"
            topic = select_topic(
                topics,
                current_date=current_date,
                override=os.environ.get("TOPIC"),
            )
            post_text = draft_for_topic(topic, token, model)
            title = f"LinkedIn draft – {current_date.isoformat()}: {topic}"

        if args.dry_run:
            print(post_text)
            return 0

        payload = {
            "title": title,
            "labels": [LABEL_NAME],
            "body": create_issue_body(
                post_text,
                token_expires_at=os.environ.get("LINKEDIN_TOKEN_EXPIRES_AT"),
                current_date=current_date,
                footer_note=fallback_note,
            ),
        }
        ensure_draft_label(token, repository)
        issue = create_issue(token, repository, payload)
        issue_url = issue.get("html_url") if isinstance(issue, dict) else None
        print(f"Created LinkedIn draft issue: {issue_url or 'success'}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
