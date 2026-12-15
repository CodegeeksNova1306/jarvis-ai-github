"""
J.A.R.V.I.S. — Web Search module
Searches the web reliably using DuckDuckGo Lite & DuckDuckGo API (no API key needed).
"""

import urllib.request
import urllib.parse
import json
import webbrowser
from bs4 import BeautifulSoup


def search_web(query: str, max_results: int = 5) -> list:
    """
    Search the web for a query and return a list of result dicts.
    Each dict has keys: 'title', 'url', 'snippet'.
    """
    results = []

    # Method 1: DuckDuckGo Lite (reliable, HTML-based, not blocked)
    try:
        data = urllib.parse.urlencode({'q': query}).encode('utf-8')
        req = urllib.request.Request(
            'https://lite.duckduckgo.com/lite/',
            data=data,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }
        )
        with urllib.request.urlopen(req, timeout=7) as response:
            html = response.read()

        soup = BeautifulSoup(html, 'html.parser')
        links = soup.find_all('a', class_='result-link')
        snippets = soup.find_all('td', class_='result-snippet')

        for i in range(min(len(links), max_results)):
            title = links[i].get_text(strip=True)
            url = links[i].get('href', '')
            snippet = snippets[i].get_text(strip=True) if i < len(snippets) else ""
            if title and url:
                results.append({
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                })

        if results:
            return results
    except Exception as e:
        print(f"[Search] DuckDuckGo Lite error: {e}")

    # Method 2: DuckDuckGo Instant Answer API fallback
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            
        abstract = data.get('AbstractText', '')
        source_url = data.get('AbstractURL', '')
        heading = data.get('Heading', query)

        if abstract:
            results.append({
                "title": heading,
                "url": source_url,
                "snippet": abstract,
            })
            return results

        # Related topics
        for item in data.get('RelatedTopics', [])[:max_results]:
            if 'Text' in item and 'FirstURL' in item:
                results.append({
                    "title": item.get('Text', '')[:60] + "...",
                    "url": item.get('FirstURL', ''),
                    "snippet": item.get('Text', ''),
                })
        if results:
            return results
    except Exception as e:
        print(f"[Search] DuckDuckGo API error: {e}")

    return [{"title": "No results", "url": f"https://www.google.com/search?q={urllib.parse.quote(query)}", "snippet": f"No direct results found. Click link to search Google for '{query}'."}]


def format_results(results: list) -> str:
    """Format search results into a readable string for the chat display."""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        if r["url"]:
            lines.append(f"   🔗 {r['url']}")
        if r["snippet"]:
            lines.append(f"   {r['snippet']}")
        lines.append("")
    return "\n".join(lines).strip()


def open_top_result(results: list):
    """Open the first result's URL in the default browser."""
    if results and results[0].get("url"):
        webbrowser.open(results[0]["url"])
