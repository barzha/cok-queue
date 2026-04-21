import re
import phonenumbers


def normalize_phone(phone: str) -> str | None:
    """
    Нормалізує номер телефону до формату +380XXXXXXXXX.
    Повертає None якщо номер невалідний.
    """
    try:
        # Прибираємо все крім цифр та +
        cleaned = re.sub(r"[^\d+]", "", phone.strip())

        # Якщо починається з 0 - додаємо 38
        if cleaned.startswith("0"):
            cleaned = "38" + cleaned

        # Якщо без + - додаємо
        if not cleaned.startswith("+"):
            cleaned = "+" + cleaned

        parsed = phonenumbers.parse(cleaned, None)

        if not phonenumbers.is_valid_number(parsed):
            return None

        return phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.E164
        )
    except Exception:
        return None


def is_valid_phone(phone: str) -> bool:
    return normalize_phone(phone) is not None