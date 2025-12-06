import sys
import os

from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QScrollArea,
    QFrame,
    QTabWidget,
    QMessageBox,
)
from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import Qt

from app.characters import get_all_characters
from app.storage import load_json, DATA_DIR


# ===== ВСПОМОГАТЕЛЬНОЕ =====

def get_data_path(*parts: str) -> str:
    """
    Возвращает путь внутри папки data.
    DATA_DIR уже должен быть настроен в storage.py.
    """
    return os.path.join(DATA_DIR, *parts)


# ===== ВКЛАДКА "ПЕРСОНАЖІ" =====

class CharacterCard(QFrame):
    def __init__(self, character: dict, parent=None):
        super().__init__(parent)
        self.character = character

        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Raised)

        layout = QHBoxLayout(self)

        # Картинка
        img_label = QLabel()
        img_label.setFixedSize(96, 96)

        sprite_path = character.get("sprite_path") or ""
        pixmap = None

        if sprite_path:
            # sprite_path ожидаем относительный: "portraits/amber.png"
            full_path = get_data_path(sprite_path)
            if os.path.exists(full_path):
                pixmap = QPixmap(full_path)

        if pixmap is not None and not pixmap.isNull():
            img_label.setPixmap(pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            img_label.setText("No image")
            img_label.setAlignment(Qt.AlignCenter)

        layout.addWidget(img_label)

        # Текстовая часть
        text_layout = QVBoxLayout()
        name_label = QLabel(f"{character.get('name', 'Без імені')}")
        name_label.setStyleSheet("font-weight: bold; font-size: 14px;")

        class_name = character.get("class_name", "Unknown")
        class_label = QLabel(f"Клас: {class_name}")

        desc = character.get("description", "")
        if len(desc) > 140:
            desc = desc[:140] + "..."
        desc_label = QLabel(desc)
        desc_label.setWordWrap(True)

        text_layout.addWidget(name_label)
        text_layout.addWidget(class_label)
        text_layout.addWidget(desc_label)

        layout.addLayout(text_layout)


class CharactersTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        main_layout = QVBoxLayout(self)

        # Кнопка обновить (если вдруг импорт сделали отдельно)
        refresh_btn = QPushButton("Оновити список персонажів")
        refresh_btn.clicked.connect(self.refresh_characters)
        main_layout.addWidget(refresh_btn)

        # Прокручиваемая область
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.inner_widget = QWidget()
        self.inner_layout = QVBoxLayout(self.inner_widget)
        self.inner_layout.setContentsMargins(8, 8, 8, 8)
        self.inner_layout.setSpacing(8)

        self.scroll_area.setWidget(self.inner_widget)
        main_layout.addWidget(self.scroll_area)

        self.refresh_characters()

    def refresh_characters(self):
        # Чистим старые карточки
        while self.inner_layout.count():
            item = self.inner_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        characters = get_all_characters()
        if not characters:
            label = QLabel("Персонажів поки немає. Імпортуйте їх з API або створіть у консолі.")
            self.inner_layout.addWidget(label)
            self.inner_layout.addStretch()
            return

        for ch in characters:
            card = CharacterCard(ch)
            self.inner_layout.addWidget(card)

        self.inner_layout.addStretch()
# ===== ВКЛАДКА "ГРА" =====

class GameTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)

        # Кнопки управления
        btn_layout = QHBoxLayout()

        self.btn_show_last_game = QPushButton("Показати останню завершену гру")
        self.btn_show_save = QPushButton("Показати останній сейв")
        self.btn_show_last_game.clicked.connect(self.show_last_game)
        self.btn_show_save.clicked.connect(self.show_save)

        btn_layout.addWidget(self.btn_show_last_game)
        btn_layout.addWidget(self.btn_show_save)

        layout.addLayout(btn_layout)

        # Текстовое поле для лога
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        layout.addWidget(self.log_view)

        # Подпись, что действия в бою поки що в консолі
        info_label = QLabel(
            "Примітка: сама покрокова битва зараз виконується в консольному режимі.\n"
            "Це вікно використовується для перегляду логів бою та сейвів."
        )
        info_label.setStyleSheet("color: grey; font-size: 10px;")
        layout.addWidget(info_label)

    def show_last_game(self):
        games = load_json("games.json", [])
        if not games:
            QMessageBox.information(self, "Історія ігор", "Ще немає завершених ігор.")
            return

        last_game = games[-1]
        lines = []
        lines.append(f"ID гри: {last_game.get('id')}")
        lines.append(f"Персонаж: {last_game.get('character_name')}")
        lines.append(f"Переможець: {last_game.get('winner')}")
        lines.append(f"Очки: {last_game.get('score')}")
        lines.append(f"Кроки: {last_game.get('steps')}")
        lines.append("\n--- Історія кроків ---")
        for line in last_game.get("log", []):
            lines.append(line)

        self.log_view.setPlainText("\n".join(lines))

    def show_save(self):
        state = load_json("savegame.json", None)
        if not isinstance(state, dict) or not state.get("in_progress"):
            QMessageBox.information(self, "Сейв", "Активного сейва немає.")
            return

        lines = []
        lines.append(f"Персонаж: {state.get('character_name')}")
        player = state.get("player", {})
        enemy = state.get("enemy", {})
        lines.append(
            f"Гравець: HP {player.get('hp')}/{player.get('max_hp')}, "
            f"атакa {player.get('attack')}, захист {player.get('defense')}, "
            f"зілля {player.get('potions')}"
        )
        lines.append(
            f"Ворог: {enemy.get('name')} — HP {enemy.get('hp')}/{enemy.get('max_hp')}, "
            f"атака {enemy.get('attack')}, захист {enemy.get('defense')}"
        )
        lines.append(f"Кроків зроблено: {state.get('steps')}")
        lines.append("\n--- Лог поточних кроків ---")
        for line in state.get("logs", []):
            lines.append(line)

        self.log_view.setPlainText("\n".join(lines))
# ===== ГЛАВНОЕ ОКНО =====

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("ConsoleRPG – GUI")
        self.resize(900, 600)

        tabs = QTabWidget()
        self.characters_tab = CharactersTab()
        self.game_tab = GameTab()

        tabs.addTab(self.characters_tab, "Персонажі")
        tabs.addTab(self.game_tab, "Гра")

        self.setCentralWidget(tabs)


# ===== ТОЧКА ВХОДА =====

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
