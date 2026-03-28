from __future__ import annotations

_TITLES_ACT1: list[str] = [
    "Boney M – Sunny",
    "Green Apelsin – «Северный ветер»",
    "Молчат Дома – «Клетка»",
    "Пошлая Молли – «Клеопатри»",
    "Metric, Brie Larson – Black Sheep",
    "Attack Attack! – Stick stickly",
    "Chris Rea – The Road to Hell",
    "bôa – Duvet",
    "Arctic Monkeys – Snap Out Of It",
]

_TITLES_ACT2: list[str] = [
    "Rufus Wainwright – Hallelujah (хор)",
    "Depeche Mode – Halo",
    "サカナクション – いらない",
    "One Direction – What Makes You Beautiful",
    "Нейромонах Феофан – «Знамо были на Руси»",
    "Король и Шут – «Кукла колдуна»",
    "Zoloto – «Улицы ждали»",
    "Van Halen – Poundcake",
    "Гражданская Оборона – «Я всегда буду против»",
    "Killing Joke – Wardance",
    "Journey – Separate Ways",
    "APT. – Rose (Bruno Mars)",
    "Girls Aloud – Here We Go",
    "Ghost – Square Hammer",
]


def _with_indices(titles: list[str], first: int) -> list[tuple[int, str]]:
    return [(first + i, t) for i, t in enumerate(titles)]


ACT1: list[tuple[int, str]] = _with_indices(_TITLES_ACT1, 1)
ACT2: list[tuple[int, str]] = _with_indices(_TITLES_ACT2, len(_TITLES_ACT1) + 1)

BALLOT: list[tuple[int, str]] = ACT1 + ACT2

VOTE_MIN = 1
VOTE_MAX = len(BALLOT)

_EXAMPLE_LIST_NO = 9


def _format_line(n: int, title: str) -> str:
    return f"{n}. {title}"


def _ballot_list_body() -> str:
    lines_act1 = "\n".join(_format_line(n, t) for n, t in ACT1)
    lines_act2 = "\n".join(_format_line(n, t) for n, t in ACT2)
    return (
        "1 акт\n"
        f"{lines_act1}\n\n"
        "2 акт\n"
        f"{lines_act2}"
    )


def _rules_short() -> str:
    return (
        f"У каждого один голос. Команда: !голос N, где N — номер в списке "
        f"({VOTE_MIN}…{VOTE_MAX})."
    )


def format_ballot_message() -> str:
    return "Голосование открыто.\n" + _rules_short() + "\n\n" + _ballot_list_body()


def format_start_viewer_message() -> str:
    n, title = next((a, t) for a, t in BALLOT if a == _EXAMPLE_LIST_NO)
    line = _format_line(n, title)
    return (
        "Номера выступлений для голосования:\n"
        + _rules_short()
        + "\n\n"
        + _ballot_list_body()
        + f"\n\nПример: !голос {n}\n"
    )


def valid_numbers_hint() -> str:
    return f"{VOTE_MIN}–{VOTE_MAX}"
