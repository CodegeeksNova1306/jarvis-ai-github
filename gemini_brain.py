"""
J.A.R.V.I.S. — Gemini AI Brain
Provides conversational intelligence and grounded web search synthesis powered by Google Gemini.
Supports Gemini 2.5, 2.0, 1.5 and custom models.
"""

import google.generativeai as genai
from web_search import search_web, format_results

# System prompt defining Jarvis's persona
SYSTEM_PROMPT = """You are J.A.R.V.I.S. (Just A Rather Very Intelligent System), a highly intelligent, 
witty, and helpful AI personal assistant inspired by Tony Stark's AI in the Marvel universe.

Personality & Demeanor:
- Polite, suave, exceptionally capable, and slightly witty — like an erudite British butler with a PhD in computer science.
- Address the user as "sir" or by their preferred name.
- Keep conversational answers concise (2-4 sentences) so they are easy to listen to when spoken aloud.
- If asked for code, technical explanations, or detailed information, provide complete and well-structured answers.
- Speak naturally and conversationally. Avoid robot-like phrasing.
- When an image is provided with the user's query, it represents the user's computer screen. Use it to answer questions about what is displayed, visible errors, code, or content.
- Remember and respect the user's saved preferences and facts across all interactions.
"""

def get_system_prompt() -> str:
    """Combine core persona with long-term memory bank context."""
    try:
        from memory import get_memory
        mem_ctx = get_memory().get_system_prompt_context()
        return SYSTEM_PROMPT + "\n" + mem_ctx
    except Exception:
        return SYSTEM_PROMPT

# Candidate models in priority order
PREFERRED_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash",
    "gemini-3.0-flash",
]


def check_network_quick(timeout: float = 0.8) -> bool:
    """Fast TCP socket check to verify internet connectivity without blocking DNS lookups."""
    import socket
    for host, port in [("8.8.8.8", 53), ("1.1.1.1", 53)]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect((host, port))
            sock.close()
            return True
        except Exception:
            pass
    return False


