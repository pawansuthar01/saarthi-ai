import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ConversationStyle:
    language: str
    is_new_chat: bool
    is_greeting: bool
    requested_language: str | None = None


class ConversationStyleLayer:
    """Keeps the assistant conversational without changing planning or tools."""

    _greeting_pattern = re.compile(
        r"^\s*(hi+|hello|hey+|namaste|namaskar|good\s+(morning|afternoon|evening))\s*[!.?]*\s*$",
        re.IGNORECASE,
    )

    def resolve(self, user_message: str, context: dict) -> ConversationStyle:
        recent_messages = context.get("recent_messages") or []
        current_id = str((context.get("current_message") or {}).get("id") or "")
        earlier_messages = [
            message for message in recent_messages if str(message.get("id") or "") != current_id
        ]
        # The current message is included in recent_messages without an id in older rows,
        # so a one-message chat is always new.
        is_new_chat = len(recent_messages) <= 1 or not earlier_messages and len(recent_messages) <= 1
        is_greeting = bool(self._greeting_pattern.match(user_message))
        requested_language = self.requested_language(user_message)
        return ConversationStyle(
            language=requested_language or self._response_language(user_message, context),
            is_new_chat=is_new_chat,
            is_greeting=is_greeting,
            requested_language=requested_language,
        )

    @staticmethod
    def requested_language(user_message: str) -> str | None:
        message = user_message.casefold().strip()
        commands = {
            "Hindi": ("hindi", "हिंदी", "हिन्दी"),
            "English": ("english", "अंग्रेज़ी", "अंग्रेजी"),
            "Hinglish": ("hinglish",),
        }
        action_words = ("karo", "kro", "kar do", "karna", "mein", "me", "language", "bhasha")
        for language, labels in commands.items():
            if any(label in message for label in labels) and (
                len(message.split()) == 1 or any(action in message for action in action_words)
            ):
                return language
        return None

    def instructions(self, style: ConversationStyle) -> list[str]:
        instructions = [
            "Sound like a concise, friendly human assistant. Do not sound like a CRM, database viewer, or workflow log.",
            "Do not mention past chats, memories, profile facts, searches, or saved preferences unless they directly answer the current request or the user asks about them.",
            "Do not push jobs, schemes, or another opportunity category in a greeting or general chat. Let the user lead.",
            "Avoid stock phrases such as 'I am here to help', 'Would you like', and repetitive capability lists.",
            "Never use honorifics such as ji, sir, ma'am, or overly formal phrasing unless the user explicitly asks for that tone.",
            "For an existing conversation, continue the current topic naturally; do not welcome the user again.",
        ]
        if style.is_new_chat:
            instructions.append("This is a new chat. For a greeting, welcome the user only and do not introduce history or recommendations.")
        if style.language:
            instructions.append(f"Write the complete response in {style.language}.")
        return instructions

    def _response_language(self, user_message: str, context: dict) -> str:
        # A meaningful language signal in the current turn wins. Short greetings such
        # as "Hi" are ambiguous, so they intentionally fall back to the saved setting.
        message = user_message.strip()
        script_languages = (
            (r"[\u0900-\u097F]", "Hindi"),
            (r"[\u0980-\u09FF]", "Bengali"),
            (r"[\u0A00-\u0A7F]", "Punjabi"),
            (r"[\u0A80-\u0AFF]", "Gujarati"),
            (r"[\u0B80-\u0BFF]", "Tamil"),
            (r"[\u0C00-\u0C7F]", "Telugu"),
            (r"[\u0C80-\u0CFF]", "Kannada"),
            (r"[\u0D00-\u0D7F]", "Malayalam"),
        )
        for pattern, language in script_languages:
            if re.search(pattern, message):
                return language
        words = re.findall(r"[A-Za-z]{2,}", message.lower())
        hindi_markers = {
            "mujhe", "mera", "meri", "chahiye", "karo", "kijiye", "batao", "bataiye",
            "kaise", "kya", "hai", "hain", "nahi", "aur", "iske", "mere", "liye",
        }
        english_markers = {
            "what", "where", "when", "why", "how", "find", "show", "tell", "help",
            "please", "jobs", "job", "scholarship", "scheme", "apply", "thanks",
        }
        if len(words) >= 2 and any(word in hindi_markers for word in words):
            return "Hinglish"
        if len(words) >= 2 and any(word in english_markers for word in words):
            return "English"

        profile = context.get("profile") or context.get("user_profile") or {}
        return str(profile.get("language") or "English").strip() or "English"


conversation_style_layer = ConversationStyleLayer()
