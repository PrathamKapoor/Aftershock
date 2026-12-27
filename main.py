"""Vercel FastAPI entry point. Uses temporary storage and the compiled Next.js export."""

from pathlib import Path
from tempfile import gettempdir

from app import create_app

app = create_app(Path(gettempdir()) / "aftershock-demo.sqlite")
