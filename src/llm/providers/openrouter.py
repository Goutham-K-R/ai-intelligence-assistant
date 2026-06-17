import os
import json
import aiohttp
from src.utils.logger import get_logger
from dotenv import load_dotenv

load_dotenv()

logger = get_logger(__name__)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

async def generate_with_openrouter(prompt: str, model_name: str) -> str:
    """Calls OpenRouter API and returns the generated JSON text."""
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY is not set.")
        
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "HTTP-Referer": "https://github.com/ai-intelligence-bot",
        "X-Title": "AI Intelligence Platform",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": "You must output strictly valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "response_format": {"type": "json_object"}
    }
    
    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
        async with session.post(url, headers=headers, json=payload) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"OpenRouter API error (status {response.status}): {error_text}")
                
            data = await response.json()
            if "choices" not in data or not data["choices"]:
                raise Exception("OpenRouter returned unexpected response format.")
                
            content = data["choices"][0]["message"]["content"]
            return content
