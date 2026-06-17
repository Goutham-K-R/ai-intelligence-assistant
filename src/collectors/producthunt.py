import asyncio
import feedparser
import aiohttp
from src.utils.logger import get_logger
from src.utils.http import fetch_url

logger = get_logger(__name__)

async def collect_producthunt():
    logger.info("Collecting Product Hunt AI tools...")
    url = "https://www.producthunt.com/feed"
    
    try:
        async with aiohttp.ClientSession() as session:
            xml_data = await fetch_url(session, url)
            feed = feedparser.parse(xml_data)
            
            tools = []
            for entry in feed.entries[:20]:
                tools.append({
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "summary": entry.get("summary", "")
                })
            return tools
    except Exception as e:
        logger.error(f"Failed to fetch Product Hunt: {e}")
        return []
