""" "Secondary Button (Subtle Glass Effect)" section of the styles_dark theme (SRP: one QSS section per module)."""

SECONDARY = """/* ===== Secondary Button (Subtle Glass Effect) ===== */
QPushButton#secondary_btn {
    background-color: rgba(30, 58, 95, 0.5);
    color: #94a3b8;
    border: 1px solid rgba(71, 85, 105, 0.5);
    border-radius: 10px;
    padding: 10px 18px;
    font-weight: 500;
}
QPushButton#secondary_btn:hover {
    background-color: rgba(34, 211, 238, 0.18);
    color: #22d3ee;
    border: 1px solid rgba(34, 211, 238, 0.6);
}
QPushButton#secondary_btn:pressed {
    background-color: rgba(34, 211, 238, 0.25);
}

"""
