"""
Seed data script to populate MongoDB with sample data
Run this script to initialize the database with sample sites, assets, tests, and records
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
from pathlib import Path
from datetime import datetime, timedelta
import random

# Load environment
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]


async def clear_collections():
    """Clear all collections before seeding"""
    print("🗑️  Clearing existing data...")
    await db.sites.delete_many({})
    await db.assets.delete_many({})
    await db.tests.delete_many({})
    await db.test_records.delete_many({})
    await db.alerts.delete_many({})
    await db.analytics.delete_many({})
    await db.maintenance.delete_many({})
    print("✅ Collections cleared")


async def seed_sites():
    """Create sample sites"""
    print("🏢 Seeding sites...")
    
    sites = [
        {
            "site_id": "SITE-001",
            "site_name": "Manufacturing Plant A",
            "location": "Delhi, India",
            "region": "North",
            "status": "warning",
            "total_assets": 95,
            "health_score": 78,
            "critical_alerts": 3,
            "warning_alerts": 8,
            "asset_breakdown": {
                "transformer": 15,
                "switchgear": 12,
                "motors": 28,
                "generators": 8,
                "cables": 30,
                "ups": 2
            },
            "site_incharge": {
                "name": "Rajesh Kumar",
                "designation": "Senior Electrical Engineer",
                "phone": "+91-98765-43210",
                "email": "rajesh.kumar@company.com"
            },
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        },
        {
            "site_id": "SITE-002",
            "site_name": "Power Station E",
            "location": "Chennai, India",
            "region": "South",
            "status": "healthy",
            "total_assets": 120,
            "health_score": 92,
            "critical_alerts": 0,
            "warning_alerts": 2,
            "asset_breakdown": {
                "transformer": 25,
                "switchgear": 18,
                "motors": 35,
                "generators": 15,
                "cables": 25,
                "ups": 2
            },
            "site_incharge": {
                "name": "Priya Sharma",
                "designation": "Chief Operations Officer",
                "phone": "+91-98765-11111",
                "email": "priya.sharma@company.com"
            },
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        },
        {
            "site_id": "SITE-003",
            "site_name": "Industrial Complex D",
            "location": "Kolkata, India",
            "region": "East",
            "status": "healthy",
            "total_assets": 85,
            "health_score": 88,
            "critical_alerts": 0,
            "warning_alerts": 3,
            "asset_breakdown": {
                "transformer": 12,
                "switchgear": 15,
                "motors": 30,
                "generators": 5,
                "cables": 20,
                "ups": 3
            },
            "site_incharge": {
                "name": "Amit Patel",
                "designation": "Plant Manager",
                "phone": "+91-98765-22222",
                "email": "amit.patel@company.com"
            },
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        },
        {
            "site_id": "SITE-004",
            "site_name": "Processing Facility B",
            "location": "Mumbai, India",
            "region": "West",
            "status": "critical",
            "total_assets": 65,
            "health_score": 65,
            "critical_alerts": 5,
            "warning_alerts": 12,
            "asset_breakdown": {
                "transformer": 8,
                "switchgear": 10,
                "motors": 22,
                "generators": 4,
                "cables": 18,
                "ups": 3
            },
            "site_incharge": {
                "name": "Sunita Desai",
                "designation": "Facility Director",
                "phone": "+91-98765-33333",
                "email": "sunita.desai@company.com"
            },
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        },
        {
            "site_id": "SITE-005",
            "site_name": "Distribution Center C",
            "location": "Nagpur, India",
            "region": "Central",
            "status": "healthy",
            "total_assets": 50,
            "health_score": 90,
            "critical_alerts": 0,
            "warning_alerts": 1,
            "asset_breakdown": {
                "transformer": 6,
                "switchgear": 8,
                "motors": 18,
                "generators": 3,
                "cables": 12,
                "ups": 3
            },
            "site_incharge": {
                "name": "Vikram Singh",
                "designation": "Operations Lead",
                "phone": "+91-98765-44444",
                "email": "vikram.singh@company.com"
            },
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
    ]
    
    await db.sites.insert_many(sites)
    print(f"✅ Seeded {len(sites)} sites")
    return sites


def generate_nameplate_data(asset_type, manufacturer, model, capacity, voltage):
    """Generate realistic nameplate data based on asset type"""
    base_data = {
        "manufacturer": manufacturer,
        "model": model,
        "serial_number": f"SN{random.randint(100000, 999999)}",
        "year_of_manufacture": str(random.randint(2015, 2023))
    }
    
    if asset_type == "transformer":
        return {
            **base_data,
            "rated_power": capacity,
            "primary_voltage": voltage.split('/')[0] if '/' in voltage else voltage,
            "secondary_voltage": voltage.split('/')[1] if '/' in voltage else "0.4 kV",
            "frequency": "50 Hz",
            "cooling_type": random.choice(["ONAN", "ONAF", "OFAF"]),
            "insulation_class": random.choice(["Class A", "Class B", "Class F"]),
            "weight": f"{random.randint(500, 5000)} kg",
            "vector_group": random.choice(["Dyn11", "Yyn0", "Dd0"]),
            "tap_changer": "OLTC ±10%",
            "impedance": f"{random.uniform(4.5, 6.5):.2f}%"
        }
    elif asset_type == "switchgear":
        return {
            **base_data,
            "rated_current": capacity,
            "rated_voltage": voltage,
            "frequency": "50 Hz",
            "insulation_level": f"{random.randint(50, 150)} kV BIL",
            "short_circuit_rating": f"{random.randint(20, 50)} kA",
            "protection_rating": "IP42",
            "arc_rating": "AFLR 25 kA",
            "bus_bar_material": "Copper",
            "operating_mechanism": random.choice(["Motorized", "Manual", "Spring"])
        }
    elif asset_type == "motors":
        return {
            **base_data,
            "rated_power": capacity,
            "rated_voltage": voltage,
            "frequency": "50 Hz",
            "rated_speed": f"{random.choice([1500, 3000, 1000])} RPM",
            "power_factor": f"{random.uniform(0.85, 0.92):.2f}",
            "efficiency": f"{random.uniform(92, 96):.1f}%",
            "insulation_class": random.choice(["Class F", "Class H"]),
            "protection": "IP55",
            "duty": "S1 Continuous",
            "frame_size": random.choice(["IEC 225", "IEC 280", "IEC 315"])
        }
    elif asset_type == "generators":
        return {
            **base_data,
            "rated_power": capacity,
            "rated_voltage": voltage,
            "frequency": "50 Hz",
            "power_factor": "0.8 lagging",
            "rated_speed": "1500 RPM",
            "excitation_type": "Brushless",
            "cooling_type": "Air Cooled",
            "fuel_type": random.choice(["Diesel", "Gas", "Dual Fuel"]),
            "alternator_type": "Synchronous",
            "protection": "IP23"
        }
    elif asset_type == "cables":
        return {
            **base_data,
            "conductor_size": capacity,
            "rated_voltage": voltage,
            "conductor_material": "Copper",
            "insulation_type": "XLPE",
            "number_of_cores": random.choice(["3 Core", "4 Core", "3.5 Core"]),
            "armour_type": random.choice(["SWA", "AWA", "Unarmoured"]),
            "outer_sheath": "PVC",
            "maximum_temperature": "90°C",
            "length": f"{random.randint(50, 500)} meters"
        }
    elif asset_type == "ups":
        return {
            **base_data,
            "rated_power": capacity,
            "input_voltage": "415V 3-Phase",
            "output_voltage": voltage,
            "frequency": "50 Hz",
            "topology": random.choice(["Online Double Conversion", "Line Interactive"]),
            "backup_time": f"{random.randint(10, 60)} minutes",
            "battery_type": random.choice(["VRLA", "Lithium-ion"]),
            "efficiency": f"{random.uniform(94, 98):.1f}%",
            "power_factor": "0.9",
            "protection": "IP20"
        }
    
    return base_data


async def seed_assets(sites):
    """Create sample assets for each site"""
    print("⚡ Seeding assets...")
    
    asset_types = {
        "transformer": {
            "manufacturers": ["ABB", "Siemens", "Schneider Electric", "GE"],
            "models": ["TR-500", "TX-1000", "PM-750", "HV-2000"],
            "capacity": ["500 kVA", "1000 kVA", "1500 kVA", "2000 kVA"],
            "voltage": ["11/0.4 kV", "33/11 kV", "66/11 kV", "132/33 kV"]
        },
        "switchgear": {
            "manufacturers": ["ABB", "Siemens", "Schneider Electric", "BHEL"],
            "models": ["SG-12", "UniGear ZS1", "SM6", "RMU-24"],
            "capacity": ["630 A", "1250 A", "2000 A", "3150 A"],
            "voltage": ["11 kV", "22 kV", "33 kV", "66 kV"]
        },
        "motors": {
            "manufacturers": ["ABB", "Siemens", "Crompton Greaves", "BHEL"],
            "models": ["M2000", "SIMOTICS", "CG-3000", "IM-500"],
            "capacity": ["50 HP", "100 HP", "200 HP", "500 HP"],
            "voltage": ["415 V", "6.6 kV", "11 kV"]
        },
        "generators": {
            "manufacturers": ["Cummins", "Caterpillar", "Kirloskar", "Mahindra"],
            "models": ["C1000", "CAT-3500", "KG-2000", "MP-1500"],
            "capacity": ["500 kVA", "1000 kVA", "1500 kVA", "2000 kVA"],
            "voltage": ["415 V", "11 kV"]
        },
        "cables": {
            "manufacturers": ["Polycab", "Havells", "KEI", "Finolex"],
            "models": ["XLPE-3C", "PVC-4C", "Armoured-3.5C", "LT-Cable"],
            "capacity": ["240 sq.mm", "400 sq.mm", "630 sq.mm", "1000 sq.mm"],
            "voltage": ["1.1 kV", "3.3 kV", "6.6 kV", "11 kV"]
        },
        "ups": {
            "manufacturers": ["APC", "Emerson", "Eaton", "Schneider Electric"],
            "models": ["UPS-5000", "GXT-10K", "9PX-6000", "Galaxy-VS"],
            "capacity": ["5 kVA", "10 kVA", "20 kVA", "40 kVA"],
            "voltage": ["230 V", "415 V"]
        }
    }
    
    all_assets = []
    asset_counter = 1
    
    for site in sites:
        site_id = site["site_id"]
        breakdown = site["asset_breakdown"]
        
        for asset_type, count in breakdown.items():
            specs = asset_types.get(asset_type, asset_types["transformer"])
            
            for i in range(count):
                manufacturer = random.choice(specs["manufacturers"])
                model = random.choice(specs["models"])
                capacity = random.choice(specs["capacity"])
                voltage = random.choice(specs["voltage"])
                
                # Generate nameplate details based on asset type
                nameplate_details = generate_nameplate_data(asset_type, manufacturer, model, capacity, voltage)
                
                # Generate asset photo URL (using placeholder service)
                asset_photo_url = f"https://placehold.co/600x400/1e40af/white?text={asset_type.upper()}"
                
                asset = {
                    "asset_id": f"ASSET-{asset_counter:04d}",
                    "site_id": site_id,
                    "asset_name": f"{asset_type.replace('_', ' ').title()} Unit {i+1}",
                    "asset_type": asset_type,
                    "manufacturer": manufacturer,
                    "model": model,
                    "serial_number": f"SN{random.randint(100000, 999999)}",
                    "installation_date": (datetime.now() - timedelta(days=random.randint(365, 3650))).strftime("%Y-%m-%d"),
                    "rated_capacity": capacity,
                    "voltage_rating": voltage,
                    "status": random.choice(["operational", "operational", "operational", "maintenance"]),
                    "health_score": random.randint(65, 98),
                    "last_test_date": (datetime.now() - timedelta(days=random.randint(1, 180))).strftime("%Y-%m-%d"),
                    "next_maintenance": (datetime.now() + timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d"),
                    "location_detail": f"Bay {random.randint(1, 10)}, Panel {random.randint(1, 5)}",
                    "nameplate_details": nameplate_details,
                    "asset_photo_url": asset_photo_url,
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat()
                }
                all_assets.append(asset)
                asset_counter += 1
    
    if all_assets:
        await db.assets.insert_many(all_assets)
    print(f"✅ Seeded {len(all_assets)} assets")
    return all_assets


async def seed_switchgear_tests():
    """Create switchgear-specific tests"""
    print("🔬 Seeding switchgear tests...")
    
    tests = [
        {
            "test_id": "TEST-SG-001",
            "test_code": "IR-THERMO-001",
            "name": "Infrared Thermography",
            "category": "Thermal",
            "description": "Non-contact temperature measurement to detect hot spots and loose connections",
            "applicable_asset_types": ["switchgear", "transformer"],
            "applicable_standards": ["IEEE 62.2", "NETA ATS-2021", "ASTM E1934"],
            "parameters": [
                {"name": "Hot Spot Temperature", "limit": "< 90°C", "unit": "°C", "severity": {"normal": "<70", "warning": "70-90", "critical": ">90"}},
                {"name": "Temperature Rise (ΔT)", "limit": "< 40°C above ambient", "unit": "°C", "severity": {"normal": "0-15", "warning": "15-40", "critical": ">40"}}
            ],
            "test_type": "thermal",
            "equipment": ["Infrared Camera", "Emissivity reference tape", "Clamp-on ammeter"],
            "safety_precautions": ["Maintain safe working distance", "Wear arc-rated PPE", "Never touch energized components"],
            "sop_steps": [
                {
                    "step_number": 1,
                    "title": "Pre-Test Safety Check",
                    "instruction": "Verify that the switchgear is energized and under normal load. Ensure you are wearing appropriate arc-rated PPE including face shield, arc-rated clothing, and insulated gloves. Confirm safe working distance of at least 3 feet from energized equipment.",
                    "safety_note": "CRITICAL: Equipment must remain energized. Never touch components during test.",
                    "photo_required": True,
                    "estimated_duration": "5 minutes"
                },
                {
                    "step_number": 2,
                    "title": "Equipment Setup & Calibration",
                    "instruction": "Set up the infrared camera and configure emissivity settings (typically 0.95 for painted surfaces, 0.85 for oxidized metal). Calibrate the camera according to manufacturer specifications. Record ambient temperature using the thermal camera.",
                    "parameters": [
                        {
                            "parameter_name": "Ambient Temperature",
                            "expected_value": "20-35",
                            "unit": "°C",
                            "is_required": True,
                            "photo_allowed": False
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                },
                {
                    "step_number": 3,
                    "title": "Load Current Measurement",
                    "instruction": "Using the clamp-on ammeter, measure and record the load current on each phase (R, Y, B). Ensure measurements are taken at the same location where thermal imaging will be performed. Document all current values.",
                    "parameters": [
                        {
                            "parameter_name": "Phase R Current",
                            "expected_value": "Within rated capacity",
                            "unit": "A",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "Phase Y Current",
                            "expected_value": "Within rated capacity",
                            "unit": "A",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "Phase B Current",
                            "expected_value": "Within rated capacity",
                            "unit": "A",
                            "is_required": True,
                            "photo_allowed": True
                        }
                    ],
                    "photo_required": False,
                    "estimated_duration": "8 minutes"
                },
                {
                    "step_number": 4,
                    "title": "Thermal Scan - Bus Bars",
                    "instruction": "Perform thermal scanning of all bus bar connections from top to bottom. Focus on bolted connections, joints, and termination points. Capture thermal images of any areas showing temperature rise > 10°C above ambient. Mark hot spots for detailed investigation.",
                    "parameters": [
                        {
                            "parameter_name": "Max Bus Bar Temperature",
                            "expected_value": "< 40",
                            "unit": "°C",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "Temperature Rise (ΔT)",
                            "expected_value": "< 40",
                            "unit": "°C",
                            "is_required": True,
                            "photo_allowed": False
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 5,
                    "title": "Thermal Scan - Circuit Breaker Contacts",
                    "instruction": "Scan all circuit breaker connections including line side and load side terminals. Pay special attention to contact areas and pressure points. Capture images showing temperature distribution across the breaker.",
                    "parameters": [
                        {
                            "parameter_name": "Hot Spot Temperature",
                            "expected_value": "< 90",
                            "unit": "°C",
                            "is_required": True,
                            "photo_allowed": True
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "12 minutes"
                },
                {
                    "step_number": 6,
                    "title": "Thermal Scan - Cable Terminations",
                    "instruction": "Inspect all incoming and outgoing cable terminations. Scan lugs, glands, and compression joints. Look for uneven heating patterns which indicate loose connections. Document any anomalies with thermal and visual images.",
                    "parameters": [
                        {
                            "parameter_name": "Cable Termination Temperature",
                            "expected_value": "< 35",
                            "unit": "°C",
                            "is_required": True,
                            "photo_allowed": True
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                },
                {
                    "step_number": 7,
                    "title": "Data Analysis & Hot Spot Documentation",
                    "instruction": "Review all thermal images and identify hot spots. For each hot spot, document: exact location, measured temperature, temperature rise (ΔT), load current at time of measurement, and severity classification. Create a thermal report summary.",
                    "safety_note": "Compare readings with baseline values if available",
                    "photo_required": False,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 8,
                    "title": "Final Inspection & Test Completion",
                    "instruction": "Perform final visual inspection of tested areas. Ensure all thermal data is saved and backed up. Complete test report with findings, recommendations, and priority actions. If any critical issues found (temp > 90°C), immediately notify facility management.",
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                }
            ],
            "estimated_duration": "85 minutes",
            "has_prpd": False,
            "has_heatmap": True,
            "has_trend_chart": False,
            "created_at": datetime.now().isoformat()
        },
        {
            "test_id": "TEST-SG-002",
            "test_code": "PD-ACOUSTIC-001",
            "name": "Acoustic Partial Discharge Detection",
            "category": "Partial Discharge",
            "description": "Ultrasonic detection of PD activity using acoustic sensors",
            "applicable_asset_types": ["switchgear"],
            "applicable_standards": ["IEC 60270", "IEEE 400.3", "IEC 62478"],
            "parameters": [
                {"name": "PD Magnitude", "limit": "< 500 pC", "unit": "pC", "severity": {"normal": "<100", "warning": "100-500", "critical": ">500"}},
                {"name": "Acoustic Intensity", "limit": "< 40 dB", "unit": "dB", "severity": {"normal": "<30", "warning": "30-40", "critical": ">40"}}
            ],
            "test_type": "pd",
            "equipment": ["Acoustic PD detector", "Ultrasonic probe", "PD analyzer"],
            "safety_precautions": ["Equipment remains energized", "Use insulated tools", "Follow arc flash safety"],
            "sop_steps": [],
            "has_prpd": True,
            "pd_type": "acoustic",
            "created_at": datetime.now().isoformat()
        },
        {
            "test_id": "TEST-TR-001",
            "test_code": "TR-RESIST-001",
            "name": "Transformer Winding Resistance Test",
            "category": "Electrical",
            "description": "Measurement of DC resistance of transformer windings to detect winding defects, loose connections, and tap changer issues",
            "applicable_asset_types": ["transformer"],
            "applicable_standards": ["IEEE C57.12.90", "IEC 60076-1", "NETA ATS"],
            "parameters": [
                {"name": "HV Winding Resistance", "limit": "As per nameplate", "unit": "Ω", "severity": {"normal": "Within 2%", "warning": "2-5% deviation", "critical": ">5% deviation"}},
                {"name": "LV Winding Resistance", "limit": "As per nameplate", "unit": "mΩ", "severity": {"normal": "Within 2%", "warning": "2-5% deviation", "critical": ">5% deviation"}}
            ],
            "test_type": "resistance",
            "equipment": ["Micro-ohmmeter", "Digital multimeter", "Test leads with kelvin clips", "Safety grounding equipment"],
            "safety_precautions": ["Transformer must be de-energized", "Discharge stored energy", "Use proper lockout/tagout", "Ground the transformer before testing"],
            "sop_steps": [
                {
                    "step_number": 1,
                    "title": "Safety Isolation & Lockout",
                    "instruction": "Verify transformer is completely de-energized. Open and lock all circuit breakers and disconnect switches. Apply lockout/tagout procedures. Post warning signs. Verify zero voltage using calibrated voltage detector on all terminals.",
                    "safety_note": "CRITICAL: Transformer must be fully isolated. Verify with two separate methods.",
                    "photo_required": True,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 2,
                    "title": "Grounding & Discharge",
                    "instruction": "Install temporary grounding on HV and LV terminals to discharge any stored energy. Leave grounds in place for at least 5 minutes. Use insulated discharge rod. Connect test equipment ground to transformer ground.",
                    "safety_note": "Capacitive and inductive stored energy must be fully discharged",
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                },
                {
                    "step_number": 3,
                    "title": "Equipment Setup & Connection",
                    "instruction": "Set up the micro-ohmmeter and verify calibration. Connect test leads using kelvin (4-wire) connections to eliminate lead resistance. Ensure clean, tight connections on terminals. Red lead to positive terminal, black to negative.",
                    "parameters": [
                        {
                            "parameter_name": "Lead Resistance",
                            "expected_value": "< 0.1",
                            "unit": "Ω",
                            "is_required": True,
                            "photo_allowed": False
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                },
                {
                    "step_number": 4,
                    "title": "HV Winding Resistance - Phase R",
                    "instruction": "Connect test leads to HV Phase R terminals (H1-H0 or H1-H2). Set test current to recommended value (typically 10A for power transformers). Allow reading to stabilize (wait for temperature compensation if available). Record resistance value in ohms.",
                    "parameters": [
                        {
                            "parameter_name": "HV Phase R Resistance",
                            "expected_value": "As per nameplate",
                            "unit": "Ω",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "Test Current",
                            "expected_value": "10",
                            "unit": "A",
                            "is_required": False,
                            "photo_allowed": False
                        }
                    ],
                    "photo_required": True,
                    "estimated_duration": "8 minutes"
                },
                {
                    "step_number": 5,
                    "title": "HV Winding Resistance - Phase Y & B",
                    "instruction": "Repeat resistance measurement for Phase Y (H2-H0 or H2-H3) and Phase B (H3-H0 or H3-H1). Ensure test current and duration are consistent across all phases. Record all values. Calculate percentage deviation between phases.",
                    "parameters": [
                        {
                            "parameter_name": "HV Phase Y Resistance",
                            "expected_value": "< 2% deviation from R",
                            "unit": "Ω",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "HV Phase B Resistance",
                            "expected_value": "< 2% deviation from R",
                            "unit": "Ω",
                            "is_required": True,
                            "photo_allowed": True
                        }
                    ],
                    "photo_required": False,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 6,
                    "title": "LV Winding Resistance - All Phases",
                    "instruction": "Connect test leads to LV terminals. Measure resistance for X1-X0, X2-X0, X3-X0 (or X1-X2, X2-X3, X3-X1 for delta). Use higher test current if available (up to 100A for low resistance windings). Record all measurements in milliohms.",
                    "parameters": [
                        {
                            "parameter_name": "LV Phase X1 Resistance",
                            "expected_value": "0.5-50",
                            "unit": "mΩ",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "LV Phase X2 Resistance",
                            "expected_value": "0.5-50",
                            "unit": "mΩ",
                            "is_required": True,
                            "photo_allowed": True
                        },
                        {
                            "parameter_name": "LV Phase X3 Resistance",
                            "expected_value": "0.5-50",
                            "unit": "mΩ",
                            "is_required": True,
                            "photo_allowed": True
                        }
                    ],
                    "photo_required": False,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 7,
                    "title": "Tap Changer Verification (If Applicable)",
                    "instruction": "If transformer has tap changer, repeat HV measurements at different tap positions (minimum, nominal, maximum). Record resistance at each tap. Calculate expected resistance variation based on tap percentage. Compare with theoretical values.",
                    "expected_reading": "Resistance should vary proportionally with tap position",
                    "photo_required": True,
                    "estimated_duration": "20 minutes"
                },
                {
                    "step_number": 8,
                    "title": "Data Analysis & Report",
                    "instruction": "Analyze all measurements. Compare with nameplate values, previous test data, and sister transformers. Calculate temperature-corrected values if needed. Check for: asymmetry between phases (>2%), deviation from historical data (>5%), tap changer issues. Document findings and recommendations.",
                    "photo_required": False,
                    "estimated_duration": "15 minutes"
                },
                {
                    "step_number": 9,
                    "title": "Restoration & Final Check",
                    "instruction": "Disconnect test equipment carefully. Remove temporary grounds. Verify all connections are tight. Remove lockout/tagout devices. Document transformer is ready for energization. Take final photo of restored equipment.",
                    "safety_note": "Ensure all test equipment and grounds are removed before restoration",
                    "photo_required": True,
                    "estimated_duration": "10 minutes"
                }
            ],
            "estimated_duration": "118 minutes",
            "has_prpd": False,
            "has_heatmap": False,
            "has_trend_chart": True,
            "created_at": datetime.now().isoformat()
        }
    ]
    
    await db.tests.insert_many(tests)
    print(f"✅ Seeded {len(tests)} tests with SOP steps")
    return tests


async def seed_test_records(assets):
    """Create test records for assets"""
    print("📋 Seeding test records...")
    
    switchgear_assets = [a for a in assets if a["asset_type"] == "switchgear"]
    
    if not switchgear_assets:
        print("⚠️  No switchgear assets found, skipping test records")
        return []
    
    records = []
    conductors = ["John Smith", "Sarah Johnson", "Mike Davis", "Emily Brown"]
    
    for asset in switchgear_assets[:5]:  # First 5 switchgear only
        # Generate 10 test records per asset
        for i in range(10):
            test_date = (datetime.now() - timedelta(days=i*30)).strftime("%Y-%m-%d")
            
            record = {
                "record_id": f"REC-{len(records)+1:05d}",
                "asset_id": asset["asset_id"],
                "test_id": "TEST-SG-001",
                "test_code": "IR-THERMO-001",
                "test_name": "Infrared Thermography",
                "test_date": test_date,
                "conductor": random.choice(conductors),
                "result": random.choice(["Pass", "Pass", "Pass", "Warning", "Fail"]),
                "test_values": {
                    "Hot Spot Temperature": round(random.uniform(50, 95), 1),
                    "Temperature Rise (ΔT)": round(random.uniform(10, 45), 1),
                    "Ambient Temperature": round(random.uniform(20, 35), 1),
                    "Load Current": round(random.uniform(100, 800), 1)
                },
                "file_name": f"IR_THERMO_{test_date}.pdf",
                "file_type": "pdf",
                "file_size": f"{round(random.uniform(1.5, 5.5), 1)} MB",
                "notes": "Routine inspection as per maintenance schedule",
                "created_at": datetime.now().isoformat()
            }
            records.append(record)
    
    if records:
        await db.test_records.insert_many(records)
    print(f"✅ Seeded {len(records)} test records")
    return records


async def seed_alerts(assets):
    """Create sample alerts"""
    print("🚨 Seeding alerts...")
    
    alerts = []
    alert_templates = [
        {"severity": "critical", "title": "High Temperature Detected", "category": "Temperature"},
        {"severity": "warning", "title": "Partial Discharge Activity", "category": "PD"},
        {"severity": "critical", "title": "Contact Resistance Exceeded", "category": "Resistance"},
        {"severity": "warning", "title": "Increased Vibration Levels", "category": "Vibration"}
    ]
    
    for i, asset in enumerate(assets[:20]):  # First 20 assets
        if i % 3 == 0:  # Create alert for every 3rd asset
            template = random.choice(alert_templates)
            alert = {
                "alert_id": f"ALERT-{len(alerts)+1:05d}",
                "asset_id": asset["asset_id"],
                "site_id": asset["site_id"],
                "severity": template["severity"],
                "title": template["title"],
                "message": f"{template['title']} on {asset['asset_name']} at {asset['location_detail']}",
                "category": template["category"],
                "status": random.choice(["active", "active", "acknowledged"]),
                "triggered_at": datetime.now().isoformat(),
                "acknowledged_at": None,
                "acknowledged_by": None,
                "resolved_at": None
            }
            alerts.append(alert)
    
    if alerts:
        await db.alerts.insert_many(alerts)
    print(f"✅ Seeded {len(alerts)} alerts")
    return alerts


async def main():
    """Main seed function"""
    print("\n🌱 Starting database seed...\n")
    
    try:
        await clear_collections()
        sites = await seed_sites()
        assets = await seed_assets(sites)
        tests = await seed_switchgear_tests()
        records = await seed_test_records(assets)
        alerts = await seed_alerts(assets)
        
        print("\n✅ Database seeding completed successfully!")
        print(f"📊 Summary:")
        print(f"   - Sites: {len(sites)}")
        print(f"   - Assets: {len(assets)}")
        print(f"   - Tests: {len(tests)}")
        print(f"   - Test Records: {len(records)}")
        print(f"   - Alerts: {len(alerts)}")
        
    except Exception as e:
        print(f"\n❌ Error during seeding: {str(e)}")
        raise
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
