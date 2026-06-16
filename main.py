import os
import json
import logging
import feedparser
import requests
from datetime import datetime
import google.generativeai as genai
from dotenv import load_dotenv

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load Environment Variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not all([GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID]):
    logger.error("Missing required environment variables. Please check your .env or GitHub Secrets.")
    exit(1)

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)

# Data Sources
NEWS_RSS = "https://news.google.com/rss/search?q=Artificial+Intelligence+OR+OpenAI+OR+Anthropic+OR+DeepMind+OR+Meta+AI+OR+NVIDIA+OR+Microsoft+AI+OR+xAI+OR+Hugging+Face&hl=en-US&gl=US&ceid=US:en"
TOOLS_RSS = "https://hnrss.org/newest?q=AI+OR+LLM+OR+agent"
JOBS_RSS_LIST = [
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-machine-learning-data-science-jobs.rss"
]
ARXIV_API = "http://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=15"

def fetch_rss_feed(url, limit=15):
    try:
        feed = feedparser.parse(url)
        results = []
        for entry in feed.entries[:limit]:
            results.append({
                "title": entry.title,
                "link": entry.link,
                "summary": entry.get("summary", ""),
                "published": entry.get("published", "")
            })
        return results
    except Exception as e:
        logger.error(f"Error fetching RSS {url}: {e}")
        return []

def fetch_jobs():
    logger.info("Fetching AI Jobs...")
    jobs = []
    keywords = ["ai", "machine learning", "llm", "data", "generative ai", "mlops", "nlp", "computer vision", "python"]
    try:
        for url in JOBS_RSS_LIST:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                title = entry.title.lower()
                if any(k in title for k in keywords):
                    jobs.append({
                        "title": entry.title,
                        "link": entry.link,
                        "published": entry.get("published", "")
                    })
        return jobs[:20]
    except Exception as e:
        logger.error(f"Error fetching jobs: {e}")
        return []

def fetch_research():
    logger.info("Fetching AI Research...")
    try:
        response = requests.get(ARXIV_API, timeout=10)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        papers = []
        for entry in feed.entries:
            papers.append({
                "title": entry.title,
                "summary": entry.summary.replace("\n", " "),
                "link": entry.link
            })
        return papers
    except Exception as e:
        logger.error(f"Error fetching research: {e}")
        return []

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

def send_telegram_message(text):
    logger.info("Sending message to Telegram...")
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    
    chunks = split_telegram_message(text)
    for chunk in chunks:
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        try:
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            logger.info("Message chunk sent successfully.")
        except Exception as e:
            logger.error(f"Error sending to Telegram: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Telegram API response: {e.response.text}")

def generate_intelligence_report(news, jobs, tools, research):
    logger.info("Generating intelligence report with Gemini...")
    
    raw_data = f"""
    --- RAW AI NEWS ---
    {json.dumps(news, indent=2)}
    
    --- RAW AI JOBS ---
    {json.dumps(jobs, indent=2)}
    
    --- RAW AI TOOLS ---
    {json.dumps(tools, indent=2)}
    
    --- RAW AI RESEARCH ---
    {json.dumps(research, indent=2)}
    """

    prompt = f"""
    You are an expert Personal AI Intelligence Assistant. I am providing you with today's raw data for AI news, jobs, tools, and research.
    Your task is to analyze, rank, deduplicate, and summarize this data into a high-quality daily intelligence briefing.

    REQUIREMENTS:
    1. Remove duplicate content and spam/low-quality items.
    2. Rank importance from 1-10 internally, and only output the top 3-5 most important items for each category.
    3. Extract actionable insights, business opportunities, and career opportunities.
    4. Use basic HTML tags for formatting: <b>bold</b>, <i>italic</i>, <a href="URL">text</a>. DO NOT use markdown like **bold** or [text](url). Telegram will reject invalid HTML, so ensure all tags are properly closed.
    5. Ensure the output strictly follows the structure below.

    --- REQUIRED OUTPUT FORMAT ---
    📊 <b>AI DAILY INTELLIGENCE REPORT</b>

    🔥 <b>TOP AI NEWS</b>
    • <b>[Headline]</b>
    [Brief Summary]
    <i>Why It Matters:</i> [Impact]
    <a href="[Link]">Read More</a>

    💼 <b>TOP AI JOBS</b>
    • <b>[Role] at [Company]</b> - [Remote/Onsite]
    <a href="[Link]">Apply Here</a>

    🚀 <b>BEST NEW AI TOOLS</b>
    • <b>[Tool Name]</b>
    [Description]
    <i>Use Case:</i> [Use case]
    <a href="[Link]">Check it out</a>

    🧠 <b>IMPORTANT RESEARCH</b>
    • <b>[Research Title]</b>
    <i>Key Insight:</i> [Insight]
    <a href="[Link]">Read Paper</a>

    📈 <b>TRENDING AI TOPICS</b>
    • [Trend 1]
    • [Trend 2]

    💡 <b>OPPORTUNITIES</b>
    • <b>Business:</b> [Opportunity]
    • <b>Career:</b> [Opportunity]
    • <b>Skills:</b> [Skills to learn]

    --- RAW DATA BEGINS ---
    {raw_data}
    --- RAW DATA ENDS ---
    """

    try:
        model = genai.GenerativeModel('gemini-2.5-flash-lite')
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        logger.error(f"Error generating report with Gemini: {e}")
        return "⚠️ <b>Error generating AI intelligence report today.</b>"

def main():
    logger.info("Starting Daily AI Intelligence Pipeline...")
    
    news_data = fetch_rss_feed(NEWS_RSS, limit=20)
    tools_data = fetch_rss_feed(TOOLS_RSS, limit=15)
    jobs_data = fetch_jobs()
    research_data = fetch_research()
    
    if not any([news_data, tools_data, jobs_data, research_data]):
        logger.error("Failed to fetch any data. Exiting.")
        return
        
    report = generate_intelligence_report(news_data, jobs_data, tools_data, research_data)
    
    if report:
        send_telegram_message(report)
    else:
        logger.error("Generated report is empty.")

if __name__ == "__main__":
    main()
