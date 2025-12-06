import os
import re
from typing import List, Dict

import requests

from .characters import (
    get_all_characters,
    save_all_characters,
    generate_character_id,
)
from .storage import DATA_DIR


API_URL = "https://genshin.jmp.blue/characters"
PORTRAITS_DIR = os.path.join(DATA_DIR, "portraits")


def _ensure_portraits_dir() -> None:
    os.makedirs(PORTRAITS_DIR, exist_ok=True)


def _safe_filename(base: str) -> str:
    base = base.lower()
    base = base.strip()
    base = re.sub(r"\s+", "_", base)
    base = re.sub(r"[^a-z0-9_\-]", "", base)
    if not base:
        base = "portrait"
    return base


def _download_image(url: str, filename_base: str) -> str:
    """
    Скачати картинку за URL і зберегти локально.
    Повертає відносний шлях до файлу (для збереження в sprite_path),
    або початковий URL, якщо щось пішло не так.
    """
    _ensure_portraits_dir()

    if not url.startswith("http"):
        return url

    # Визначаємо розширення
    ext = ".png"
    tail = url.split("?")[0]
    if "." in tail:
        possible_ext = tail.split(".")[-1]
        if 1 <= len(possible_ext) <= 4:
            ext = "." + possible_ext

    filename = _safe_filename(filename_base) + ext
    filepath = os.path.join(PORTRAITS_DIR, filename)

    # Якщо вже є в кеші — повторно не качаємо
    if os.path.exists(filepath):
        return os.path.join("portraits", filename)

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            f.write(resp.content)
    except Exception as e:
        print(f"Не вдалося завантажити зображення {url}: {e}")
        return url

    return os.path.join("portraits", filename)


def _fetch_raw_characters() -> List:
    """
    Тягнемо сирі дані з API.
    """
    try:
        resp = requests.get(API_URL, timeout=10)
        resp.raise_for_status()
    except Exception as e:
        print(f"Не вдалося отримати дані з API: {e}")
        return []

    try:
        data = resp.json()
    except ValueError:
        print("API повернуло невалідний JSON.")
        return []

    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if "characters" in data and isinstance(data["characters"], list):
            return data["characters"]
        return [data]

    print("Несподіваний формат відповіді від API.")
    return []


def _map_api_item_to_character(item: Dict, new_id: int) -> Dict:
    """
    Маппінг одного об'єкта з API у внутрішню модель Character.
    """
    if not isinstance(item, dict):
        name = str(item)
        return {
            "id": new_id,
            "name": name,
            "class_name": "Unknown",
            "level": 1,
            "health": 100,
            "description": "",
            "sprite_path": "",
        }

    name = item.get("name") or str(item.get("id") or "Unknown")
    class_name = (
        item.get("vision")
        or item.get("weapon")
        or item.get("rarity")
        or "Unknown"
    )
    description = (
        item.get("description")
        or item.get("title")
        or ""
    )
    sprite_path = (
        item.get("icon")
        or item.get("image")
        or item.get("portrait")
        or ""
    )

    # Кешуємо зображення, якщо sprite_path — це URL
    if sprite_path:
        local_path = _download_image(sprite_path, name)
    else:
        local_path = ""

    return {
        "id": new_id,
        "name": name,
        "class_name": class_name,
        "level": 1,
        "health": 100,
        "description": description,
        "sprite_path": local_path or sprite_path,
    }


def import_characters_from_api(limit: int | None = 20) -> None:
    """
    Головна функція імпорту.
    1. Тягне дані з API
    2. Перетворює у наш формат Character
    3. Додає до локального каталогу персонажів та зберігає
    4. Скачує та кешує портрети персонажів
    """
    print("Імпорт персонажів з API...")
    raw_items = _fetch_raw_characters()
    if not raw_items:
        print("Немає даних для імпорту.")
        return

    if limit is not None:
        raw_items = raw_items[:limit]

    characters = get_all_characters()
    added = 0

    for raw in raw_items:
        new_id = generate_character_id(characters)
        ch = _map_api_item_to_character(raw, new_id)
        # Перевірка на дублікати за ім'ям
        if any(c["name"] == ch["name"] for c in characters):
            continue
        characters.append(ch)
        added += 1

    save_all_characters(characters)
    print(f"Імпорт завершено. Додано персонажів: {added}.")
