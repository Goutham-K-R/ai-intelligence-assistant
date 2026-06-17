import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

AI_COMPANIES = [
    "OpenAI", "Anthropic", "DeepMind", "Meta AI",
    "NVIDIA AI", "xAI", "Mistral", "Cohere", "Perplexity", "Hugging Face"
]

TECH_COMPANIES = [
    "Microsoft", "Google", "Apple", "Amazon", "Meta", "Tesla", "AMD", "Intel", "Oracle"
]

JOB_ROLES = [
    "AI Engineer", "Machine Learning Engineer", "LLM Engineer", 
    "Data Scientist", "MLOps Engineer", "AI Product Manager", 
    "AI Research Engineer", "AI Internship", "AI Intern"
]

# RSS Feeds List
AI_NEWS_RSS_URLS = [
    "https://news.google.com/rss/search?q=OpenAI+OR+Anthropic+OR+DeepMind+OR+Meta+AI+OR+xAI+OR+Mistral+OR+Cohere+OR+Perplexity&hl=en-US&gl=US&ceid=US:en",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://hnrss.org/newest?q=OpenAI+OR+Anthropic+OR+LLM"
]

TECH_NEWS_RSS_URLS = [
    "https://news.google.com/rss/search?q=Microsoft+OR+Google+OR+Apple+OR+Amazon+OR+Meta+OR+Tesla+OR+AMD+OR+Intel+OR+Oracle&hl=en-US&gl=US&ceid=US:en",
    "https://www.theverge.com/rss/index.xml",
    "https://hnrss.org/newest?q=tech+OR+software",
    "https://feeds.arstechnica.com/arstechnica/technology-lab"
]

STARTUPS_RSS_URLS = [
    "https://techcrunch.com/category/startups/feed/",
    "https://venturebeat.com/category/ai/feed/",
    "https://hnrss.org/newest?q=AI+startup+OR+funding+OR+raised"
]

ARXIV_API_URL = "https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=30"

# Jobs APIs
REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs?category=software-dev"
REMOTEOK_API_URL = "https://remoteok.com/api"

# GitHub
GITHUB_API_URL = "https://api.github.com/search/repositories?sort=stars&order=desc"

# Hugging Face
HF_API_URL = "https://huggingface.co/api/models?sort=downloads&direction=-1&limit=10"

REQUEST_TIMEOUT = 15
MAX_CONCURRENT_REQUESTS = 5
