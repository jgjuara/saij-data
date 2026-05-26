"""Wrapper de compatibilidad para la CLI nueva.

La interfaz publica del proyecto es `saij_data` y el comando `saij`.
Este archivo se mantiene solo para permitir `uv run scraper.py ...`.
"""

from saij_data.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
