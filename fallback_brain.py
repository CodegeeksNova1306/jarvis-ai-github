from __future__ import annotations

"""
J.A.R.V.I.S. — Fallback Brain
Provides autonomous, zero-API-key conversational intelligence, question answering,
and live web search synthesis when the Gemini API is rate-limited or unavailable.
Tier 1: Local Qwen 3.5 2B (Ollama) with SkillManager tool calling (if Ollama is active).
Tier 2: Offline math calculations & predefined conversational templates.
Tier 3: Wikipedia encyclopedia summaries.
Tier 4: Live DuckDuckGo web search synthesis.
"""

import urllib.request
import urllib.parse
import json
import re
import math
import random
import os
from typing import Any, Optional
import requests

from web_search import search_web, format_results

# Allow overriding the host if running in Docker/WSL or a Cloud VPS connecting back home
CUSTOM_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_HOSTS = [CUSTOM_HOST, "http://localhost:11434", "http://host.docker.internal:11434"]
DEFAULT_FALLBACK_MODEL = "qwen3.5:2b"

_detected_ollama_host = None
_detected_ollama_model = None

def get_ollama_info() -> tuple[Optional[str], Optional[str]]:
    """
    Dynamically identifies the installed Qwen model tag (e.g. qwen3.5:2b, qwen2.5-coder:3b)
    so Jarvis never fails with a 404 Model Not Found error.
    """
    global _detected_ollama_host, _detected_ollama_model

    for host in OLLAMA_HOSTS:
        try:
            res = requests.get(f"{host}/api/tags", timeout=2.0)
            if res.status_code == 200:
                _detected_ollama_host = host
                data = res.json()
                models = [m.get("name", "") for m in data.get("models", [])]

                # Expanded candidate list to catch coder variants and newer parameters
                candidates = [
                    "qwen3.5:2b", "qwen2.5-coder:3b", "qwen2.5:3b", 
                    "qwen2.5:1.5b", "qwen3.5", "qwen2.5:latest", 
                    "qwen:2b", "qwen"
                ]
                
                chosen = None
                for cand in candidates:
                    for m in models:
                        if m == cand or m.startswith(cand):
                            chosen = m
                            break
                    if chosen:
                        break

                # Fallback: Just grab anything with 'qwen' in the name
                if not chosen:
                    for m in models:
                        if "qwen" in m.lower():
                            chosen = m
                            break

                # Ultimate Fallback: Grab the first available model so it doesn't crash
                if not chosen and models:
                    chosen = models[0]
                elif not chosen:
                    chosen = DEFAULT_FALLBACK_MODEL

                _detected_ollama_model = chosen
                print(f"[FallbackBrain] Bound to Ollama at {host} using model '{chosen}'")
                return _detected_ollama_host, _detected_ollama_model
        except Exception:
            continue

    return None, None


def is_ollama_ready(base_url: Optional[str] = None) -> bool:
    """Quick health check to verify the local Ollama server is running."""
    if base_url:
        try:
            res = requests.get(f"{base_url}/api/tags", timeout=1.5)
            return res.status_code == 200
        except Exception:
            return False
    host, _ = get_ollama_info()
    return host is not None


