import json
import os
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from src.config.settings import GEMINI_API_KEY
from src.utils.logger import get_logger

logger = get_logger(__name__)

genai.configure(api_key=GEMINI_API_KEY)
# We will use gemini-2.5-flash which supports response_mime_type
model = genai.GenerativeModel('gemini-2.5-flash')

CACHE_FILE = "cache/latest_gemini_report.json"

def get_image_for_link(link, raw_data):
    """Finds the image associated with a specific link from the raw data."""
    if not link or not raw_data:
        return None
        
    clean_target = link.split("?")[0].strip().lower()
    
    for item in raw_data:
        if isinstance(item, dict) and item.get("link") and item.get("image"):
            clean_item_link = item["link"].split("?")[0].strip().lower()
            if clean_target in clean_item_link or clean_item_link in clean_target:
                return item["image"]
                
    for item in raw_data:
        if isinstance(item, dict) and item.get("image"):
            return item["image"]
            
    return None

def generate_fallback_posts(all_data):
    """Fallback mechanism if API completely fails. Generates simple HTML from raw data."""
    logger.warning("Generating fallback posts from raw data without AI.")
    fallback_report = {}
    
    post_icons = {
        "AI_NEWS": "📰", "TECH_NEWS": "🌍", "JOBS_INDIA": "🇮🇳", "JOBS_UAE": "🇦🇪",
        "JOBS_JAPAN": "🇯🇵", "JOBS_REMOTE": "🌐", "AI_TOOLS": "🛠️", "RESEARCH": "🧠",
        "STARTUPS": "🚀", "GROWTH": "🌱", "EXECUTIVE_SUMMARY": "🏆"
    }
    
    for post_type, data in all_data.items():
        if not data:
            continue
        
        icon = post_icons.get(post_type.upper(), "📝")
        html_lines = [f"{icon} <b>{post_type.replace('_', ' ')}</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"]
        
        limit = 10 if "JOBS" in post_type.upper() else 5
        count = 0
        
        for item in data:
            if count >= limit:
                break
                
            title = item.get("title") or item.get("role") or item.get("name") or "Item"
            link = item.get("link", "#")
            
            if "JOBS" in post_type.upper():
                company = item.get("company", "Unknown Company")
                loc = item.get("location", "Remote")
                html_lines.append(f"• <b>{title}</b> at <b>{company}</b>\n📍 {loc}\n<a href=\"{link}\">Apply Here</a>\n━━━━━━━━━━━━━━━━━━━━━━\n")
            else:
                html_lines.append(f"• <b>{title}</b>\n<a href=\"{link}\">Read More</a>\n━━━━━━━━━━━━━━━━━━━━━━\n")
            count += 1
            
        fallback_report[post_type.upper()] = {
            "top_link": data[0].get("link") if data and isinstance(data[0], dict) else None,
            "html_text": "\n".join(html_lines)
        }
        
    return fallback_report

