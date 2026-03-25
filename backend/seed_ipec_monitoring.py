"""
Seed script for iPEC Company - Online PD Monitoring Demo Tenant
Creates comprehensive demo data for Online Monitoring Module (Partial Discharge Monitoring in Substations)
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone, timedelta
import uuid
import os
from dotenv import load_dotenv
import random
import math

load_dotenv()

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
db_name = os.environ.get('DB_NAME', 'dms_insight')

client = AsyncIOMotorClient(mongo_url)
db = client[db_name]

# Tenant ID for iPEC
TENANT_ID = "COMP-IPEC"
COMPANY_NAME = "iPEC Monitoring Solutions"

# SEC Regions and Substations
SEC_REGIONS = {
    "central": {
        "name": "Central Region",
        "code": "CR",
        "substations": [
            {"name": "Riyadh Main", "code": "RYD-MAIN", "voltage": "380kV", "lat": 24.7136, "lng": 46.6753},
            {"name": "Riyadh North", "code": "RYD-N", "voltage": "132kV", "lat": 24.8500, "lng": 46.7200},
            {"name": "Riyadh South", "code": "RYD-S", "voltage": "132kV", "lat": 24.5800, "lng": 46.7100},
            {"name": "Qassim Central", "code": "QSM-C", "voltage": "132kV", "lat": 26.3260, "lng": 43.9750},
        ]
    },
    "eastern": {
        "name": "Eastern Region",
        "code": "ER",
        "substations": [
            {"name": "Dammam Main", "code": "DMM-MAIN", "voltage": "380kV", "lat": 26.3927, "lng": 49.9777},
            {"name": "Dammam Industrial", "code": "DMM-IND", "voltage": "132kV", "lat": 26.4200, "lng": 50.0100},
            {"name": "Jubail Industrial", "code": "JBL-IND", "voltage": "132kV", "lat": 27.0046, "lng": 49.6225},
            {"name": "Al-Khobar", "code": "KHB", "voltage": "132kV", "lat": 26.2172, "lng": 50.1971},
        ]
    },
    "southern": {
        "name": "Southern Region",
        "code": "SR",
        "substations": [
            {"name": "Abha Main", "code": "ABH-MAIN", "voltage": "132kV", "lat": 18.2164, "lng": 42.5053},
            {"name": "Najran", "code": "NJR", "voltage": "132kV", "lat": 17.4924, "lng": 44.1322},
            {"name": "Jizan", "code": "JZN", "voltage": "132kV", "lat": 16.8892, "lng": 42.5706},
        ]
    },
    "western": {
        "name": "Western Region",
        "code": "WR",
        "substations": [
            {"name": "Jeddah Main", "code": "JED-MAIN", "voltage": "380kV", "lat": 21.5433, "lng": 39.1728},
            {"name": "Jeddah South", "code": "JED-S", "voltage": "132kV", "lat": 21.4000, "lng": 39.1500},
            {"name": "Makkah", "code": "MKH", "voltage": "132kV", "lat": 21.3891, "lng": 39.8579},
            {"name": "Madinah", "code": "MDN", "voltage": "132kV", "lat": 24.5247, "lng": 39.5692},
            {"name": "Taif", "code": "TAF", "voltage": "132kV", "lat": 21.2703, "lng": 40.4158},
        ]
    }
}

# Equipment types for monitoring
EQUIPMENT_TYPES = [
    {"type": "power_transformer", "name": "Power Transformer", "icon": "Zap"},
    {"type": "gis_switchgear", "name": "GIS Switchgear", "icon": "Box"},
    {"type": "cable_termination", "name": "Cable Termination", "icon": "Cable"},
    {"type": "cable_joint", "name": "Cable Joint", "icon": "Link"},
    {"type": "bushing", "name": "Bushing", "icon": "CircleDot"},
]

async def create_company():
    """Create iPEC company record"""
    
    existing = await db.companies.find_one({"company_id": TENANT_ID})
    if existing:
        print(f"Company {TENANT_ID} already exists, updating...")
        await db.companies.update_one(
            {"company_id": TENANT_ID},
            {"$set": {"subscription.modules.online_monitoring.enabled": True}}
        )
        return
    
    company = {
        "company_id": TENANT_ID,
        "company_name": COMPANY_NAME,
        "industry": "Power Utility Monitoring",
        "address": "King Fahd Road, Riyadh, Saudi Arabia",
        "contact_email": "info@ipec-monitoring.com",
        "contact_phone": "+966 11 234 5678",
        "website": "www.ipec-monitoring.com",
        "settings": {
            "timezone": "Asia/Riyadh",
            "date_format": "DD/MM/YYYY",
            "logo_url": None,
            "branding": {
                "primary_color": "#0ea5e9",
                "company_tagline": "PD Monitoring Excellence"
            }
        },
        "subscription": {
            "plan": "enterprise",
            "modules": {
                "asset_management": {"enabled": False},
                "production_testing": {"enabled": False},
                "online_monitoring": {
                    "enabled": True,
                    "tier": "enterprise",
                    "activated_at": datetime.now(timezone.utc).isoformat(),
                    "features": ["real_time_monitoring", "ai_analysis", "trend_prediction", "alerts"]
                },
                "process_industry": {"enabled": False},
                "iso_50001": {"enabled": False}
            }
        },
        "created_at": datetime.now(timezone.utc),
        "status": "active"
    }
    
    await db.companies.insert_one(company)
    print(f"Created company: {COMPANY_NAME}")

async def create_users():
    """Create demo users for iPEC"""
    
    users = [
        {
            "user_id": f"USER-IPEC-ADMIN",
            "username": "iPECAdmin",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",  # Test@123
            "email": "admin@ipec-monitoring.com",
            "full_name": "Ahmed Al-Rashid",
            "role": "admin",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Operations Manager",
            "phone": "+966 50 123 4567",
            "is_active": True,
            "regions": ["central", "eastern", "southern", "western"],  # Access to all regions
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-IPEC-CR",
            "username": "CentralOps",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "central@ipec-monitoring.com",
            "full_name": "Mohammed Hassan",
            "role": "operator",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Regional Operator - Central",
            "phone": "+966 50 234 5678",
            "is_active": True,
            "regions": ["central"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-IPEC-ER",
            "username": "EasternOps",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "eastern@ipec-monitoring.com",
            "full_name": "Khalid Al-Dosari",
            "role": "operator",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Regional Operator - Eastern",
            "phone": "+966 50 345 6789",
            "is_active": True,
            "regions": ["eastern"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-IPEC-ANALYST",
            "username": "PDAnalyst",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "analyst@ipec-monitoring.com",
            "full_name": "Sara Al-Faisal",
            "role": "analyst",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "PD Analysis Expert",
            "phone": "+966 50 456 7890",
            "is_active": True,
            "regions": ["central", "eastern", "southern", "western"],
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    for user in users:
        existing = await db.users.find_one({"username": user["username"]})
        if not existing:
            await db.users.insert_one(user)
            print(f"Created user: {user['full_name']} ({user['username']})")
        else:
            print(f"User {user['username']} already exists")

async def create_substations():
    """Create SEC substations for monitoring"""
    
    substation_count = 0
    for region_key, region_data in SEC_REGIONS.items():
        for ss in region_data["substations"]:
            substation_id = f"SS-{ss['code']}"
            
            existing = await db.mon_substations.find_one({"substation_id": substation_id, "tenant_id": TENANT_ID})
            if existing:
                continue
            
            substation = {
                "substation_id": substation_id,
                "tenant_id": TENANT_ID,
                "name": ss["name"],
                "code": ss["code"],
                "region": region_key,
                "region_name": region_data["name"],
                "region_code": region_data["code"],
                "voltage_level": ss["voltage"],
                "location": {
                    "latitude": ss["lat"],
                    "longitude": ss["lng"],
                    "address": f"{ss['name']} Substation, {region_data['name']}, Saudi Arabia"
                },
                "status": "operational",
                "equipment_count": 0,  # Will be updated after equipment creation
                "alarm_count": 0,
                "warning_count": 0,
                "critical_count": 0,
                "last_data_received": datetime.now(timezone.utc) - timedelta(minutes=random.randint(1, 10)),
                "connectivity_status": "online",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }
            
            await db.mon_substations.insert_one(substation)
            substation_count += 1
    
    print(f"Created {substation_count} substations")

async def create_equipment():
    """Create monitoring equipment for each substation"""
    
    equipment_count = 0
    substations = await db.mon_substations.find({"tenant_id": TENANT_ID}).to_list(length=100)
    
    for ss in substations:
        # Each substation has multiple equipment
        num_transformers = random.randint(2, 4)
        num_gis = random.randint(3, 6)
        num_cables = random.randint(4, 8)
        
        equipment_list = []
        
        # Power Transformers
        for i in range(1, num_transformers + 1):
            equipment_list.append({
                "type": "power_transformer",
                "name": f"Power Transformer T{i}",
                "code": f"PT-{i}",
                "rating": f"{random.choice([100, 150, 200, 250])} MVA",
                "manufacturer": random.choice(["ABB", "Siemens", "GE", "Hitachi"])
            })
        
        # GIS Switchgear
        for i in range(1, num_gis + 1):
            equipment_list.append({
                "type": "gis_switchgear",
                "name": f"GIS Bay {i}",
                "code": f"GIS-{i}",
                "rating": ss["voltage_level"],
                "manufacturer": random.choice(["ABB", "Siemens", "Alstom", "Schneider"])
            })
        
        # Cable Terminations
        for i in range(1, num_cables + 1):
            equipment_list.append({
                "type": "cable_termination",
                "name": f"Cable Termination CT{i}",
                "code": f"CT-{i}",
                "rating": ss["voltage_level"],
                "manufacturer": random.choice(["Prysmian", "Nexans", "Brugg", "NKT"])
            })
        
        # Create equipment records
        for eq in equipment_list:
            equipment_id = f"EQ-{ss['code']}-{eq['code']}"
            
            existing = await db.mon_equipment.find_one({"equipment_id": equipment_id, "tenant_id": TENANT_ID})
            if existing:
                continue
            
            # Determine health status
            rand = random.random()
            if rand < 0.7:
                health_status = "healthy"
                pd_level = random.uniform(0.5, 5)
            elif rand < 0.9:
                health_status = "warning"
                pd_level = random.uniform(5, 15)
            else:
                health_status = "critical"
                pd_level = random.uniform(15, 50)
            
            equipment_doc = {
                "equipment_id": equipment_id,
                "tenant_id": TENANT_ID,
                "substation_id": ss["substation_id"],
                "substation_name": ss["name"],
                "region": ss["region"],
                "equipment_type": eq["type"],
                "name": eq["name"],
                "code": eq["code"],
                "rating": eq["rating"],
                "manufacturer": eq["manufacturer"],
                "installation_date": (datetime.now(timezone.utc) - timedelta(days=random.randint(365, 3650))).strftime("%Y-%m-%d"),
                "sensor_info": {
                    "sensor_id": f"SENSOR-{uuid.uuid4().hex[:8].upper()}",
                    "sensor_type": "UHF",
                    "calibration_date": (datetime.now(timezone.utc) - timedelta(days=random.randint(30, 180))).strftime("%Y-%m-%d")
                },
                "current_readings": {
                    "pd_level_pc": round(pd_level, 2),
                    "pd_count_per_sec": random.randint(10, 500),
                    "temperature_c": round(random.uniform(35, 65), 1),
                    "humidity_percent": round(random.uniform(30, 70), 1),
                    "timestamp": datetime.now(timezone.utc)
                },
                "thresholds": {
                    "pd_warning_pc": 10,
                    "pd_critical_pc": 20,
                    "temp_warning_c": 60,
                    "temp_critical_c": 75
                },
                "health_status": health_status,
                "trend": random.choice(["stable", "improving", "degrading"]),
                "last_maintenance": (datetime.now(timezone.utc) - timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d"),
                "next_maintenance": (datetime.now(timezone.utc) + timedelta(days=random.randint(30, 180))).strftime("%Y-%m-%d"),
                "status": "active",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }
            
            await db.mon_equipment.insert_one(equipment_doc)
            equipment_count += 1
        
        # Update substation equipment count
        await db.mon_substations.update_one(
            {"substation_id": ss["substation_id"], "tenant_id": TENANT_ID},
            {"$set": {"equipment_count": len(equipment_list)}}
        )
    
    print(f"Created {equipment_count} equipment items")

async def create_historical_data():
    """Create historical PD readings for trend analysis"""
    
    equipment_list = await db.mon_equipment.find({"tenant_id": TENANT_ID}).to_list(length=500)
    readings_count = 0
    
    for eq in equipment_list:
        # Generate 7 days of historical data (readings every 15 minutes)
        base_pd = eq["current_readings"]["pd_level_pc"]
        base_temp = eq["current_readings"]["temperature_c"]
        
        readings = []
        for hours_ago in range(0, 168):  # 7 days = 168 hours
            for minute in [0, 15, 30, 45]:
                timestamp = datetime.now(timezone.utc) - timedelta(hours=hours_ago, minutes=minute)
                
                # Add some variation
                pd_variation = random.uniform(-2, 2)
                temp_variation = random.uniform(-3, 3)
                
                # Add daily pattern (higher during peak hours)
                hour_of_day = (timestamp.hour + 3) % 24  # Adjust for Saudi time
                if 10 <= hour_of_day <= 18:  # Peak hours
                    pd_variation += random.uniform(0, 3)
                    temp_variation += random.uniform(0, 5)
                
                pd_level = max(0.1, base_pd + pd_variation)
                temperature = max(25, base_temp + temp_variation)
                
                readings.append({
                    "reading_id": f"RDG-{uuid.uuid4().hex[:12].upper()}",
                    "tenant_id": TENANT_ID,
                    "equipment_id": eq["equipment_id"],
                    "substation_id": eq["substation_id"],
                    "region": eq["region"],
                    "timestamp": timestamp,
                    "readings": {
                        "pd_level_pc": round(pd_level, 2),
                        "pd_count_per_sec": random.randint(10, 500),
                        "temperature_c": round(temperature, 1),
                        "humidity_percent": round(random.uniform(30, 70), 1)
                    },
                    "anomaly_detected": pd_level > eq["thresholds"]["pd_warning_pc"]
                })
        
        # Batch insert for performance
        if readings:
            await db.mon_readings.insert_many(readings)
            readings_count += len(readings)
    
    print(f"Created {readings_count} historical readings")

async def create_alarms():
    """Create sample alarms/alerts for equipment"""
    
    # Get equipment with warning or critical status
    critical_equipment = await db.mon_equipment.find({
        "tenant_id": TENANT_ID,
        "health_status": {"$in": ["warning", "critical"]}
    }).to_list(length=100)
    
    alarm_count = 0
    for eq in critical_equipment:
        alarm_id = f"ALARM-{uuid.uuid4().hex[:12].upper()}"
        
        if eq["health_status"] == "critical":
            severity = "critical"
            pd_level = random.uniform(20, 50)
            message = f"Critical PD level detected: {pd_level:.1f} pC"
        else:
            severity = "warning"
            pd_level = random.uniform(10, 20)
            message = f"Elevated PD level: {pd_level:.1f} pC"
        
        alarm = {
            "alarm_id": alarm_id,
            "tenant_id": TENANT_ID,
            "equipment_id": eq["equipment_id"],
            "equipment_name": eq["name"],
            "substation_id": eq["substation_id"],
            "substation_name": eq["substation_name"],
            "region": eq["region"],
            "severity": severity,
            "type": "pd_threshold_exceeded",
            "message": message,
            "value": round(pd_level, 2),
            "threshold": eq["thresholds"]["pd_critical_pc"] if severity == "critical" else eq["thresholds"]["pd_warning_pc"],
            "status": random.choice(["active", "acknowledged", "resolved"]) if severity == "warning" else "active",
            "acknowledged_by": None,
            "acknowledged_at": None,
            "resolved_by": None,
            "resolved_at": None,
            "created_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 72)),
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db.mon_alarms.insert_one(alarm)
        alarm_count += 1
        
        # Update substation alarm counts
        if severity == "critical":
            await db.mon_substations.update_one(
                {"substation_id": eq["substation_id"], "tenant_id": TENANT_ID},
                {"$inc": {"critical_count": 1, "alarm_count": 1}}
            )
        else:
            await db.mon_substations.update_one(
                {"substation_id": eq["substation_id"], "tenant_id": TENANT_ID},
                {"$inc": {"warning_count": 1, "alarm_count": 1}}
            )
    
    print(f"Created {alarm_count} alarms")

async def create_indexes():
    """Create database indexes for monitoring collections"""
    
    # Substations indexes
    await db.mon_substations.create_index([("tenant_id", 1), ("substation_id", 1)], unique=True)
    await db.mon_substations.create_index([("tenant_id", 1), ("region", 1)])
    await db.mon_substations.create_index([("tenant_id", 1), ("status", 1)])
    
    # Equipment indexes
    await db.mon_equipment.create_index([("tenant_id", 1), ("equipment_id", 1)], unique=True)
    await db.mon_equipment.create_index([("tenant_id", 1), ("substation_id", 1)])
    await db.mon_equipment.create_index([("tenant_id", 1), ("health_status", 1)])
    await db.mon_equipment.create_index([("tenant_id", 1), ("region", 1), ("equipment_type", 1)])
    
    # Readings indexes
    await db.mon_readings.create_index([("tenant_id", 1), ("equipment_id", 1), ("timestamp", -1)])
    await db.mon_readings.create_index([("tenant_id", 1), ("substation_id", 1), ("timestamp", -1)])
    await db.mon_readings.create_index([("tenant_id", 1), ("region", 1), ("timestamp", -1)])
    await db.mon_readings.create_index([("timestamp", 1)], expireAfterSeconds=30*24*60*60)  # 30 days TTL
    
    # Alarms indexes
    await db.mon_alarms.create_index([("tenant_id", 1), ("alarm_id", 1)], unique=True)
    await db.mon_alarms.create_index([("tenant_id", 1), ("status", 1), ("severity", 1)])
    await db.mon_alarms.create_index([("tenant_id", 1), ("substation_id", 1), ("created_at", -1)])
    
    print("Created database indexes")

async def main():
    """Main seed function"""
    print("\n" + "="*60)
    print("  SEEDING iPEC MONITORING DEMO DATA")
    print("="*60 + "\n")
    
    await create_indexes()
    await create_company()
    await create_users()
    await create_substations()
    await create_equipment()
    await create_historical_data()
    await create_alarms()
    
    # Calculate summary
    substation_count = await db.mon_substations.count_documents({"tenant_id": TENANT_ID})
    equipment_count = await db.mon_equipment.count_documents({"tenant_id": TENANT_ID})
    alarm_count = await db.mon_alarms.count_documents({"tenant_id": TENANT_ID})
    
    print("\n" + "="*60)
    print("  SEED COMPLETE!")
    print("="*60)
    print(f"\n Company: {COMPANY_NAME}")
    print(f" Substations: {substation_count}")
    print(f" Equipment: {equipment_count}")
    print(f" Active Alarms: {alarm_count}")
    print(f"\n Admin Login: iPECAdmin / Test@123")
    print(f" Central Ops: CentralOps / Test@123")
    print(f" Eastern Ops: EasternOps / Test@123")
    print(f" Analyst: PDAnalyst / Test@123")
    print("\n")

if __name__ == "__main__":
    asyncio.run(main())
