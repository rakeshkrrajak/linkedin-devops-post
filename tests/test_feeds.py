from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from scripts.feeds import (
    FeedItem,
    choose_unused_article,
    collect_fresh_articles,
    fetch_feed,
    parse_feed,
)


RSS_FIXTURE = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><item>
  <title>RSS &amp; DevOps</title>
  <link>https://example.com/rss</link>
  <pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate>
  <description>&lt;p&gt;Build &lt;b&gt;reliably&lt;/b&gt; &amp;amp; safely&lt;/p&gt;</description>
</item></channel></rss>"""

ATOM_FIXTURE = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><entry>
  <title>Atom platform news</title>
  <link rel="self" href="https://example.com/self"/>
  <link rel="alternate" href="https://example.com/article"/>
  <published>2024-01-02T10:00:00Z</published>
  <summary type="html">&lt;p&gt;A &lt;em&gt;useful&lt;/em&gt; update&lt;/p&gt;</summary>
</entry></feed>"""


class FeedTests(TestCase):
    def test_parse_rss_item_and_strip_html(self):
        items = parse_feed(RSS_FIXTURE, "https://example.com/feed.xml")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "RSS & DevOps")
        self.assertEqual(items[0].link, "https://example.com/rss")
        self.assertEqual(
            items[0].published,
            datetime(2024, 1, 1, 10, tzinfo=timezone.utc),
        )
        self.assertEqual(items[0].summary, "Build reliably & safely")

    def test_parse_atom_prefers_alternate_link(self):
        items = parse_feed(ATOM_FIXTURE, "https://example.com/atom.xml")
        self.assertEqual(items[0].link, "https://example.com/article")
        self.assertEqual(items[0].summary, "A useful update")
        self.assertEqual(items[0].feed_host, "example.com")

    def test_fetch_feed_uses_timeout_and_user_agent(self):
        response = BytesIO(RSS_FIXTURE)
        with patch("scripts.feeds.urllib.request.urlopen", return_value=response) as urlopen:
            items = fetch_feed("https://example.com/feed.xml")
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.get_header("User-agent"),
            "linkedin-devops-poster/1.0",
        )
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 15)
        self.assertEqual(items[0].title, "RSS & DevOps")

    def test_bad_feed_does_not_stop_remaining_feeds(self):
        now = datetime(2024, 1, 2, tzinfo=timezone.utc)
        article = FeedItem(
            "Fresh", "https://example.com/fresh", now, "summary", "example.com"
        )

        def fetcher(url):
            if url.endswith("bad"):
                raise ValueError("invalid XML")
            return [article]

        with patch("scripts.feeds.sys.stderr") as stderr:
            result = collect_fresh_articles(
                ["https://example.com/bad", "https://example.com/good"],
                now=now,
                fetcher=fetcher,
            )
        self.assertEqual(result, [article])
        stderr.write.assert_called()

    def test_72_hour_filter_and_undated_fallback(self):
        now = datetime(2024, 1, 4, 12, tzinfo=timezone.utc)
        fresh = FeedItem(
            "Fresh",
            "https://example.com/fresh",
            now - timedelta(hours=48),
            "",
            "example.com",
        )
        stale = FeedItem(
            "Stale",
            "https://example.com/stale",
            now - timedelta(hours=73),
            "",
            "example.com",
        )
        undated = FeedItem(
            "Undated",
            "https://example.com/undated",
            None,
            "",
            "example.com",
        )
        fetcher = lambda _url: [stale, undated, fresh]
        self.assertEqual(
            collect_fresh_articles(["feed"], now=now, fetcher=fetcher),
            [fresh],
        )
        self.assertEqual(
            collect_fresh_articles(
                ["feed"],
                now=now,
                fetcher=lambda _url: [stale, undated],
            ),
            [undated],
        )

    def test_issue_body_deduplication_selects_newest_unused(self):
        newest = FeedItem(
            "New",
            "https://example.com/new",
            datetime(2024, 1, 2, tzinfo=timezone.utc),
            "",
            "example.com",
        )
        older = FeedItem(
            "Old",
            "https://example.com/old",
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            "",
            "example.com",
        )
        issues = [
            {"body": "<!-- POST:START -->\nSource: https://example.com/new"},
        ]
        self.assertIs(choose_unused_article([newest, older], issues), older)
        self.assertIsNone(choose_unused_article([newest], issues))
