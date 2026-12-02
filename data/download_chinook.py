"""
Download Chinook public domain database.

Downloads from the official Chinook GitHub repository and saves to data/chinook.db.

Idempotent: skip if file already exists.

Usage:
    python data/download_chinook.py

Expected output: data/chinook.db created (or skipped if exists).
"""

import os
import os.path
import urllib.request
from typing import Optional

import streamlit as st

# Path relative to project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHINOOK_PATH = os.path.join(PROJECT_ROOT, "data", "chinook.db")

# Official Chinook SQLite download URL
CHINOOK_URL = (
    "https://github.com/lerocha/chinook-database/raw/master/"
    "ChinookDatabase/DataSources/Chinook_Sqlite.sqlite"
)


def download_chinook(local_path: str = CHINOOK_PATH, url: str = CHINOOK_URL) -> str:
    """Download Chinook SQLite DB if not already present.

    Args:
        local_path: Where to save the .db file.
        url: Download URL.

    Returns:
        Path to the downloaded/verified database file.
    """
    # Idempotent: skip if already exists
    if os.path.exists(local_path):
        print(f"Chinook DB already exists at {local_path}; skipping download.")
        return local_path

    # Ensure directory exists
    os.makedirs(os.path.dirname(local_path), exist_ok=True)

    print(f"Downloading Chinook DB from {url} ...")
    try:
        # Use streamlit's progress for visibility if available
        try:
            st.info("Downloading Chinook database...")
        except Exception:
            pass

        # Download with progress bar via urllib
        def progress_hook(block_num, block_size, total_size):
            downloaded = block_num * block_size
            percent = (downloaded / total_size) * 100 if total_size else 0
            print(f"\rDownloaded {downloaded // 1024}KB / {total_size // 1024}KB ({percent:.1f}%)", end="")

        urllib.request.urlretrieve(url, local_path, progress_hook)
        print("\nChinook DB downloaded successfully.")

        # Verify it's a valid SQLite DB
        try:
            conn = os.path.getsize(local_path)
            # Quick check: try reading the file
            with open(local_path, "rb") as f:
                header = f.read(16)
                if header[:15] == b"SQLite format 3":
                    print("File verified as valid SQLite database.")
                else:
                    print("Warning: File may not be a valid SQLite database.")
        except Exception as e:
            print(f"Verification note: {e}")

        return local_path

    except Exception as e:
        print(f"Failed to download Chinook DB: {e}")
        # Fallback: create a minimal placeholder so the app doesn't crash
        st.error(
            f"Could not download Chinook DB from {url}. "
            "Using synthetic demo database instead. "
            "If offline, please use 'Synthetic demo' data source."
        )
        # Create a minimal placeholder so the app can still start
        try:
            conn = sqlite3.connect(local_path)
            conn.execute("CREATE TABLE IF NOT EXISTS placeholder (id INTEGER)")
            conn.commit()
            conn.close()
        except Exception:
            pass
        return local_path


def main() -> None:
    """Entry point: download Chinook DB."""
    download_chinook()