from __future__ import annotations

import asyncio
import logging
import re
import sys

from vkbottle.bot import Bot, Message
from vkbottle.exception_factory.base_exceptions import VKAPIError

import ballot
import config
import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("vk_vote_bot")

bot = Bot(token=config.VK_GROUP_TOKEN)


def _is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


async def _send_results(message: Message, poll_id: int) -> None:
    rows, total = await db.get_results(poll_id)
    if total == 0:
        lines = [f"№{idx}. {title}: 0" for idx, title, _ in rows]
        body = "\n".join(lines) + "\n\nПока никто не голосовал."
    else:
        lines = []
        for idx, title, cnt in rows:
            pct = round(100.0 * cnt / total)
            lines.append(f"№{idx}. {title}: {cnt} ({pct}%)")
        body = "\n".join(lines) + f"\n\nВсего голосов: {total}"
    await message.answer(body)


async def _resolve_active_poll(peer_id: int) -> db.ActivePoll | None:
    active = await db.get_active_poll(peer_id)
    if active is not None:
        return active
    return await db.get_latest_active_poll()


@bot.on.message()
async def voting_handler(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return

    uid = message.from_id
    if uid <= 0:
        return

    peer_id = message.peer_id
    lower = text.lower()

    if lower in ("!старт", "!start"):
        await message.answer(ballot.format_start_viewer_message())
        return

    if lower == "/start":
        await message.answer(
            ballot.format_start_viewer_message()
            + "\n\n---\n"
        )
        return

    if lower.startswith("!опрос") and text[len("!опрос") :].strip():
        await message.answer(
            "Админ открывает голосование командой !начать"
        )
        return

    if lower.startswith("!начать") or (
        lower.startswith("!опрос") and not text[len("!опрос") :].strip()
    ):
        if not _is_admin(uid):
            await message.answer("Только администраторы могут открывать голосование.")
            return
        await db.create_poll_with_numbers(peer_id, ballot.BALLOT)
        await message.answer(ballot.format_ballot_message())
        return

    if lower in ("!очистить", "!сброс"):
        if not _is_admin(uid):
            await message.answer("Только администраторы могут обнулить голоса.")
            return
        active = await _resolve_active_poll(peer_id)
        if active is None:
            await message.answer("Нет открытого голосования — нечего очищать.")
            return
        deleted = await db.clear_votes_for_poll(active.poll_id)
        await message.answer(
            f"Голоса сброшены (удалено записей: {deleted}). "
        )
        return

    if lower.startswith("!стоп"):
        if not _is_admin(uid):
            await message.answer("Только администраторы могут закрыть голосование.")
            return
        active = await _resolve_active_poll(peer_id)
        if active is None:
            await message.answer("Сейчас нет открытого голосования.")
            return
        await db.close_poll(active.poll_id, active.peer_id)
        await message.answer("Голосование закрыто. Итоги:")
        await _send_results(message, active.poll_id)
        return

    if lower.startswith("!итоги") or lower.startswith("!результаты"):
        if not _is_admin(uid):
            await message.answer("Просматривать результаты могут только администраторы.")
            return
        active = await _resolve_active_poll(peer_id)
        if active is None:
            await message.answer("Нет открытого голосования. Начать: !начать")
            return
        await _send_results(message, active.poll_id)
        return

    m = re.match(r"!голос\s+(\d+)\s*$", text, re.IGNORECASE)
    if m:
        n = int(m.group(1))
        active = await _resolve_active_poll(peer_id)
        if active is None:
            await message.answer("Сейчас нет активного голосования.")
            return
        result = await db.cast_vote(active.poll_id, uid, n)
        if result.outcome == "already":
            prev = result.title or "уже записан"
            await message.answer(
                f"Вы уже голосовали (выбор: {prev}). Один человек — один голос."
            )
            return
        if result.outcome == "invalid":
            await message.answer(
                f"Нет выступления с номером {n}. Допустимые номера: "
                f"{ballot.valid_numbers_hint()}"
            )
            return
        await message.answer(f"Голос учтён: №{n}. {result.title}")
        return


def main() -> None:
    try:
        config.validate_config()
    except SystemExit as e:
        log.error("%s", e)
        raise

    asyncio.run(db.init_db())
    log.info("База готова, запуск Long Poll…")

    try:
        bot.run_forever()
    except VKAPIError as e:
        if e.code == 15:
            log.error(
                "У ключа сообщества нет прав для Long Poll "
            )
        else:
            log.error("Ошибка ВК API [%s]: %s", e.code, e)
        sys.exit(1)
    except KeyboardInterrupt:
        log.info("Остановка")
        sys.exit(0)


if __name__ == "__main__":
    main()
