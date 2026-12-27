"""Vercel entry point requiring shared PostgreSQL storage."""

from app import create_app

app = create_app(require_shared=True)
