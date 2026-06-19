import re

BOOKING_KEYWORDS = (
    "reserv",
    "agend",
    "mesa",
    "turno",
    "disponib",
    "lugar",
    "booking",
    "appointment",
)

CANCEL_KEYWORDS = ("cancelar", "salir", "abortar", "no quiero", "olvidate")

CONFIRM_YES = ("si", "sí", "yes", "ok", "dale", "confirmo", "confirmar")
CONFIRM_NO = ("no", "nop", "negativo", "cancelar")


def is_booking_intent(text: str) -> bool:
    lower = text.lower().strip()
    return any(k in lower for k in BOOKING_KEYWORDS)


def is_cancel_intent(text: str) -> bool:
    lower = text.lower().strip()
    return any(k in lower for k in CANCEL_KEYWORDS)


def is_confirm_yes(text: str) -> bool:
    lower = text.lower().strip()
    return lower in CONFIRM_YES or lower.startswith("si ") or lower == "s"


def is_confirm_no(text: str) -> bool:
    lower = text.lower().strip()
    return lower in CONFIRM_NO


def parse_party_size(text: str) -> int | None:
    lower = text.lower().strip()
    match = re.search(r"\b(\d{1,2})\b", lower)
    if not match:
        word_map = {
            "uno": 1,
            "una": 1,
            "dos": 2,
            "tres": 3,
            "cuatro": 4,
            "cinco": 5,
            "seis": 6,
            "siete": 7,
            "ocho": 8,
        }
        for word, n in word_map.items():
            if word in lower:
                return n
        return None
    n = int(match.group(1))
    if 1 <= n <= 30:
        return n
    return None
