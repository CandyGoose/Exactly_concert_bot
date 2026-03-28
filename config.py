import os

from dotenv import load_dotenv

load_dotenv()

VK_GROUP_TOKEN = os.environ.get("VK_GROUP_TOKEN", "").strip()
_raw_admins = os.environ.get("ADMIN_IDS", "")
ADMIN_IDS = {int(x.strip()) for x in _raw_admins.split(",") if x.strip().isdigit()}


def validate_config() -> None:
    if not VK_GROUP_TOKEN:
        raise SystemExit(
            "Задайте VK_GROUP_TOKEN"
        )
    if not ADMIN_IDS:
        raise SystemExit(
            "Задайте ADMIN_IDS"
        )
