#!/usr/bin/env python3
"""
Setup script to create demo user for testing authentication.
"""

from pathlib import Path
import sys

# Add src to path
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from heatmap_nifty50.database import db

def create_demo_user():
    """Create a demo user for testing"""
    try:
        success = db.create_user(
            username="demo",
            password="demo123",
            first_name="Demo",
            last_name="User",
            email="demo@example.com"
        )

        if success:
            print("✅ Demo user created successfully!")
            print("Username: demo")
            print("Password: demo123")
        else:
            print("⚠️  Demo user already exists or creation failed.")

    except Exception as e:
        print(f"❌ Error creating demo user: {e}")

if __name__ == "__main__":
    create_demo_user()