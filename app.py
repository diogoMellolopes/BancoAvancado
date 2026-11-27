import sys, random, os, traceback

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QStackedWidget,
    QLineEdit,
    QScrollArea,
    QMessageBox,
    QDialog,
    QComboBox,
    QToolButton,
    QCheckBox,
    QSpinBox
)
from PyQt6.QtCore import (
    Qt,
    QUrl,
    QRectF,
    QSize,
    QObject,
    pyqtSignal,
    QRunnable,
    QThreadPool
)
from PyQt6.QtGui import (
    QFont,
    QFontDatabase,
    QPixmap,
    QPainter,
    QPainterPath,
    QIcon
)
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from database import Database
from biblioteca import Biblioteca
from recommendations import recommend_anime, recommend_from_library

def make_rounded_pixmap(pixmap, width, height, radius=10):
    if pixmap.isNull() or width <= 0 or height <= 0:
        return QPixmap()

    scaled = pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation
    )

    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x, y, width, height)

    rounded = QPixmap(width, height)
    rounded.fill(Qt.GlobalColor.transparent)

    painter = QPainter(rounded)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, width, height), float(radius), float(radius))
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()

    return rounded

class TaskSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

class BackgroundTask(QRunnable):
    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = TaskSignals()

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:
            self.signals.error.emit(str(exc))
        else:
            self.signals.finished.emit(result)

class AspectRatioContainer(QWidget):
    def __init__(self, content, parent=None):
        super().__init__(parent)

        self.setObjectName("aspect_container")

        self.content = content
        self.content.setParent(self)
        self.content.show()

        self.setStyleSheet(
            "#aspect_container { background-color: #0B0E15; }"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)

        available_width = self.width()
        available_height = self.height()

        if available_width <= 0 or available_height <= 0:
            return

        target_ratio = 16 / 9
        available_ratio = available_width / available_height

        if available_ratio > target_ratio:
            height = available_height
            width = int(height * target_ratio)
        else:
            width = available_width
            height = int(width / target_ratio)

        x = (available_width - width) // 2
        y = (available_height - height) // 2

        self.content.setGeometry(x, y, width, height)

