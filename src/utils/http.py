import asyncio
import aiohttp
from bs4 import BeautifulSoup
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Rate limiting
semaphore = asyncio.Semaphore(5)

@retry(
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
    reraise=True
)
async def fetch_url(session, url, timeout=15):
    async with semaphore:
        try:
            async with session.get(url, timeout=timeout, ssl=False) as response:
                response.raise_for_status()
                return await response.text()
        except Exception as e:
            # We don't log warnings for 403s on extraction to reduce noise
            if not (isinstance(e, aiohttp.ClientResponseError) and e.status == 403):
                logger.warning(f"Error fetching {url}: {e}")
            raise

async def fetch_json(session, url, headers=None, timeout=15):
    async with semaphore:
        try:
            async with session.get(url, headers=headers, timeout=timeout, ssl=False) as response:
                response.raise_for_status()
                return await response.json()
        except Exception as e:
            logger.warning(f"Error fetching JSON from {url}: {e}")
            raise

async def extract_og_image(session, url):
    """Fetches a URL and attempts to extract images with extensive fallbacks."""
    try:
        html = await fetch_url(session, url, timeout=10)
        soup = BeautifulSoup(html, 'lxml')
        
        # Priority 1: og:image
        meta_og = soup.find("meta", property="og:image")
        if meta_og and meta_og.get("content"):
            return meta_og.get("content")
            
        # Priority 2: twitter:image
        meta_twitter = soup.find("meta", attrs={"name": "twitter:image"})
        if meta_twitter and meta_twitter.get("content"):
            return meta_twitter.get("content")
            
        # Priority 3: article hero image or large img
        for img in soup.find_all('img'):
            src = img.get('src')
            if src and ('http' in src) and not any(x in src.lower() for x in ['icon', 'logo', 'spinner', 'avatar', 'button', 'pixel']):
                # Sometimes images are lazy loaded via data-src
                data_src = img.get('data-src')
                return data_src if data_src and 'http' in data_src else src

    except aiohttp.ClientResponseError as e:
        if e.status == 403:
            logger.debug(f"403 Forbidden extracting image from {url}, gracefully skipping.")
        else:
            logger.debug(f"Failed to extract image from {url} (HTTP {e.status})")
    except Exception as e:
        logger.debug(f"Failed to extract image from {url}: {e}")
    return None
