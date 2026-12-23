"""Ventana principal de LocalPDF con barra lateral, búsqueda instantánea, recientes y temas."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, __version__
from app.ui.catalog import CATEGORIES, TOOL_MAP, TOOLS, filter_tools
from app.ui.icons import render_svg_icon, render_svg_pixmap
from app.ui.theme import build_stylesheet, get_palette
from app.ui.tools.base_tool_view import BaseToolView
from app.ui.tools.convert_views import ExtractContentView, ImagesToPDFView, PDFToImagesView
from app.ui.tools.edit_views import PageNumbersView, WatermarkView
from app.ui.tools.optimize_views import CompressPDFView, RepairPDFView
from app.ui.tools.organize_views import MergePDFView, OrganizePagesView, SplitPDFView
from app.ui.tools.security_views import CleanMetadataView, ProtectPDFView, UnlockPDFView
from app.ui.widgets.tool_card import ToolCard
from app.utils.config import AppConfig
from app.utils.resources import get_app_icon_path
from app.utils.session_temp import get_session_temp_manager
from app.workers.task_runner import TaskManager


def _create_tool_view(tool_id: str, config: AppConfig, task_manager: TaskManager) -> BaseToolView:
    spec = TOOL_MAP[tool_id]
    mapping: dict[str, type[BaseToolView]] = {
        "merge": MergePDFView,
        "split": SplitPDFView,
        "organize": OrganizePagesView,
        "compress": CompressPDFView,
        "repair": RepairPDFView,
        "img_to_pdf": ImagesToPDFView,
        "pdf_to_img": PDFToImagesView,
        "extract": ExtractContentView,
        "watermark": WatermarkView,
        "numbers": PageNumbersView,
        "protect": ProtectPDFView,
        "unlock": UnlockPDFView,
        "metadata": CleanMetadataView,
    }
    return mapping[tool_id](spec, config, task_manager)


class MainWindow(QMainWindow):
    """Ventana principal de escritorio para LocalPDF."""

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.config = config if config is not None else AppConfig.load()
        self.task_manager = TaskManager(self)
        self._tool_views: dict[str, BaseToolView] = {}
        self._nav_buttons: dict[str, QPushButton] = {}
        self._current_page_id = "home"

        self.setWindowTitle(f"{APP_NAME} — Herramientas PDF 100% locales")
        self.resize(1240, 800)
        self.setMinimumSize(960, 640)

        icon_path = get_app_icon_path()
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        central = QWidget()
        central.setObjectName("MainSurface")
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra lateral izquierda
        self.sidebar = self._build_sidebar()
        root.addWidget(self.sidebar)

        # Área principal con stack
        self.stack = QStackedWidget()
        self.home_page = self._build_home_page()
        self.stack.addWidget(self.home_page)
        root.addWidget(self.stack, 1)

        self.apply_theme(self.config.theme)
        self.refresh_recents()
        self.show_home()

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(265)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(8)

        # Marca
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        self.brand_logo = QLabel()
        self.brand_logo.setFixedSize(36, 36)
        self.brand_logo.setScaledContents(True)
        icon_path = get_app_icon_path()
        if icon_path.exists():
            self.brand_logo.setPixmap(QPixmap(str(icon_path)))
        else:
            self.brand_logo.setPixmap(render_svg_pixmap("file_pdf", color="#DC2626", size=32))

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_title = QLabel(APP_NAME)
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel(f"100% local • v{__version__}")
        brand_sub.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)
        brand_row.addWidget(self.brand_logo)
        brand_row.addLayout(brand_text, 1)
        layout.addLayout(brand_row)

        # Buscador instantáneo
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar herramienta...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search_changed)
        layout.addWidget(self.search_input)

        # Scroll de navegación
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_container = QWidget()
        self.nav_layout = QVBoxLayout(nav_container)
        self.nav_layout.setContentsMargins(0, 4, 4, 4)
        self.nav_layout.setSpacing(2)

        self.home_nav_btn = QPushButton("Inicio")
        self.home_nav_btn.setObjectName("SidebarNavBtn")
        self.home_nav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.home_nav_btn.clicked.connect(self.show_home)
        self.nav_layout.addWidget(self.home_nav_btn)

        # Sección Recientes
        self.recents_header = QLabel("RECIENTES")
        self.recents_header.setObjectName("SidebarSection")
        self.nav_layout.addWidget(self.recents_header)
        self.recents_container = QWidget()
        self.recents_layout = QVBoxLayout(self.recents_container)
        self.recents_layout.setContentsMargins(0, 0, 0, 0)
        self.recents_layout.setSpacing(2)
        self.nav_layout.addWidget(self.recents_container)

        # Categorías ordenadas
        self._category_headers: dict[str, QLabel] = {}
        for category in CATEGORIES:
            cat_label = QLabel(category.upper())
            cat_label.setObjectName("SidebarSection")
            self.nav_layout.addWidget(cat_label)
            self._category_headers[category] = cat_label
            for tool in TOOLS:
                if tool.category != category:
                    continue
                btn = QPushButton(tool.name)
                btn.setObjectName("SidebarNavBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _checked=False, tid=tool.id: self.open_tool(tid))
                self._nav_buttons[tool.id] = btn
                self.nav_layout.addWidget(btn)

        self.nav_layout.addStretch(1)
        nav_scroll.setWidget(nav_container)
        layout.addWidget(nav_scroll, 1)

        # Botón de tema claro/oscuro
        self.theme_btn = QPushButton("Cambiar a modo oscuro")
        self.theme_btn.setObjectName("SecondaryButton")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        layout.addWidget(self.theme_btn)

        # Insignia de privacidad local
        privacy_lbl = QLabel("Sin nube • Sin telemetría • Tus archivos nunca salen de tu PC")
        privacy_lbl.setObjectName("MutedLabel")
        privacy_lbl.setWordWrap(True)
        privacy_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(privacy_lbl)

        return sidebar

    def _build_home_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        self.home_layout = QVBoxLayout(content)
        self.home_layout.setContentsMargins(32, 26, 32, 32)
        self.home_layout.setSpacing(16)

        hero_title = QLabel("Todo lo que necesitas para tus PDF, en local")
        hero_title.setObjectName("HeroTitle")
        hero_sub = QLabel(
            "Elige una herramienta o usa el buscador de la izquierda. "
            "Todos los archivos se procesan en tu equipo y nunca se sobrescriben los originales."
        )
        hero_sub.setObjectName("HeroSubtitle")
        hero_sub.setWordWrap(True)

        self.home_layout.addWidget(hero_title)
        self.home_layout.addWidget(hero_sub)

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 6, 0, 0)
        self.cards_layout.setSpacing(18)
        self.home_layout.addWidget(self.cards_container)
        self.home_layout.addStretch(1)

        scroll.setWidget(content)
        self._render_home_cards("")
        return scroll

    def _render_home_cards(self, query: str) -> None:
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        matched = filter_tools(query)
        if not matched:
            empty = QLabel(f"No se encontraron herramientas para «{query}».")
            empty.setObjectName("MutedLabel")
            self.cards_layout.addWidget(empty)
            return

        for category in CATEGORIES:
            cat_tools = [t for t in matched if t.category == category]
            if not cat_tools:
                continue
            section = QWidget()
            sec_lay = QVBoxLayout(section)
            sec_lay.setContentsMargins(0, 0, 0, 0)
            sec_lay.setSpacing(10)

            cat_header = QLabel(category)
            cat_header.setObjectName("CategoryHeader")
            sec_lay.addWidget(cat_header)

            grid = QGridLayout()
            grid.setSpacing(12)
            cols = 3
            for idx, spec in enumerate(cat_tools):
                card = ToolCard(spec)
                card.clicked.connect(self.open_tool)
                grid.addWidget(card, idx // cols, idx % cols)
            for col in range(cols):
                grid.setColumnStretch(col, 1)
            sec_lay.addLayout(grid)
            self.cards_layout.addWidget(section)

    def _on_search_changed(self, text: str) -> None:
        matched_ids = {t.id for t in filter_tools(text)}
        for tool_id, btn in self._nav_buttons.items():
            btn.setVisible(tool_id in matched_ids)
        for category, header_lbl in self._category_headers.items():
            has_visible = any(t.category == category and t.id in matched_ids for t in TOOLS)
            header_lbl.setVisible(has_visible)
        self._render_home_cards(text)
        if self._current_page_id != "home" and text.strip():
            self.show_home()

    def refresh_recents(self) -> None:
        while self.recents_layout.count():
            item = self.recents_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        valid_recents = [tid for tid in self.config.recent_tools if tid in TOOL_MAP]
        self.recents_header.setVisible(bool(valid_recents))
        self.recents_container.setVisible(bool(valid_recents))

        p = get_palette(self.config.theme)
        for tid in valid_recents[:5]:
            spec = TOOL_MAP[tid]
            btn = QPushButton(spec.name)
            btn.setObjectName("SidebarNavBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(render_svg_icon("clock", color=p["text_subtle"], size=16))
            btn.clicked.connect(lambda _checked=False, target=tid: self.open_tool(target))
            self.recents_layout.addWidget(btn)

    def _set_active_nav(self, page_id: str) -> None:
        self._current_page_id = page_id
        self.home_nav_btn.setProperty("active", page_id == "home")
        self.home_nav_btn.style().unpolish(self.home_nav_btn)
        self.home_nav_btn.style().polish(self.home_nav_btn)
        for tid, btn in self._nav_buttons.items():
            btn.setProperty("active", tid == page_id)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def show_home(self) -> None:
        self.stack.setCurrentWidget(self.home_page)
        self._set_active_nav("home")
        self.refresh_recents()

    def get_tool_view(self, tool_id: str) -> BaseToolView:
        if tool_id not in self._tool_views:
            view = _create_tool_view(tool_id, self.config, self.task_manager)
            self._tool_views[tool_id] = view
            self.stack.addWidget(view)
        return self._tool_views[tool_id]

    def open_tool(self, tool_id: str) -> BaseToolView:
        view = self.get_tool_view(tool_id)
        view.apply_theme(self.config.theme)
        self.stack.setCurrentWidget(view)
        self._set_active_nav(tool_id)
        return view

    def toggle_theme(self) -> None:
        next_theme = "dark" if self.config.theme == "light" else "light"
        self.apply_theme(next_theme)
        try:
            self.config.save()
        except OSError:
            pass

    def apply_theme(self, theme_name: str) -> None:
        self.config.theme = "dark" if theme_name == "dark" else "light"
        p = get_palette(self.config.theme)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(build_stylesheet(self.config.theme))
        else:
            self.setStyleSheet(build_stylesheet(self.config.theme))

        self.home_nav_btn.setIcon(render_svg_icon("home", color=p["text_muted"], size=18))
        for tid, btn in self._nav_buttons.items():
            spec = TOOL_MAP[tid]
            btn.setIcon(render_svg_icon(spec.icon_name, color=spec.accent_color, size=18))

        if self.config.theme == "dark":
            self.theme_btn.setText("Cambiar a modo claro")
            self.theme_btn.setIcon(render_svg_icon("sun", color=p["warning"], size=18))
        else:
            self.theme_btn.setText("Cambiar a modo oscuro")
            self.theme_btn.setIcon(render_svg_icon("moon", color=p["text_muted"], size=18))

        for view in self._tool_views.values():
            view.apply_theme(self.config.theme)
        self.refresh_recents()

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        self.task_manager.cancel_all()
        self.task_manager.wait_for_done(2000)
        try:
            self.config.save()
        except OSError:
            pass
        get_session_temp_manager().cleanup_all()
        super().closeEvent(event)
