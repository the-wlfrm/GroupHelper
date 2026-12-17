from app.config import GENERAL_IDS


def person_link(person: dict) -> str:
    name = person["full_name"]
    if person.get("username"):
        return f'<a href="https://t.me/{person["username"]}">{name}</a>'
    if person.get("user_id"):
        return f'<a href="tg://user?id={person["user_id"]}">{name}</a>'
    return name


def format_text(person: dict, header: str) -> str:
    return f"{header}\n- {person_link(person)}"


def is_general(user_id: int) -> bool:
    return user_id in GENERAL_IDS