def call_local_qwen(
    prompt: str,
    system_prompt: str = "You are Jarvis, a concise and helpful AI assistant.",
    enable_thinking: bool = False,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Sends a prompt to local qwen3.5:2b optimized for a 7 GB RAM Intel i5 laptop.
    """
    host, detected_model = get_ollama_info()
    active_host = base_url or host
    active_model = model or detected_model or DEFAULT_FALLBACK_MODEL

    if not active_host:
        raise ConnectionError("Local Ollama server is not running on 127.0.0.1:11434.")

    payload = {
        "model": active_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "think": enable_thinking,  # False skips <think> tokens for 3-5s replies
        "keep_alive": "1m",        # Frees ~2.5 GB RAM 1 minute after responding
        "options": {
            "num_ctx": 4096,       # Caps context window to prevent RAM spikes
            "temperature": 0.4,
        },
    }

    response = requests.post(
        f"{active_host}/api/chat",
        json=payload,
        timeout=45,  # Generous timeout for cold-loading the model on CPU
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def run_jarvis_with_skills(
    user_prompt: str,
    skills=None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Executes a prompt against local Qwen 3.5 2B with tool calling for SkillManager.
    """
    host, detected_model = get_ollama_info()
    active_host = base_url or host or "http://127.0.0.1:11434"
    active_model = model or detected_model or DEFAULT_FALLBACK_MODEL

    if skills is None:
        try:
            from skill_manager import get_skill_manager
            skills = get_skill_manager()
        except Exception:
            skills = None

    messages = [
        {
            "role": "system",
            "content": (
                "You are Jarvis, a polite, highly capable desktop AI assistant. "
                "Use your registered tools whenever the user asks to read, create, or edit "
                "PDF, Word (.docx), Excel (.xlsx), or PowerPoint (.pptx) files, or run custom skills. "
                "When calling tools, always supply the required parameters."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    tools = skills.get_ollama_tools() if skills else []

    payload: dict[str, Any] = {
        "model": active_model,
        "messages": messages,
        "stream": False,
        "think": False,       # Fast execution on 7 GB RAM Intel i5
        "keep_alive": "1m",
        "options": {"num_ctx": 4096, "temperature": 0.2},
    }
    if tools:
        payload["tools"] = tools

    res = requests.post(f"{active_host}/api/chat", json=payload, timeout=60)
    res.raise_for_status()
    msg = res.json().get("message", {})

    # Check if Qwen 3.5 decided to invoke one of your skills
    if msg.get("tool_calls") and skills:
        messages.append(msg)
        for call in msg["tool_calls"]:
            func_obj = call.get("function", {})
            fn_name = func_obj.get("name")
            fn_args = func_obj.get("arguments", {})

            # Robustness: Ollama may return arguments as a serialized JSON string
            if isinstance(fn_args, str):
                try:
                    fn_args = json.loads(fn_args)
                except Exception:
                    fn_args = {}

            print(f"[Jarvis] Executing skill '{fn_name}' with args: {fn_args}")
            tool_output = skills.execute(fn_name, **fn_args)
            messages.append(
                {
                    "role": "tool",
                    "content": str(tool_output),
                }
            )

        # Send tool execution result back to Qwen 3.5 for final confirmation
        follow_up = requests.post(
            f"{active_host}/api/chat",
            json={
                "model": active_model,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {"num_ctx": 4096},
            },
            timeout=60,
        )
        follow_up.raise_for_status()
        return follow_up.json().get("message", {}).get("content", "")

    return msg.get("content", "")


# Predefined conversational knowledge
CONVERSATIONAL_PATTERNS = [
    (r"\b(hello|hi|hey|greetings)\b", [
        "Good day, sir. At your service.",
        "Hello, sir. How can I assist you right now?",
        "Greetings. All offline and live search systems are operational.",
    ]),
    (r"\b(who are you|what is your name|what are you)\b", [
        "I am J.A.R.V.I.S. — Just A Rather Very Intelligent System. Your personal AI desktop assistant.",
    ]),
    (r"\b(how are you|how do you do|how's it going)\b", [
        "All internal protocols and search systems are functioning at peak efficiency, sir.",
        "Operational and ready for your next directive, sir.",
    ]),
    (r"\b(thank you|thanks|good job|well done)\b", [
        "Always a pleasure to be of service, sir.",
        "You're very welcome, sir.",
        "Glad I could assist.",
    ]),
    (r"\b(tell me a joke|joke|something funny)\b", [
        "Why do programmers prefer dark mode? Because light attracts bugs.",
        "There are only 10 types of people in the world: those who understand binary, and those who don't.",
        "I told my computer I needed a break, and now it won't stop sending me Kit-Kat ads.",
        "Why did the database administrator leave his wife? She had one-to-many relationships.",
    ]),
]


def try_calculate(query: str):
    """Attempt to solve basic mathematical expressions safely."""
    cleaned = re.sub(r'^(what is|calculate|solve|evaluate)\s+', '', query.lower().strip()).strip()
    cleaned = re.sub(r'[?!=]', '', cleaned).strip()

    if re.match(r'^[\d\s+\-*/^().,%sqrtpie]+$', cleaned):
        try:
            safe_dict = {
                "sqrt": math.sqrt,
                "sin": math.sin,
                "cos": math.cos,
                "tan": math.tan,
                "pi": math.pi,
                "e": math.e,
                "pow": pow,
                "abs": abs,
            }
            expr = cleaned.replace('^', '**')
            result = eval(expr, {"__builtins__": None}, safe_dict)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return f"The result of {cleaned} is {result:,}." if isinstance(result, (int, float)) else f"The result is {result}."
        except Exception:
            return None
    return None


def get_wikipedia_summary(query: str):
    """Retrieve an encyclopedia summary from Wikipedia REST API."""
    clean_q = re.sub(r'^(what is|who is|who was|tell me about|explain|where is)\s+', '', query.lower().strip())
    clean_q = clean_q.rstrip('?').strip()

    if not clean_q or len(clean_q) < 3:
        return None

    wiki_title = urllib.parse.quote(clean_q.title())
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_title}"
    req = urllib.request.Request(url, headers={'User-Agent': 'JarvisDesktopAssistant/2.0'})

    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            extract = data.get('extract')
            page_url = data.get('content_urls', {}).get('desktop', {}).get('page', '')
            title = data.get('title', clean_q)

            if extract and not extract.startswith("May refer to"):
                sentences = extract.split('. ')
                short_extract = ". ".join(sentences[:3]) + "."
                return {
                    "title": title,
                    "summary": short_extract,
                    "url": page_url,
                }
    except Exception:
        pass
    return None


def synthesize_web_search(query: str) -> dict:
    """Perform a live web search and synthesize the snippets into an answer."""
    results = search_web(query, max_results=4)
    if not results or (len(results) == 1 and results[0]["title"] == "No results"):
        simplified = re.sub(r'\b(latest|recent|news|update|updates|today|current|on|about)\b', '', query, flags=re.IGNORECASE).strip()
        simplified = re.sub(r'\s+', ' ', simplified)
        if simplified and simplified.lower() != query.lower():
            results = search_web(simplified, max_results=4)

    if not results or (len(results) == 1 and results[0]["title"] == "No results"):
        return {
            "answer": f"I couldn't locate specific web results for '{query}'. Click below to search directly:",
            "sources": results,
            "speak_text": f"I couldn't find definitive web results for {query}."
        }

    informative_snippets = []
    for r in results:
        snip = r.get("snippet", "").strip()
        if snip and len(snip) > 25:
            informative_snippets.append(snip)

    if informative_snippets:
        top_snippet = informative_snippets[0]
        top_snippet = re.sub(r'\s+', ' ', top_snippet)
        speak = f"According to web search results: {top_snippet[:220]}."
        answer = f"Based on live search results for **\"{query}\"**:\n\n{top_snippet}"
        if len(informative_snippets) > 1:
            answer += f"\n\n{informative_snippets[1]}"
    else:
        top_title = results[0]["title"]
        speak = f"The top search result for {query} is {top_title}."
        answer = f"Top result for **\"{query}\"**:\n\n{top_title}"

    formatted = format_results(results)
    full_response = f"{answer}\n\n📚 **Sources & References:**\n{formatted}"

    return {
        "answer": full_response,
        "sources": results,
        "speak_text": speak,
    }


def fallback_answer(query: str) -> dict:
    """
    Main fallback solver. Resolves questions without needing external cloud AI API keys.
    Tier 1: Local Qwen 3.5 2B (Ollama) with SkillManager tool calling (if Ollama is active).
    Tier 2: Offline math calculations & predefined conversational templates.
    Tier 3: Wikipedia encyclopedia summaries.
    Tier 4: Live DuckDuckGo web search synthesis.
    """
    # 0. Check if local Ollama server is running with Qwen 3.5 2B
    if is_ollama_ready():
        try:
            print("[FallbackBrain] Local Ollama is ready. Invoking Qwen with SkillManager...")
            from skill_manager import get_skill_manager
            skills = get_skill_manager()
            qwen_resp = run_jarvis_with_skills(query, skills)
            if qwen_resp:
                return {
                    "response": f"🦙 *(Local Qwen Engine)*\n\n{qwen_resp}",
                    "speak_text": qwen_resp,
                }
        except Exception as e:
            print(f"[FallbackBrain] Ollama Qwen execution note: {e}. Falling back to heuristic solver.")

    q = query.strip()

    # 1. Check math expressions
    math_ans = try_calculate(q)
    if math_ans:
        return {
            "response": f"🔢 {math_ans}",
            "speak_text": math_ans,
        }

    # 2. Check conversational patterns
    for pattern, responses in CONVERSATIONAL_PATTERNS:
        if re.search(pattern, q, re.IGNORECASE):
            chosen = random.choice(responses)
            return {
                "response": chosen,
                "speak_text": chosen,
            }

    # 3. Check Wikipedia for entity definitions (what is X, who is Y)
    if any(q.lower().startswith(p) for p in ("who is", "who was", "what is", "tell me about", "define", "where is")):
        wiki = get_wikipedia_summary(q)
        if wiki:
            resp = (
                f"📖 **{wiki['title']}**\n\n"
                f"{wiki['summary']}\n\n"
                f"🔗 {wiki['url']}"
            )
            return {
                "response": resp,
                "speak_text": wiki['summary'],
            }

    # 4. Live Web Search & Synthesis
    clean_search = re.sub(r'^(search for|search|look up|google|find info on|find)\s+', '', q, flags=re.IGNORECASE).strip()
    synth = synthesize_web_search(clean_search or q)
    return {
        "response": synth["answer"],
        "speak_text": synth["speak_text"],
    }