class AnimeDetailsDialog(QDialog):
    def __init__(self, detalhes, network_manager, parent=None):
        super().__init__(parent)

        self.network_manager = network_manager

        anime = detalhes.get("anime", detalhes)

        self.setWindowTitle("Detalhes do anime")
        self.setMinimumSize(750, 650)
        self.resize(900, 760)

        self.setStyleSheet("""
            QDialog {
                background-color: #151923;
            }

            QLabel {
                background-color: transparent;
                color: #E4E7F0;
                font-family: "Roboto";
            }

            #detail_hero {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #2A2F45, stop:1 #1D2232
                );
                border: 1px solid #3A4156;
                border-radius: 18px;
            }

            #detail_cover {
                background-color: transparent;
                color: #5A6275;
                font-size: 12px;
            }

            #detail_title {
                color: #FFFFFF;
                font-size: 26px;
                font-weight: bold;
            }

            #detail_english {
                color: #A8B0C5;
                font-size: 14px;
            }

            #detail_score {
                background-color: rgba(124, 111, 232, 40);
                color: #C4BCFF;
                border: 1px solid rgba(124, 111, 232, 100);
                border-radius: 12px;
                padding: 5px 14px;
                font-size: 14px;
                font-weight: bold;
            }

            #detail_metadata {
                color: #A8B0C5;
                font-size: 13px;
            }

            #section_card {
                background-color: #1F2432;
                border: 1px solid #323951;
                border-radius: 14px;
            }

            #section_title {
                color: #B8AFFF;
                font-size: 13px;
                font-weight: bold;
            }

            #section_text {
                color: #C5CBD9;
                font-size: 14px;
            }

            #detail_close {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 28px;
                font-weight: bold;
                font-size: 13px;
            }

            #detail_close:hover {
                background-color: #8E82F2;
            }

            #detail_close:pressed {
                background-color: #6A5ED6;
            }

            QScrollArea {
                border: none;
                background-color: transparent;
            }

            QScrollArea::corner {
                background: transparent;
                border: none;
            }

            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 4px 2px 4px 2px;
                border: none;
            }

            QScrollBar::handle:vertical {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3A4156, stop:1 #4A5270
                );
                min-height: 36px;
                border-radius: 4px;
                border: none;
            }

            QScrollBar::handle:vertical:hover {
                background: #7C6FE8;
            }

            QScrollBar::handle:vertical:pressed {
                background: #8E82F2;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                background: none;
                height: 0px;
                border: none;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(18)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        container.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(16)

        hero = QFrame()
        hero.setObjectName("detail_hero")

        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 22, 22, 22)
        hero_layout.setSpacing(24)

        cover = QLabel("Sem capa")
        cover.setObjectName("detail_cover")
        cover.setFixedSize(190, 265)
        cover.setAlignment(Qt.AlignmentFlag.AlignCenter)

        image_url = anime.get("image_url")

        if image_url:
            reply = self.network_manager.get(
                QNetworkRequest(QUrl(str(image_url)))
            )

            reply.finished.connect(
                lambda r=reply, label=cover:
                self.load_cover(r, label)
            )

        hero_layout.addWidget(cover, 0, Qt.AlignmentFlag.AlignTop)

        information = QVBoxLayout()
        information.setSpacing(12)

        title = QLabel(
            str(anime.get("title", "Anime sem título"))
        )
        title.setObjectName("detail_title")
        title.setWordWrap(True)

        information.addWidget(title)

        english_title = anime.get("title_english")

        if english_title and english_title != anime.get("title"):
            english = QLabel(str(english_title))
            english.setObjectName("detail_english")
            english.setWordWrap(True)
            information.addWidget(english)

        score = anime.get("score")

        score_label = QLabel(
            f"Nota: {score}" if score is not None else "Sem nota"
        )
        score_label.setObjectName("detail_score")

        score_row = QHBoxLayout()
        score_row.addWidget(score_label)
        score_row.addStretch()
        information.addLayout(score_row)

        metadata = []

        fields = [
            ("Tipo", "type"),
            ("Episódios", "episodes"),
            ("Ano", "year"),
            ("Status", "status"),
            ("Classificação", "rating")
        ]

        for label, key in fields:
            value = anime.get(key)

            if value is not None and value != "":
                metadata.append(f"{label}:  {value}")

        metadata_label = QLabel("\n".join(metadata))
        metadata_label.setObjectName("detail_metadata")
        metadata_label.setWordWrap(True)

        information.addWidget(metadata_label)
        information.addStretch()

        hero_layout.addLayout(information, 1)
        layout.addWidget(hero)

        synopsis = anime.get("synopsis")

        if synopsis:
            self.add_section(
                layout,
                "Sinopse",
                synopsis
            )

        sections = [
            ("Gêneros", "genres"),
            ("Temas", "themes"),
            ("Demografia", "demographics"),
            ("Estúdios", "studios"),
            ("Produtores", "producers")
        ]

        for section_title, key in sections:
            values = detalhes.get(key, anime.get(key, []))

            formatted = self.format_values(values)

            if formatted:
                self.add_section(
                    layout,
                    section_title,
                    formatted
                )

        layout.addStretch()

        scroll.setWidget(container)
        main_layout.addWidget(scroll)

        close_button = QPushButton("Fechar")
        close_button.setObjectName("detail_close")
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.clicked.connect(self.accept)

        main_layout.addWidget(
            close_button,
            alignment=Qt.AlignmentFlag.AlignRight
        )

    def add_section(self, layout, title, text):
        card = QFrame()
        card.setObjectName("section_card")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 18)
        card_layout.setSpacing(10)

        heading = QLabel(title)
        heading.setObjectName("section_title")

        content = QLabel(str(text))
        content.setObjectName("section_text")
        content.setWordWrap(True)
        content.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        card_layout.addWidget(heading)
        card_layout.addWidget(content)

        layout.addWidget(card)

    def format_values(self, values):
        if isinstance(values, str):
            return values

        if isinstance(values, dict):
            values = list(values.values())

        if not values:
            return ""

        result = []

        for item in values:
            if isinstance(item, dict):
                name = (
                    item.get("name")
                    or item.get("title")
                    or str(item)
                )
                result.append(str(name))
            else:
                result.append(str(item))

        return ", ".join(result)

    def load_cover(self, reply, label):
        if reply.error() == reply.NetworkError.NoError:
            pixmap = QPixmap()
            pixmap.loadFromData(reply.readAll())

            if not pixmap.isNull():
                rounded = make_rounded_pixmap(
                    pixmap,
                    label.width(),
                    label.height(),
                    radius=14
                )
                if not rounded.isNull():
                    label.setPixmap(rounded)
                else:
                    label.setText("Imagem indisponível")
            else:
                label.setText("Imagem indisponível")
        else:
            label.setText("Imagem indisponível")

        reply.deleteLater()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Biblioteca de Animes")
        self.setMinimumSize(1100, 700)

        self.database = None
        self.biblioteca = None
        self.current_results = []

        self.current_library_status = "WATCHED"
        self.current_library_items = []
        self.library_status_by_id = {}

        self.current_page = 1
        self.page_size = 10

        self._background_tasks = set()
        self._closing = False

        self.network_manager = QNetworkAccessManager(self)

        self.setup_ui()
        self.connect_database()

    def setup_ui(self):
        app_content = QWidget()
        app_content.setObjectName("app_content")

        main_layout = QHBoxLayout(app_content)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(260)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 30, 16, 20)
        sidebar_layout.setSpacing(4)

        brand = QLabel("AniShelf")
        brand.setObjectName("sidebar_brand")
        sidebar_layout.addWidget(brand)

        brand_subtitle = QLabel("BIBLIOTECA PESSOAL")
        brand_subtitle.setObjectName("sidebar_subtitle")
        sidebar_layout.addWidget(brand_subtitle)

        sidebar_layout.addSpacing(18)

        divider_top = QFrame()
        divider_top.setObjectName("sidebar_divider")
        divider_top.setFixedHeight(1)
        sidebar_layout.addWidget(divider_top)

        sidebar_layout.addSpacing(14)

        self.pages = QStackedWidget()
        self.pages.setStyleSheet("background: transparent;")
        self.buttons = {}

        menu_items = [
            ("Início", 0),
            ("Pesquisar", 1),
            ("Minha biblioteca", 2),
            ("Recomendações", 3)
        ]

        for name, index in menu_items:
            button = QPushButton(name)
            button.setObjectName("menu_button")
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.clicked.connect(
                lambda checked=False, i=index:
                self.change_page(i)
            )

            sidebar_layout.addWidget(button)
            self.buttons[index] = button

        sidebar_layout.addStretch()

        content = QFrame()
        content.setObjectName("content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(40, 35, 40, 35)

        self.pages.addWidget(self.create_home_page())
        self.pages.addWidget(self.create_search_page())
        self.pages.addWidget(self.create_library_page())
        self.pages.addWidget(self.create_recommendations_page())

        content_layout.addWidget(self.pages)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(content)

        self.change_page(0)

        aspect_container = AspectRatioContainer(app_content)
        self.setCentralWidget(aspect_container)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #151923;
                border: none;
            }

            QWidget {
                font-family: "Roboto";
            }

            #app_content {
                background-color: #151923;
            }

            QFrame#sidebar {
                background-color: #171C2A;
                border: none;
                border-right: 1px solid #242A3A;
            }

            #sidebar_brand {
                color: #F2F4FA;
                font-size: 24px;
                font-weight: bold;
                padding: 0 4px;
                background: transparent;
            }

            #sidebar_subtitle {
                color: #7C6FE8;
                font-size: 10px;
                font-weight: bold;
                padding: 2px 4px 0 4px;
                background: transparent;
            }

            #sidebar_divider {
                background-color: #242A3A;
                border: none;
            }

            #sidebar_version {
                color: #4A5265;
                font-size: 10px;
                padding: 0 4px;
                background: transparent;
            }

            #menu_button {
                color: #A8B0C5;
                background-color: transparent;
                border: none;
                border-left: 3px solid transparent;
                border-radius: 8px;
                padding: 12px 16px;
                text-align: left;
                font-size: 14px;
                font-weight: 500;
            }

            #menu_button:hover {
                background-color: #20263A;
                color: #F2F4FA;
                border-left: 3px solid #30384C;
            }

            #menu_button:pressed {
                background-color: #1B2030;
            }

            #menu_button:focus {
                background-color: transparent;
                border-left: 3px solid transparent;
            }

            #menu_button[active="true"] {
                background-color: rgba(124, 111, 232, 50);
                border-left: 3px solid #7C6FE8;
                color: #C4BCFF;
                font-weight: bold;
            }

            #menu_button[active="true"]:hover {
                background-color: rgba(124, 111, 232, 70);
                border-left: 3px solid #8E82F2;
            }

            #menu_button[active="true"]:focus {
                background-color: rgba(124, 111, 232, 50);
                border-left: 3px solid #7C6FE8;
            }

            #content {
                background-color: #151923;
            }

            #page_title {
                color: #F2F4FA;
                font-size: 28px;
                font-weight: bold;
                background-color: transparent;
            }

            #page_description {
                color: #A8B0C5;
                font-size: 14px;
                background-color: transparent;
            }

            #recommendation_section {
                background-color: #1C2130;
                border: 1px solid #2A3040;
                border-radius: 14px;
            }

            #recommendation_section_step {
                background-color: rgba(124, 111, 232, 50);
                color: #C4BCFF;
                border: 1px solid rgba(124, 111, 232, 100);
                border-radius: 12px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: bold;
            }

            #recommendation_section_title {
                color: #F2F4FA;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
            }

            #recommendation_section_hint {
                color: #727A92;
                font-size: 12px;
                background: transparent;
            }

            #recommendation_status {
                color: #A8B0C5;
                font-size: 12px;
                background-color: #1C2130;
                border: 1px solid #2A3040;
                border-radius: 10px;
                padding: 10px 14px;
            }

            #recommendation_score {
                background-color: rgba(124, 111, 232, 40);
                color: #C4BCFF;
                border: 1px solid rgba(124, 111, 232, 100);
                border-radius: 10px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: bold;
            }

            #recommendation_shared {
                color: #A8B0C5;
                font-size: 11px;
                background: transparent;
            }

            #recommendation_mode, #recommendation_anime_combo, #recommendation_limit {
                background-color: #13161F;
                color: #F2F4FA;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 9px 12px;
                font-size: 13px;
            }

            #recommendation_mode:hover, #recommendation_anime_combo:hover, #recommendation_limit:hover {
                border: 1px solid #4A5280;
            }

            #recommendation_mode:focus, #recommendation_anime_combo:focus, #recommendation_limit:focus {
                border: 1px solid #7C6FE8;
            }

            #recommendation_mode QAbstractItemView, #recommendation_anime_combo QAbstractItemView {
                background-color: #1C2130;
                color: #F2F4FA;
                selection-background-color: #7C6FE8;
                selection-color: white;
                border: 1px solid #323951;
                outline: none;
            }

            #recommendation_filter {
                background-color: #1C2130;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 14px;
                padding: 7px 16px;
                font-size: 12px;
                font-weight: 600;
                spacing: 0px;
            }

            #recommendation_filter:hover {
                background-color: #232838;
                color: #F2F4FA;
                border: 1px solid #424A64;
            }

            #recommendation_filter:checked {
                background-color: #7C6FE8;
                color: white;
                border: 1px solid #7C6FE8;
            }

            #recommendation_filter:checked:hover {
                background-color: #8E82F2;
                border: 1px solid #8E82F2;
            }

            #recommendation_filter::indicator {
                image: none;
                width: 0px;
                height: 0px;
                border: none;
                background: transparent;
            }

            #recommendation_primary_button {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 13px 30px;
                font-size: 14px;
                font-weight: bold;
            }

            #recommendation_primary_button:hover {
                background-color: #8E82F2;
            }

            #recommendation_primary_button:pressed {
                background-color: #6A5ED6;
            }

            #recommendation_primary_button:disabled {
                background-color: #3A3F52;
                color: #727A92;
            }

            #welcome_card {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #2A2F45, stop:1 #1D2232
                );
                border: 1px solid #353B50;
                border-radius: 18px;
            }

            #welcome_title {
                color: #F2F4FA;
                font-size: 25px;
                font-weight: bold;
                background-color: transparent;
            }

            #welcome_description {
                color: #C5CBD9;
                font-size: 14px;
                background-color: transparent;
            }

            #search_panel {
                background-color: #1C2130;
                border: 1px solid #2A3040;
                border-radius: 14px;
            }

            #search_input {
                background-color: #13161F;
                color: #F2F4FA;
                border: 1px solid #323951;
                border-radius: 10px;
                padding: 12px 16px;
                font-size: 14px;
                selection-background-color: #7C6FE8;
            }

            #search_input:focus {
                border: 1px solid #7C6FE8;
                background-color: #161A24;
            }

            #search_input::placeholder {
                color: #5A6275;
            }

            #search_button {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 26px;
                font-size: 13px;
                font-weight: bold;
            }

            #search_button:hover {
                background-color: #8E82F2;
            }

            #search_button:pressed {
                background-color: #6A5ED6;
            }

            #search_button:disabled {
                background-color: #3A3F52;
                color: #727A92;
            }

            #sort_combo {
                background-color: #13161F;
                color: #F2F4FA;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 8px 14px;
                min-width: 190px;
                font-size: 12px;
            }

            #sort_combo:hover {
                border: 1px solid #7C6FE8;
            }

            #sort_combo::drop-down {
                border: none;
                width: 26px;
            }

            #sort_combo::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #A8B0C5;
                width: 0;
                height: 0;
                margin-right: 10px;
            }

            #sort_combo QAbstractItemView {
                background-color: #1C2130;
                color: #F2F4FA;
                selection-background-color: #7C6FE8;
                selection-color: white;
                border: 1px solid #323951;
                outline: none;
                padding: 4px;
            }

            #sort_combo QAbstractItemView::item {
                padding: 6px 8px;
                border-radius: 6px;
            }

            #search_status {
                color: #A8B0C5;
                font-size: 13px;
            }

            #results_heading {
                color: #E4E7F0;
                font-size: 17px;
                font-weight: bold;
            }

            #anime_card {
                background-color: #1C2130;
                border: 1px solid #2A3040;
                border-radius: 14px;
            }

            #anime_card:hover {
                background-color: #202535;
                border: 1px solid #4A5280;
            }

            #anime_cover {
                background-color: transparent;
                color: #5A6275;
                font-size: 11px;
            }

            #anime_title {
                color: #F2F4FA;
                font-size: 16px;
                font-weight: bold;
            }

            #anime_english {
                color: #A8B0C5;
                font-size: 12px;
            }

            #anime_score {
                background-color: rgba(124, 111, 232, 40);
                color: #C4BCFF;
                border: 1px solid rgba(124, 111, 232, 80);
                border-radius: 10px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: bold;
            }

            #anime_type {
                color: #727A92;
                font-size: 11px;
            }

            #search_library_status {
                color: #B8AFFF;
                font-size: 11px;
                font-weight: bold;
            }

            #details_button {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 9px 16px;
                font-weight: bold;
                font-size: 12px;
            }

            #details_button:hover {
                background-color: #8E82F2;
            }

            #details_button:pressed {
                background-color: #6A5ED6;
            }

            #library_tab_button {
                background-color: transparent;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 16px;
                padding: 8px 18px;
                font-size: 13px;
                font-weight: 600;
            }

            #library_tab_button:hover {
                background-color: #232838;
                color: #F2F4FA;
                border: 1px solid #424A64;
            }

            #library_tab_button[active="true"] {
                background-color: #7C6FE8;
                color: white;
                border: 1px solid #7C6FE8;
            }

            #library_tab_button[active="true"]:hover {
                background-color: #8E82F2;
                border: 1px solid #8E82F2;
            }

            #library_count {
                color: #727A92;
                font-size: 12px;
            }

            #library_empty {
                color: #727A92;
                font-size: 14px;
                background-color: transparent;
                padding: 40px 24px;
            }

            #add_library_button {
                background-color: transparent;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 9px 12px;
                font-weight: 600;
                font-size: 12px;
            }

            #add_library_button:hover {
                background-color: #232838;
                color: #B8AFFF;
                border: 1px solid #7C6FE8;
            }

            #library_action_button {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 9px 14px;
                font-weight: bold;
                font-size: 12px;
            }

            #library_action_button:hover {
                background-color: #8E82F2;
            }

            #library_action_button:pressed {
                background-color: #6A5ED6;
            }

            #library_remove_button {
                background-color: transparent;
                color: #F0A8BE;
                border: 1px solid #4A2E3C;
                border-radius: 8px;
                padding: 9px 14px;
                font-weight: 600;
                font-size: 12px;
            }

            #library_remove_button:hover {
                background-color: #3A2430;
                border: 1px solid #6B3A4D;
            }

            #library_refresh_button {
                background-color: #1C2130;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 9px 14px;
                font-size: 12px;
            }

            #library_refresh_button:hover {
                background-color: #232838;
            }

            QScrollArea {
                background-color: transparent;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background-color: transparent;
            }

            QScrollArea::corner {
                background: transparent;
                border: none;
            }

            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 4px 2px 4px 2px;
                border: none;
            }

            QScrollBar::handle:vertical {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3A4156, stop:1 #4A5270
                );
                min-height: 36px;
                border-radius: 4px;
                border: none;
            }

            QScrollBar::handle:vertical:hover {
                background: #7C6FE8;
            }

            QScrollBar::handle:vertical:pressed {
                background: #8E82F2;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                background: none;
                height: 0px;
                border: none;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }

            QScrollBar:horizontal {
                background: transparent;
                height: 10px;
                margin: 2px 4px 2px 4px;
                border: none;
            }

            QScrollBar::handle:horizontal {
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #3A4156, stop:1 #4A5270
                );
                min-width: 36px;
                border-radius: 4px;
                border: none;
            }

            QScrollBar::handle:horizontal:hover {
                background: #7C6FE8;
            }

            QScrollBar::handle:horizontal:pressed {
                background: #8E82F2;
            }

            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {
                background: none;
                width: 0px;
                border: none;
            }

            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {
                background: transparent;
            }

            #pagination_nav {
                background-color: #1C2130;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: 600;
            }

            #pagination_nav:hover {
                background-color: #232838;
                color: #F2F4FA;
                border: 1px solid #424A64;
            }

            #pagination_nav:disabled {
                background-color: #1C2130;
                color: #3A4156;
                border: 1px solid #242A3A;
            }

            #pagination_number {
                background-color: transparent;
                color: #A8B0C5;
                border: 1px solid #323951;
                border-radius: 8px;
                padding: 6px 12px;
                min-width: 14px;
                font-size: 12px;
                font-weight: 600;
            }

            #pagination_number:hover {
                background-color: #232838;
                color: #F2F4FA;
                border: 1px solid #424A64;
            }

            #pagination_number[active="true"] {
                background-color: #7C6FE8;
                color: white;
                border: 1px solid #7C6FE8;
            }

            #pagination_number[active="true"]:hover {
                background-color: #8E82F2;
                border: 1px solid #8E82F2;
            }

            #pagination_ellipsis {
                color: #4A5265;
                font-size: 12px;
                padding: 0 6px;
                background: transparent;
            }

            #home_quick_panel {
                background-color: #1C2130;
                border: 1px solid #2A3040;
                border-radius: 14px;
            }

            #stat_card {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #242A3E, stop:1 #1C2130
                );
                border: 1px solid #2A3040;
                border-radius: 14px;
            }

            #stat_value {
                color: #C4BCFF;
                font-size: 26px;
                font-weight: bold;
                background: transparent;
            }

            #stat_label {
                color: #727A92;
                font-size: 11px;
                font-weight: 600;
                background: transparent;
            }

            #choose_card {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #2A2F45, stop:1 #1D2232
                );
                border: 1px solid #353B50;
                border-radius: 16px;
            }

            #choose_title {
                color: #F2F4FA;
                font-size: 18px;
                font-weight: bold;
                background: transparent;
            }

            #choose_desc {
                color: #A8B0C5;
                font-size: 13px;
                background: transparent;
            }

            #choose_button {
                background-color: #7C6FE8;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 22px;
                font-weight: bold;
                font-size: 13px;
            }

            #choose_button:hover {
                background-color: #8E82F2;
            }

            #choose_button:pressed {
                background-color: #6A5ED6;
            }

            #home_section_heading {
                color: #E4E7F0;
                font-size: 16px;
                font-weight: bold;
                background: transparent;
            }

            #recent_card {
                background-color: transparent;
                color: #F2F4FA;
                border: none;
                border-radius: 10px;
                padding: 4px;
                font-size: 11px;
                font-weight: 600;
            }

            #recent_card:hover {
                background-color: #20253A;
                color: #C4BCFF;
            }

            #recent_empty {
                color: #727A92;
                font-size: 13px;
                background: transparent;
                padding: 20px;
            }

            #genre_row_name {
                color: #C5CBD9;
                font-size: 12px;
                background: transparent;
            }

            #genre_row_count {
                background-color: rgba(124, 111, 232, 40);
                color: #C4BCFF;
                border: 1px solid rgba(124, 111, 232, 80);
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: bold;
            }

            #genre_bar {
                background-color: #7C6FE8;
                border-radius: 5px;
            }

            #genre_bar_track {
                background-color: #1C2130;
                border-radius: 5px;
            }
        """)

    def run_in_background(self, fn, on_success, on_error=None, *args, **kwargs):
        task = BackgroundTask(fn, *args, **kwargs)
        self._background_tasks.add(task)

        def handle_success(result):
            self._background_tasks.discard(task)
            if self._closing:
                return
            try:
                on_success(result)
            except Exception:
                traceback.print_exc()

        def handle_error(message):
            self._background_tasks.discard(task)
            if self._closing:
                return
            try:
                if on_error is not None:
                    on_error(message)
                else:
                    print(f"[background task error] {message}")
            except Exception:
                traceback.print_exc()

        task.signals.finished.connect(handle_success)
        task.signals.error.connect(handle_error)
        QThreadPool.globalInstance().start(task)

    def _build_library_status_map(self):
        if self.biblioteca is None:
            return {}

        status_map = {}
        for status in ("WATCHED", "PLAN_TO_WATCH"):
            try:
                items = self.biblioteca.consultar_biblioteca(status) or []
                for item in items:
                    mal_id = item.get("mal_id")
                    if mal_id is not None:
                        status_map[int(mal_id)] = status
            except Exception:
                continue

        return status_map

    def refresh_library_status_map(self):
        self.library_status_by_id = self._build_library_status_map()

    def connect_database(self):
        try:
            self.database = Database()
            self.database.verify_connection()

            self.biblioteca = Biblioteca(self.database)
            self.biblioteca.criar_perfil()
            self.refresh_library_status_map()
            self.refresh_home_data()

            self.search_status.clear()

        except Exception as error:
            self.biblioteca = None

            self.search_status.setText(
                "Não foi possível conectar ao banco de dados."
            )
            QMessageBox.critical(
                self,
                "Erro de conexão",
                f"Não foi possível conectar ao Neo4j:\n\n{error}"
            )

    def create_home_page(self):
        page = QWidget()
        page.setStyleSheet("background: transparent;")

        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        container.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(18)

        title = QLabel("Início")
        title.setObjectName("page_title")
        layout.addWidget(title)

        description = QLabel("Sua biblioteca pessoal de animes.")
        description.setObjectName("page_description")
        layout.addWidget(description)

        quick_panel = QFrame()
        quick_panel.setObjectName("home_quick_panel")

        quick_layout = QHBoxLayout(quick_panel)
        quick_layout.setContentsMargins(14, 14, 14, 14)
        quick_layout.setSpacing(10)

        self.home_quick_input = QLineEdit()
        self.home_quick_input.setObjectName("search_input")
        self.home_quick_input.setPlaceholderText(
            "Busca rápida: digite o nome de um anime..."
        )
        self.home_quick_input.returnPressed.connect(self.quick_search)
        quick_layout.addWidget(self.home_quick_input, 1)

        quick_button = QPushButton("Pesquisar")
        quick_button.setObjectName("search_button")
        quick_button.setCursor(Qt.CursorShape.PointingHandCursor)
        quick_button.clicked.connect(self.quick_search)
        quick_layout.addWidget(quick_button)

        layout.addWidget(quick_panel)

        self.home_stats_layout = QHBoxLayout()
        self.home_stats_layout.setSpacing(12)

        stat_watched_card, self.home_watched_value = self._make_stat_card(
            "0", "Assistidos"
        )
        stat_plan_card, self.home_plan_value = self._make_stat_card(
            "0", "Quero assistir"
        )
        stat_score_card, self.home_score_value = self._make_stat_card(
            "--", "Nota média"
        )
        stat_episodes_card, self.home_episodes_value = self._make_stat_card(
            "0", "Episódios"
        )

        self.home_stats_layout.addWidget(stat_watched_card)
        self.home_stats_layout.addWidget(stat_plan_card)
        self.home_stats_layout.addWidget(stat_score_card)
        self.home_stats_layout.addWidget(stat_episodes_card)

        layout.addLayout(self.home_stats_layout)

        choose_card = QFrame()
        choose_card.setObjectName("choose_card")

        choose_layout = QHBoxLayout(choose_card)
        choose_layout.setContentsMargins(24, 20, 24, 20)
        choose_layout.setSpacing(18)

        choose_text = QVBoxLayout()
        choose_text.setSpacing(4)

        choose_title = QLabel("Não sabe o que assistir?")
        choose_title.setObjectName("choose_title")

        choose_desc = QLabel(
            "Deixa a gente escolher um anime da sua lista "
            "Quero assistir."
        )
        choose_desc.setObjectName("choose_desc")
        choose_desc.setWordWrap(True)

        choose_text.addWidget(choose_title)
        choose_text.addWidget(choose_desc)
        choose_layout.addLayout(choose_text, 1)

        choose_button = QPushButton("Escolher por mim")
        choose_button.setObjectName("choose_button")
        choose_button.setCursor(Qt.CursorShape.PointingHandCursor)
        choose_button.clicked.connect(self.choose_random_anime)
        choose_layout.addWidget(choose_button)

        layout.addWidget(choose_card)

        recent_heading = QLabel("Adicionados recentemente")
        recent_heading.setObjectName("home_section_heading")
        layout.addWidget(recent_heading)

        self.home_recent_layout = QHBoxLayout()
        self.home_recent_layout.setSpacing(10)
        self.home_recent_layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.home_recent_layout)

        genres_heading = QLabel("Gêneros mais presentes na sua biblioteca")
        genres_heading.setObjectName("home_section_heading")
        layout.addWidget(genres_heading)

        self.home_genres_layout = QVBoxLayout()
        self.home_genres_layout.setSpacing(8)
        self.home_genres_layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.home_genres_layout)

        layout.addStretch()

        scroll.setWidget(container)
        page_layout.addWidget(scroll)

        return page

    def _make_stat_card(self, value, label):
        card = QFrame()
        card.setObjectName("stat_card")
        card.setMinimumHeight(90)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(4)

        value_label = QLabel(value)
        value_label.setObjectName("stat_value")

        text_label = QLabel(label)
        text_label.setObjectName("stat_label")

        card_layout.addWidget(value_label)
        card_layout.addWidget(text_label)
        card_layout.addStretch()

        return card, value_label

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
            else:
                child = item.layout()
                if child is not None:
                    self._clear_layout(child)

    def refresh_home_data(self):
        if not hasattr(self, "home_stats_layout"):
            return

        def fetch():
            watched = []
            plan = []

            if self.biblioteca is not None:
                try:
                    watched = list(
                        self.biblioteca.consultar_biblioteca("WATCHED") or []
                    )
                except Exception:
                    watched = []
                try:
                    plan = list(
                        self.biblioteca.consultar_biblioteca("PLAN_TO_WATCH") or []
                    )
                except Exception:
                    plan = []

            return (watched, plan)

        def on_success(result):
            watched, plan = result
            self._apply_home_data(watched, plan)

        self.run_in_background(fetch, on_success)

    def _apply_home_data(self, watched, plan):
        watched_count = len(watched)

        plan_count = len(plan)

        scores = []
        for item in watched:
            try:
                value = item.get("score")
                if value is not None:
                    scores.append(float(value))
            except (TypeError, ValueError):
                continue

        if scores:
            avg_text = f"{sum(scores) / len(scores):.1f}"
        else:
            avg_text = "--"

        total_eps = 0
        for item in watched:
            eps = None
            for key in (
                "episodes",
                "num_episodes",
                "episode_count",
                "total_episodes"
            ):
                if item.get(key) is not None:
                    eps = item.get(key)
                    break

            try:
                if eps is not None:
                    total_eps += int(eps)
            except (TypeError, ValueError):
                continue

        self.home_watched_value.setText(str(watched_count))
        self.home_plan_value.setText(str(plan_count))
        self.home_score_value.setText(avg_text)
        self.home_episodes_value.setText(str(total_eps))

        self._clear_layout(self.home_recent_layout)

        recent = []
        if watched:
            recent.extend(watched[-3:])
        if plan:
            recent.extend(plan[-3:])
        recent = recent[:6]

        if not recent:
            empty = QLabel(
                "Nenhum anime adicionado ainda. "
                "Vá em Pesquisar para começar."
            )
            empty.setObjectName("recent_empty")
            empty.setWordWrap(True)
            self.home_recent_layout.addWidget(empty)
            self.home_recent_layout.addStretch()
        else:
            for anime in recent:
                card = self._make_recent_card(anime)
                self.home_recent_layout.addWidget(card)
            self.home_recent_layout.addStretch()

        self._clear_layout(self.home_genres_layout)

        genre_counts = {}
        for item in watched + plan:
            genres = item.get("genres") or []
            if isinstance(genres, str):
                genres = [genres]
            for genre in genres:
                if isinstance(genre, dict):
                    name = genre.get("name") or str(genre)
                else:
                    name = str(genre)
                if name:
                    genre_counts[name] = genre_counts.get(name, 0) + 1

        if not genre_counts:
            empty = QLabel(
                "Nenhum gênero disponível na sua biblioteca."
            )
            empty.setObjectName("recent_empty")
            self.home_genres_layout.addWidget(empty)
        else:
            top = sorted(
                genre_counts.items(),
                key=lambda pair: pair[1],
                reverse=True
            )[:6]

            for name, count in top:
                row = QHBoxLayout()
                row.setContentsMargins(0, 3, 0, 3)
                row.setSpacing(10)

                name_label = QLabel(name)
                name_label.setObjectName("genre_row_name")
                row.addWidget(name_label)

                row.addStretch()

                count_label = QLabel(str(count))
                count_label.setObjectName("genre_row_count")
                row.addWidget(count_label)

                self.home_genres_layout.addLayout(row)

    def _make_recent_card(self, anime):
        button = QToolButton()
        button.setObjectName("recent_card")
        button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        )
        button.setIconSize(QSize(85, 118))
        button.setFixedWidth(100)
        button.setCursor(Qt.CursorShape.PointingHandCursor)

        full_title = str(anime.get("title") or "Sem título")
        short_title = full_title
        if len(short_title) > 16:
            short_title = short_title[:15] + "..."

        button.setText(short_title)
        button.setToolTip(full_title)

        mal_id = anime.get("mal_id")
        if mal_id is not None:
            button.clicked.connect(
                lambda checked=False, i=mal_id:
                self.show_anime_details(i)
            )

        image_url = anime.get("image_url")
        if image_url:
            reply = self.network_manager.get(
                QNetworkRequest(QUrl(str(image_url)))
            )
            reply.finished.connect(
                lambda r=reply, b=button:
                self._load_recent_cover(r, b)
            )

        return button

    def _load_recent_cover(self, reply, button):
        if reply.error() == reply.NetworkError.NoError:
            pixmap = QPixmap()
            pixmap.loadFromData(reply.readAll())
            if not pixmap.isNull():
                rounded = make_rounded_pixmap(pixmap, 85, 118, radius=10)
                if not rounded.isNull():
                    button.setIcon(QIcon(rounded))
        reply.deleteLater()

    def quick_search(self):
        termo = self.home_quick_input.text().strip()
        if not termo:
            return

        self.search_input.setText(termo)
        self.change_page(1)
        self.search_animes()

    def choose_random_anime(self):
        if self.biblioteca is None:
            QMessageBox.warning(
                self,
                "Banco indisponível",
                "Não há conexão com o banco de dados."
            )
            return

        def on_success(items):
            plan = list(items or [])

            if not plan:
                QMessageBox.information(
                    self,
                    "Lista vazia",
                    "Sua lista Quero assistir está vazia. Adicione "
                    "animes pela página Pesquisar."
                )
                return

            anime = random.choice(plan)
            mal_id = anime.get("mal_id")
            if mal_id is None:
                return

            self.show_anime_details(mal_id)

        def on_error(msg):
            QMessageBox.critical(self, "Erro", msg)

        self.run_in_background(
            self.biblioteca.consultar_biblioteca,
            on_success,
            on_error,
            "PLAN_TO_WATCH"
        )

    def create_search_page(self):
        page = QWidget()
        page.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        title = QLabel("Explorar animes")
        title.setObjectName("page_title")

        layout.addWidget(title)

        search_panel = QFrame()
        search_panel.setObjectName("search_panel")

        search_layout = QHBoxLayout(search_panel)
        search_layout.setContentsMargins(15, 15, 15, 15)
        search_layout.setSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("search_input")
        self.search_input.setPlaceholderText(
            "Digite o nome de um anime..."
        )
        self.search_input.returnPressed.connect(
            self.search_animes
        )

        self.search_button = QPushButton("Pesquisar")
        self.search_button.setObjectName("search_button")
        self.search_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.search_button.clicked.connect(
            self.search_animes
        )

        search_layout.addWidget(self.search_input, 1)
        search_layout.addWidget(self.search_button)

        layout.addWidget(search_panel)

        self.search_status = QLabel(
            "Digite o nome de um anime para começar."
        )
        self.search_status.setObjectName("search_status")

        layout.addWidget(self.search_status)

        results_header = QHBoxLayout()
        results_header.setSpacing(12)

        self.results_heading = QLabel("Resultados")
        self.results_heading.setObjectName("results_heading")

        sort_label = QLabel("Ordenar por")
        sort_label.setObjectName("search_status")

        self.sort_combo = QComboBox()
        self.sort_combo.setObjectName("sort_combo")
        self.sort_combo.addItem("Nome (A-Z)", "name_asc")
        self.sort_combo.addItem("Nome (Z-A)", "name_desc")
        self.sort_combo.addItem("Nota (maior primeiro)", "score_desc")
        self.sort_combo.addItem("Nota (menor primeiro)", "score_asc")
        self.sort_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sort_combo.setEnabled(False)
        self.sort_combo.currentIndexChanged.connect(self.sort_results)

        results_header.addWidget(self.results_heading)
        results_header.addStretch()
        results_header.addWidget(sort_label)
        results_header.addWidget(self.sort_combo)

        layout.addLayout(results_header)

        self.results_container = QWidget()
        self.results_container.setStyleSheet(
            "background: transparent;"
        )

        self.results_layout = QVBoxLayout(
            self.results_container
        )
        self.results_layout.setContentsMargins(0, 0, 8, 0)
        self.results_layout.setSpacing(12)
        self.results_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.results_container)

        layout.addWidget(scroll, 1)

        self.pagination_layout = QHBoxLayout()
        self.pagination_layout.setSpacing(6)
        self.pagination_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(self.pagination_layout)

        return page

    def search_animes(self):
        if self.biblioteca is None:
            QMessageBox.warning(
                self,
                "Banco indisponível",
                "Não há conexão com o banco de dados."
            )
            return

        termo = self.search_input.text().strip()

        if not termo:
            self.search_status.setText(
                "Digite o nome de um anime."
            )
            return

        self.search_button.setEnabled(False)
        self.search_status.setText("Pesquisando...")
        self.results_heading.setText("Buscando resultados")

        self.current_results = []
        self.current_page = 1
        self.sort_combo.setEnabled(False)
        self.clear_results()

        def on_success(resultados):
            try:
                if not resultados:
                    self.current_results = []
                    self.current_page = 1
                    self.sort_combo.setEnabled(False)
                    self.search_status.setText(
                        "Nenhum anime encontrado. Tente outro nome."
                    )
                    self.results_heading.setText("Nenhum resultado")
                    return

                self.search_status.setText(
                    f"Foram encontrados {len(resultados)} anime(s)."
                )

                self.results_heading.setText(
                    "Resultados da pesquisa"
                )

                self.current_results = list(resultados)
                self.sort_combo.setEnabled(True)
                self.render_sorted_results()
            finally:
                self.search_button.setEnabled(True)

        def on_error(message):
            self.search_status.setText(
                "Ocorreu um erro durante a pesquisa."
            )
            self.search_button.setEnabled(True)
            QMessageBox.critical(
                self,
                "Erro na pesquisa",
                message
            )

        self.run_in_background(
            self.biblioteca.pesquisar_animes,
            on_success,
            on_error,
            termo,
            limite=200
        )

    def clear_results(self):
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.results_layout.addStretch()

        if hasattr(self, "pagination_layout"):
            while self.pagination_layout.count():
                item = self.pagination_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

    def sort_results(self):
        if self.current_results:
            self.current_page = 1
            self.render_sorted_results()

    def render_sorted_results(self):
        if not self.current_results:
            return

        sort_mode = self.sort_combo.currentData()
        resultados = list(self.current_results)

        def score_value(anime):
            try:
                score = anime.get("score")
                return float(score) if score is not None else None
            except (TypeError, ValueError):
                return None

        if sort_mode == "name_asc":
            resultados.sort(
                key=lambda anime: str(anime.get("title") or "").casefold()
            )

        elif sort_mode == "name_desc":
            resultados.sort(
                key=lambda anime: str(anime.get("title") or "").casefold(),
                reverse=True
            )

        elif sort_mode == "score_desc":
            resultados.sort(
                key=lambda anime: (
                    score_value(anime) is None,
                    -(score_value(anime) if score_value(anime) is not None else 0)
                )
            )

        elif sort_mode == "score_asc":
            resultados.sort(
                key=lambda anime: (
                    score_value(anime) is None,
                    score_value(anime) if score_value(anime) is not None else 0
                )
            )

        self.clear_results()

        total = len(resultados)
        total_pages = max(1, (total + self.page_size - 1) // self.page_size)

        if self.current_page < 1:
            self.current_page = 1
        if self.current_page > total_pages:
            self.current_page = total_pages

        start = (self.current_page - 1) * self.page_size
        end = start + self.page_size
        page_items = resultados[start:end]

        for anime in page_items:
            self.create_anime_card(anime)

        self.render_pagination()

    def go_to_page(self, page):
        if not self.current_results:
            return

        total = len(self.current_results)
        total_pages = max(1, (total + self.page_size - 1) // self.page_size)

        if page < 1 or page > total_pages:
            return

        self.current_page = page
        self.render_sorted_results()

    def render_pagination(self):
        if not hasattr(self, "pagination_layout"):
            return

        while self.pagination_layout.count():
            item = self.pagination_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        total = len(self.current_results)
        if total == 0:
            return

        total_pages = max(1, (total + self.page_size - 1) // self.page_size)

        prev_button = QPushButton("Anterior")
        prev_button.setObjectName("pagination_nav")
        prev_button.setCursor(Qt.CursorShape.PointingHandCursor)
        prev_button.setEnabled(self.current_page > 1)
        prev_button.clicked.connect(
            lambda checked=False: self.go_to_page(self.current_page - 1)
        )
        self.pagination_layout.addWidget(prev_button)

        if total_pages <= 7:
            page_numbers = list(range(1, total_pages + 1))
        else:
            page_numbers = [1]

            if self.current_page > 3:
                page_numbers.append(None)

            start_p = max(2, self.current_page - 1)
            end_p = min(total_pages, self.current_page + 1)

            for p in range(start_p, end_p + 1):
                page_numbers.append(p)

            if self.current_page < total_pages - 2:
                page_numbers.append(None)

            page_numbers.append(total_pages)

        for value in page_numbers:
            if value is None:
                ellipsis = QLabel("...")
                ellipsis.setObjectName("pagination_ellipsis")
                self.pagination_layout.addWidget(ellipsis)
            else:
                number_button = QPushButton(str(value))
                number_button.setObjectName("pagination_number")
                number_button.setCursor(Qt.CursorShape.PointingHandCursor)
                number_button.setProperty(
                    "active",
                    value == self.current_page
                )
                number_button.style().unpolish(number_button)
                number_button.style().polish(number_button)
                number_button.clicked.connect(
                    lambda checked=False, pg=value: self.go_to_page(pg)
                )
                self.pagination_layout.addWidget(number_button)

        next_button = QPushButton("Próxima")
        next_button.setObjectName("pagination_nav")
        next_button.setCursor(Qt.CursorShape.PointingHandCursor)
        next_button.setEnabled(self.current_page < total_pages)
        next_button.clicked.connect(
            lambda checked=False: self.go_to_page(self.current_page + 1)
        )
        self.pagination_layout.addWidget(next_button)

    def create_anime_card(self, anime):
        card = QFrame()
        card.setObjectName("anime_card")

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 18, 14)
        card_layout.setSpacing(18)

        cover = QLabel("Carregando")
        cover.setObjectName("anime_cover")
        cover.setFixedSize(105, 148)
        cover.setAlignment(Qt.AlignmentFlag.AlignCenter)

        image_url = anime.get("image_url")

        if image_url:
            request = QNetworkRequest(QUrl(str(image_url)))
            reply = self.network_manager.get(request)

            reply.finished.connect(
                lambda r=reply, label=cover:
                self.load_cover(r, label, 10)
            )
        else:
            cover.setText("Sem capa")

        card_layout.addWidget(cover, 0, Qt.AlignmentFlag.AlignTop)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(6)

        title = QLabel(
            str(anime.get("title", "Anime sem título"))
        )
        title.setObjectName("anime_title")
        title.setWordWrap(True)

        info_layout.addWidget(title)

        english_title = anime.get("title_english")

        if english_title and english_title != anime.get("title"):
            english = QLabel(str(english_title))
            english.setObjectName("anime_english")
            english.setWordWrap(True)
            info_layout.addWidget(english)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)

        score = anime.get("score")
        score_label = QLabel(
            f"Nota: {score}" if score is not None else "Sem nota"
        )
        score_label.setObjectName("anime_score")
        meta_row.addWidget(score_label)

        anime_type = anime.get("type") or "Tipo desconhecido"
        type_label = QLabel(str(anime_type))
        type_label.setObjectName("anime_type")
        meta_row.addWidget(type_label)

        mal_id = anime.get("mal_id")
        library_status = self.library_status_by_id.get(
            int(mal_id) if mal_id is not None else -1
        )

        if library_status == "WATCHED":
            status_text = "Já assistido"
        elif library_status == "PLAN_TO_WATCH":
            status_text = "Na lista Quero assistir"
        else:
            status_text = None

        if status_text:
            library_label = QLabel(status_text)
            library_label.setObjectName("search_library_status")
            meta_row.addWidget(library_label)

        meta_row.addStretch()
        info_layout.addLayout(meta_row)

        info_layout.addStretch()

        actions = QHBoxLayout()
        actions.setSpacing(8)

        details_button = QPushButton("Ver detalhes")
        details_button.setObjectName("details_button")
        details_button.setCursor(Qt.CursorShape.PointingHandCursor)
        details_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.show_anime_details(anime_id)
        )
        actions.addWidget(details_button)

        watched_button = QPushButton("Assistido")
        watched_button.setObjectName("add_library_button")
        watched_button.setCursor(Qt.CursorShape.PointingHandCursor)
        watched_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.add_anime_to_library(anime_id, "WATCHED")
        )
        actions.addWidget(watched_button)

        plan_button = QPushButton("Quero assistir")
        plan_button.setObjectName("add_library_button")
        plan_button.setCursor(Qt.CursorShape.PointingHandCursor)
        plan_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.add_anime_to_library(anime_id, "PLAN_TO_WATCH")
        )
        actions.addWidget(plan_button)

        actions.addStretch()

        info_layout.addLayout(actions)
        card_layout.addLayout(info_layout, 1)

        self.results_layout.insertWidget(
            self.results_layout.count() - 1,
            card
        )

    def add_anime_to_library(self, mal_id, status):
        if self.biblioteca is None or mal_id is None:
            return

        if status == "WATCHED":
            fn = self.biblioteca.adicionar_assistido
            message = "Anime adicionado à lista de assistidos."
        else:
            fn = self.biblioteca.adicionar_para_assistir
            message = "Anime adicionado à lista Quero assistir."

        def on_success(success):
            if success:
                self.library_status_by_id[int(mal_id)] = status
                self.render_sorted_results()
                self.search_status.setText(message)
            else:
                QMessageBox.warning(
                    self,
                    "Anime não encontrado",
                    "Não foi possível adicionar este anime à biblioteca."
                )

        def on_error(msg):
            QMessageBox.critical(
                self,
                "Erro na biblioteca",
                msg
            )

        self.run_in_background(fn, on_success, on_error, mal_id)

    def load_cover(self, reply, label, radius=10):
        if reply.error() == reply.NetworkError.NoError:
            pixmap = QPixmap()
            pixmap.loadFromData(reply.readAll())

            if not pixmap.isNull():
                rounded = make_rounded_pixmap(
                    pixmap,
                    label.width(),
                    label.height(),
                    radius=radius
                )
                if not rounded.isNull():
                    label.setPixmap(rounded)
                else:
                    label.setText("Imagem indisponível")
            else:
                label.setText("Imagem indisponível")
        else:
            label.setText("Imagem indisponível")

        reply.deleteLater()

    def show_anime_details(self, mal_id):
        if self.biblioteca is None or mal_id is None:
            return

        def on_success(detalhes):
            if not detalhes:
                QMessageBox.information(
                    self,
                    "Anime não encontrado",
                    "Não foi possível encontrar os detalhes deste anime."
                )
                return

            dialog = AnimeDetailsDialog(
                detalhes,
                self.network_manager,
                self
            )

            dialog.exec()

        def on_error(msg):
            QMessageBox.critical(
                self,
                "Erro",
                f"Não foi possível carregar os detalhes:\n\n{msg}"
            )

        self.run_in_background(
            self.biblioteca.consultar_detalhes,
            on_success,
            on_error,
            mal_id
        )

    def create_library_page(self):
        page = QWidget()
        page.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        title = QLabel("Minha biblioteca")
        title.setObjectName("page_title")
        layout.addWidget(title)

        controls = QHBoxLayout()
        controls.setSpacing(10)

        self.watched_button = QPushButton("Assistidos")
        self.watched_button.setObjectName("library_tab_button")
        self.watched_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.watched_button.clicked.connect(
            lambda: self.load_library("WATCHED")
        )

        self.plan_button = QPushButton("Quero assistir")
        self.plan_button.setObjectName("library_tab_button")
        self.plan_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.plan_button.clicked.connect(
            lambda: self.load_library("PLAN_TO_WATCH")
        )

        controls.addWidget(self.watched_button)
        controls.addWidget(self.plan_button)
        controls.addStretch()
        layout.addLayout(controls)

        self.library_count = QLabel("")
        self.library_count.setObjectName("library_count")
        layout.addWidget(self.library_count)

        self.library_results_container = QWidget()
        self.library_results_container.setStyleSheet("background: transparent;")
        self.library_results_layout = QVBoxLayout(self.library_results_container)
        self.library_results_layout.setContentsMargins(0, 0, 8, 0)
        self.library_results_layout.setSpacing(10)
        self.library_results_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.library_results_container)
        layout.addWidget(scroll, 1)

        self.update_library_tabs()
        return page

    def update_library_tabs(self):
        for button, status in (
            (self.watched_button, "WATCHED"),
            (self.plan_button, "PLAN_TO_WATCH")
        ):
            button.setProperty("active", self.current_library_status == status)
            button.style().unpolish(button)
            button.style().polish(button)

    def clear_library_results(self):
        while self.library_results_layout.count():
            item = self.library_results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.library_results_layout.addStretch()

    def load_library(self, status=None):
        if status is not None:
            self.current_library_status = status

        self.update_library_tabs()
        self.clear_library_results()

        if self.biblioteca is None:
            self.library_count.setText("Banco de dados indisponível.")
            return

        status_atual = self.current_library_status

        def on_success(items):
            self.current_library_items = list(items or [])

            category = (
                "animes assistidos"
                if status_atual == "WATCHED"
                else "animes na lista Quero assistir"
            )
            quantidade = len(self.current_library_items)
            self.library_count.setText(
                f"{quantidade} {category}."
            )

            if not self.current_library_items:
                empty = QLabel(
                    "Sua lista está vazia.\n\n"
                    "Adicione animes pela página Pesquisar."
                )
                empty.setObjectName("library_empty")
                empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.library_results_layout.insertWidget(0, empty)
                return

            for anime in self.current_library_items:
                self.create_library_card(anime)

        def on_error(message):
            self.library_count.setText("Não foi possível carregar sua biblioteca.")
            QMessageBox.critical(
                self,
                "Erro na biblioteca",
                message
            )

        self.run_in_background(
            self.biblioteca.consultar_biblioteca,
            on_success,
            on_error,
            status_atual
        )

    def create_library_card(self, anime):
        card = QFrame()
        card.setObjectName("anime_card")
        card.setFixedHeight(116)

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(12, 10, 14, 10)
        card_layout.setSpacing(14)

        cover = QLabel("Carregando")
        cover.setObjectName("anime_cover")
        cover.setFixedSize(62, 88)
        cover.setAlignment(Qt.AlignmentFlag.AlignCenter)

        image_url = anime.get("image_url")
        if image_url:
            reply = self.network_manager.get(
                QNetworkRequest(QUrl(str(image_url)))
            )
            reply.finished.connect(
                lambda r=reply, label=cover: self.load_cover(r, label, 8)
            )
        else:
            cover.setText("Sem capa")

        card_layout.addWidget(cover, 0, Qt.AlignmentFlag.AlignVCenter)

        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(4)

        title = QLabel(str(anime.get("title") or "Anime sem título"))
        title.setObjectName("anime_title")
        title.setWordWrap(False)
        title.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        info.addWidget(title)

        english_title = anime.get("title_english")
        if english_title and english_title != anime.get("title"):
            english = QLabel(str(english_title))
            english.setObjectName("anime_english")
            english.setWordWrap(False)
            info.addWidget(english)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)

        score = anime.get("score")
        score_label = QLabel(
            f"Nota: {score}" if score is not None else "Sem nota"
        )
        score_label.setObjectName("anime_score")
        meta_row.addWidget(score_label)

        anime_type = QLabel(str(anime.get("type") or "Tipo desconhecido"))
        anime_type.setObjectName("anime_type")
        meta_row.addWidget(anime_type)

        meta_row.addStretch()
        info.addLayout(meta_row)

        card_layout.addLayout(info, 1)

        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)

        mal_id = anime.get("mal_id")

        details_button = QPushButton("Ver detalhes")
        details_button.setObjectName("details_button")
        details_button.setCursor(Qt.CursorShape.PointingHandCursor)
        details_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.show_anime_details(anime_id)
        )
        actions.addWidget(details_button)

        move_button = QPushButton(
            "Marcar como assistido"
            if self.current_library_status == "PLAN_TO_WATCH"
            else "Mover para quero assistir"
        )
        move_button.setObjectName("library_action_button")
        move_button.setCursor(Qt.CursorShape.PointingHandCursor)
        move_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.move_library_anime(anime_id)
        )
        actions.addWidget(move_button)

        remove_button = QPushButton("Remover")
        remove_button.setObjectName("library_remove_button")
        remove_button.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.remove_library_anime(anime_id)
        )
        actions.addWidget(remove_button)

        card_layout.addLayout(actions)

        self.library_results_layout.insertWidget(
            self.library_results_layout.count() - 1,
            card
        )

    def move_library_anime(self, mal_id):
        if self.biblioteca is None:
            return

        if self.current_library_status == "PLAN_TO_WATCH":
            fn = self.biblioteca.adicionar_assistido
        else:
            fn = self.biblioteca.adicionar_para_assistir

        new_status = (
            "WATCHED"
            if self.current_library_status == "PLAN_TO_WATCH"
            else "PLAN_TO_WATCH"
        )

        def on_success(success):
            if not success:
                QMessageBox.warning(
                    self,
                    "Não foi possível mover",
                    "O anime não foi encontrado no catálogo."
                )
                return

            self.library_status_by_id[int(mal_id)] = new_status
            self.load_library(self.current_library_status)

        def on_error(msg):
            QMessageBox.critical(self, "Erro", msg)

        self.run_in_background(fn, on_success, on_error, mal_id)

    def remove_library_anime(self, mal_id):
        if self.biblioteca is None:
            return

        confirm = QMessageBox.question(
            self,
            "Remover anime",
            "Deseja remover este anime da sua biblioteca?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirm != QMessageBox.StandardButton.Yes:
            return

        def on_success(success):
            if not success:
                QMessageBox.warning(
                    self,
                    "Não foi possível remover",
                    "O anime não foi encontrado no catálogo."
                )
                return

            self.library_status_by_id.pop(int(mal_id), None)
            self.load_library(self.current_library_status)

        def on_error(msg):
            QMessageBox.critical(self, "Erro", msg)

        self.run_in_background(
            self.biblioteca.remover_da_biblioteca,
            on_success,
            on_error,
            mal_id
        )

    def create_recommendations_page(self):
        page = QWidget()
        page.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = QLabel("Recomendações")
        title.setObjectName("page_title")
        layout.addWidget(title)

        description = QLabel(
            "Descubra animes com base no seu histórico ou em um título específico."
        )
        description.setObjectName("page_description")
        description.setWordWrap(True)
        layout.addWidget(description)

        origin_section = QFrame()
        origin_section.setObjectName("recommendation_section")

        origin_layout = QVBoxLayout(origin_section)
        origin_layout.setContentsMargins(20, 16, 20, 18)
        origin_layout.setSpacing(10)

        origin_header = QHBoxLayout()
        origin_header.setSpacing(10)

        origin_step = QLabel("1")
        origin_step.setObjectName("recommendation_section_step")
        origin_header.addWidget(origin_step)

        origin_title = QLabel("Origem das recomendações")
        origin_title.setObjectName("recommendation_section_title")
        origin_header.addWidget(origin_title)
        origin_header.addStretch()
        origin_layout.addLayout(origin_header)

        origin_hint = QLabel(
            "De onde a gente deve partir para sugerir animes para você?"
        )
        origin_hint.setObjectName("recommendation_section_hint")
        origin_hint.setWordWrap(True)
        origin_layout.addWidget(origin_hint)

        self.recommendation_mode = QComboBox()
        self.recommendation_mode.setObjectName("recommendation_mode")
        self.recommendation_mode.addItem("Minha biblioteca", "library")
        self.recommendation_mode.addItem("Um anime específico", "anime")
        self.recommendation_mode.setCursor(Qt.CursorShape.PointingHandCursor)
        self.recommendation_mode.currentIndexChanged.connect(
            self.update_recommendation_mode
        )
        origin_layout.addWidget(self.recommendation_mode)

        self.recommendation_anime_row = QWidget()
        self.recommendation_anime_row.setStyleSheet("background: transparent;")
        anime_row_layout = QVBoxLayout(self.recommendation_anime_row)
        anime_row_layout.setContentsMargins(0, 0, 0, 0)
        anime_row_layout.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.recommendation_anime_search = QLineEdit()
        self.recommendation_anime_search.setObjectName("search_input")
        self.recommendation_anime_search.setPlaceholderText(
            "Pesquise o anime que servirá de referência..."
        )
        self.recommendation_anime_search.returnPressed.connect(
            self.search_recommendation_anime
        )
        search_row.addWidget(self.recommendation_anime_search, 1)

        self.recommendation_anime_search_button = QPushButton("Buscar")
        self.recommendation_anime_search_button.setObjectName("search_button")
        self.recommendation_anime_search_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.recommendation_anime_search_button.clicked.connect(
            self.search_recommendation_anime
        )
        search_row.addWidget(self.recommendation_anime_search_button)

        anime_row_layout.addLayout(search_row)

        self.recommendation_anime_combo = QComboBox()
        self.recommendation_anime_combo.setObjectName("recommendation_anime_combo")
        self.recommendation_anime_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        anime_row_layout.addWidget(self.recommendation_anime_combo)

        origin_layout.addWidget(self.recommendation_anime_row)
        layout.addWidget(origin_section)

        filters_section = QFrame()
        filters_section.setObjectName("recommendation_section")

        filters_layout = QVBoxLayout(filters_section)
        filters_layout.setContentsMargins(20, 16, 20, 18)
        filters_layout.setSpacing(10)

        filters_header = QHBoxLayout()
        filters_header.setSpacing(10)

        filters_step = QLabel("2")
        filters_step.setObjectName("recommendation_section_step")
        filters_header.addWidget(filters_step)

        filters_title = QLabel("Filtros")
        filters_title.setObjectName("recommendation_section_title")
        filters_header.addWidget(filters_title)
        filters_header.addStretch()
        filters_layout.addLayout(filters_header)

        filters_hint = QLabel(
            "Ative ou desative os tipos de anime que você prefere evitar."
        )
        filters_hint.setObjectName("recommendation_section_hint")
        filters_hint.setWordWrap(True)
        filters_layout.addWidget(filters_hint)

        filters_row = QHBoxLayout()
        filters_row.setSpacing(8)

        self.recommendation_exclude_movies = QCheckBox("Excluir filmes")
        self.recommendation_exclude_sequels = QCheckBox("Excluir continuações")
        self.recommendation_exclude_specials = QCheckBox("Excluir especiais")
        self.recommendation_exclude_related = QCheckBox("Excluir relacionados")

        for checkbox in (
            self.recommendation_exclude_movies,
            self.recommendation_exclude_sequels,
            self.recommendation_exclude_specials,
            self.recommendation_exclude_related
        ):
            checkbox.setObjectName("recommendation_filter")
            checkbox.setChecked(True)
            checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
            filters_row.addWidget(checkbox)

        filters_row.addStretch()
        filters_layout.addLayout(filters_row)
        layout.addWidget(filters_section)

        action_section = QFrame()
        action_section.setObjectName("recommendation_section")

        action_layout = QHBoxLayout(action_section)
        action_layout.setContentsMargins(20, 16, 20, 16)
        action_layout.setSpacing(14)

        action_text = QVBoxLayout()
        action_text.setSpacing(4)

        action_title = QLabel("Quantas recomendações você quer?")
        action_title.setObjectName("recommendation_section_title")
        action_text.addWidget(action_title)

        action_hint = QLabel(
            "Escolha a quantidade e clique em gerar."
        )
        action_hint.setObjectName("recommendation_section_hint")
        action_text.addWidget(action_hint)

        action_layout.addLayout(action_text, 1)

        self.recommendation_limit = QSpinBox()
        self.recommendation_limit.setObjectName("recommendation_limit")
        self.recommendation_limit.setRange(5, 50)
        self.recommendation_limit.setSingleStep(5)
        self.recommendation_limit.setValue(10)
        self.recommendation_limit.setFixedWidth(90)
        self.recommendation_limit.setCursor(Qt.CursorShape.PointingHandCursor)
        action_layout.addWidget(self.recommendation_limit)

        self.recommendation_button = QPushButton("Gerar recomendações")
        self.recommendation_button.setObjectName("recommendation_primary_button")
        self.recommendation_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.recommendation_button.clicked.connect(self.generate_recommendations)
        action_layout.addWidget(self.recommendation_button)

        layout.addWidget(action_section)

        self.recommendation_status = QLabel(
            "Escolha uma origem e gere suas recomendações."
        )
        self.recommendation_status.setObjectName("recommendation_status")
        self.recommendation_status.setWordWrap(True)
        layout.addWidget(self.recommendation_status)

        self.recommendation_results_container = QWidget()
        self.recommendation_results_container.setStyleSheet(
            "background: transparent;"
        )
        self.recommendation_results_layout = QVBoxLayout(
            self.recommendation_results_container
        )
        self.recommendation_results_layout.setContentsMargins(0, 0, 8, 0)
        self.recommendation_results_layout.setSpacing(10)
        self.recommendation_results_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.recommendation_results_container)
        layout.addWidget(scroll, 1)

        self.recommendation_anime_row.hide()
        return page

    def update_recommendation_mode(self):
        if not hasattr(self, "recommendation_anime_row"):
            return
        is_anime_mode = (
            self.recommendation_mode.currentData() == "anime"
        )
        self.recommendation_anime_row.setVisible(is_anime_mode)

    def search_recommendation_anime(self):
        if self.biblioteca is None:
            QMessageBox.warning(
                self,
                "Banco indisponível",
                "Não há conexão com o banco de dados."
            )
            return

        term = self.recommendation_anime_search.text().strip()
        if not term:
            self.recommendation_status.setText(
                "Digite o nome de um anime para pesquisar."
            )
            return

        self.recommendation_anime_search_button.setEnabled(False)
        self.recommendation_status.setText("Pesquisando animes...")

        def on_success(found):
            try:
                found = found or []
                self.recommendation_anime_combo.clear()

                for anime in found:
                    mal_id = anime.get("mal_id")
                    if mal_id is None:
                        continue
                    anime_title = anime.get("title") or "Anime sem título"
                    anime_type = anime.get("type") or "Tipo desconhecido"
                    self.recommendation_anime_combo.addItem(
                        f"{anime_title}  •  {anime_type}  •  ID {mal_id}",
                        int(mal_id)
                    )

                if found and self.recommendation_anime_combo.count():
                    self.recommendation_status.setText(
                        f"{self.recommendation_anime_combo.count()} resultado(s). "
                        "Selecione o anime e gere as recomendações."
                    )
                else:
                    self.recommendation_status.setText(
                        "Nenhum anime encontrado. Tente outro título."
                    )
            finally:
                self.recommendation_anime_search_button.setEnabled(True)

        def on_error(msg):
            self.recommendation_status.setText(
                "Não foi possível pesquisar esse anime."
            )
            self.recommendation_anime_search_button.setEnabled(True)
            QMessageBox.critical(
                self,
                "Erro na pesquisa",
                msg
            )

        self.run_in_background(
            self.biblioteca.pesquisar_animes,
            on_success,
            on_error,
            term,
            limite=50
        )

    def clear_recommendation_results(self):
        while self.recommendation_results_layout.count():
            item = self.recommendation_results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.recommendation_results_layout.addStretch()

    def generate_recommendations(self):
        if self.database is None or self.biblioteca is None:
            QMessageBox.warning(
                self,
                "Banco indisponível",
                "Não há conexão com o banco de dados."
            )
            return

        mode = self.recommendation_mode.currentData()
        limit = self.recommendation_limit.value()

        if mode == "anime":
            mal_id = self.recommendation_anime_combo.currentData()
            if mal_id is None:
                QMessageBox.information(
                    self,
                    "Selecione um anime",
                    "Pesquise e selecione um anime antes de gerar recomendações."
                )
                return

        self.recommendation_button.setEnabled(False)
        self.recommendation_status.setText(
            "Analisando sua biblioteca..." if mode == "library"
            else "Procurando animes semelhantes..."
        )
        self.clear_recommendation_results()

        options = {
            "limit": limit,
            "exclude_movies": self.recommendation_exclude_movies.isChecked(),
            "exclude_sequels": self.recommendation_exclude_sequels.isChecked(),
            "exclude_specials": self.recommendation_exclude_specials.isChecked(),
            "exclude_related_titles": self.recommendation_exclude_related.isChecked()
        }

        selected_mal_id = None
        if mode == "library":
            source_text = "sua biblioteca de animes assistidos"
        else:
            selected_mal_id = int(mal_id)
            selected_title = self.recommendation_anime_combo.currentText()
            source_text = selected_title.split("  •  ID ")[0]

        def task():
            if mode == "library":
                results = recommend_from_library(self.database, **options)
            else:
                results = recommend_anime(
                    self.database,
                    selected_mal_id,
                    **options
                )
            status_map = self._build_library_status_map()
            return (list(results or []), status_map)

        def on_success(result):
            try:
                results, status_map = result
                self.current_recommendation_results = results
                self.library_status_by_id = status_map

                if not results:
                    self.recommendation_status.setText(
                        "Nenhuma recomendação encontrada. "
                        "Tente desativar alguns filtros ou adicionar mais animes à biblioteca."
                    )
                    empty = QLabel("Não encontramos recomendações para os filtros selecionados.")
                    empty.setObjectName("library_empty")
                    empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.recommendation_results_layout.insertWidget(0, empty)
                    return

                self.recommendation_status.setText(
                    f"{len(results)} recomendação(ões) "
                    f"encontrada(s) a partir de {source_text}."
                )

                for anime in results:
                    self.create_recommendation_card(anime)
            finally:
                self.recommendation_button.setEnabled(True)

        def on_error(msg):
            self.recommendation_status.setText(
                "Ocorreu um erro ao gerar as recomendações."
            )
            self.recommendation_button.setEnabled(True)
            QMessageBox.critical(
                self,
                "Erro nas recomendações",
                msg
            )

        self.run_in_background(task, on_success, on_error)

    def create_recommendation_card(self, anime):
        card = QFrame()
        card.setObjectName("anime_card")

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 16, 12)
        card_layout.setSpacing(15)

        cover = QLabel("Carregando")
        cover.setObjectName("anime_cover")
        cover.setFixedSize(76, 108)
        cover.setAlignment(Qt.AlignmentFlag.AlignCenter)

        image_url = anime.get("image_url")
        if image_url:
            reply = self.network_manager.get(
                QNetworkRequest(QUrl(str(image_url)))
            )
            reply.finished.connect(
                lambda r=reply, label=cover: self.load_cover(r, label, 9)
            )
        else:
            cover.setText("Sem capa")

        card_layout.addWidget(cover, 0, Qt.AlignmentFlag.AlignVCenter)

        info = QVBoxLayout()
        info.setSpacing(6)

        title = QLabel(str(anime.get("title") or "Anime sem título"))
        title.setObjectName("anime_title")
        title.setWordWrap(True)
        info.addWidget(title)

        english_title = anime.get("title_english")
        if english_title and english_title != anime.get("title"):
            english = QLabel(str(english_title))
            english.setObjectName("anime_english")
            english.setWordWrap(True)
            info.addWidget(english)

        meta = QHBoxLayout()
        meta.setSpacing(8)

        score = anime.get("score")
        score_label = QLabel(
            f"Nota: {score}" if score is not None else "Sem nota"
        )
        score_label.setObjectName("anime_score")
        meta.addWidget(score_label)

        type_label = QLabel(str(anime.get("type") or "Tipo desconhecido"))
        type_label.setObjectName("anime_type")
        meta.addWidget(type_label)

        similarity = anime.get(
            "similarity",
            anime.get("compatibility", anime.get("compatibilidade"))
        )
        try:
            compatibility_text = f"Compatibilidade: {float(similarity):.2f}"
        except (TypeError, ValueError):
            compatibility_text = "Compatibilidade indisponível"

        compatibility = QLabel(compatibility_text)
        compatibility.setObjectName("recommendation_score")
        meta.addWidget(compatibility)
        meta.addStretch()
        info.addLayout(meta)

        shared_parts = []
        for keys, label in (
            (("shared_genres", "genres"), "Gêneros"),
            (("shared_themes", "themes"), "Temas"),
            (("shared_demographics", "demographics"), "Demografia"),
            (("shared_studios", "studios"), "Estúdios"),
            (("shared_producers", "producers"), "Produtores")
        ):
            values = next(
                (anime.get(key) for key in keys if anime.get(key)),
                []
            )
            if values:
                if isinstance(values, str):
                    values = [values]
                shared_parts.append(
                    f"{label}: {', '.join(str(value) for value in values[:4])}"
                )

        if shared_parts:
            shared = QLabel("  •  ".join(shared_parts))
            shared.setObjectName("recommendation_shared")
            shared.setWordWrap(True)
            info.addWidget(shared)

        actions = QHBoxLayout()
        actions.addStretch()

        details_button = QPushButton("Ver detalhes")
        details_button.setObjectName("details_button")
        details_button.setCursor(Qt.CursorShape.PointingHandCursor)
        mal_id = anime.get("mal_id")
        details_button.clicked.connect(
            lambda checked=False, anime_id=mal_id:
            self.show_anime_details(anime_id)
        )
        actions.addWidget(details_button)
        info.addLayout(actions)

        card_layout.addLayout(info, 1)
        self.recommendation_results_layout.insertWidget(
            self.recommendation_results_layout.count() - 1,
            card
        )

    def create_placeholder(self, title_text):
        page = QWidget()
        page.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(page)

        title = QLabel(title_text)
        title.setObjectName("page_title")

        description = QLabel(
            "Esta seção será implementada em breve."
        )
        description.setObjectName("page_description")

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addStretch()

        return page

    def change_page(self, index):
        self.pages.setCurrentIndex(index)

        if index == 0 and hasattr(self, "home_stats_layout"):
            self.refresh_home_data()

        if index == 2 and hasattr(self, "library_results_layout"):
            self.load_library(self.current_library_status)

        if index == 3 and hasattr(self, "recommendation_status"):
            self.refresh_library_status_map()

        for button_index, button in self.buttons.items():
            button.setProperty(
                "active",
                button_index == index
            )

            button.style().unpolish(button)
            button.style().polish(button)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F11:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self._closing = True
        QThreadPool.globalInstance().waitForDone(3000)

        if self.database is not None:
            self.database.close()

        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)

    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    
    caminho_icone = os.path.join(base_path, "anishelf.ico")
    app.setWindowIcon(QIcon(caminho_icone))

    fontes_disponiveis = QFontDatabase.families()
    app.setFont(QFont("Arial", 11))

    window = MainWindow()
    window.showFullScreen()

    sys.exit(app.exec())