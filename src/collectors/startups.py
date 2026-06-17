import asyncio
import feedparser

import aiohttp
from src.config.settings import STARTUPS_RSS_URLS
from src.utils.logger import get_logger
from src.utils.http import fetch_url

logger = get_logger(__name__)

async def fetch_rss_startups(session, url):
    try:
        xml_data = await fetch_url(session, url)
        feed = feedparser.parse(xml_data)
        
        results = []
        for entry in feed.entries[:15]:
            results.append({
                "title": entry.get("title", ""),
                "link": entry.get("link", ""),
                "summary": entry.get("summary", ""),
                "published": entry.get("published", "")
            })
        return results
    except Exception as e:
        logger.error(f"Failed to fetch startups from {url}: {e}")
        return []

async def collect_startups():
    """Collects AI startups and funding news."""
    logger.info("Collecting AI startups news...")
    
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_rss_startups(session, url) for url in STARTUPS_RSS_URLS]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_startups = []
        for result in results:
            if isinstance(result, list):
                all_startups.extend(result)
                
        logger.info(f"Collected {len(all_startups)} startup news items.")
        return all_startups
