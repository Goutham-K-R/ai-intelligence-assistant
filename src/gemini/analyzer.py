import json
import os
import time
import datetime
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from src.config.settings import GEMINI_API_KEY
from src.utils.logger import get_logger
from src.llm.providers.openrouter import generate_with_openrouter

logger = get_logger(__name__)

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

CACHE_FILE = "cache/latest_gemini_report.json"

def get_image_for_link(link, raw_data):
    if not link or not raw_data: return None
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

def trim_payload(all_data):
    """Trims datasets to reduce LLM payload size and logs original vs trimmed counts."""
    limits = {
        "ai_news": 15, "tech_news": 15,
        "jobs_india": 15, "jobs_uae": 15, "jobs_japan": 15, "jobs_remote": 20,
        "tools": 20, "research": 10, "startups": 15
    }
    
    trimmed_data = {}
    for key, data in all_data.items():
        if not data:
            trimmed_data[key] = []
            continue
        original_count = len(data)
        limit = limits.get(key, 15)
        trimmed_data[key] = data[:limit]
        trimmed_count = len(trimmed_data[key])
        if original_count > trimmed_count:
            logger.info(f"Trimmed {key}: {original_count} -> {trimmed_count} items")
    return trimmed_data

def generate_fallback_posts(all_data):
    """Fallback mechanism that creates all 11 posts strictly using raw data without AI."""
    logger.warning("Generating fallback posts from raw data without AI.")
    fallback_report = {}
    
    post_definitions = [
        ("AI_NEWS", "ai_news", "📰"),
        ("TECH_NEWS", "tech_news", "🌍"),
        ("JOBS_INDIA", "jobs_india", "🇮🇳"),
        ("JOBS_UAE", "jobs_uae", "🇦🇪"),
        ("JOBS_JAPAN", "jobs_japan", "🇯🇵"),
        ("JOBS_REMOTE", "jobs_remote", "🌐"),
        ("AI_TOOLS", "tools", "🛠️"),
        ("RESEARCH", "research", "🧠"),
        ("STARTUPS", "startups", "🚀")
    ]
    
    for post_type, data_key, icon in post_definitions:
        data = all_data.get(data_key, [])
        if not data:
            fallback_report[post_type] = {"top_link": None, "html_text": f"⚠️ <b>{post_type.replace('_', ' ')}</b>\n━━━━━━━━━━━━━━━━━━━━━━\nNo data collected today.\n━━━━━━━━━━━━━━━━━━━━━━"}
            continue
            
        html_lines = [f"{icon} <b>{post_type.replace('_', ' ')}</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"]
        limit = 10 if "JOBS" in post_type else 5
        count = 0
        
        for item in data:
            if count >= limit: break
            title = item.get("title") or item.get("role") or item.get("name") or "Item"
            link = item.get("link", "#")
            
            if "JOBS" in post_type:
                company = item.get("company", "Unknown")
                loc = item.get("location", "Remote")
                html_lines.append(f"• <b>{title}</b> at <b>{company}</b>\n📍 {loc}\n<a href=\"{link}\">Apply Here</a>\n━━━━━━━━━━━━━━━━━━━━━━\n")
            else:
                html_lines.append(f"• <b>{title}</b>\n<a href=\"{link}\">Read More</a>\n━━━━━━━━━━━━━━━━━━━━━━\n")
            count += 1
            
        fallback_report[post_type] = {
            "top_link": data[0].get("link") if data and isinstance(data[0], dict) else None,
            "html_text": "\n".join(html_lines)
        }
        
    # Generate GROWTH fallback
    growth_lines = ["🌱 <b>PERSONAL GROWTH INTELLIGENCE</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"]
    if all_data.get("tools") and len(all_data["tools"]) > 0:
        tool = all_data["tools"][0]
        growth_lines.append(f"🎯 <b>Actionable Insight:</b> Try exploring the new tool <b>{tool.get('name', 'AI Tool')}</b>. <a href=\"{tool.get('link', '#')}\">Check it out</a>.\n")
    if all_data.get("research") and len(all_data["research"]) > 0:
        paper = all_data["research"][0]
        growth_lines.append(f"💡 <b>Learn Concept:</b> Read about <b>{paper.get('title', 'AI Research')}</b> to stay updated. <a href=\"{paper.get('link', '#')}\">Read Paper</a>.\n")
    if len(growth_lines) == 1:
        growth_lines.append("• Stay curious and keep building!")
    growth_lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    fallback_report["GROWTH"] = {"top_link": None, "html_text": "\n".join(growth_lines)}
    
    # Generate EXECUTIVE_SUMMARY fallback
    summary_lines = ["🏆 <b>DAILY EXECUTIVE SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"]
    if all_data.get("ai_news"):
        summary_lines.append(f"🔥 <b>Biggest News:</b> {all_data['ai_news'][0].get('title', 'N/A')}")
    if all_data.get("jobs_remote"):
        summary_lines.append(f"💰 <b>Top Remote Job:</b> {all_data['jobs_remote'][0].get('role', 'N/A')} at {all_data['jobs_remote'][0].get('company', 'Unknown')}")
    if all_data.get("startups"):
        summary_lines.append(f"🚀 <b>Promising Startup:</b> {all_data['startups'][0].get('title', 'N/A')}")
    summary_lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    fallback_report["EXECUTIVE_SUMMARY"] = {"top_link": None, "html_text": "\n".join(summary_lines)}
    
    return fallback_report

