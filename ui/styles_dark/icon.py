""" "Icon Button (Modern Circle-ish)" section of the styles_dark theme (SRP: one QSS section per module)."""

ICON = """/* ===== Icon Button (Modern Circle-ish) ===== */
QPushButton#icon_btn {
    background-color: rgba(30, 58, 95, 0.3);
    border: 1px solid rgba(71, 85, 105, 0.4);
    border-radius: 10px;
    padding: 8px;
    min-width: 40px;
    max-width: 40px;
    min-height: 40px;
    max-height: 40px;
    font-size: 16px;
}
QPushButton#icon_btn:hover {
    background-color: rgba(34, 211, 238, 0.2);
    border: 1px solid rgba(34, 211, 238, 0.6);
}
QPushButton#icon_btn:pressed {
    background-color: rgba(34, 211, 238, 0.3);
}

"""
