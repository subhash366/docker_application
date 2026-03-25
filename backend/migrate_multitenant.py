"""
Migration Script: Convert to Multi-Tenant Architecture
This script:
1. Creates DMS default company
2. Converts existing admin (DMSInsight) to master role
3. Assigns existing data to DMS company
4. Updates all sites, assets, etc. with company_id
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
from datetime import datetime, timezone
import uuid

# Load environment variables
load_dotenv()

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'dms_insight')

async def migrate_to_multitenant():
    """Migrate existing data to multi-tenant structure"""
    
    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    print("=== DMS Insight - Multi-Tenant Migration ===\n")
    
    # Step 1: Create DMS Default Company
    print("1. Creating DMS default company...")
    
    dms_company_id = str(uuid.uuid4())
    dms_company = {
        "company_id": dms_company_id,
        "company_name": "DMS Corporation",
        "company_code": "DMS",
        "industry": "Electrical Asset Management",
        "contact_email": "vgoli@dmscbm.com",
        "contact_phone": None,
        "address": None,
        "website": "https://www.dmscbm.com",
        "is_active": True,
        "subscription_plan": "enterprise",
        "max_users": 100,
        "max_assets": 10000,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    # Check if company already exists
    existing_company = await db.companies.find_one({"company_code": "DMS"})
    if existing_company:
        print("   ✓ DMS company already exists")
        dms_company_id = existing_company["company_id"]
    else:
        await db.companies.insert_one(dms_company)
        print(f"   ✓ Created DMS company: {dms_company_id}")
    
    # Step 2: Convert DMSInsight to Master Role
    print("\n2. Converting DMSInsight user to Master role...")
    
    master_user = await db.users.find_one({"username": "DMSInsight"})
    if master_user:
        # Update to master role and remove company_id
        await db.users.update_one(
            {"username": "DMSInsight"},
            {"$set": {
                "role": "master",
                "company_id": None,  # Master users have no company_id
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        print("   ✓ DMSInsight converted to Master role")
    else:
        print("   ! DMSInsight user not found")
    
    # Step 3: Update all other users to DMS company
    print("\n3. Assigning existing users to DMS company...")
    
    other_users = await db.users.find({"username": {"$ne": "DMSInsight"}}).to_list(length=None)
    for user in other_users:
        if not user.get("company_id"):  # Only update if no company_id
            await db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {
                    "company_id": dms_company_id,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }}
            )
    
    print(f"   ✓ Assigned {len(other_users)} users to DMS company")
    
    # Step 4: Update Sites with company_id
    print("\n4. Updating sites with company_id...")
    
    sites_count = await db.sites.count_documents({"company_id": {"$exists": False}})
    if sites_count > 0:
        await db.sites.update_many(
            {"company_id": {"$exists": False}},
            {"$set": {
                "company_id": dms_company_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        print(f"   ✓ Updated {sites_count} sites")
    else:
        print("   ✓ No sites to update")
    
    # Step 5: Update Assets with company_id
    print("\n5. Updating assets with company_id...")
    
    assets_count = await db.assets.count_documents({"company_id": {"$exists": False}})
    if assets_count > 0:
        await db.assets.update_many(
            {"company_id": {"$exists": False}},
            {"$set": {
                "company_id": dms_company_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        print(f"   ✓ Updated {assets_count} assets")
    else:
        print("   ✓ No assets to update")
    
    # Step 6: Update Test Executions with company_id
    print("\n6. Updating test executions with company_id...")
    
    test_executions_count = await db.test_executions.count_documents({"company_id": {"$exists": False}})
    if test_executions_count > 0:
        await db.test_executions.update_many(
            {"company_id": {"$exists": False}},
            {"$set": {
                "company_id": dms_company_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        print(f"   ✓ Updated {test_executions_count} test executions")
    else:
        print("   ✓ No test executions to update")
    
    # Step 7: Update Reports with company_id
    print("\n7. Updating reports with company_id...")
    
    reports_count = await db.reports.count_documents({"company_id": {"$exists": False}})
    if reports_count > 0:
        await db.reports.update_many(
            {"company_id": {"$exists": False}},
            {"$set": {
                "company_id": dms_company_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        print(f"   ✓ Updated {reports_count} reports")
    else:
        print("   ✓ No reports to update")
    
    # Step 8: Summary
    print("\n=== Migration Summary ===")
    
    # Get final counts
    total_companies = await db.companies.count_documents({})
    total_master_users = await db.users.count_documents({"role": "master"})
    total_company_users = await db.users.count_documents({"role": {"$ne": "master"}})
    total_sites = await db.sites.count_documents({"company_id": dms_company_id})
    total_assets = await db.assets.count_documents({"company_id": dms_company_id})
    
    print(f"✓ Companies: {total_companies}")
    print(f"✓ Master Users: {total_master_users}")
    print(f"✓ Company Users: {total_company_users}")
    print(f"✓ Sites in DMS: {total_sites}")
    print(f"✓ Assets in DMS: {total_assets}")
    
    print(f"\n✅ Migration completed successfully!")
    print(f"📋 DMS Company ID: {dms_company_id}")
    print(f"👤 Master User: DMSInsight (global access)")
    print(f"🏢 Demo Data: All existing data assigned to DMS company")
    
    # Close connection
    client.close()


if __name__ == "__main__":
    asyncio.run(migrate_to_multitenant())