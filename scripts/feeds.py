"""Fetch and parse RSS/Atom feeds using only the Python standard library."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlparse


FEED_USER_AGENT = "linkedin-devops-poster/1.0"
FEED_TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class FeedItem:
    title: str
    link: str
    published: datetime | None
    summary: str
    feed_host: str


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def strip_html(value):
    parser = _TextExtractor()
    try:
        parser.feed(value or "")
        parser.close()
        text = " ".join(parser.parts)
    except Exception:
        text = value or ""
    return re.sub(r"\s+", " ", text).strip()[:600]


def _local_name(tag):
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element, name):
    for child in element.iter():
        if child is not element and _local_name(child.tag) == name:
            return "".join(child.itertext()).strip()
    return ""


def _parse_datetime(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            iso_value = value.strip()
            if iso_value.endswith("Z"):
                iso_value = iso_value[:-1] + "+00:00"
            parsed = datetime.fromisoformat(iso_value)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_feed(xml_data, feed_url):
    root = ET.fromstring(xml_data)
    root_name = _local_name(root.tag)
    host = urlparse(feed_url).netloc

    if root_name == "rss" or root_name == "rdf":
        elements = [
            element
            for element in root.iter()
            if _local_name(element.tag) == "item"
        ]
        is_atom = False
    elif root_name == "feed":
        elements = [
            element
            for element in root.iter()
            if _local_name(element.tag) == "entry"
        ]
        is_atom = True
    else:
        raise ValueError("Unsupported feed format")

    items = []
    for element in elements:
        title = _child_text(element, "title")
        if is_atom:
            links = [
                child
                for child in element
                if _local_name(child.tag) == "link"
            ]
            alternate = next(
                (
                    link
                    for link in links
                    if link.attrib.get("rel", "alternate") == "alternate"
                    and link.attrib.get("href")
                ),
                None,
            )
            selected_link = (
                alternate
                if alternate is not None
                else next(
                    (link for link in links if link.attrib.get("href")),
                    None,
                )
            )
            link = (
                selected_link.attrib.get("href", "")
                if selected_link is not None
                else ""
            )
            published = _parse_datetime(
                _child_text(element, "published")
                or _child_text(element, "updated")
            )
            summary = _child_text(element, "summary") or _child_text(
                element, "content"
            )
        else:
            link = _child_text(element, "link")
            published = _parse_datetime(
                _child_text(element, "pubdate")
                or _child_text(element, "published")
                or _child_text(element, "updated")
            )
            summary = _child_text(element, "description") or _child_text(
                element, "summary"
            )
        if title and link:
            items.append(
                FeedItem(
                    title=strip_html(title),
                    link=link,
                    published=published,
                    summary=strip_html(summary),
                    feed_host=host,
                )
            )
    return items


def fetch_feed(feed_url):
    request = urllib.request.Request(
        feed_url,
        headers={"User-Agent": FEED_USER_AGENT},
    )
    with urllib.request.urlopen(
        request,
        timeout=FEED_TIMEOUT_SECONDS,
    ) as response:
        xml_data = response.read()
    return parse_feed(xml_data, feed_url)


def collect_fresh_articles(feed_urls, now=None, fetcher=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)
    fetcher = fetcher or fetch_feed
    all_items = []
    for feed_url in feed_urls:
        try:
            all_items.extend(fetcher(feed_url))
        except Exception as exc:
            print(
                f"Warning: skipping feed {feed_url}: {type(exc).__name__}",
                file=sys.stderr,
            )

    cutoff = now - timedelta(hours=72)
    fresh = [
        item
        for item in all_items
        if item.published is not None and cutoff <= item.published <= now
    ]
    selected = fresh or [item for item in all_items if item.published is None]
    return sorted(
        selected,
        key=lambda item: item.published or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )


def choose_unused_article(articles, issues):
    issue_bodies = [
        issue.get("body") or ""
        for issue in issues
        if isinstance(issue, dict)
    ]
    for article in articles:
        if not any(article.link in body for body in issue_bodies):
            return article
    return None
