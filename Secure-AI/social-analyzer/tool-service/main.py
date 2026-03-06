"""
LangChain Tool Enrichment Service — port 8089
Enriches LinkedIn profile analysis with external world context.

Design Patterns applied:
  Singleton — SilverToolConfig       (single config instance, Ag #47)
  Adapter   — TinWikipediaAdapter    (Sn #50) | uniform search interface
  Adapter   — LeadDuckDuckGoAdapter  (Pb #82)
  Adapter   — TelluriumYouTubeAdapter (Te #52)
  Adapter   — BismuthNewsAdapter     (Bi #83)
  Strategy  — AntimonEnrichStrategy  (Sb #51) swappable enrichment pipeline
"""

import os
import asyncio
import re
from abc import ABC, abstractmethod
from typing import Optional, List
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# LangChain tools
from langchain_community.tools import WikipediaQueryRun, DuckDuckGoSearchRun
from langchain_community.utilities import WikipediaAPIWrapper

app = FastAPI(title="LangChain Tool Enrichment Service", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Singleton Pattern
# Silver (Ag, #47) — best conductor → single shared config instance
# ─────────────────────────────────────────────────────────────────────────────
class SilverToolConfig:
    """Singleton: one config instance across the whole tool service."""
    _instance: Optional["SilverToolConfig"] = None

    def __new__(cls) -> "SilverToolConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self):
        self.youtube_api_key = os.getenv("YOUTUBE_API_KEY", "")
        self.news_api_key    = os.getenv("NEWS_API_KEY", "")


# ─────────────────────────────────────────────────────────────────────────────
# Adapter Pattern — uniform search interface across different APIs
# ─────────────────────────────────────────────────────────────────────────────
class AntimonSearchAdapter(ABC):
    """Adapter base: uniform search(query) → str interface for all tools."""

    @abstractmethod
    def search(self, query: str) -> str:
        pass


class TinWikipediaAdapter(AntimonSearchAdapter):
    """Tin (Sn, #50) — protective coating → wraps WikipediaQueryRun."""
    def search(self, query: str) -> str:
        try:
            wiki = WikipediaQueryRun(api_wrapper=WikipediaAPIWrapper(top_k_results=2, doc_content_chars_max=1200))
            result = wiki.run(query)
            return result if result else "No Wikipedia results found."
        except Exception as e:
            return f"Wikipedia search unavailable: {str(e)}"


class LeadDuckDuckGoAdapter(AntimonSearchAdapter):
    """Lead (Pb, #82) — dense, stops everything → wraps DuckDuckGoSearchRun."""
    def search(self, query: str) -> str:
        try:
            ddg = DuckDuckGoSearchRun()
            result = ddg.run(query)
            return result if result else "No web results found."
        except Exception as e:
            return f"DuckDuckGo search unavailable: {str(e)}"


class TelluriumYouTubeAdapter(AntimonSearchAdapter):
    """
    Tellurium (Te, #52) — semiconductor → bridges YouTube API / DuckDuckGo fallback.
    Adapter: Uniform video search; query format: 'name||topics'.
    """
    def __init__(self):
        self._config = SilverToolConfig()
        self._ddg    = LeadDuckDuckGoAdapter()

    def search(self, query: str) -> str:
        name, topics = query.split("||") if "||" in query else (query, query)
        if self._config.youtube_api_key:
            try:
                from googleapiclient.discovery import build
                youtube = build("youtube", "v3", developerKey=self._config.youtube_api_key)
                q = f"{name} {topics[:60]} talk lecture keynote"
                response = youtube.search().list(q=q, part="snippet", type="video", maxResults=3).execute()
                items = response.get("items", [])
                if not items:
                    return "No YouTube videos found."
                lines = [
                    f'• "{i["snippet"]["title"]}" by {i["snippet"]["channelTitle"]} — https://youtube.com/watch?v={i["id"]["videoId"]}'
                    for i in items
                ]
                return "\n".join(lines)
            except Exception:
                pass
        return self._ddg.search(f"site:youtube.com {name} {topics[:60]} talk")


class BismuthNewsAdapter(AntimonSearchAdapter):
    """
    Bismuth (Bi, #83) — post-transition, complex → bridges NewsAPI / DuckDuckGo fallback.
    Adapter: Uniform news search; query format: 'name||topics'.
    """
    def __init__(self):
        self._config = SilverToolConfig()
        self._ddg    = LeadDuckDuckGoAdapter()

    def search(self, query: str) -> str:
        name, topics = query.split("||") if "||" in query else (query, query)
        if self._config.news_api_key:
            try:
                from newsapi import NewsApiClient
                newsapi = NewsApiClient(api_key=self._config.news_api_key)
                articles = newsapi.get_everything(q=f"{name} OR {topics[:60]}",
                                                   language='en', sort_by='relevancy', page_size=4)
                if articles.get('articles'):
                    return "\n".join(
                        f'• {a["title"]} ({a["source"]["name"]}) — {a["url"]}'
                        for a in articles['articles'][:4]
                    )
            except Exception:
                pass
        return self._ddg.search(f"{name} {topics[:60]} recent news 2024 2025")


# ─────────────────────────────────────────────────────────────────────────────
# Strategy Pattern — swappable enrichment pipelines
# Antimony (Sb, #51) → base enrichment strategy
# Polonium (Po, #84) → full 4-source enrichment (default)
# ─────────────────────────────────────────────────────────────────────────────
class AntimonEnrichStrategy(ABC):
    """Strategy: Abstract enrichment pipeline."""

    @abstractmethod
    def enrich(self, name: str, topics: str) -> tuple:
        """Returns (enriched_context: str, sources_used: list[str])"""
        pass


class PoloniumFullEnrichStrategy(AntimonEnrichStrategy):
    """Polonium (Po, #84) — runs all 4 adapters: Wikipedia + DuckDuckGo + YouTube + News."""
    def __init__(self):
        self._wiki    = TinWikipediaAdapter()
        self._ddg     = LeadDuckDuckGoAdapter()
        self._youtube = TelluriumYouTubeAdapter()
        self._news    = BismuthNewsAdapter()
        self._config  = SilverToolConfig()

    def enrich(self, name: str, topics: str) -> tuple:
        wiki_r    = self._wiki.search(f"{name} {topics}")
        ddg_r     = self._ddg.search(f"{name} LinkedIn professional expertise {topics}")
        youtube_r = self._youtube.search(f"{name}||{topics}")
        news_r    = self._news.search(f"{name}||{topics}")

        enriched = f"""
=== WIKIPEDIA CONTEXT ===
Query: {name} {topics[:60]}
{wiki_r}

=== WEB SEARCH CONTEXT (DuckDuckGo) ===
Query: {name} LinkedIn professional {topics[:60]}
{ddg_r}

=== YOUTUBE CONTENT CONTEXT ===
Person: {name} | Topics: {topics[:60]}
{youtube_r}

=== LATEST NEWS CONTEXT ===
{news_r}
""".strip()

        sources = ["Wikipedia", "DuckDuckGo"]
        sources.append("YouTube Data API" if self._config.youtube_api_key else "YouTube (via DuckDuckGo)")
        sources.append("NewsAPI"          if self._config.news_api_key    else "News (via DuckDuckGo)")
        return enriched, sources


# Active strategy (can be swapped at runtime)
_enrichment_strategy: AntimonEnrichStrategy = PoloniumFullEnrichStrategy()

# Backward-compatible config references (via Singleton)
YOUTUBE_API_KEY = SilverToolConfig().youtube_api_key
NEWS_API_KEY    = SilverToolConfig().news_api_key


# ─────────────────────────────────────────────────────────────────────────────
# Request / Response Models
# ─────────────────────────────────────────────────────────────────────────────
class EnrichRequest(BaseModel):
    url: str
    post_content: str

class EnrichResponse(BaseModel):
    enriched_context: str
    sources_used: list[str]

# ─────────────────────────────────────────────────────────────────────────────
# Helpers (unchanged logic)
# ─────────────────────────────────────────────────────────────────────────────
def extract_name_from_url(url: str) -> str:
    """Extract a guessable name from a LinkedIn URL like /in/john-doe/"""
    match = re.search(r'/in/([^/]+)', url)
    if match:
        slug = match.group(1)
        # Convert john-doe-123abc to 'john doe'
        name = re.sub(r'-\w{6,}$', '', slug)  # strip trailing random ID
        return name.replace('-', ' ').title()
    return "this person"

def extract_key_topics(post_content: str) -> str:
    """Extract first 120 chars as a rough topic hint for tools."""
    clean = re.sub(r'[#@\n\r]', ' ', post_content)
    return clean[:120].strip()


# ─────────────────────────────────────────────────────────────────────────────
# Main Endpoint — delegates to active AntimonEnrichStrategy
# ─────────────────────────────────────────────────────────────────────────────
@app.post("/enrich", response_model=EnrichResponse)
def enrich(req: EnrichRequest):
    name   = extract_name_from_url(req.url)
    topics = extract_key_topics(req.post_content)
    enriched, sources_used = _enrichment_strategy.enrich(name, topics)
    return EnrichResponse(enriched_context=enriched, sources_used=sources_used)

@app.get("/health")
def health():
    cfg = SilverToolConfig()
    return {
        "status": "ok",
        "youtube_api": bool(cfg.youtube_api_key),
        "news_api": bool(cfg.news_api_key)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8089)
