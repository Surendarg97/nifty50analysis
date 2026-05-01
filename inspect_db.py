#!/usr/bin/env python3
"""
Database inspection script for heatmap_nifty50.db
Run this to see all tables, their structure, and current data.
"""

import sqlite3
import json
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent / "data" / "heatmap_nifty50.db"

def inspect_database():
    if not DB_PATH.exists():
        print(f"Database not found at: {DB_PATH}")
        print("Run the Streamlit app first to create the database.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print(f"📊 Database: {DB_PATH}")
    print("=" * 60)

    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()

    for table in tables:
        table_name = table['name']
        print(f"\n📋 Table: {table_name}")
        print("-" * 40)

        # Get table structure
        cursor.execute(f"PRAGMA table_info({table_name});")
        columns = cursor.fetchall()

        print("Columns:")
        for col in columns:
            print(f"  - {col['name']} ({col['type']}) {'PRIMARY KEY' if col['pk'] else ''}")
        print()

        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
        count = cursor.fetchone()[0]
        print(f"Rows: {count}")

        if count > 0:
            print("\nSample data:")
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 5;")
            rows = cursor.fetchall()

            for row in rows:
                row_dict = dict(row)
                # Pretty print JSON fields
                for key, value in row_dict.items():
                    if isinstance(value, str) and (value.startswith('{') or value.startswith('[')):
                        try:
                            row_dict[key] = json.loads(value)
                        except:
                            pass
                print(f"  {row_dict}")

        print()

    conn.close()

if __name__ == "__main__":
    inspect_database()