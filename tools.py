import os

from dotenv import load_dotenv
from langchain.tools import tool
from tavily import TavilyClient

load_dotenv()

tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


@tool(response_format="content_and_artifact")
def web_search(query: str) -> tuple[str, list[dict[str, str]]]:
    """Search the web for recent, reliable information and return source titles, URLs, and snippets."""
    results = tavily.search(query=query, max_results=5, include_raw_content=True)
    sources = [
        {
            "title": result["title"],
            "url": result["url"],
            "snippet": (result.get("content") or "").strip()[:300],
            "page_text": (result.get("raw_content") or "").strip()[:3000],
        }
        for result in results["results"]
    ]
    summaries = [
        f"Title: {source['title']}\nURL: {source['url']}\nSnippet: {source['snippet']}\n"
        for source in sources
    ]
    return "\n----\n".join(summaries), sources