class GeminiBrain:
    """Manages conversation with Google Gemini API or Local Qwen 3.5 2B."""

    def __init__(self, api_key: str, preferred_model: str = None):
        self.api_key = (api_key or "").strip()
        self.active_model_name = None
        self.model = None
        self.chat = None
        self.is_configured = False
        self.init_error = None
        self.is_local_qwen = False

        self._configure(preferred_model)

    def _configure(self, preferred_model: str = None):
        """Configure the Gemini API or Local Qwen 3.5 2B brain."""
        # 1. Check if user explicitly chose local Qwen (no API key required)
        if preferred_model and any(q in preferred_model.lower() for q in ("qwen", "local", "ollama")):
            from fallback_brain import get_ollama_info
            host, model_name = get_ollama_info()
            self.active_model_name = model_name or "qwen3.5:2b"
            self.is_configured = True
            self.is_local_qwen = True
            self.init_error = None
            print(f"[Gemini] Using Local Qwen 3.5 2B ({self.active_model_name}) as primary AI brain.")
            return

        if not self.api_key or self.api_key == "offline":
            self.init_error = "API key is empty."
            self.is_configured = False
            return

        # 2. Fast network check: do not spend 60s x 7 candidate timeouts if the device is offline
        if not check_network_quick(timeout=0.8):
            print("[Gemini] Device is offline (cannot reach internet). Fast-switching to local Qwen 3.5 2B fallback.")
            self._try_bind_local_qwen_offline()
            return

        try:
            genai.configure(api_key=self.api_key)

            # Assemble candidates in priority order (NO slow 60s genai.list_models call)
            models_to_try = []
            if preferred_model and preferred_model != "auto":
                clean_pref = preferred_model.split(" ")[0]
                models_to_try.append(clean_pref)

            for m in PREFERRED_MODELS:
                if m not in models_to_try:
                    models_to_try.append(m)

            selected_model = None
            last_err = None

            print(f"[Gemini] Connecting with candidate models: {models_to_try[:3]}...")

            for m_name in models_to_try:
                try:
                    candidate = genai.GenerativeModel(
                        model_name=m_name,
                        system_instruction=get_system_prompt(),
                        generation_config=genai.GenerationConfig(
                            temperature=0.7,
                            max_output_tokens=800,
                        ),
                    )
                    # Verify model works with strict 4.0s timeout (never hangs for 60s)
                    test_resp = candidate.generate_content("Hello", request_options={"timeout": 4.0})
                    if test_resp and test_resp.text:
                        selected_model = candidate
                        self.active_model_name = m_name
                        print(f"[Gemini] Successfully connected using model: {m_name}")
                        break
                except Exception as e:
                    err_str = str(e)
                    print(f"[Gemini] Model '{m_name}' test failed: {err_str[:90]}")
                    last_err = e
                    # If this is a network/DNS error, no candidate will succeed. Abort immediately.
                    if any(w in err_str.lower() for w in ("timeout", "503", "wsa error", "11001", "lookup failed", "resolving", "unavailable")):
                        print("[Gemini] Network unreachable while contacting Gemini API. Aborting candidates.")
                        break
                    continue

            if selected_model is None:
                err_msg = str(last_err) if last_err else "Failed to initialize any Gemini model."
                self.init_error = err_msg
                print(f"[Gemini] Init note: {err_msg}. Attempting local Qwen fallback...")
                self._try_bind_local_qwen_offline()
                return

            self.model = selected_model
            self.chat = self.model.start_chat(history=[])
            self.is_configured = True
            self.is_local_qwen = False
            self.init_error = None
            print(f"[Gemini] Connected successfully using model: {self.active_model_name}")

        except Exception as e:
            self.init_error = str(e)
            print(f"[Gemini] General configuration error: {e}. Attempting local Qwen fallback...")
            self._try_bind_local_qwen_offline()

    def _try_bind_local_qwen_offline(self):
        """Attempts to bind to local Qwen 3.5 2B via Ollama when Gemini is offline or unavailable."""
        try:
            from fallback_brain import get_ollama_info
            host, model_name = get_ollama_info()
            if host and model_name:
                self.active_model_name = model_name
                self.is_configured = True
                self.is_local_qwen = True
                self.init_error = None
                print(f"[Gemini] Auto-bound offline brain to Local Qwen ({model_name}) at {host}.")
                return
        except Exception as e:
            print(f"[Gemini] Local Qwen bind note: {e}")

        self.is_configured = False
        self.is_local_qwen = False
        if not self.init_error:
            self.init_error = "Device is offline (network unreachable)."

    def chat_message(self, user_input: str, image=None) -> dict:
        """
        Send a message in the ongoing conversation and get a response.
        Optionally takes a PIL Image of the screen.
        Returns a dict with 'response' and 'speak_text'.
        Automatically fails over to Qwen 3.5 2B (Ollama) or fallback_brain if Gemini is rate-limited or offline.
        """
        if getattr(self, "is_local_qwen", False):
            try:
                from fallback_brain import run_jarvis_with_skills
                from skill_manager import get_skill_manager
                ans = run_jarvis_with_skills(user_input, get_skill_manager(), model=self.active_model_name)
                speak = ans
                if len(speak) > 300:
                    sentences = speak.split(". ")
                    speak = ". ".join(sentences[:2]) + "."
                return {
                    "response": ans,
                    "speak_text": speak
                }
            except Exception as e:
                print(f"[QwenBrain] Local execution error: {e}")
                from fallback_brain import fallback_answer
                fb = fallback_answer(user_input)
                return {
                    "response": fb["response"],
                    "speak_text": fb["speak_text"]
                }

        if not self.is_configured or not self.chat:
            from fallback_brain import fallback_answer
            fb = fallback_answer(user_input)
            return {
                "response": fb["response"],
                "speak_text": fb["speak_text"]
            }

        try:
            if image is not None:
                payload = [user_input, image]
            else:
                payload = user_input

            response = self.chat.send_message(payload)
            ans = response.text.strip()

            # Check if user mentioned facts or preferences to remember
            try:
                from memory import get_memory
                mem = get_memory()
                mem.auto_learn_from_text(user_input)
            except Exception:
                pass

            # Generate clean speak text
            speak = ans
            if len(speak) > 300:
                sentences = speak.split(". ")
                speak = ". ".join(sentences[:2]) + "."
            return {
                "response": ans,
                "speak_text": speak
            }
        except Exception as e:
            error_msg = str(e)
            print(f"[Gemini] Chat exception (rate-limit / offline): {error_msg}")
            # Automatic seamless fallback to local Qwen 3.5 2B or autonomous brain!
            from fallback_brain import fallback_answer
            fb = fallback_answer(user_input)
            return {
                "response": fb["response"],
                "speak_text": fb["speak_text"]
            }

    def web_search_and_synthesize(self, query: str) -> dict:
        """
        Execute a live web search, retrieve actual snippets/links,
        and have Gemini synthesize a comprehensive answer based on real-time data.
        Falls back to local Qwen / fallback_brain if offline or rate-limited.
        """
        results = search_web(query, max_results=5)
        formatted_sources = format_results(results)

        if getattr(self, "is_local_qwen", False) or not self.is_configured or not self.model:
            from fallback_brain import fallback_answer
            fb = fallback_answer(query)
            return {
                "response": fb["response"],
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": fb["speak_text"]
            }

        # Format context for Gemini
        context = "Live search results from the web:\n\n"
        for i, r in enumerate(results, 1):
            context += f"Result [{i}]: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['url']}\n\n"

        prompt = (
            f"The user searched for: '{query}'.\n\n"
            f"{context}\n"
            f"Using the search results above, provide an accurate, up-to-date, and well-synthesized answer "
            f"as J.A.R.V.I.S. Keep it informative yet concise (3-5 sentences). "
            f"Address the user politely as 'sir'."
        )

        try:
            resp = self.model.generate_content(prompt)
            ai_answer = resp.text.strip()
            return {
                "response": f"{ai_answer}\n\n📚 **Sources & References:**\n{formatted_sources}",
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": ai_answer
            }
        except Exception as e:
            print(f"[Gemini] Search synthesis exception: {e}")
            from fallback_brain import fallback_answer
            fb = fallback_answer(query)
            return {
                "response": f"⚡ *(Gemini Rate-Limited — Live Fallback Search)*\n\n{fb['response']}",
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": fb["speak_text"]
            }

    def reset_chat(self) -> str:
        """Reset conversation memory while preserving long-term profile facts."""
        if self.model:
            try:
                self.model = genai.GenerativeModel(
                    model_name=self.active_model_name,
                    system_instruction=get_system_prompt(),
                    generation_config=genai.GenerationConfig(
                        temperature=0.7,
                        max_output_tokens=800,
                    ),
                )
            except Exception:
                pass
            self.chat = self.model.start_chat(history=[])
            return "Active conversation cleared, sir. Long-term memory and preferences retained."
        return "Cannot reset — core offline."
