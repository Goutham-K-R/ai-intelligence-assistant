import asyncio
import aiohttp
import feedparser
import urllib.parse
from src.utils.logger import get_logger
from src.utils.http import fetch_json, fetch_url
from src.config.settings import REMOTIVE_API_URL, REMOTEOK_API_URL

logger = get_logger(__name__)

async def fetch_remoteok_jobs(session):
    url = f"{REMOTEOK_API_URL}?tag=ai"
    headers = {"User-Agent": "AITelegramBot/1.0"}
    try:
        data = await fetch_json(session, url, headers=headers)
        jobs = []
        if data and isinstance(data, list):
            for entry in data[1:16]:
                jobs.append({
                    "title": entry.get("position", ""),
                    "company": entry.get("company", ""),
                    "link": entry.get("url", ""),
                    "summary": entry.get("description", "")[:500],
                    "salary": f"${entry.get('salary_min', 0)} - ${entry.get('salary_max', 0)}",
                    "location": "Worldwide"
                })
        return jobs
    except Exception as e:
        logger.error(f"Failed to fetch RemoteOK jobs: {e}")
        return []

async def fetch_remotive_jobs(session):
    url = f"{REMOTIVE_API_URL}"
    try:
        data = await fetch_json(session, url)
        jobs = []
        if data and "jobs" in data:
            for entry in data["jobs"]:
                req_loc = entry.get("candidate_required_location", "").lower()
                if "anywhere" in req_loc or "worldwide" in req_loc:
                    jobs.append({
                        "title": entry.get("title", ""),
                        "company": entry.get("company_name", ""),
                        "link": entry.get("url", ""),
                        "summary": entry.get("description", "")[:500],
                        "salary": entry.get("salary", "N/A"),
                        "location": "Global Remote"
                    })
        return jobs[:15]
    except Exception as e:
        logger.error(f"Failed to fetch Remotive global jobs: {e}")
        return []

async def fetch_company_specific_jobs(session, company):
    encoded_company = urllib.parse.quote(company)
    url = f'https://news.google.com/rss/search?q="AI"+OR+"Machine+Learning"+job+OR+hiring+{encoded_company}&hl=en-US&gl=US&ceid=US:en'
    try:
        xml_data = await fetch_url(session, url)
        feed = feedparser.parse(xml_data)
        
        jobs = []
        for entry in feed.entries[:5]:
            jobs.append({
                "title": entry.get("title", ""),
                "company": company,
                "link": entry.get("link", ""),
                "summary": entry.get("summary", ""),
                "salary": "N/A",
                "location": "Global / Various"
            })
        return jobs
    except Exception as e:
        logger.error(f"Failed to fetch GNews jobs for {company}: {e}")
        return []

async def collect_jobs_remote():
    logger.info("Collecting Global Remote AI jobs & specific company hiring...")
    
    companies = [
        "OpenAI", "Anthropic", "Google DeepMind", "Microsoft AI", "NVIDIA", 
        "Meta AI", "Amazon AGI", "Hugging Face", "Mistral", "Cohere"
    ]
    
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_remotive_jobs(session), fetch_remoteok_jobs(session)]
        for company in companies:
            tasks.append(fetch_company_specific_jobs(session, company))
            
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_jobs = []
        for res in results:
            if isinstance(res, list):
                all_jobs.extend(res)
                
        return all_jobs
