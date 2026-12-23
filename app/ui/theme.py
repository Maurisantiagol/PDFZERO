"""Sistema de temas claro y oscuro con QSS moderno para Qt 6."""

from __future__ import annotations

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#F4F6F9",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "sidebar_bg": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text": "#0F172A",
    "text_muted": "#475569",
    "text_subtle": "#64748B",
    "primary": "#DC2626",
    "primary_hover": "#B91C1C",
    "primary_soft": "#FEE2E2",
    "accent": "#2563EB",
    "success": "#16A34A",
    "success_soft": "#DCFCE7",
    "warning": "#D97706",
    "warning_soft": "#FEF3C7",
    "danger": "#DC2626",
    "danger_soft": "#FEE2E2",
    "hover": "#F1F5F9",
    "selected": "#FEF2F2",
    "selected_text": "#B91C1C",
    "input_bg": "#FFFFFF",
}

DARK_PALETTE: dict[str, str] = {
    "bg": "#0F172A",
    "surface": "#1E293B",
    "surface_alt": "#162032",
    "sidebar_bg": "#111827",
    "border": "#334155",
    "border_strong": "#475569",
    "text": "#F1F5F9",
    "text_muted": "#CBD5E1",
    "text_subtle": "#94A3B8",
    "primary": "#EF4444",
    "primary_hover": "#DC2626",
    "primary_soft": "#3B181A",
    "accent": "#60A5FA",
    "success": "#22C55E",
    "success_soft": "#122B1E",
    "warning": "#F59E0B",
    "warning_soft": "#332510",
    "danger": "#F87171",
    "danger_soft": "#3B181A",
    "hover": "#243247",
    "selected": "#351A1C",
    "selected_text": "#FCA5A5",
    "input_bg": "#0F172A",
}


def get_palette(theme_name: str) -> dict[str, str]:
    return DARK_PALETTE if theme_name == "dark" else LIGHT_PALETTE


