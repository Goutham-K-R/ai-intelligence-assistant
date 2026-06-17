import asyncio
import aiohttp
from src.config.settings import GITHUB_API_URL
from src.utils.logger import get_logger
from src.utils.http import fetch_json

logger = get_logger(__name__)

async def fetch_github_topic(session, topic, headers):
    url = f"{GITHUB_API_URL}&q=topic:{topic}"
    try:
        data = await fetch_json(session, url, headers=headers)
        repos = []
        if data and "items" in data:
            for item in data["items"][:5]:
                repos.append({
                    "title": item.get("full_name", ""),
                    "link": item.get("html_url", ""),
                    "summary": item.get("description", ""),
                    "stars": item.get("stargazers_count", 0)
                })
        return repos
    except Exception as e:
        logger.error(f"Failed to fetch GitHub topic {topic}: {e}")
        return []

async def collect_github_trending():
    logger.info("Collecting trending GitHub AI projects...")
    
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "AITelegramBot"
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            topics = ["ai", "llm", "machine-learning"]
            tasks = [fetch_github_topic(session, t, headers) for t in topics]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            all_repos = []
            seen = set()
            for res in results:
                if isinstance(res, list):
                    for r in res:
                        if r["link"] not in seen:
                            seen.add(r["link"])
                            all_repos.append(r)
                            
            # Sort overall by stars
            all_repos.sort(key=lambda x: x.get("stars", 0), reverse=True)
            return all_repos[:10]
    except Exception as e:
        logger.error(f"Failed to fetch GitHub trending: {e}")
        return []
