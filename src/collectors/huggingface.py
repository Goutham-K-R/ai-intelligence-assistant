import asyncio
import aiohttp
from src.config.settings import HF_API_URL
from src.utils.logger import get_logger
from src.utils.http import fetch_json

logger = get_logger(__name__)

async def collect_huggingface():
    logger.info("Collecting trending Hugging Face models...")
    
    try:
        async with aiohttp.ClientSession() as session:
            data = await fetch_json(session, HF_API_URL)
            
            models = []
            if data and isinstance(data, list):
                for item in data[:10]:
                    models.append({
                        "title": item.get("id", ""),
                        "link": f"https://huggingface.co/{item.get('id', '')}",
                        "task": item.get("pipeline_tag", "Unknown"),
                        "downloads": item.get("downloads", 0)
                    })
            return models
    except Exception as e:
        logger.error(f"Failed to fetch Hugging Face trending: {e}")
        return []
