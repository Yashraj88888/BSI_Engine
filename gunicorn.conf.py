"""Gunicorn auto-loads this file from the working directory.

Guarantees Render's port scan finds the service no matter what the dashboard
"Start Command" says, and keeps a single worker so the in-process lock in
cloud/mobile_sync.py protects the JSON state files.
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '5050')}"
workers = 1
threads = 8
timeout = 120
accesslog = "-"
errorlog = "-"
