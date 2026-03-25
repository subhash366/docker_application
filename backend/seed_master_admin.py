"""
Seed Master Admin User
This script creates the master admin user for DMS Insight
Run once during initial setup
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
import bcrypt
from datetime import datetime, timezone
import uuid

# Load environment variables
load_dotenv()

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'dms_insight')

def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


async def create_master_admin():
    """Create master admin user"""
    
    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    # Master admin credentials
    master_admin = {
        "user_id": str(uuid.uuid4()),
        "username": "DMSInsight",
        "email": "vgoli@dmscbm.com",
        "full_name": "DMS Insight Master Admin",
        "role": "admin",
        "phone": None,
        "hashed_password": hash_password("Insight@CBM"),
        "must_change_password": False,  # Master admin doesn't need to change password
        "is_active": True,
        "created_by": None,  # Self-created
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    # Check if master admin already exists
    existing = await db.users.find_one({"username": "DMSInsight"})
    
    if existing:
        print("✓ Master admin already exists")
        print(f"  Username: {existing['username']}")
        print(f"  Email: {existing['email']}")
        print(f"  Role: {existing['role']}")
    else:
        # Create master admin
        await db.users.insert_one(master_admin)
        print("✓ Master admin created successfully!")
        print(f"  Username: {master_admin['username']}")
        print(f"  Email: {master_admin['email']}")
        print(f"  Password: Insight@CBM")
        print(f"  Role: {master_admin['role']}")
    
    # Close connection
    client.close()


if __name__ == "__main__":
    print("=== DMS Insight - Master Admin Setup ===\n")
    asyncio.run(create_master_admin())
    print("\n=== Setup Complete ===")
