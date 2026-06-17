import asyncio
import feedparser
import aiohttp
from src.utils.logger import get_logger
from src.utils.http import fetch_url, fetch_json
import urllib.parse

logger = get_logger(__name__)

async def fetch_remotive_jobs(session, location_keyword):
    url = f"https://remotive.com/api/remote-jobs?search=AI"
    try:
        data = await fetch_json(session, url)
        jobs = []
        if data and "jobs" in data:
            for entry in data["jobs"]:
                req_loc = entry.get("candidate_required_location", "").lower()
                if location_keyword.lower() in req_loc or "anywhere" in req_loc or "worldwide" in req_loc:
                    jobs.append({
                        "title": entry.get("title", ""),
                        "company": entry.get("company_name", ""),
                        "link": entry.get("url", ""),
                        "summary": entry.get("description", "")[:500],
                        "salary": entry.get("salary", "N/A"),
                        "location": entry.get("candidate_required_location", location_keyword)
                    })
        return jobs[:10]
    except Exception as e:
        logger.error(f"Failed to fetch Remotive jobs for {location_keyword}: {e}")
        return []

async def fetch_gnews_jobs(session, location_keyword):
    encoded_loc = urllib.parse.quote(location_keyword)
    url = f'https://news.google.com/rss/search?q="AI"+OR+"Machine+Learning"+job+OR+hiring+(Greenhouse+OR+Lever+OR+Wellfound)+{encoded_loc}&hl=en-IN&gl=IN&ceid=IN:en'
    try:
        xml_data = await fetch_url(session, url)
        feed = feedparser.parse(xml_data)
        
        jobs = []
        for entry in feed.entries[:10]:
            jobs.append({
                "title": entry.get("title", ""),
                "company": "See link",
                "link": entry.get("link", ""),
                "summary": entry.get("summary", ""),
                "salary": "N/A",
                "location": location_keyword
            })
        return jobs
    except Exception as e:
        logger.error(f"Failed to fetch GNews jobs for {location_keyword}: {e}")
        return []

async def collect_jobs_india():
    logger.info("Collecting expanded India AI jobs...")
    cities = ["Bangalore", "Hyderabad", "Pune", "Chennai", "Mumbai", "Gurgaon", "Noida", "India"]
    
    async with aiohttp.ClientSession() as session:
        tasks = []
        for city in cities:
            tasks.append(fetch_remotive_jobs(session, city))
            tasks.append(fetch_gnews_jobs(session, city))
            
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_jobs = []
        for res in results:
            if isinstance(res, list):
                all_jobs.extend(res)
                
        return all_jobs