async def generate_all_posts(all_data):
    logger.info("Analyzing all data in a single Gemini API call...")

    base_rules = """
    REQUIREMENTS (STRICT LENGTH LIMIT: TARGET 1500-2500 CHARS, MAX 3500 CHARS PER POST):
    1. Quality > Quantity. Limit items strictly as specified per post type (Top 5 for news/tools/research/startups, Top 10 for jobs).
    2. Summaries must be strictly 2-3 sentences max.
    3. 'Why It Matters' / 'Business Impact' / 'Key Insight' must be strictly 1 sentence.
    4. Always provide an Opportunity Score (1-10/10) for items (except where not applicable).
    5. Format using PREMIUM newsletter styling. Use basic HTML tags: <b>bold</b>, <i>italic</i>, <a href="URL">text</a>, <u>underline</u>. 
    6. DO NOT use markdown like **bold** or [text](url). Telegram will reject invalid HTML, ensure all tags are closed properly.
    7. Use visual dividers (━━━━━━━━━━━━━━━━━━━━━━) between major items.
    8. You must return a SINGLE JSON OBJECT where the keys are the post types (e.g., "AI_NEWS") and the values are objects containing "top_link" (the URL of the #1 ranked item, or null) and "html_text" (the full formatted HTML string for that post).
    """

    prompt = f"""
    You are an elite AI Chief Intelligence Officer.
    You will receive raw JSON data collected from various sources.
    Your task is to analyze this data and generate 11 highly curated, professionally formatted Telegram posts.
    
    {base_rules}
    
    EXPECTED JSON OUTPUT STRUCTURE:
    {{
      "AI_NEWS": {{
        "top_link": "https://...",
        "html_text": "📰 <b>AI INDUSTRY INTELLIGENCE</b>\\n━━━━━━━━━━━━━━━━━━━━━━\\n• <b>Headline</b>\\n..."
      }},
      "TECH_NEWS": {{ "top_link": "...", "html_text": "..." }},
      "JOBS_INDIA": {{ "top_link": null, "html_text": "..." }},
      "JOBS_UAE": {{ "top_link": null, "html_text": "..." }},
      "JOBS_JAPAN": {{ "top_link": null, "html_text": "..." }},
      "JOBS_REMOTE": {{ "top_link": null, "html_text": "..." }},
      "AI_TOOLS": {{ "top_link": "...", "html_text": "..." }},
      "RESEARCH": {{ "top_link": "...", "html_text": "..." }},
      "STARTUPS": {{ "top_link": "...", "html_text": "..." }},
      "GROWTH": {{ "top_link": null, "html_text": "..." }},
      "EXECUTIVE_SUMMARY": {{ "top_link": null, "html_text": "..." }}
    }}
    
    POST REQUIREMENTS:
    - AI_NEWS: Top 5 stories.
    - TECH_NEWS: Top 5 stories.
    - JOBS (all regions): Top 10 jobs. Extract Role, Company, Location, Salary. Explicitly state Seniority and Company Reputation Score.
    - AI_TOOLS: Top 5 trending tools.
    - RESEARCH: Top 5 papers. 1 key insight per paper.
    - STARTUPS: Top 5 funding events.
    - GROWTH: Max 5 insights based on today's trends.
    - EXECUTIVE_SUMMARY: Max 1000 characters total. Synthesize the absolute best insights.
    
    RAW DATA TO ANALYZE:
    {json.dumps(all_data, indent=2)}
    """

    try:
        response = await model.generate_content_async(
            prompt,
            generation_config=genai.types.GenerationConfig(
                response_mime_type="application/json",
            )
        )
        
        parsed_report = json.loads(response.text)
        logger.info("Gemini Requests Used: 1")
        
        # Cache the report
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(parsed_report, f, ensure_ascii=False, indent=2)
            
        return process_report_images(parsed_report, all_data)
        
    except ResourceExhausted:
        logger.error("Gemini Quota Exceeded (ResourceExhausted).")
        if os.path.exists(CACHE_FILE):
            logger.info("Loading latest cached report...")
            logger.info("Gemini Requests Saved: 1")
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cached_report = json.load(f)
            return process_report_images(cached_report, all_data)
        else:
            logger.warning("No cache found. Falling back to raw data.")
            return process_report_images(generate_fallback_posts(all_data), all_data)
            
    except Exception as e:
        logger.error(f"Error during Gemini API call: {e}")
        if os.path.exists(CACHE_FILE):
            logger.info("Loading latest cached report due to failure...")
            logger.info("Gemini Requests Saved: 1")
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cached_report = json.load(f)
            return process_report_images(cached_report, all_data)
        else:
            logger.warning("No cache found. Falling back to raw data.")
            return process_report_images(generate_fallback_posts(all_data), all_data)

def process_report_images(report_dict, all_data):
    """Injects image_urls into the report dictionary based on top_link."""
    final_report = {}
    for post_type, content in report_dict.items():
        if not content or not isinstance(content, dict):
            continue
            
        top_link = content.get("top_link")
        html_text = content.get("html_text", "")
        
        raw_category_data = all_data.get(post_type.lower())
        image_url = get_image_for_link(top_link, raw_category_data) if top_link and raw_category_data else None
        
        # Fallback to first available image if no match
        if not image_url and raw_category_data and post_type not in ["JOBS_INDIA", "JOBS_UAE", "JOBS_JAPAN", "JOBS_REMOTE", "GROWTH", "EXECUTIVE_SUMMARY"]:
            for item in raw_category_data:
                if isinstance(item, dict) and item.get("image"):
                    image_url = item["image"]
                    break
                    
        final_report[post_type] = {
            "image_url": image_url,
            "html_text": html_text
        }
        
    return final_report
