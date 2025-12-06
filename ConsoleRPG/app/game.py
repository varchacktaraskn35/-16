from typing import List, Dict, Optional
from .storage import load_json, save_json

GAMES_FILE = "games.json"
SAVE_FILE = "savegame.json"


# ===== ЗБЕРІГАННЯ ІГОР (завершені бої) =====

def get_all_games() -> List[Dict]:
    """Завантажити всі збережені ігри з файлу."""
    return load_json(GAMES_FILE, [])


def save_all_games(games: List[Dict]) -> None:
    """Зберегти всі ігри в файл."""
    save_json(GAMES_FILE, games)


def generate_game_id(games: List[Dict]) -> int:
    """Згенерувати новий id гри."""
    if not games:
        return 1
    return max(g["id"] for g in games) + 1


# ===== ЗБЕРІГАННЯ ПОТОЧНОГО СТАНУ ГРИ (SAVE/LOAD) =====

def load_game_state() -> Optional[Dict]:
    """
    Завантажити сейв гри.
    Якщо сейва немає або він неактивний, повертає None.
    """
    state = load_json(SAVE_FILE, None)
    if not isinstance(state, dict):
        return None
    if not state.get("in_progress"):
        return None
    return state


def save_game_state(state: Dict) -> None:
    """
    Зберегти поточний стан гри.
    Очікується, що в state вже є in_progress=True.
    """
    state["in_progress"] = True
    save_json(SAVE_FILE, state)


def clear_game_state() -> None:
    """
    Позначити, що активного сейва немає.
    """
    save_json(SAVE_FILE, {"in_progress": False})


# ===== ДОПОМІЖНІ ФУНКЦІЇ ДЛЯ БОЮ =====

def _create_player_stats(character: Dict) -> Dict:
    """
    На основі персонажа формуємо бойові характеристики гравця.
    """
    level = int(character.get("level", 1))
    base_health = int(character.get("health", 100))

    return {
        "name": character["name"],
        "max_hp": base_health,
        "hp": base_health,
        "attack": 10 + level * 2,
        "defense": 5 + level,
        "potions": 2,
    }


def _create_enemy_for_character(character: Dict) -> Dict:
    """
    Створюємо ворога, який масштабується від рівня персонажа.
    """
    level = int(character.get("level", 1))
    base_health = int(character.get("health", 100))

    return {
        "name": "Ворог",
        "max_hp": int(base_health * 0.9),
        "hp": int(base_health * 0.9),
        "attack": 8 + level * 2,
        "defense": 3 + level,
    }


