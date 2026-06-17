import asyncio
import feedparser
import aiohttp
from src.config.settings import AI_NEWS_RSS_URLS
from src.utils.logger import get_logger
from src.utils.http import fetch_url, extract_og_image

logger = get_logger(__name__)

async def fetch_feed(session, url):
    try:
        xml_data = await fetch_url(session, url)
        feed = feedparser.parse(xml_data)
        
        results = []
        for entry in feed.entries[:10]:
            item = {
                "title": entry.get("title", ""),
                "link": entry.get("link", ""),
                "summary": entry.get("summary", ""),
                "published": entry.get("published", ""),
                "image": None
            }
            
            # Check for media content in RSS directly as a fallback
            if "media_content" in entry and len(entry.media_content) > 0:
                item["image"] = entry.media_content[0].get("url")
            
            if not item["image"] and item["link"]:
                if "news.google.com" not in item["link"]:
                    item["image"] = await extract_og_image(session, item["link"])
            
            results.append(item)
        return results
    except Exception as e:
        logger.error(f"Failed to process AI news feed {url}: {e}")
        return []

async def collect_ai_news():
    logger.info("Collecting AI news...")
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_feed(session, url) for url in AI_NEWS_RSS_URLS]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_news = []
        for result in results:
            if isinstance(result, list):
                all_news.extend(result)
                
        logger.info(f"Collected {len(all_news)} AI news items.")
        return all_news
