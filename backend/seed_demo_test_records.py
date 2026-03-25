"""
Seed Demo Test Records for iPEC Company
Run this script to populate test records for demo purposes.
These records will then be included in data exports.

Usage:
  python seed_demo_test_records.py
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone, timedelta
import os
import uuid

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'dms_insight')

async def seed_test_records():
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    # Get iPEC company
    ipec_company = await db.companies.find_one({"company_id": "COMP-IPEC"})
    if not ipec_company:
        ipec_company = await db.companies.find_one({"company_name": {"$regex": "iPEC", "$options": "i"}})
    if not ipec_company:
        print("iPEC company not found!")
        return
    
    company_id = ipec_company.get("company_id")
    print(f"Found iPEC company: {company_id}")
    
    # Get transformer assets for this company (case-insensitive)
    assets = await db.assets.find({
        "company_id": company_id,
        "asset_type": {"$regex": "^transformer$", "$options": "i"}
    }).to_list(length=50)
    
    print(f"Found {len(assets)} transformer assets")
    
    if not assets:
        print("No transformer assets found!")
        return
    
    records_created = 0
    
    for asset in assets[:10]:  # Seed for first 10 assets
        asset_id = asset.get("asset_id")
        asset_name = asset.get("asset_name", "Unknown")
        
        print(f"\nSeeding test records for: {asset_name} ({asset_id})")
        
        # Check if records already exist
        existing = await db.test_records.count_documents({"asset_id": asset_id})
        if existing > 0:
            print(f"  Skipping - {existing} records already exist")
            continue
        
        # Generate test records
        test_records = []
        
        # IR Tests - 4 records over past year
        for i in range(4):
            days_ago = i * 90  # Quarterly tests
            test_date = datetime.now(timezone.utc) - timedelta(days=days_ago)
            
            # Simulate gradual degradation
            base_hv_lv = 2800 - (i * 80)
            base_hv_gnd = 3400 - (i * 60)
            base_lv_gnd = 3100 - (i * 70)
            
            test_records.append({
                "record_id": f"REC-{uuid.uuid4().hex[:8].upper()}",
                "asset_id": asset_id,
                "test_code": f"IR-{test_date.strftime('%Y')}-{str(i+1).zfill(3)}",
                "test_type": "IR",
                "test_name": "Insulation Resistance Test",
                "test_date": test_date.isoformat(),
                "status": "Passed",
                "tested_by": ["John Smith", "Sarah Johnson", "Mike Chen", "Lab Tech"][i % 4],
                "parameters": {
                    "HV-LV (MΩ)": str(base_hv_lv + (i % 3) * 20),
                    "HV-Ground (MΩ)": str(base_hv_gnd + (i % 2) * 30),
                    "LV-Ground (MΩ)": str(base_lv_gnd - (i % 2) * 25),
                    "Temperature (°C)": str(26 + i * 1.5),
                    "Humidity (%)": str(45 + i * 2)
                },
                "created_at": datetime.now(timezone.utc),
                "source": "demo_seed"
            })
        
        # PI Tests - 3 records
        for i in range(3):
            days_ago = i * 120  # Every 4 months
            test_date = datetime.now(timezone.utc) - timedelta(days=days_ago + 15)
            
            pi_ratio = 3.2 - (i * 0.15)
            
            test_records.append({
                "record_id": f"REC-{uuid.uuid4().hex[:8].upper()}",
                "asset_id": asset_id,
                "test_code": f"PI-{test_date.strftime('%Y')}-{str(i+1).zfill(3)}",
                "test_type": "PI",
                "test_name": "Polarization Index Test",
                "test_date": test_date.isoformat(),
                "status": "Passed",
                "tested_by": ["John Smith", "Mike Chen", "Sarah Johnson"][i % 3],
                "parameters": {
                    "PI Ratio": str(round(pi_ratio, 2)),
                    "R1 (1 min)": str(1800 + i * 50),
                    "R10 (10 min)": str(int((1800 + i * 50) * pi_ratio)),
                    "Temperature (°C)": str(27 + i),
                    "Test Voltage (V)": "5000"
                },
                "created_at": datetime.now(timezone.utc),
                "source": "demo_seed"
            })
        
        # DGA Tests - 3 records
        for i in range(3):
            days_ago = i * 100
            test_date = datetime.now(timezone.utc) - timedelta(days=days_ago + 20)
            
            # Simulate gas levels with slight increase over time
            h2_base = 35 + i * 8
            ch4_base = 20 + i * 5
            
            status = "Passed" if i < 2 else "Warning"
            
            test_records.append({
                "record_id": f"REC-{uuid.uuid4().hex[:8].upper()}",
                "asset_id": asset_id,
                "test_code": f"DGA-{test_date.strftime('%Y')}-{str(i+1).zfill(3)}",
                "test_type": "DGA",
                "test_name": "Dissolved Gas Analysis",
                "test_date": test_date.isoformat(),
                "status": status,
                "tested_by": "Lab Technician",
                "parameters": {
                    "H2 (ppm)": str(h2_base),
                    "CH4 (ppm)": str(ch4_base),
                    "C2H6 (ppm)": str(8 + i * 3),
                    "C2H4 (ppm)": str(5 + i * 2),
                    "C2H2 (ppm)": str(round(0.3 + i * 0.2, 1)),
                    "CO (ppm)": str(280 + i * 50),
                    "CO2 (ppm)": str(2100 + i * 200)
                },
                "created_at": datetime.now(timezone.utc),
                "source": "demo_seed"
            })
        
        # PD Tests - 2 records
        for i in range(2):
            days_ago = i * 150
            test_date = datetime.now(timezone.utc) - timedelta(days=days_ago + 30)
            
            pd_level = 100 + i * 30
            status = "Passed" if pd_level < 200 else "Warning"
            
            test_records.append({
                "record_id": f"REC-{uuid.uuid4().hex[:8].upper()}",
                "asset_id": asset_id,
                "test_code": f"PD-{test_date.strftime('%Y')}-{str(i+1).zfill(3)}",
                "test_type": "PD",
                "test_name": "Partial Discharge Test",
                "test_date": test_date.isoformat(),
                "status": status,
                "tested_by": ["Mike Chen", "Sarah Johnson"][i % 2],
                "parameters": {
                    "PD Level (pC)": str(pd_level),
                    "PDIV (kV)": str(round(19.5 - i * 0.8, 1)),
                    "PDEV (kV)": str(round(16.2 - i * 0.5, 1)),
                    "Max PD (pC)": str(pd_level + 50),
                    "Noise Level (pC)": str(12 + i * 2)
                },
                "created_at": datetime.now(timezone.utc),
                "source": "demo_seed"
            })
        
        # Insert all records for this asset
        if test_records:
            await db.test_records.insert_many(test_records)
            records_created += len(test_records)
            print(f"  Created {len(test_records)} test records")
    
    print(f"\n=== Summary ===")
    print(f"Total test records created: {records_created}")
    
    # Verify
    total = await db.test_records.count_documents({"source": "demo_seed"})
    print(f"Total demo test records in database: {total}")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_test_records())
