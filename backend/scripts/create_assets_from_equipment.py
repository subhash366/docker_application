"""
Script to create assets in Asset Management module from Online Monitoring equipment.
This links the two modules together for cross-module navigation.
"""
import asyncio
import os
import sys
from datetime import datetime, timezone, timedelta
import random
import uuid

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motor.motor_asyncio import AsyncIOMotorClient

# MongoDB connection
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'dms_insight')

# Asset type mapping from monitoring equipment types
ASSET_TYPE_MAPPING = {
    'power_transformer': 'Transformer',
    'gis_switchgear': 'GIS Switchgear',
    'cable_termination': 'Cable Termination',
    'circuit_breaker': 'Circuit Breaker',
    'current_transformer': 'Current Transformer',
    'potential_transformer': 'Potential Transformer',
    'surge_arrester': 'Surge Arrester',
    'bus_bar': 'Bus Bar',
    'cable_joint': 'Cable Joint',
    'bushing': 'Bushing'
}

# Manufacturers by type
MANUFACTURERS = {
    'Transformer': ['ABB', 'Siemens', 'GE', 'Hitachi', 'Schneider Electric'],
    'GIS Switchgear': ['ABB', 'Siemens', 'Alstom', 'Hitachi Energy'],
    'Cable Termination': ['3M', 'Raychem', 'Nexans', 'Prysmian'],
    'Circuit Breaker': ['ABB', 'Siemens', 'Schneider', 'Eaton'],
    'Current Transformer': ['ABB', 'Siemens', 'Arteche', 'GE'],
    'Potential Transformer': ['ABB', 'Siemens', 'Arteche', 'GE'],
    'Surge Arrester': ['ABB', 'Siemens', 'Tridelta', 'Hubbell'],
    'Bus Bar': ['ABB', 'Schneider', 'Eaton', 'Rittal'],
    'Cable Joint': ['3M', 'Raychem', 'Nexans', 'Prysmian'],
    'Bushing': ['ABB', 'Siemens', 'Trench', 'HSP']
}

async def create_assets_from_equipment():
    """Create assets from monitoring equipment"""
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    # Get all monitoring equipment
    equipment_list = await db.mon_equipment.find({}).to_list(length=1000)
    print(f"Found {len(equipment_list)} monitoring equipment")
    
    # Get sites for assignment
    sites = await db.sites.find({}).to_list(length=100)
    site_ids = [s.get('site_id') for s in sites if s.get('site_id')]
    print(f"Found {len(site_ids)} sites")
    
    if not site_ids:
        print("No sites found! Creating default site...")
        default_site = {
            'site_id': 'SITE-DEFAULT',
            'site_name': 'Main Facility',
            'address': 'Default Location',
            'status': 'active',
            'created_at': datetime.now(timezone.utc)
        }
        await db.sites.insert_one(default_site)
        site_ids = ['SITE-DEFAULT']
    
    # Group equipment by type to leave some without assets
    by_type = {}
    for eq in equipment_list:
        eq_type = eq.get('equipment_type', 'unknown')
        if eq_type not in by_type:
            by_type[eq_type] = []
        by_type[eq_type].append(eq)
    
    # Track which equipment codes to skip (leave without assets for demo)
    skip_codes = set()
    for eq_type, items in by_type.items():
        # Skip 2 items per type (or 1 if only a few items)
        num_to_skip = min(2, max(1, len(items) // 10))
        for item in items[:num_to_skip]:
            skip_codes.add(item.get('code'))
    
    print(f"\nSkipping {len(skip_codes)} equipment codes for demo (Asset Not Found):")
    for code in list(skip_codes)[:5]:
        print(f"  - {code}")
    
    # Create assets for remaining equipment
    assets_created = 0
    assets_skipped = 0
    
    for eq in equipment_list:
        code = eq.get('code')
        
        # Skip if marked for demo
        if code in skip_codes:
            assets_skipped += 1
            continue
        
        # Check if asset already exists
        existing = await db.assets.find_one({
            '$or': [
                {'serial_number': code},
                {'linked_equipment_code': code},
                {'code': code}
            ]
        })
        
        if existing:
            continue
        
        # Map equipment type to asset type
        eq_type = eq.get('equipment_type', 'unknown')
        asset_type = ASSET_TYPE_MAPPING.get(eq_type, eq_type.replace('_', ' ').title())
        
        # Get manufacturer
        manufacturers = MANUFACTURERS.get(asset_type, ['Generic'])
        manufacturer = eq.get('manufacturer') or random.choice(manufacturers)
        
        # Generate random installation date (1-10 years ago)
        days_ago = random.randint(365, 3650)
        installation_date = datetime.now(timezone.utc) - timedelta(days=days_ago)
        
        # Generate random last test date (1-180 days ago)
        test_days_ago = random.randint(1, 180)
        last_test_date = datetime.now(timezone.utc) - timedelta(days=test_days_ago)
        
        # Create asset
        asset = {
            'asset_id': f"AST-{uuid.uuid4().hex[:8].upper()}",
            'company_id': eq.get('tenant_id', ''),
            'site_id': random.choice(site_ids),
            'site_ids': [random.choice(site_ids)],
            'asset_name': eq.get('name'),
            'asset_type': asset_type,
            'manufacturer': manufacturer,
            'model': eq.get('rating') or f"{asset_type} Model",
            'serial_number': code,  # Link via code
            'code': code,
            'linked_equipment_code': code,  # Explicit link to monitoring equipment
            'linked_equipment_id': eq.get('equipment_id'),
            'installation_date': installation_date.isoformat(),
            'rated_capacity': eq.get('rating', 'N/A'),
            'voltage_rating': '33kV',
            'status': 'operational',
            'health_score': random.randint(70, 100),
            'last_test_date': last_test_date.isoformat(),
            'next_test_due': (last_test_date + timedelta(days=180)).isoformat(),
            'substation_name': eq.get('substation_name'),
            'region': eq.get('region'),
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc),
            'notes': f"Auto-created from monitoring equipment {eq.get('equipment_id')}"
        }
        
        await db.assets.insert_one(asset)
        assets_created += 1
    
    print(f"\n✅ Created {assets_created} assets")
    print(f"⏭️  Skipped {assets_skipped} equipment (for demo)")
    
    # Summary by type
    print("\nAssets created by type:")
    created_assets = await db.assets.find({}).to_list(length=2000)
    by_asset_type = {}
    for asset in created_assets:
        at = asset.get('asset_type', 'unknown')
        by_asset_type[at] = by_asset_type.get(at, 0) + 1
    
    for at, count in sorted(by_asset_type.items()):
        print(f"  {at}: {count}")
    
    client.close()

if __name__ == '__main__':
    asyncio.run(create_assets_from_equipment())
