"""Shared Qt families for the desktop, floating windows and custom painters."""


FAMILIES = ('Aptos', 'Noto Sans SC', 'Microsoft YaHei UI', 'PingFang SC')
FONT_CSS = ','.join(f'"{name}"' for name in FAMILIES)


def load_aptos():
    """Qt resolves the first available system font without reading Office caches."""
    return None
