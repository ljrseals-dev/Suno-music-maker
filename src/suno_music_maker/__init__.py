"""Offline-first Suno Music Maker core.

The package does not automate Suno or redistribute the personal-use production pack.
"""
from .models import ProjectSpec, PromptBundle
from .compiler import compile_prompt

__all__ = ["ProjectSpec", "PromptBundle", "compile_prompt"]
__version__ = "0.1.0"
