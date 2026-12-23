"""Азербайджанские номера: принимаем привычные записи, храним как +994XXXXXXXXX."""
import re


def normalize_phone(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"\+?[0-9 ()\-]+", value):
        raise ValueError("Введите номер в формате +994 50 123 45 67")
    digits = re.sub(r"\D", "", value)
    if value.startswith("+") or digits.startswith("00"):
        digits = digits.removeprefix("00")
        national = digits[3:] if digits.startswith("994") else ""
    elif len(digits) == 12 and digits.startswith("994"):
        national = digits[3:]
    else:
        national = digits[1:] if digits.startswith("0") else ""
    if len(national) != 9 or national.startswith("0"):
        raise ValueError("Введите номер в формате +994 50 123 45 67")
    return "+994" + national
