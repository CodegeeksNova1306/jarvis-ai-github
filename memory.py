"""
J.A.R.V.I.S. — Long-term Memory & Personalization Module
Maintains persistent user profile, preferences, conversation summaries,
and custom facts across sessions in memory.json.
"""

import os
import json
import datetime
import re

MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")


class JarvisMemory:
    """Manages persistent long-term memory and preferences for J.A.R.V.I.S."""

    def __init__(self, memory_file: str = MEMORY_FILE):
        self.memory_file = memory_file
        self.data = self._load()

    def _default_memory(self) -> dict:
        return {
            "user_profile": {
                "name": "Pragyan",
                "title": "sir",
                "created_at": datetime.datetime.now().isoformat()
            },
            "preferences": {},
            "facts": [],
            "conversation_notes": []
        }

    def _load(self) -> dict:
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "user_profile" not in data:
                        data["user_profile"] = {"name": "Pragyan", "title": "sir"}
                    if "preferences" not in data:
                        data["preferences"] = {}
                    if "facts" not in data:
                        data["facts"] = []
                    if "conversation_notes" not in data:
                        data["conversation_notes"] = []
                    return data
            except Exception as e:
                print(f"[Memory] Load error: {e}")
        return self._default_memory()

    def _save(self):
        try:
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[Memory] Save error: {e}")

    # ── Fact Management ──────────────────────────────────────────────

    def add_fact(self, fact_text: str, category: str = "general") -> bool:
        """Add a memory fact if not already present."""
        clean = fact_text.strip().rstrip(".").strip()
        if not clean:
            return False

        # Avoid exact duplicates
        for item in self.data["facts"]:
            if item.get("fact", "").lower() == clean.lower():
                return False

        self.data["facts"].append({
            "fact": clean,
            "category": category,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        self._save()
        return True

    def remove_fact(self, query: str) -> list:
        """Remove facts matching a search keyword."""
        q = query.lower().strip()
        removed = []
        kept = []
        for item in self.data["facts"]:
            if q in item.get("fact", "").lower():
                removed.append(item.get("fact"))
            else:
                kept.append(item)
        if removed:
            self.data["facts"] = kept
            self._save()
        return removed

    # ── Preference Management ────────────────────────────────────────

    def set_preference(self, key: str, value: str):
        """Set a named user preference (e.g. 'theme', 'preferred_editor')."""
        self.data["preferences"][key.lower().strip()] = str(value).strip()
        self._save()

    def get_preference(self, key: str, default=None):
        return self.data["preferences"].get(key.lower().strip(), default)

    def set_user_name(self, name: str):
        self.data["user_profile"]["name"] = name.strip()
        self._save()

    def get_user_name(self) -> str:
        return self.data["user_profile"].get("name", "sir")

    def set_user_title(self, title: str):
        self.data["user_profile"]["title"] = title.strip()
        self._save()

    def get_user_title(self) -> str:
        return self.data["user_profile"].get("title", "sir")

    # ── Conversation Notes ───────────────────────────────────────────

    def add_conversation_note(self, note: str):
        """Record an important summary or topic from a conversation."""
        if not note:
            return
        self.data["conversation_notes"].append({
            "note": note.strip(),
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        # Keep last 25 notes to prevent unbounded growth
        if len(self.data["conversation_notes"]) > 25:
            self.data["conversation_notes"] = self.data["conversation_notes"][-25:]
        self._save()

    # ── Auto-Extraction from User Query ──────────────────────────────

    def auto_learn_from_text(self, text: str) -> str:
        """
        Check for explicit memory triggers like 'remember that...', 'my name is...',
        'my favorite X is Y', 'call me X', etc.
        Returns a confirmation message if a fact was learned, or None.
        """
        clean = text.strip()
        lower = clean.lower()

        # 1. "remember that [fact]" or "remember [fact]"
        m = re.match(r"^(?:please\s+)?remember(?:\s+that)?\s+(.+)$", lower, re.IGNORECASE)
        if m:
            fact = m.group(1).strip()
            # Normalize first-person references: "I like..." -> "User likes..."
            self.add_fact(fact, category="user_directive")
            return f"I have committed that to memory, sir: \"{fact}\"."

        # 2. "my name is [name]" or "call me [name]"
        m_name = re.match(r"^(?:my\s+name\s+is|call\s+me)\s+([A-Za-z0-9_\- ]+)$", lower, re.IGNORECASE)
        if m_name:
            new_name = clean.split()[-1].strip().title()
            self.set_user_name(new_name)
            self.add_fact(f"User's name is {new_name}", category="profile")
            return f"Understood, sir. I shall address you as {new_name} from now on."

        # 3. "my favorite [X] is [Y]"
        m_fav = re.match(r"^my\s+favou?rite\s+([\w\s]+?)\s+is\s+(.+)$", lower, re.IGNORECASE)
        if m_fav:
            item = m_fav.group(1).strip()
            val = m_fav.group(2).strip()
            self.set_preference(f"favorite_{item}", val)
            self.add_fact(f"User's favorite {item} is {val}", category="preference")
            return f"Noted, sir. Your favorite {item} is {val}."

        # 4. "I prefer [X] over [Y]" or "I prefer [X]"
        m_pref = re.match(r"^i\s+prefer\s+(.+)$", lower, re.IGNORECASE)
        if m_pref:
            pref = m_pref.group(1).strip()
            self.add_fact(f"User prefers {pref}", category="preference")
            return f"Noted your preference, sir: {pref}."

        return None

    # ── Context Generation for Gemini Brain ──────────────────────────

    def get_system_prompt_context(self) -> str:
        """
        Generates a concise markdown context block for the Gemini Brain system prompt
        so the assistant always recalls the user's name, preferences, and facts.
        """
        profile = self.data.get("user_profile", {})
        prefs = self.data.get("preferences", {})
        facts = self.data.get("facts", [])
        notes = self.data.get("conversation_notes", [])

        lines = ["\n[User Long-Term Memory & Profile Context]"]
        user_name = profile.get("name", "User")
        title = profile.get("title", "sir")
        lines.append(f"- User Name: {user_name} (Address as '{title}' or '{user_name}')")

        if prefs:
            lines.append("- Preferences:")
            for k, v in prefs.items():
                lines.append(f"  • {k.replace('_', ' ').title()}: {v}")

        if facts:
            lines.append("- Known Facts & Directives:")
            # Use up to 15 most recent facts
            for item in facts[-15:]:
                lines.append(f"  • {item.get('fact')}")

        if notes:
            lines.append("- Recent Context Notes:")
            for n in notes[-5:]:
                lines.append(f"  • {n.get('note')}")

        lines.append("[End of User Memory]\n")
        return "\n".join(lines)

    # ── Human-Readable Summary ───────────────────────────────────────

    def get_memory_summary(self) -> str:
        """Return formatted summary for 'what do you remember about me' command."""
        profile = self.data.get("user_profile", {})
        prefs = self.data.get("preferences", {})
        facts = self.data.get("facts", [])
        notes = self.data.get("conversation_notes", [])

        lines = ["🧠 **J.A.R.V.I.S. Neural Memory Bank**\n"]
        lines.append(f"👤 **User Profile:** {profile.get('name', 'sir')} (Preferred Title: {profile.get('title', 'sir')})")

        if prefs:
            lines.append("\n⭐ **Saved Preferences:**")
            for k, v in prefs.items():
                lines.append(f"  • **{k.replace('_', ' ').title()}**: {v}")

        if facts:
            lines.append(f"\n📝 **Remembered Facts ({len(facts)}):**")
            for item in facts:
                ts = item.get("timestamp", "")
                cat = item.get("category", "general")
                lines.append(f"  • [{ts}] *({cat})* {item.get('fact')}")
        else:
            lines.append("\n📝 **Remembered Facts:** None yet. Say *'remember that [fact]'* to teach me.")

        if notes:
            lines.append(f"\n💭 **Conversation Highlights ({len(notes)}):**")
            for n in notes[-5:]:
                lines.append(f"  • [{n.get('timestamp', '')}] {n.get('note')}")

        lines.append("\n💡 *Commands:*")
        lines.append("  • *'remember that [fact]'* — Save a new fact")
        lines.append("  • *'forget [keyword]'* — Remove a fact")
        lines.append("  • *'clear memory'* — Reset memory bank")

        return "\n".join(lines)

    def clear_memory(self):
        """Reset memory to default."""
        self.data = self._default_memory()
        self._save()


# Singleton instance
_memory_instance = None

def get_memory() -> JarvisMemory:
    global _memory_instance
    if _memory_instance is None:
        _memory_instance = JarvisMemory()
    return _memory_instance
