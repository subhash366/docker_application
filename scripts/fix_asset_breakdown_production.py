"""
Database Fix Script: Recalculate Asset Breakdown Counts
========================================================
This script fixes the asset_breakdown counts on sites collection
to match the actual assets in the assets collection.

Usage:
1. Set MONGO_URL environment variable to your production MongoDB connection string
2. Run: python fix_asset_breakdown_production.py

Or run with connection string directly:
    MONGO_URL="mongodb+srv://..." python fix_asset_breakdown_production.py
"""

import asyncio
import os
from motor.motor_asyncio import AsyncIOMotorClient
from collections import defaultdict

# MongoDB connection
MONGO_URL = os.environ.get('MONGO_URL')
DB_NAME = os.environ.get('DB_NAME', 'dms_insight')

async def fix_asset_breakdown():
    if not MONGO_URL:
        print("ERROR: MONGO_URL environment variable not set!")
        print("Usage: MONGO_URL='mongodb://...' python fix_asset_breakdown_production.py")
        return
    
    print(f"Connecting to MongoDB...")
    print(f"Database: {DB_NAME}")
    
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    try:
        # Step 1: Get all sites
        print("\n" + "="*60)
        print("STEP 1: Fetching all sites...")
        print("="*60)
        
        sites = await db.sites.find({}).to_list(length=None)
        print(f"Found {len(sites)} sites")
        
        # Step 2: For each site, count actual assets by type
        print("\n" + "="*60)
        print("STEP 2: Analyzing assets per site...")
        print("="*60)
        
        fixes_needed = []
        
        for site in sites:
            site_id = site.get('site_id')
            site_name = site.get('site_name', 'Unknown')
            current_breakdown = site.get('asset_breakdown', {})
            current_total = site.get('total_assets', 0)
            
            # Count actual assets for this site
            # Check both site_id field and site_ids array
            assets = await db.assets.find({
                "$or": [
                    {"site_id": site_id},
                    {"site_ids": site_id}
                ]
            }).to_list(length=None)
            
            # Calculate actual breakdown
            actual_breakdown = defaultdict(int)
            for asset in assets:
                asset_type = asset.get('asset_type', 'unknown').lower()
                actual_breakdown[asset_type] += 1
            
            actual_total = len(assets)
            actual_breakdown_dict = dict(actual_breakdown)
            
            # Ensure all expected keys exist
            expected_keys = ['transformer', 'switchgear', 'motors', 'generators', 'cables', 'ups']
            for key in expected_keys:
                if key not in actual_breakdown_dict:
                    actual_breakdown_dict[key] = 0
            
            # Check if fix is needed
            breakdown_mismatch = current_breakdown != actual_breakdown_dict
            total_mismatch = current_total != actual_total
            
            print(f"\n📍 Site: {site_name} ({site_id})")
            print(f"   Current breakdown: {current_breakdown}")
            print(f"   Actual breakdown:  {actual_breakdown_dict}")
            print(f"   Current total: {current_total}, Actual total: {actual_total}")
            
            if breakdown_mismatch or total_mismatch:
                print(f"   ⚠️  FIX NEEDED!")
                fixes_needed.append({
                    'site_id': site_id,
                    'site_name': site_name,
                    'current_breakdown': current_breakdown,
                    'actual_breakdown': actual_breakdown_dict,
                    'current_total': current_total,
                    'actual_total': actual_total
                })
            else:
                print(f"   ✅ OK - No fix needed")
        
        # Step 3: Apply fixes
        print("\n" + "="*60)
        print("STEP 3: Applying fixes...")
        print("="*60)
        
        if not fixes_needed:
            print("✅ No fixes needed! All sites have correct asset counts.")
            return
        
        print(f"\n🔧 {len(fixes_needed)} sites need fixing:")
        for fix in fixes_needed:
            print(f"   - {fix['site_name']}: {fix['current_total']} → {fix['actual_total']} assets")
        
        # Confirm before applying
        confirm = input("\nApply these fixes? (yes/no): ").strip().lower()
        
        if confirm != 'yes':
            print("❌ Fixes NOT applied. Exiting.")
            return
        
        # Apply fixes
        for fix in fixes_needed:
            result = await db.sites.update_one(
                {"site_id": fix['site_id']},
                {
                    "$set": {
                        "asset_breakdown": fix['actual_breakdown'],
                        "total_assets": fix['actual_total']
                    }
                }
            )
            
            if result.modified_count > 0:
                print(f"   ✅ Fixed: {fix['site_name']}")
            else:
                print(f"   ⚠️  No change for: {fix['site_name']}")
        
        print("\n" + "="*60)
        print("✅ ALL FIXES APPLIED SUCCESSFULLY!")
        print("="*60)
        
        # Step 4: Verify fixes
        print("\n" + "="*60)
        print("STEP 4: Verifying fixes...")
        print("="*60)
        
        for fix in fixes_needed:
            site = await db.sites.find_one({"site_id": fix['site_id']})
            print(f"   {fix['site_name']}: {site.get('asset_breakdown')} (total: {site.get('total_assets')})")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        raise
    finally:
        client.close()
        print("\nDatabase connection closed.")


async def dry_run():
    """Just analyze without making changes"""
    if not MONGO_URL:
        print("ERROR: MONGO_URL environment variable not set!")
        return
    
    print("DRY RUN MODE - No changes will be made")
    print(f"Connecting to MongoDB...")
    
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    try:
        sites = await db.sites.find({}).to_list(length=None)
        print(f"\nFound {len(sites)} sites\n")
        
        issues_found = 0
        
        for site in sites:
            site_id = site.get('site_id')
            site_name = site.get('site_name', 'Unknown')
            current_breakdown = site.get('asset_breakdown', {})
            current_total = site.get('total_assets', 0)
            
            # Count actual assets
            assets = await db.assets.find({
                "$or": [
                    {"site_id": site_id},
                    {"site_ids": site_id}
                ]
            }).to_list(length=None)
            
            actual_breakdown = defaultdict(int)
            for asset in assets:
                asset_type = asset.get('asset_type', 'unknown').lower()
                actual_breakdown[asset_type] += 1
            
            actual_total = len(assets)
            
            # Check for mismatches
            has_issue = False
            for key in set(list(current_breakdown.keys()) + list(actual_breakdown.keys())):
                if current_breakdown.get(key, 0) != actual_breakdown.get(key, 0):
                    has_issue = True
                    break
            
            if current_total != actual_total:
                has_issue = True
            
            if has_issue:
                issues_found += 1
                print(f"⚠️  {site_name}")
                print(f"   Site ID: {site_id}")
                print(f"   Dashboard shows: {current_breakdown} (total: {current_total})")
                print(f"   Actual assets:   {dict(actual_breakdown)} (total: {actual_total})")
                
                # List actual assets
                print(f"   Assets in DB:")
                for asset in assets:
                    print(f"      - {asset.get('asset_name')} ({asset.get('asset_type')})")
                print()
        
        if issues_found == 0:
            print("✅ No issues found! All sites have correct counts.")
        else:
            print(f"\n{'='*60}")
            print(f"Found {issues_found} sites with incorrect counts.")
            print(f"Run without --dry-run to fix these issues.")
            print(f"{'='*60}")
        
    finally:
        client.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--dry-run":
        asyncio.run(dry_run())
    else:
        asyncio.run(fix_asset_breakdown())
