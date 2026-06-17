import asyncio
import aiohttp
from src.config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from src.utils.logger import get_logger
from tenacity import retry, wait_exponential, stop_after_attempt

logger = get_logger(__name__)

def split_telegram_message(text, max_length=4000):
    """Splits text into chunks to respect Telegram's message length limits."""
    paragraphs = text.split('\n\n')
    chunks = []
    current_chunk = ""
    for paragraph in paragraphs:
        if len(current_chunk) + len(paragraph) + 2 > max_length:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = paragraph
        else:
            if current_chunk:
                current_chunk += "\n\n" + paragraph
            else:
                current_chunk = paragraph
    if current_chunk:
        chunks.append(current_chunk)
    return chunks

# Retry only for sendMessage
@retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
async def send_text_with_retry(session, payload):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    async with session.post(url, json=payload, timeout=30) as response:
        logger.info(f"Telegram API Response Code (sendMessage): {response.status}")
        if response.status != 200:
            error_data = await response.text()
            logger.error(f"Telegram API Error (sendMessage): {error_data}")
        response.raise_for_status()

async def send_photo_no_retry(session, payload):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
    # Timeout set to 30 for image download handling
    async with session.post(url, json=payload, timeout=30) as response:
        logger.info(f"Telegram API Response Code (sendPhoto): {response.status}")
        if response.status != 200:
            error_data = await response.text()
            logger.error(f"Telegram API Error (sendPhoto): {error_data}")
        response.raise_for_status()

async def deliver_post(post_data):
    image_url = post_data.get("image_url")
    html_text = post_data.get("html_text", "")
    
    if not html_text:
        return
        
    chunks = split_telegram_message(html_text)
    
    logger.info(f"Preparing to send - Message length: {len(html_text)}, Image URL: {image_url}, Chunks: {len(chunks)}")
    
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
        if image_url and len(html_text) <= 1000:
            payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "photo": image_url,
                "caption": html_text,
                "parse_mode": "HTML"
            }
            try:
                await send_photo_no_retry(session, payload)
                logger.info("Sent photo with caption successfully.")
                return
            except Exception as e:
                logger.warning(f"Failed to sendPhoto (took > 5s or failed): {type(e).__name__} {e}. Falling back to sendMessage.")
                
        elif image_url and len(html_text) > 1000:
            payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "photo": image_url
            }
            try:
                await send_photo_no_retry(session, payload)
                logger.info("Sent standalone photo successfully.")
            except Exception as e:
                logger.warning(f"Failed to send standalone photo: {type(e).__name__} {e}. Falling back to text only.")

        # Send text chunks (fallback or standalone text)
        for chunk in chunks:
            # Enforce strict 4000 char truncation per chunk just in case
            if len(chunk) > 4000:
                chunk = chunk[:3997] + "..."
                
            payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "text": chunk,
                "parse_mode": "HTML",
                "disable_web_page_preview": False if not image_url else True
            }
            await send_text_with_retry(session, payload)
            logger.info("Sent message chunk successfully.")
            await asyncio.sleep(1) # Prevent spamming Telegram
