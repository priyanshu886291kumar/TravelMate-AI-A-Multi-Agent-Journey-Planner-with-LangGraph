import os
from dotenv import load_dotenv

load_dotenv()

try:
    from tavily import TavilyClient
except ImportError:
    TavilyClient = None


def tavily_search(query: str, max_results: int = 5) -> str:
    """
    Performs focused web searches using the Tavily Search API.
    Used by the hotel research agent to discover verified hotels, stays, and pricing.
    """
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return (
            "Tavily API error: TAVILY_API_KEY is missing.\n"
            "Please add TAVILY_API_KEY to your .env file for live hotel research."
        )

    if TavilyClient is None:
        return (
            "Tavily module not installed.\n"
            "Please install it using: pip install tavily-python"
        )

    try:
        client = TavilyClient(api_key=api_key)
        response = client.search(
            query=query,
            max_results=max_results
        )

        results = []
        for i, r in enumerate(response.get("results", []), 1):
            title   = r.get("title", "Unknown")
            url     = r.get("url", "")
            snippet = r.get("content", "").strip()
            if len(snippet) > 300:
                snippet = snippet[:300].rsplit(" ", 1)[0] + "..."
            results.append(f"{i}. **{title}**\n   {url}\n   {snippet}")

        return "\n\n".join(results) if results else "No accommodations found."

    except Exception as e:
        return f"Tavily search failed: {e}"
