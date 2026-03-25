"""
Seed script for Torrent Electricals - Cable Manufacturing Demo Tenant
Creates comprehensive demo data for Production Testing Module
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone, timedelta
import uuid
import os
from dotenv import load_dotenv
import random

load_dotenv()

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
db_name = os.environ.get('DB_NAME', 'dms_insight')

client = AsyncIOMotorClient(mongo_url)
db = client[db_name]

# Tenant ID for Torrent Electricals
TENANT_ID = "COMP-TORRENT"
COMPANY_NAME = "Torrent Electricals Pvt. Ltd."

async def create_company():
    """Create Torrent Electricals company record"""
    
    # Check if already exists
    existing = await db.companies.find_one({"company_id": TENANT_ID})
    if existing:
        print(f"Company {TENANT_ID} already exists, skipping...")
        return
    
    company = {
        "company_id": TENANT_ID,
        "company_name": COMPANY_NAME,
        "industry": "Cable Manufacturing",
        "address": "Plot No. 45, Industrial Area Phase II, Ahmedabad, Gujarat - 382445",
        "contact_email": "info@torrentelectricals.com",
        "contact_phone": "+91 79 2589 1234",
        "website": "www.torrentelectricals.com",
        "gstin": "24AABCT1234M1Z5",
        "settings": {
            "timezone": "Asia/Kolkata",
            "date_format": "DD/MM/YYYY",
            "logo_url": None
        },
        "subscription": {
            "plan": "professional",
            "modules": {
                "asset_management": {"enabled": False},
                "production_testing": {
                    "enabled": True,
                    "tier": "professional",
                    "activated_at": datetime.now(timezone.utc).isoformat()
                },
                "process_industry": {"enabled": False},
                "iso_50001": {"enabled": False}
            }
        },
        "created_at": datetime.now(timezone.utc),
        "status": "active"
    }
    
    await db.companies.insert_one(company)
    print(f"✅ Created company: {COMPANY_NAME}")

async def create_users():
    """Create demo users for Torrent Electricals"""
    
    users = [
        {
            "user_id": f"USER-{uuid.uuid4().hex[:8].upper()}",
            "username": "TorrentAdmin",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",  # Test@123
            "email": "admin@torrentelectricals.com",
            "full_name": "Rajesh Mehta",
            "role": "admin",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Production Manager",
            "phone": "+91 98765 43210",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-{uuid.uuid4().hex[:8].upper()}",
            "username": "QCEngineer1",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "qc1@torrentelectricals.com",
            "full_name": "Priya Sharma",
            "role": "qc_engineer",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "QC Engineer",
            "phone": "+91 98765 43211",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-{uuid.uuid4().hex[:8].upper()}",
            "username": "Operator1",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "op1@torrentelectricals.com",
            "full_name": "Amit Kumar",
            "role": "operator",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Test Operator",
            "phone": "+91 98765 43212",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "user_id": f"USER-{uuid.uuid4().hex[:8].upper()}",
            "username": "Operator2",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYLgFtYH7Kxe",
            "email": "op2@torrentelectricals.com",
            "full_name": "Suresh Patel",
            "role": "operator",
            "company_id": TENANT_ID,
            "company_name": COMPANY_NAME,
            "designation": "Test Operator",
            "phone": "+91 98765 43213",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    for user in users:
        existing = await db.users.find_one({"username": user["username"]})
        if not existing:
            await db.users.insert_one(user)
            print(f"✅ Created user: {user['full_name']} ({user['username']})")
        else:
            print(f"⏭️  User {user['username']} already exists")

async def create_products():
    """Create cable products for Torrent Electricals"""
    
    products = [
        {
            "product_id": "PROD-33KV-XLPE",
            "tenant_id": TENANT_ID,
            "product_name": "33kV XLPE Power Cable",
            "product_code": "33KV-XLPE-AL-3C",
            "product_category": "Cable",
            "specifications": {
                "voltage_rating": "33kV",
                "insulation_type": "XLPE",
                "conductor_material": "Aluminium",
                "cores": 3,
                "conductor_size_sqmm": 400,
                "applicable_standard": "IS 7098 Part 2",
                "armour_type": "Steel Wire Armoured",
                "outer_sheath": "PVC"
            },
            "unit_attributes_schema": [
                {"field": "length_meters", "label": "Length (m)", "type": "number", "required": True},
                {"field": "drum_number", "label": "Drum Number", "type": "text", "required": True},
                {"field": "conductor_size", "label": "Conductor Size", "type": "text", "required": False}
            ],
            "required_tests": ["IR", "TAN_DELTA", "PD", "HV"],
            "test_sequence": ["IR", "TAN_DELTA", "PD", "HV"],
            "certificate_template_id": None,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "product_id": "PROD-11KV-XLPE",
            "tenant_id": TENANT_ID,
            "product_name": "11kV XLPE Power Cable",
            "product_code": "11KV-XLPE-AL-3C",
            "product_category": "Cable",
            "specifications": {
                "voltage_rating": "11kV",
                "insulation_type": "XLPE",
                "conductor_material": "Aluminium",
                "cores": 3,
                "conductor_size_sqmm": 240,
                "applicable_standard": "IS 7098 Part 2",
                "armour_type": "Steel Tape Armoured",
                "outer_sheath": "PVC"
            },
            "unit_attributes_schema": [
                {"field": "length_meters", "label": "Length (m)", "type": "number", "required": True},
                {"field": "drum_number", "label": "Drum Number", "type": "text", "required": True}
            ],
            "required_tests": ["IR", "TAN_DELTA", "PD", "HV"],
            "test_sequence": ["IR", "TAN_DELTA", "PD", "HV"],
            "certificate_template_id": None,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "product_id": "PROD-LT-XLPE",
            "tenant_id": TENANT_ID,
            "product_name": "LT XLPE Power Cable",
            "product_code": "LT-XLPE-CU-4C",
            "product_category": "Cable",
            "specifications": {
                "voltage_rating": "1.1kV",
                "insulation_type": "XLPE",
                "conductor_material": "Copper",
                "cores": 4,
                "conductor_size_sqmm": 95,
                "applicable_standard": "IS 7098 Part 1",
                "armour_type": "Steel Strip Armoured",
                "outer_sheath": "PVC"
            },
            "unit_attributes_schema": [
                {"field": "length_meters", "label": "Length (m)", "type": "number", "required": True},
                {"field": "drum_number", "label": "Drum Number", "type": "text", "required": True}
            ],
            "required_tests": ["IR", "HV", "SPARK"],
            "test_sequence": ["IR", "HV", "SPARK"],
            "certificate_template_id": None,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "product_id": "PROD-CONTROL",
            "tenant_id": TENANT_ID,
            "product_name": "Control Cable",
            "product_code": "CTRL-PVC-CU-12C",
            "product_category": "Cable",
            "specifications": {
                "voltage_rating": "1.1kV",
                "insulation_type": "PVC",
                "conductor_material": "Copper",
                "cores": 12,
                "conductor_size_sqmm": 2.5,
                "applicable_standard": "IS 1554 Part 1",
                "armour_type": "Steel Strip Armoured",
                "outer_sheath": "PVC"
            },
            "unit_attributes_schema": [
                {"field": "length_meters", "label": "Length (m)", "type": "number", "required": True},
                {"field": "drum_number", "label": "Drum Number", "type": "text", "required": True},
                {"field": "core_count", "label": "Core Count", "type": "number", "required": False}
            ],
            "required_tests": ["IR", "HV"],
            "test_sequence": ["IR", "HV"],
            "certificate_template_id": None,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        }
    ]
    
    for product in products:
        existing = await db.prod_products.find_one({"product_id": product["product_id"], "tenant_id": TENANT_ID})
        if not existing:
            await db.prod_products.insert_one(product)
            print(f"✅ Created product: {product['product_name']}")
        else:
            print(f"⏭️  Product {product['product_code']} already exists")

async def create_test_specs():
    """Create test specifications for cable testing"""
    
    test_specs = [
        {
            "test_spec_id": "SPEC-IR-HV",
            "tenant_id": TENANT_ID,
            "test_code": "IR",
            "test_name": "Insulation Resistance Test",
            "test_category": "electrical",
            "applicable_products": ["*"],
            "parameters": [
                {
                    "param_id": "ir_value",
                    "param_name": "Insulation Resistance",
                    "unit": "MΩ·km",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "min",
                        "value": 1000,
                        "warning_threshold": 1500
                    },
                    "ocr_hints": {
                        "expected_format": "numeric",
                        "value_range": [100, 50000]
                    }
                },
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "V DC",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 2400,
                        "max": 2600
                    }
                },
                {
                    "param_id": "temperature",
                    "param_name": "Ambient Temperature",
                    "unit": "°C",
                    "data_type": "number",
                    "is_required": False,
                    "tolerance": None
                }
            ],
            "test_duration_typical_minutes": 5,
            "instructions": "1. Ensure cable ends are properly prepared and clean\n2. Connect megger leads - Line to conductor, Earth to armour\n3. Apply test voltage for 1 minute\n4. Record stabilized reading\n5. Normalize to 1 km length if required",
            "safety_notes": "Ensure cable is discharged before and after test. Use appropriate PPE.",
            "equipment_type": "digital_lcd",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        },
        {
            "test_spec_id": "SPEC-TAN-DELTA",
            "tenant_id": TENANT_ID,
            "test_code": "TAN_DELTA",
            "test_name": "Tan Delta Test",
            "test_category": "electrical",
            "applicable_products": ["PROD-33KV-XLPE", "PROD-11KV-XLPE"],
            "parameters": [
                {
                    "param_id": "tan_delta",
                    "param_name": "Tan Delta Value",
                    "unit": "",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "max",
                        "value": 0.005,
                        "warning_threshold": 0.003
                    },
                    "ocr_hints": {
                        "expected_format": "decimal",
                        "value_range": [0, 0.1]
                    }
                },
                {
                    "param_id": "capacitance",
                    "param_name": "Capacitance",
                    "unit": "nF",
                    "data_type": "number",
                    "is_required": False,
                    "tolerance": None
                },
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 0.5,
                        "max": 2.0
                    }
                }
            ],
            "test_duration_typical_minutes": 15,
            "instructions": "1. Connect Tan Delta bridge to cable\n2. Apply test voltage in steps (0.5U0, 1.0U0, 1.5U0, 2.0U0)\n3. Record tan delta at each voltage level\n4. Check for voltage dependency (tip-up)",
            "safety_notes": "High voltage test - Follow HV safety protocols",
            "equipment_type": "digital_lcd",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        },
        {
            "test_spec_id": "SPEC-PD",
            "tenant_id": TENANT_ID,
            "test_code": "PD",
            "test_name": "Partial Discharge Test",
            "test_category": "electrical",
            "applicable_products": ["PROD-33KV-XLPE", "PROD-11KV-XLPE"],
            "parameters": [
                {
                    "param_id": "pd_level",
                    "param_name": "PD Level",
                    "unit": "pC",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "max",
                        "value": 10,
                        "warning_threshold": 5
                    },
                    "ocr_hints": {
                        "expected_format": "numeric",
                        "value_range": [0, 100]
                    }
                },
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 18,
                        "max": 22
                    }
                },
                {
                    "param_id": "inception_voltage",
                    "param_name": "PD Inception Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": False,
                    "tolerance": None
                }
            ],
            "test_duration_typical_minutes": 30,
            "instructions": "1. Connect PD detector with proper shielding\n2. Calibrate system with known charge injection\n3. Raise voltage to 1.73 × U0 gradually\n4. Maintain for 10 seconds and record PD level\n5. Reduce voltage and check extinction",
            "safety_notes": "Ensure proper shielding to avoid external noise. High voltage hazard.",
            "equipment_type": "digital_lcd",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        },
        {
            "test_spec_id": "SPEC-HV-33KV",
            "tenant_id": TENANT_ID,
            "test_code": "HV",
            "test_name": "High Voltage Test",
            "test_category": "electrical",
            "applicable_products": ["PROD-33KV-XLPE"],
            "parameters": [
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 63,
                        "max": 66
                    }
                },
                {
                    "param_id": "duration",
                    "param_name": "Duration",
                    "unit": "minutes",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "min",
                        "value": 15
                    }
                },
                {
                    "param_id": "result",
                    "param_name": "Result",
                    "unit": "",
                    "data_type": "select",
                    "options": ["No Breakdown", "Breakdown"],
                    "is_required": True,
                    "tolerance": {
                        "type": "exact",
                        "value": "No Breakdown"
                    }
                }
            ],
            "test_duration_typical_minutes": 20,
            "instructions": "1. Connect cable to HV test set\n2. Raise voltage gradually to 2U0 (64 kV for 33kV cable)\n3. Maintain for 15 minutes\n4. Monitor for any breakdown or flashover\n5. Reduce voltage gradually",
            "safety_notes": "DANGER: High voltage test. Ensure all safety interlocks active. Clear area before energizing.",
            "equipment_type": "analog_meter",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        },
        {
            "test_spec_id": "SPEC-HV-11KV",
            "tenant_id": TENANT_ID,
            "test_code": "HV",
            "test_name": "High Voltage Test",
            "test_category": "electrical",
            "applicable_products": ["PROD-11KV-XLPE"],
            "parameters": [
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 21,
                        "max": 23
                    }
                },
                {
                    "param_id": "duration",
                    "param_name": "Duration",
                    "unit": "minutes",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "min",
                        "value": 15
                    }
                },
                {
                    "param_id": "result",
                    "param_name": "Result",
                    "unit": "",
                    "data_type": "select",
                    "options": ["No Breakdown", "Breakdown"],
                    "is_required": True,
                    "tolerance": {
                        "type": "exact",
                        "value": "No Breakdown"
                    }
                }
            ],
            "test_duration_typical_minutes": 20,
            "instructions": "1. Connect cable to HV test set\n2. Raise voltage gradually to 2U0 (22 kV for 11kV cable)\n3. Maintain for 15 minutes\n4. Monitor for any breakdown\n5. Reduce voltage gradually",
            "safety_notes": "DANGER: High voltage test",
            "equipment_type": "analog_meter",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        },
        {
            "test_spec_id": "SPEC-SPARK",
            "tenant_id": TENANT_ID,
            "test_code": "SPARK",
            "test_name": "Spark Test",
            "test_category": "electrical",
            "applicable_products": ["PROD-LT-XLPE", "PROD-CONTROL"],
            "parameters": [
                {
                    "param_id": "test_voltage",
                    "param_name": "Test Voltage",
                    "unit": "kV",
                    "data_type": "number",
                    "is_required": True,
                    "tolerance": {
                        "type": "range",
                        "min": 5.5,
                        "max": 6.5
                    }
                },
                {
                    "param_id": "result",
                    "param_name": "Result",
                    "unit": "",
                    "data_type": "select",
                    "options": ["Pass", "Fail"],
                    "is_required": True,
                    "tolerance": {
                        "type": "exact",
                        "value": "Pass"
                    }
                },
                {
                    "param_id": "fault_location",
                    "param_name": "Fault Location (if any)",
                    "unit": "m",
                    "data_type": "number",
                    "is_required": False,
                    "tolerance": None
                }
            ],
            "test_duration_typical_minutes": 5,
            "instructions": "1. Pass cable through spark tester electrode\n2. Set voltage as per specification\n3. Run cable through at production speed\n4. Note any spark faults and location",
            "safety_notes": "Automatic line test - ensure guards are in place",
            "equipment_type": "digital_lcd",
            "is_active": True,
            "version": 1,
            "created_at": datetime.now(timezone.utc),
            "created_by": "system"
        }
    ]
    
    for spec in test_specs:
        existing = await db.prod_test_specs.find_one({"test_spec_id": spec["test_spec_id"], "tenant_id": TENANT_ID})
        if not existing:
            await db.prod_test_specs.insert_one(spec)
            print(f"✅ Created test spec: {spec['test_name']} ({spec['test_code']})")
        else:
            print(f"⏭️  Test spec {spec['test_spec_id']} already exists")

async def create_customers():
    """Create sample customers"""
    customers = [
        {"customer_id": "CUST-GSECL", "name": "Gujarat State Electricity Corporation Ltd.", "short_name": "GSECL"},
        {"customer_id": "CUST-PGVCL", "name": "Paschim Gujarat Vij Company Ltd.", "short_name": "PGVCL"},
        {"customer_id": "CUST-TATA", "name": "Tata Power Company Ltd.", "short_name": "Tata Power"},
        {"customer_id": "CUST-ADANI", "name": "Adani Electricity Mumbai Ltd.", "short_name": "AEML"},
        {"customer_id": "CUST-INFRA", "name": "Metro Rail Infrastructure Ltd.", "short_name": "MRIL"},
    ]
    return customers

async def create_batches_and_units():
    """Create sample production batches with units"""
    
    customers = await create_customers()
    
    batches = [
        {
            "batch_id": "BATCH-2026-001",
            "tenant_id": TENANT_ID,
            "batch_number": "TE/2026/001",
            "product_id": "PROD-33KV-XLPE",
            "product_name": "33kV XLPE Power Cable",
            "product_category": "Cable",
            "customer_id": "CUST-GSECL",
            "customer_name": "Gujarat State Electricity Corporation Ltd.",
            "order_reference": "GSECL/PO/2026/1234",
            "quantity_planned": 25,
            "quantity_registered": 25,
            "quantity_tested": 22,
            "quantity_passed": 20,
            "quantity_failed": 2,
            "quantity_pending": 3,
            "production_date": "2026-01-15",
            "target_completion_date": "2026-01-31",
            "status": "in_progress",
            "notes": "Priority order for Ahmedabad substation project",
            "created_at": datetime.now(timezone.utc) - timedelta(days=10),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "batch_id": "BATCH-2026-002",
            "tenant_id": TENANT_ID,
            "batch_number": "TE/2026/002",
            "product_id": "PROD-11KV-XLPE",
            "product_name": "11kV XLPE Power Cable",
            "product_category": "Cable",
            "customer_id": "CUST-PGVCL",
            "customer_name": "Paschim Gujarat Vij Company Ltd.",
            "order_reference": "PGVCL/PO/2026/567",
            "quantity_planned": 50,
            "quantity_registered": 45,
            "quantity_tested": 30,
            "quantity_passed": 28,
            "quantity_failed": 2,
            "quantity_pending": 15,
            "production_date": "2026-01-18",
            "target_completion_date": "2026-02-15",
            "status": "in_progress",
            "notes": "Rural electrification project",
            "created_at": datetime.now(timezone.utc) - timedelta(days=7),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "batch_id": "BATCH-2026-003",
            "tenant_id": TENANT_ID,
            "batch_number": "TE/2026/003",
            "product_id": "PROD-LT-XLPE",
            "product_name": "LT XLPE Power Cable",
            "product_category": "Cable",
            "customer_id": "CUST-INFRA",
            "customer_name": "Metro Rail Infrastructure Ltd.",
            "order_reference": "MRIL/PO/2026/890",
            "quantity_planned": 100,
            "quantity_registered": 80,
            "quantity_tested": 60,
            "quantity_passed": 58,
            "quantity_failed": 2,
            "quantity_pending": 20,
            "production_date": "2026-01-20",
            "target_completion_date": "2026-02-28",
            "status": "in_progress",
            "notes": "Ahmedabad Metro Phase 2 project",
            "created_at": datetime.now(timezone.utc) - timedelta(days=5),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        }
    ]
    
    for batch in batches:
        existing = await db.prod_batches.find_one({"batch_id": batch["batch_id"], "tenant_id": TENANT_ID})
        if not existing:
            await db.prod_batches.insert_one(batch)
            print(f"✅ Created batch: {batch['batch_number']} for {batch['customer_name']}")
        else:
            print(f"⏭️  Batch {batch['batch_number']} already exists")
    
    # Create production units for each batch
    await create_units_for_batch("BATCH-2026-001", "PROD-33KV-XLPE", "TE33-", 25, 500)
    await create_units_for_batch("BATCH-2026-002", "PROD-11KV-XLPE", "TE11-", 45, 250)
    await create_units_for_batch("BATCH-2026-003", "PROD-LT-XLPE", "TELT-", 80, 100)

async def create_units_for_batch(batch_id, product_id, serial_prefix, count, cable_length):
    """Create production units for a batch"""
    
    product = await db.prod_products.find_one({"product_id": product_id, "tenant_id": TENANT_ID})
    if not product:
        print(f"❌ Product {product_id} not found")
        return
    
    created_count = 0
    for i in range(1, count + 1):
        unit_id = f"{serial_prefix}2026-{str(i).zfill(4)}"
        
        existing = await db.prod_units.find_one({"unit_id": unit_id, "tenant_id": TENANT_ID})
        if existing:
            continue
        
        # Determine status randomly for demo variety
        rand = random.random()
        if rand < 0.6:
            test_status = "passed"
            completed = product.get("required_tests", [])
            pending = []
        elif rand < 0.7:
            test_status = "failed"
            completed = product.get("required_tests", [])
            pending = []
        elif rand < 0.85:
            test_status = "testing"
            completed = product.get("required_tests", [])[:2]
            pending = product.get("required_tests", [])[2:]
        else:
            test_status = "pending"
            completed = []
            pending = product.get("required_tests", []).copy()
        
        unit = {
            "unit_id": unit_id,
            "tenant_id": TENANT_ID,
            "batch_id": batch_id,
            "product_id": product_id,
            "product_name": product.get("product_name"),
            "product_category": product.get("product_category"),
            "attributes": {
                "length_meters": cable_length + random.randint(-20, 20),
                "drum_number": f"DRM-{random.randint(1000, 9999)}"
            },
            "custom_fields": {},
            "manufacturing_date": (datetime.now(timezone.utc) - timedelta(days=random.randint(5, 15))).strftime("%Y-%m-%d"),
            "manufacturing_location": "Plant A",
            "required_tests": product.get("required_tests", []),
            "completed_tests": completed,
            "pending_tests": pending,
            "test_status": test_status,
            "certificate_id": None,
            "certificate_number": None,
            "qc_reviewed": test_status in ["passed", "failed"],
            "qc_reviewed_by": "Priya Sharma" if test_status in ["passed", "failed"] else None,
            "qc_reviewed_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 48)) if test_status in ["passed", "failed"] else None,
            "created_at": datetime.now(timezone.utc) - timedelta(days=random.randint(3, 10)),
            "created_by": "system",
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db.prod_units.insert_one(unit)
        created_count += 1
    
    print(f"✅ Created {created_count} production units for batch {batch_id}")

async def create_test_executions():
    """Create sample test executions for some units"""
    
    # Get units that have completed tests
    units = await db.prod_units.find({
        "tenant_id": TENANT_ID,
        "test_status": {"$in": ["passed", "failed", "testing"]}
    }).to_list(length=100)
    
    operators = ["Amit Kumar", "Suresh Patel"]
    
    execution_count = 0
    for unit in units:
        # Create test executions for completed tests
        for test_code in unit.get("completed_tests", []):
            existing = await db.prod_test_executions.find_one({
                "unit_id": unit["unit_id"],
                "test_code": test_code,
                "tenant_id": TENANT_ID
            })
            
            if existing:
                continue
            
            # Get test spec
            spec = await db.prod_test_specs.find_one({
                "test_code": test_code,
                "tenant_id": TENANT_ID
            })
            
            if not spec:
                continue
            
            # Generate readings based on test type
            readings = []
            overall_pass = True
            
            for param in spec.get("parameters", []):
                param_id = param.get("param_id")
                tolerance = param.get("tolerance", {})
                
                # Generate a value based on tolerance
                if tolerance.get("type") == "max":
                    base_val = tolerance.get("value", 10) * 0.5
                    final_value = round(base_val + random.uniform(-base_val*0.3, base_val*0.5), 2)
                    tolerance_result = "pass" if final_value < tolerance.get("value") else "fail"
                elif tolerance.get("type") == "min":
                    base_val = tolerance.get("value", 1000) * 1.5
                    final_value = round(base_val + random.uniform(-base_val*0.2, base_val*0.5), 1)
                    tolerance_result = "pass" if final_value > tolerance.get("value") else "fail"
                elif tolerance.get("type") == "range":
                    mid = (tolerance.get("min", 0) + tolerance.get("max", 100)) / 2
                    final_value = round(mid + random.uniform(-2, 2), 2)
                    tolerance_result = "pass" if tolerance.get("min") <= final_value <= tolerance.get("max") else "fail"
                elif tolerance.get("type") == "exact":
                    final_value = tolerance.get("value")
                    tolerance_result = "pass"
                else:
                    final_value = round(random.uniform(1, 100), 2)
                    tolerance_result = "pass"
                
                if tolerance_result == "fail":
                    overall_pass = False
                
                readings.append({
                    "param_id": param_id,
                    "param_name": param.get("param_name"),
                    "unit": param.get("unit", ""),
                    "ocr_raw_value": str(final_value),
                    "ocr_confidence": round(random.uniform(0.92, 0.99), 2),
                    "final_value": final_value,
                    "was_manually_edited": random.random() < 0.1,
                    "tolerance_result": tolerance_result,
                    "tolerance_limit": f"{tolerance.get('type')} {tolerance.get('value', tolerance.get('min', ''))}"
                })
            
            # For failed units, make at least one reading fail
            if unit["test_status"] == "failed" and test_code == unit.get("completed_tests", [])[-1]:
                if readings:
                    readings[0]["tolerance_result"] = "fail"
                    readings[0]["final_value"] = readings[0]["final_value"] * 2  # Make it out of spec
                    overall_pass = False
            
            execution = {
                "execution_id": f"EXEC-{uuid.uuid4().hex[:12].upper()}",
                "tenant_id": TENANT_ID,
                "unit_id": unit["unit_id"],
                "test_spec_id": spec["test_spec_id"],
                "test_code": test_code,
                "test_name": spec["test_name"],
                "captured_image": None,
                "readings": readings,
                "overall_result": "pass" if overall_pass else "fail",
                "failure_reason": None if overall_pass else "Parameter outside tolerance",
                "tested_by": f"USER-{uuid.uuid4().hex[:8].upper()}",
                "tested_by_name": random.choice(operators),
                "tested_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(2, 72)),
                "review_status": "approved" if unit["qc_reviewed"] else "pending",
                "reviewed_by": "Priya Sharma" if unit["qc_reviewed"] else None,
                "reviewed_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 24)) if unit["qc_reviewed"] else None,
                "review_notes": None,
                "notes": None,
                "_sync": {
                    "status": "synced",
                    "created_offline": False,
                    "synced_at": datetime.now(timezone.utc)
                },
                "created_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(2, 72)),
                "updated_at": datetime.now(timezone.utc)
            }
            
            await db.prod_test_executions.insert_one(execution)
            execution_count += 1
    
    print(f"✅ Created {execution_count} test executions")

async def create_certificates():
    """Create certificates for passed units"""
    
    # Get passed units without certificates
    units = await db.prod_units.find({
        "tenant_id": TENANT_ID,
        "test_status": "passed",
        "certificate_id": None
    }).to_list(length=50)
    
    cert_count = 0
    for unit in units:
        # Only create certs for 70% of passed units (leave some for demo)
        if random.random() > 0.7:
            continue
        
        batch = await db.prod_batches.find_one({"batch_id": unit["batch_id"], "tenant_id": TENANT_ID})
        
        executions = await db.prod_test_executions.find({
            "unit_id": unit["unit_id"],
            "tenant_id": TENANT_ID
        }).to_list(length=10)
        
        test_summary = []
        for exec in executions:
            readings = exec.get("readings", [])
            value_str = ""
            if readings:
                primary = readings[0]
                value_str = f"{primary.get('final_value')} {primary.get('unit', '')}"
            
            test_summary.append({
                "test_code": exec.get("test_code"),
                "test_name": exec.get("test_name"),
                "result": "PASS",
                "value": value_str,
                "tested_at": exec.get("tested_at"),
                "tested_by": exec.get("tested_by_name")
            })
        
        cert_id = f"CERT-{uuid.uuid4().hex[:12].upper()}"
        cert_number = f"TE/{datetime.now().year}/TC/{str(cert_count + 1).zfill(4)}"
        
        cert = {
            "certificate_id": cert_id,
            "certificate_number": cert_number,
            "tenant_id": TENANT_ID,
            "unit_id": unit["unit_id"],
            "batch_id": unit["batch_id"],
            "product_id": unit["product_id"],
            "unit_details": {
                "serial_number": unit["unit_id"],
                "product_name": unit["product_name"],
                "product_category": unit["product_category"],
                "attributes": unit.get("attributes", {}),
                "manufacturing_date": unit.get("manufacturing_date"),
                "customer_name": batch.get("customer_name") if batch else None,
                "order_reference": batch.get("order_reference") if batch else None
            },
            "test_summary": test_summary,
            "overall_verdict": "PASS",
            "approved_by": "Priya Sharma",
            "approved_by_name": "Priya Sharma",
            "approved_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 24)),
            "approval_notes": "All tests within specification",
            "digital_signature": {
                "signed": True,
                "signer_id": "USER-QC1",
                "signed_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 24))
            },
            "pdf_url": None,
            "qr_code_url": f"/verify/{cert_id}",
            "verification_code": uuid.uuid4().hex[:8].upper(),
            "status": "issued",
            "created_at": datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 24)),
            "created_by": "USER-QC1"
        }
        
        await db.prod_certificates.insert_one(cert)
        
        # Update unit
        await db.prod_units.update_one(
            {"unit_id": unit["unit_id"], "tenant_id": TENANT_ID},
            {"$set": {"certificate_id": cert_id, "certificate_number": cert_number}}
        )
        
        cert_count += 1
    
    print(f"✅ Created {cert_count} certificates")

async def create_indexes():
    """Create database indexes for production collections"""
    
    # Products indexes
    await db.prod_products.create_index([("tenant_id", 1), ("product_id", 1)], unique=True)
    await db.prod_products.create_index([("tenant_id", 1), ("product_code", 1)])
    await db.prod_products.create_index([("tenant_id", 1), ("product_category", 1), ("is_active", 1)])
    
    # Test specs indexes
    await db.prod_test_specs.create_index([("tenant_id", 1), ("test_spec_id", 1)], unique=True)
    await db.prod_test_specs.create_index([("tenant_id", 1), ("test_code", 1)])
    
    # Batches indexes
    await db.prod_batches.create_index([("tenant_id", 1), ("batch_id", 1)], unique=True)
    await db.prod_batches.create_index([("tenant_id", 1), ("status", 1), ("created_at", -1)])
    
    # Units indexes
    await db.prod_units.create_index([("tenant_id", 1), ("unit_id", 1)], unique=True)
    await db.prod_units.create_index([("tenant_id", 1), ("batch_id", 1), ("test_status", 1)])
    await db.prod_units.create_index([("tenant_id", 1), ("test_status", 1), ("created_at", -1)])
    
    # Test executions indexes
    await db.prod_test_executions.create_index([("tenant_id", 1), ("execution_id", 1)], unique=True)
    await db.prod_test_executions.create_index([("tenant_id", 1), ("unit_id", 1), ("test_code", 1)])
    await db.prod_test_executions.create_index([("tenant_id", 1), ("tested_at", -1)])
    
    # Certificates indexes
    await db.prod_certificates.create_index([("tenant_id", 1), ("certificate_id", 1)], unique=True)
    await db.prod_certificates.create_index([("tenant_id", 1), ("certificate_number", 1)], unique=True)
    await db.prod_certificates.create_index([("verification_code", 1)])
    
    print("✅ Created database indexes")

async def main():
    """Main seed function"""
    print("\n" + "="*60)
    print("  SEEDING TORRENT ELECTRICALS DEMO DATA")
    print("="*60 + "\n")
    
    await create_indexes()
    await create_company()
    await create_users()
    await create_products()
    await create_test_specs()
    await create_batches_and_units()
    await create_test_executions()
    await create_certificates()
    
    print("\n" + "="*60)
    print("  SEED COMPLETE!")
    print("="*60)
    print(f"\n📋 Demo Tenant: {COMPANY_NAME}")
    print(f"🔑 Admin Login: TorrentAdmin / Test@123")
    print(f"🔑 QC Login: QCEngineer1 / Test@123")
    print(f"🔑 Operator Login: Operator1 / Test@123")
    print("\n")

if __name__ == "__main__":
    asyncio.run(main())
