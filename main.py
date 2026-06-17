import asyncio
import sys
from src.utils.logger import get_logger

from src.collectors.ai_news import collect_ai_news
from src.collectors.tech_news import collect_tech_news

from src.collectors.jobs_india import collect_jobs_india
from src.collectors.jobs_uae import collect_jobs_uae
from src.collectors.jobs_japan import collect_jobs_japan
from src.collectors.jobs_remote import collect_jobs_remote

from src.collectors.producthunt import collect_producthunt
from src.collectors.github_trending import collect_github_trending
from src.collectors.huggingface import collect_huggingface

from src.collectors.startups import collect_startups
from src.collectors.research import collect_research

from src.gemini.analyzer import generate_all_posts
from src.telegram.sender import deliver_post

logger = get_logger(__name__)

def safe_list(result):
    return result if isinstance(result, list) else []

def deduplicate_jobs(jobs_list):
    """Deduplicates jobs based on link and title."""
    seen_links = set()
    seen_titles = set()
    unique_jobs = []
    
    for job in jobs_list:
        link = job.get('link', '')
        title = job.get('title', '').lower()
        
        if link and link not in seen_links:
            seen_links.add(link)
            seen_titles.add(title)
            unique_jobs.append(job)
        elif title and title not in seen_titles:
            seen_titles.add(title)
            unique_jobs.append(job)
            
    return unique_jobs

async def main():
    logger.info("Starting Phase 4 Personal AI Intelligence Platform...")
    
    # Concurrent data collection
    logger.info("Initiating high-speed concurrent data collection...")
    results = await asyncio.gather(
        collect_ai_news(),
        collect_tech_news(),
        collect_jobs_india(),
        collect_jobs_uae(),
        collect_jobs_japan(),
        collect_jobs_remote(),
        collect_producthunt(),
        collect_github_trending(),
        collect_huggingface(),
        collect_startups(),
        collect_research(),
        return_exceptions=True
    )
    
    # Process results safely (if a collector fails, return_exceptions=True ensures it doesn't crash the whole run)
    ai_news_data = safe_list(results[0])
    tech_news_data = safe_list(results[1])
    
    jobs_india_data = deduplicate_jobs(safe_list(results[2]))
    jobs_uae_data = deduplicate_jobs(safe_list(results[3]))
    jobs_japan_data = deduplicate_jobs(safe_list(results[4]))
    jobs_remote_data = deduplicate_jobs(safe_list(results[5]))
    
    tools_data = []
    tools_data.extend(safe_list(results[6]))
    tools_data.extend(safe_list(results[7]))
    tools_data.extend(safe_list(results[8]))
    
    startups_data = safe_list(results[9])
    research_data = safe_list(results[10])
    
    all_data = {
        "ai_news": ai_news_data,
        "tech_news": tech_news_data,
        "jobs_india": jobs_india_data,
        "jobs_uae": jobs_uae_data,
        "jobs_japan": jobs_japan_data,
        "jobs_remote": jobs_remote_data,
        "tools": tools_data,
        "startups": startups_data,
        "research": research_data
    }
    
    # Collection Health Report
    logger.info("=========================================")
    logger.info("COLLECTION HEALTH REPORT")
    logger.info("=========================================")
    logger.info(f"AI News: {len(ai_news_data)} items")
    logger.info(f"Tech News: {len(tech_news_data)} items")
    logger.info(f"India Jobs: {len(jobs_india_data)} items")
    logger.info(f"UAE Jobs: {len(jobs_uae_data)} items")
    logger.info(f"Japan Jobs: {len(jobs_japan_data)} items")
    logger.info(f"Remote Jobs: {len(jobs_remote_data)} items")
    logger.info(f"Tools: {len(tools_data)} items")
    logger.info(f"Research: {len(research_data)} items")
    logger.info(f"Startups: {len(startups_data)} items")
    logger.info("=========================================")
    
    # 11 Posts exact order required by Phase 4
    post_definitions = [
        ("AI_NEWS", ai_news_data),
        ("TECH_NEWS", tech_news_data),
        ("JOBS_INDIA", jobs_india_data),
        ("JOBS_UAE", jobs_uae_data),
        ("JOBS_JAPAN", jobs_japan_data),
        ("JOBS_REMOTE", jobs_remote_data),
        ("AI_TOOLS", tools_data),
        ("RESEARCH", research_data),
        ("STARTUPS", startups_data),
        ("GROWTH", all_data),
        ("EXECUTIVE_SUMMARY", all_data)
    ]
    
    # Delivery metrics
    posts_attempted = 0
    posts_sent = 0
    posts_failed = 0

    logger.info("Requesting all posts from Gemini in a single API call...")
    try:
        all_generated_posts = await generate_all_posts(all_data)
    except Exception as e:
        logger.error(f"Critical failure generating posts: {e}")
        all_generated_posts = {}

    # Deliver sequentially to preserve Telegram post order
    for post_type, data in post_definitions:
        if not data and post_type not in ["GROWTH", "EXECUTIVE_SUMMARY"]:
            logger.warning(f"No raw data available for {post_type}, skipping...")
            continue
            
        post_content = all_generated_posts.get(post_type)
        if not post_content or not post_content.get("html_text"):
            logger.warning(f"No generated content available for {post_type}, skipping...")
            continue
            
        posts_attempted += 1
        
        char_count = len(post_content["html_text"])
        logger.info(f"{post_type}: {char_count} chars")
        
        if char_count > 3500:
            logger.warning(f"{post_type} generated {char_count} chars, exceeding 3500 limit. Truncating locally to save API calls.")
            post_content["html_text"] = post_content["html_text"][:3490] + "...\n━━━━━━━━━━━━━━━━━━━━━━"
            
        logger.info(f"Delivering {post_type} to Telegram...")
        try:
            await deliver_post(post_content)
            posts_sent += 1
            await asyncio.sleep(3) # Prevent Telegram rate limits
        except Exception as e:
            logger.error(f"Failed to deliver {post_type}: {e}")
            posts_failed += 1

    logger.info("=========================================")
    logger.info("DELIVERY SUMMARY")
    logger.info("=========================================")
    logger.info(f"Posts attempted: {posts_attempted}")
    logger.info(f"Posts sent: {posts_sent}")
    logger.info(f"Posts failed: {posts_failed}")
    logger.info("=========================================")
    logger.info("Daily intelligence briefing completed successfully.")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
