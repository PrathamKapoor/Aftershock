"""Vercel FastAPI entry point. Files in public/ are served by the hosting platform."""

from pathlib import Path
from tempfile import gettempdir

from app import create_app

app = create_app(Path(gettempdir()) / "aftershock-demo.sqlite")