def _calc_damage(attacker: Dict, defender: Dict, is_defending: bool = False) -> int:
    """
    Обчислення урону:
    raw = attack - 0.5 * defense
    Якщо ціль в обороні — урон ділять навпіл.
    """
    raw = attacker["attack"] - 0.5 * defender["defense"]
    dmg = int(raw)
    if dmg < 1:
        dmg = 1

    if is_defending:
        dmg = max(1, dmg // 2)

    return dmg


# ===== ОСНОВНИЙ ЦИКЛ БОЮ =====

def _print_battle_state(state: Dict) -> None:
    player = state["player"]
    enemy = state["enemy"]
    print("\n=== Стан бою ===")
    print(f"{player['name']}: {player['hp']}/{player['max_hp']} HP")
    print(f"{enemy['name']}: {enemy['hp']}/{enemy['max_hp']} HP")
    print(f"Зілля лікування: {player['potions']}")


def battle_loop(state: Dict) -> Optional[Dict]:
    """
    Один або декілька ходів бою до:
    - перемоги/поразки/здачі (тоді повертає результат бою),
    - або до "зберегти і вийти" (тоді повертає None, але сейв записаний).
    """
    while True:
        _print_battle_state(state)

        print("\nВаш хід:")
        print("1. Атакувати")
        print("2. Захиститись (зменшити вхідний урон)")
        print("3. Використати зілля (+30 HP)")
        print("4. Зберегти гру і вийти")
        print("0. Завершити бій (здатися)")
        choice = input("Ваш вибір: ").strip()

        player = state["player"]
        enemy = state["enemy"]

        # ----- хід гравця -----
        if choice == "1":
            dmg = _calc_damage(player, enemy, is_defending=False)
            enemy["hp"] = max(0, enemy["hp"] - dmg)
            state["steps"] += 1
            state["logs"].append(
                f"Крок {state['steps']}: {player['name']} атакує {enemy['name']} на {dmg} урону. "
                f"HP ворога: {enemy['hp']}/{enemy['max_hp']}."
            )
            print(f"Ви атакуєте ворога на {dmg} урону!")
            state["player_defending"] = False

        elif choice == "2":
            state["steps"] += 1
            state["player_defending"] = True
            state["logs"].append(
                f"Крок {state['steps']}: {player['name']} переходить у захист. "
                f"Наступна атака по ньому буде послаблена."
            )
            print("Ви займаєте оборонну позицію. Наступна атака по вам буде слабшою.")

        elif choice == "3":
            state["steps"] += 1
            if player["potions"] > 0:
                heal = 30
                old_hp = player["hp"]
                player["hp"] = min(player["max_hp"], player["hp"] + heal)
                player["potions"] -= 1
                state["logs"].append(
                    f"Крок {state['steps']}: {player['name']} використовує зілля (+{heal} HP). "
                    f"HP: {old_hp} → {player['hp']}/{player['max_hp']}. "
                    f"Залишилось зіль: {player['potions']}."
                )
                print(f"Ви відновили {player['hp'] - old_hp} HP.")
            else:
                state["logs"].append(
                    f"Крок {state['steps']}: {player['name']} намагається використати зілля, "
                    "але зіль більше немає."
                )
                print("Зіль більше немає!")
            state["player_defending"] = False

        elif choice == "4":
            # зберегти сейв і вийти
            state["in_progress"] = True
            save_game_state(state)
            print("Гру збережено. Ви можете продовжити пізніше.")
            return None

        elif choice == "0":
            state["steps"] += 1
            state["logs"].append(
                f"Крок {state['steps']}: {player['name']} здається. Бій завершено достроково."
            )
            print("Ви здалися. Бій завершено.")
            state["winner"] = "abort"
            break

        else:
            print("Невірний вибір, спробуйте ще раз.")
            continue

        # Перевірка: ворог помер?
        if enemy["hp"] <= 0:
            state["logs"].append(
                f"{enemy['name']} переможено! {player['name']} виграє бій."
            )
            print(f"Ворог переможений! {player['name']} виграє бій.")
            state["winner"] = "player"
            # Проста система очок: чим більше HP залишилося, тим краще
            state["score"] = player["hp"] + state["steps"] * 5
            break

        # ----- хід ворога -----
        enemy_dmg = _calc_damage(enemy, player, is_defending=state["player_defending"])
        old_hp = player["hp"]
        player["hp"] = max(0, player["hp"] - enemy_dmg)
        state["steps"] += 1
        state["logs"].append(
            f"Крок {state['steps']}: {enemy['name']} атакує {player['name']} на {enemy_dmg} урону. "
            f"HP гравця: {old_hp} → {player['hp']}/{player['max_hp']}."
        )
        print(f"Ворог атакує вас на {enemy_dmg} урону.")
        state["player_defending"] = False

        # Перевірка: гравець помер?
        if player["hp"] <= 0:
            state["logs"].append(
                f"{player['name']} впав у бою. Переміг {enemy['name']}."
            )
            print(f"{player['name']} загинув у бою. Ви програли.")
            state["winner"] = "enemy"
            state["score"] = state["steps"]  # чим довше тримався, тим більше очок
            break

    # Бій завершено, сейв очищаємо
    clear_game_state()
    state["in_progress"] = False

    # Вивести історію бою
    print("\n=== Історія бою ===")
    for line in state["logs"]:
        print(line)

    print(
        f"\nПідсумок: переможець = {state['winner']}, "
        f"очки = {state['score']}, кроків = {state['steps']}."
    )

    # Формуємо компактний результат для запису в games.json
    result = {
        "character_id": state["character_id"],
        "character_name": state["character_name"],
        "score": state["score"],
        "steps": state["steps"],
        "is_finished": True,
        "winner": state["winner"],
        "log": state["logs"],
        "player_final_hp": state["player"]["hp"],
        "enemy_final_hp": state["enemy"]["hp"],
    }
    return result


# ===== ПУБЛІЧНІ ФУНКЦІЇ ДЛЯ ВИКЛИКУ З CLI =====

def start_new_battle(character: Dict) -> Optional[Dict]:
    """
    Створити новий стан гри для переданого персонажа і запустити бій.
    Повертає результат бою (для запису в games.json) або None, якщо гравець зробив save&exit.
    """
    state: Dict = {
        "in_progress": True,
        "character_id": character["id"],
        "character_name": character["name"],
        "player": _create_player_stats(character),
        "enemy": _create_enemy_for_character(character),
        "steps": 0,
        "score": 0,
        "winner": None,
        "logs": [],
        "player_defending": False,
    }
    save_game_state(state)  # одразу створюємо початковий сейв
    return battle_loop(state)


def continue_battle_from_save() -> Optional[Dict]:
    """
    Завантажити стан гри із сейва та продовжити бій.
    Якщо сейва немає — повертає None.
    Якщо бій завершено — повертає результат,
    якщо зроблено save&exit — повертає None.
    """
    state = load_game_state()
    if state is None:
        print("Активного сейва немає.")
        return None
    print("Завантажено збережений бій. Продовжуємо...")
    return battle_loop(state)
