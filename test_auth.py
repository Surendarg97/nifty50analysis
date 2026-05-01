#!/usr/bin/env python3
"""
Test script for authentication functionality.
"""

from pathlib import Path
import sys

# Add src to path
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from heatmap_nifty50.database import db
from heatmap_nifty50.services.auth import auth_service

def test_authentication():
    """Test authentication functionality"""
    print("🧪 Testing Authentication System")
    print("=" * 50)

    # Test 1: Login with demo user
    print("\n1. Testing demo user login...")
    user = db.authenticate_user("demo", "demo123")
    if user:
        print("✅ Demo user authentication successful!")
        print(f"   User: {user['first_name']} {user['last_name']}")
        print(f"   Username: {user['username']}")
    else:
        print("❌ Demo user authentication failed!")

    # Test 2: Login with wrong password
    print("\n2. Testing wrong password...")
    user = db.authenticate_user("demo", "wrongpassword")
    if user:
        print("❌ Wrong password was accepted!")
    else:
        print("✅ Wrong password correctly rejected!")

    # Test 3: Login with non-existent user
    print("\n3. Testing non-existent user...")
    user = db.authenticate_user("nonexistent", "password")
    if user:
        print("❌ Non-existent user was accepted!")
    else:
        print("✅ Non-existent user correctly rejected!")

    # Test 4: Create new user
    print("\n4. Testing new user creation...")
    success = db.create_user("testuser", "testpass123", "Test", "User", "test@example.com")
    if success:
        print("✅ New user created successfully!")
    else:
        print("❌ Failed to create new user!")

    # Test 5: Login with new user
    print("\n5. Testing new user login...")
    user = db.authenticate_user("testuser", "testpass123")
    if user:
        print("✅ New user authentication successful!")
    else:
        print("❌ New user authentication failed!")

    # Test 6: Password reset
    print("\n6. Testing password reset...")
    success = db.update_user_password("testuser", "newpass123")
    if success:
        print("✅ Password reset successful!")
        # Test login with new password
        user = db.authenticate_user("testuser", "newpass123")
        if user:
            print("✅ Login with new password successful!")
        else:
            print("❌ Login with new password failed!")
    else:
        print("❌ Password reset failed!")

    print("\n🎉 Authentication testing completed!")

if __name__ == "__main__":
    test_authentication()