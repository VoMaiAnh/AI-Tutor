"""
Core package for AI Tutor backend.
"""

from .config import settings
from .database import Base, get_db, init_db, close_db

__all__ = [
    "settings",
    "Base",
    "get_db",
    "init_db",
    "close_db",
]