def build_stylesheet(theme_name: str) -> str:
    p = get_palette(theme_name)
    return f"""
    QMainWindow, QWidget#MainSurface {{
        background-color: {p['bg']};
        color: {p['text']};
        font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif;
        font-size: 13px;
    }}
    QWidget {{
        color: {p['text']};
        font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif;
        font-size: 13px;
    }}
    QFrame#Sidebar {{
        background-color: {p['sidebar_bg']};
        border-right: 1px solid {p['border']};
    }}
    QLabel#BrandTitle {{
        font-size: 19px;
        font-weight: 800;
        color: {p['text']};
    }}
    QLabel#BrandSubtitle {{
        font-size: 11px;
        color: {p['text_subtle']};
    }}
    QLabel#SidebarSection {{
        font-size: 11px;
        font-weight: 700;
        color: {p['text_subtle']};
        padding-top: 8px;
        padding-bottom: 2px;
        padding-left: 8px;
    }}
    QLabel#HeroTitle {{
        font-size: 26px;
        font-weight: 800;
        color: {p['text']};
    }}
    QLabel#HeroSubtitle {{
        font-size: 14px;
        color: {p['text_muted']};
    }}
    QLabel#ToolTitle {{
        font-size: 22px;
        font-weight: 700;
        color: {p['text']};
    }}
    QLabel#ToolDesc {{
        font-size: 13px;
        color: {p['text_muted']};
    }}
    QLabel#StepBadge {{
        background-color: {p['primary']};
        color: #FFFFFF;
        font-size: 12px;
        font-weight: 700;
        border-radius: 12px;
        min-width: 24px;
        max-width: 24px;
        min-height: 24px;
        max-height: 24px;
    }}
    QLabel#StepTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {p['text']};
    }}
    QLabel#CategoryHeader {{
        font-size: 16px;
        font-weight: 700;
        color: {p['text']};
        padding-top: 6px;
    }}
    QLabel#MutedLabel {{
        color: {p['text_subtle']};
        font-size: 12px;
    }}
    QPushButton#SidebarNavBtn {{
        text-align: left;
        padding: 7px 10px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: {p['text_muted']};
        font-weight: 500;
    }}
    QPushButton#SidebarNavBtn:hover {{
        background-color: {p['hover']};
        color: {p['text']};
    }}
    QPushButton#SidebarNavBtn[active="true"] {{
        background-color: {p['selected']};
        color: {p['selected_text']};
        font-weight: 700;
    }}
    QFrame#Card, QFrame#StepCard {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}
    QFrame#ToolCard {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 14px;
    }}
    QFrame#ToolCard:hover {{
        border: 1px solid {p['primary']};
        background-color: {p['surface_alt']};
    }}
    QFrame#PresetCard {{
        background-color: {p['surface_alt']};
        border: 2px solid {p['border']};
        border-radius: 12px;
    }}
    QFrame#PresetCard[selected="true"] {{
        background-color: {p['selected']};
        border: 2px solid {p['primary']};
    }}
    QFrame#DropZone {{
        background-color: {p['surface_alt']};
        border: 2px dashed {p['border_strong']};
        border-radius: 12px;
    }}
    QFrame#DropZone[dragOver="true"] {{
        background-color: {p['selected']};
        border: 2px dashed {p['primary']};
    }}
    QFrame#AdvancedPanel {{
        background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}
    QFrame#SuccessBanner {{
        background-color: {p['success_soft']};
        border: 1px solid {p['success']};
        border-radius: 12px;
    }}
    QFrame#ErrorBanner {{
        background-color: {p['danger_soft']};
        border: 1px solid {p['danger']};
        border-radius: 10px;
    }}
    QFrame#StatBox {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}
    QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p['input_bg']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 6px 10px;
        color: {p['text']};
        selection-background-color: {p['primary']};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1.5px solid {p['primary']};
    }}
    QComboBox::drop-down {{
        border: none;
        padding-right: 6px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        selection-background-color: {p['selected']};
        selection-color: {p['text']};
    }}
    QPushButton#PrimaryButton {{
        background-color: {p['primary']};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 10px 20px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p['primary_hover']};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {p['border_strong']};
        color: {p['text_subtle']};
    }}
    QPushButton#SecondaryButton {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton#SecondaryButton:hover {{
        background-color: {p['hover']};
        border-color: {p['primary']};
    }}
    QPushButton#SecondaryButton:checked {{
        background-color: {p['selected']};
        border-color: {p['primary']};
        color: {p['selected_text']};
    }}
    QPushButton#GhostButton {{
        background-color: transparent;
        color: {p['text_muted']};
        border: none;
        border-radius: 8px;
        padding: 6px 10px;
        font-weight: 600;
    }}
    QPushButton#GhostButton:hover {{
        background-color: {p['hover']};
        color: {p['text']};
    }}
    QProgressBar {{
        background-color: {p['border']};
        border: none;
        border-radius: 6px;
        height: 12px;
        text-align: center;
        color: {p['text']};
        font-size: 11px;
        font-weight: 700;
    }}
    QProgressBar::chunk {{
        background-color: {p['primary']};
        border-radius: 6px;
    }}
    QListWidget, QTableWidget {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 10px;
        outline: none;
    }}
    QListWidget::item {{
        padding: 6px;
        border-radius: 8px;
    }}
    QListWidget::item:selected {{
        background-color: {p['selected']};
        color: {p['text']};
        border: 1px solid {p['primary']};
    }}
    QListWidget::item:hover {{
        background-color: {p['hover']};
    }}
    QHeaderView::section {{
        background-color: {p['surface_alt']};
        color: {p['text_muted']};
        font-weight: 700;
        border: none;
        border-bottom: 1px solid {p['border']};
        padding: 6px 10px;
    }}
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p['border_strong']};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QCheckBox, QRadioButton {{
        spacing: 8px;
        color: {p['text']};
    }}
    QSlider::groove:horizontal {{
        height: 6px;
        background: {p['border']};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: {p['primary']};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p['primary']};
        border-radius: 3px;
    }}
    QToolTip {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        padding: 5px 8px;
        border-radius: 6px;
    }}
    """
