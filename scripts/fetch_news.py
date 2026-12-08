import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from html import unescape
from datetime import datetime, timezone

FEEDS = [
    {
        "name": "Punch Newspapers",
        "url": "https://rss.punchng.com/v1/category/latest_news",
        "category": "Nigeria News"
    },
    {
        "name": "Premium Times",
        "url": "https://www.premiumtimesng.com/feed",
        "category": "Nigeria News"
    },
    {
        "name": "Channels Television",
        "url": "https://www.channelstv.com/feed/",
        "category": "Nigeria News"
    },
    {
        "name": "The Guardian Nigeria",
        "url": "https://guardian.ng/feed/",
        "category": "Nigeria News"
    },
    {
        "name": "BBC Africa",
        "url": "https://feeds.bbci.co.uk/news/world/africa/rss.xml",
        "category": "World News"
    },
    {
        "name": "BBC World",
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "category": "World News"
    }
]


def clean_text(value):
    if not value:
        return ""

    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    return " ".join(value.split())


def get_child(element, names):
    for child in element:
        tag = child.tag.split("}")[-1].lower()

        if tag in names:
            return child

    return None


def get_image(item):
    for element in item.iter():
        tag = element.tag.split("}")[-1].lower()
        url = element.attrib.get("url", "")

        if tag in ["thumbnail", "content"] and url:
            return url

        if tag == "enclosure" and url:
            if "image" in element.attrib.get("type", ""):
                return url

    return ""


def fetch_feed(feed):
    print("Checking:", feed["name"])

    request = urllib.request.Request(
        feed["url"],
        headers={"User-Agent": "RealFactMediaNewsBot/1.0"}
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    articles = []

    for item in root.iter():
        tag = item.tag.split("}")[-1].lower()

        if tag not in ["item", "entry"]:
            continue

        title_element = get_child(item, ["title"])
        link_element = get_child(item, ["link"])
        description_element = get_child(
            item, ["description", "summary", "encoded"]
        )
        date_element = get_child(
            item, ["pubdate", "published", "updated", "date"]
        )

        title = clean_text(
            title_element.text if title_element is not None else ""
        )

        link = ""

        if link_element is not None:
            link = link_element.attrib.get(
                "href", link_element.text or ""
            )

        summary = clean_text(
            description_element.text
            if description_element is not None else ""
        )

        if not title or not link:
            continue

        articles.append({
            "title": title,
            "summary": summary[:700],
            "link": link,
            "image": get_image(item),
            "source": feed["name"],
            "category": feed["category"],
            "publishedAt": (
                date_element.text
                if date_element is not None else ""
            )
        })

    return articles


all_articles = []
successful_feeds = 0

for feed in FEEDS:
    try:
        results = fetch_feed(feed)
        all_articles.extend(results)
        successful_feeds += 1
        print("Collected:", len(results))

    except Exception as error:
        print("Feed unavailable:", feed["name"], error)


if successful_feeds == 0 or not all_articles:
    raise RuntimeError(
        "No news feeds returned articles. Existing news file preserved."
    )


unique_articles = []
seen_links = set()

for article in all_articles:
    if article["link"] in seen_links:
        continue

    seen_links.add(article["link"])
    unique_articles.append(article)


unique_articles = unique_articles[:60]

output = {
    "articles": unique_articles,
    "lastUpdated": datetime.now(timezone.utc).isoformat(),
    "sourcesChecked": successful_feeds
}

Path("online-news.json").write_text(
    json.dumps(output, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("Total headlines saved:", len(unique_articles))
