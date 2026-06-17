import asyncio
import feedparser
import aiohttp
import ssl
from src.config.settings import ARXIV_API_URL
from src.utils.logger import get_logger
from src.utils.http import fetch_url

logger = get_logger(__name__)

async def collect_research():
    logger.info("Collecting AI research papers...")
    
    # ArXiv sometimes has SSL certificate issues, so we use a custom connector
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_context)) as session:
            xml_data = await fetch_url(session, ARXIV_API_URL)
            feed = feedparser.parse(xml_data)
            
            papers = []
            for entry in feed.entries[:10]:
                papers.append({
                    "title": entry.get("title", "").replace("\n", " "),
                    "link": entry.get("link", ""),
                    "summary": entry.get("summary", "").replace("\n", " ")[:500],
                    "published": entry.get("published", ""),
                    "authors": [author.name for author in entry.get("authors", [])]
                })
            return papers
    except Exception as e:
        logger.error(f"Failed to fetch ArXiv research: {e}")
        return []