async def try_parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```json"): text = text[7:]
    if text.startswith("```"): text = text[3:]
    if text.endswith("```"): text = text[:-3]
    return json.loads(text.strip())

async def generate_all_posts(all_data):
    start_time = time.time()
    logger.info("Analyzing data through multi-provider chain...")
    
    trimmed_data = trim_payload(all_data)

    base_rules = """
    REQUIREMENTS (STRICT LENGTH LIMIT: TARGET 1500-2500 CHARS, MAX 3500 CHARS PER POST):
    1. Quality > Quantity. Limit items strictly as specified per post type (Top 5 for news/tools/research/startups, Top 10 for jobs).
    2. Summaries must be strictly 2-3 sentences max.
    3. 'Why It Matters' / 'Business Impact' / 'Key Insight' must be strictly 1 sentence.
    4. Always provide an Opportunity Score (1-10/10) for items (except where not applicable).
    5. Format using PREMIUM newsletter styling. Use basic HTML tags: <b>bold</b>, <i>italic</i>, <a href="URL">text</a>, <u>underline</u>. 
    6. DO NOT use markdown like **bold** or [text](url). Telegram will reject invalid HTML. Ensure tags are closed properly.
    7. Use visual dividers (━━━━━━━━━━━━━━━━━━━━━━).
    8. Return a SINGLE JSON OBJECT where keys are post types (e.g., "AI_NEWS") and values are objects containing "top_link" and "html_text".
    """

    prompt = f"""
    You are an elite AI Chief Intelligence Officer.
    Analyze this raw data and generate 11 highly curated, professionally formatted Telegram posts.
    
    {base_rules}
    
    EXPECTED JSON OUTPUT:
    {{
      "AI_NEWS": {{ "top_link": "https://...", "html_text": "📰 <b>AI INDUSTRY INTELLIGENCE</b>\\n━━━━━━━━━━━━━━━━━━━━━━\\n..." }},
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
    - AI_NEWS & TECH_NEWS: Top 5 stories.
    - JOBS: Top 10 jobs. State Seniority and Company Reputation Score.
    - AI_TOOLS & RESEARCH & STARTUPS: Top 5 items.
    - GROWTH: Max 5 insights.
    - EXECUTIVE_SUMMARY: Max 1000 characters total.
    
    RAW DATA TO ANALYZE:
    {json.dumps(trimmed_data, indent=2)}
    """

    provider_used = "Raw Fallback"
    gemini_status = "Not Attempted"
    openrouter_status = "Not Attempted"
    cache_used = False
    response_size = 0
    estimated_tokens = len(prompt) // 4
    parsed_report = None

    # 1. Gemini (Primary)
    try:
        response = await model.generate_content_async(
            prompt,
            generation_config=genai.types.GenerationConfig(response_mime_type="application/json")
        )
        parsed_report = await try_parse_json(response.text)
        provider_used = "Gemini"
        gemini_status = "Success"
        response_size = len(response.text)
    except ResourceExhausted:
        logger.error("Gemini Quota Exceeded. Marking Gemini unavailable.")
        gemini_status = "Quota Exceeded"
    except Exception as e:
        logger.error(f"Gemini API Error: {e}")
        gemini_status = "Failed"

    # 2. OpenRouter: Gemini
    if not parsed_report:
        try:
            logger.info("Attempting OpenRouter: google/gemini-2.5-flash")
            response_text = await generate_with_openrouter(prompt, "google/gemini-2.5-flash")
            parsed_report = await try_parse_json(response_text)
            provider_used = "OpenRouter (Gemini)"
            openrouter_status = "Success"
            response_size = len(response_text)
        except Exception as e:
            logger.error(f"OpenRouter Gemini Failed: {e}")
            openrouter_status = "Failed (Gemini)"

    # 3. OpenRouter: Qwen
    if not parsed_report:
        try:
            logger.info("Attempting OpenRouter: qwen/qwen3-32b")
            response_text = await generate_with_openrouter(prompt, "qwen/qwen3-32b")
            parsed_report = await try_parse_json(response_text)
            provider_used = "OpenRouter (Qwen)"
            openrouter_status = "Success"
            response_size = len(response_text)
        except Exception as e:
            logger.error(f"OpenRouter Qwen Failed: {e}")
            if openrouter_status != "Success": openrouter_status = "Failed Completely"

    # Cache Writing
    if parsed_report:
        try:
            os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
            cache_payload = {
                "provider": provider_used,
                "timestamp": datetime.datetime.now().isoformat(),
                "report": parsed_report
            }
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(cache_payload, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to write cache: {e}")

    # 4. Cache Reading Fallback
    if not parsed_report and os.path.exists(CACHE_FILE):
        try:
            logger.info("Loading from cache...")
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cached_data = json.load(f)
                parsed_report = cached_data.get("report")
                provider_used = "Cache"
                cache_used = True
                response_size = len(json.dumps(parsed_report))
        except Exception as e:
            logger.error(f"Failed to read cache: {e}")

    # 5. Raw Fallback
    if not parsed_report:
        logger.warning("All AI providers and cache failed. Using raw data fallback.")
        parsed_report = generate_fallback_posts(all_data)
        provider_used = "Raw Fallback"
        response_size = len(json.dumps(parsed_report))

    # Health Logging
    gen_time = round(time.time() - start_time, 2)
    logger.info("=========================================")
    logger.info("PROVIDER HEALTH LOGGING")
    logger.info("=========================================")
    logger.info(f"Provider Used: {provider_used}")
    logger.info(f"Gemini Status: {gemini_status}")
    logger.info(f"OpenRouter Status: {openrouter_status}")
    logger.info(f"Cache Used: {cache_used}")
    logger.info(f"Generation Time: {gen_time}s")
    logger.info(f"Response Size: {response_size} chars")
    logger.info(f"Estimated Tokens: {estimated_tokens} in / {response_size // 4} out")
    logger.info("=========================================")

    # Process images and return
    return process_report_images(parsed_report, all_data)

def process_report_images(report_dict, all_data):
    final_report = {}
    for post_type, content in report_dict.items():
        if not content or not isinstance(content, dict): continue
        top_link = content.get("top_link")
        html_text = content.get("html_text", "")
        
        # Get raw data matching key
        post_key = post_type.lower()
        if post_key == "ai_tools": post_key = "tools"
        raw_category_data = all_data.get(post_key)
        
        image_url = get_image_for_link(top_link, raw_category_data) if top_link and raw_category_data else None
        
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
