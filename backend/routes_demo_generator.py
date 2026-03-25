"""
AI-Powered Demo Company Generator
Generates realistic demo companies with configurable data based on natural language prompts.
Master Admin only.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional, List, Dict
from motor.motor_asyncio import AsyncIOMotorClient
import os
import uuid
import bcrypt
import random
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

# LLM Integration
from emergentintegrations.llm.chat import LlmChat, UserMessage

router = APIRouter(prefix="/api/admin")

# Database connection (will be injected from server.py)
db = None

def init_demo_routes(database):
    """Initialize routes with database connection"""
    global db
    db = database
    return router

# ============= PYDANTIC MODELS =============

class DemoGeneratorRequest(BaseModel):
    prompt: str

class DemoGeneratorResponse(BaseModel):
    success: bool
    company_id: str
    company_name: str
    admin_username: str
    admin_password: str
    summary: Dict
    message: str

# ============= HELPER FUNCTIONS =============

def generate_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def random_date(start_year: int = 2020, end_year: int = 2026) -> str:
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    delta = end - start
    random_days = random.randint(0, delta.days)
    return (start + timedelta(days=random_days)).strftime("%Y-%m-%d")

def generate_test_parameters(test_type: str, is_good: bool = True) -> dict:
    """Generate realistic test parameters based on test type"""
    if test_type == "IR":
        base_value = random.uniform(800, 2000) if is_good else random.uniform(50, 300)
        return {
            "insulation_resistance_1min": round(base_value, 1),
            "insulation_resistance_10min": round(base_value * 1.3, 1),
            "test_voltage": random.choice([1000, 2500, 5000]),
            "temperature": round(random.uniform(20, 35), 1),
            "humidity": round(random.uniform(40, 70), 1)
        }
    elif test_type == "PI":
        pi_value = random.uniform(2.5, 4.5) if is_good else random.uniform(1.0, 1.8)
        r1 = random.uniform(500, 1500)
        return {
            "polarization_index": round(pi_value, 2),
            "resistance_1min": round(r1, 1),
            "resistance_10min": round(r1 * pi_value, 1),
            "test_voltage": random.choice([1000, 2500, 5000]),
            "temperature": round(random.uniform(20, 35), 1)
        }
    elif test_type == "DGA":
        if is_good:
            return {
                "hydrogen_h2": round(random.uniform(10, 100), 1),
                "methane_ch4": round(random.uniform(5, 50), 1),
                "ethane_c2h6": round(random.uniform(2, 30), 1),
                "ethylene_c2h4": round(random.uniform(5, 50), 1),
                "acetylene_c2h2": round(random.uniform(0, 5), 1),
                "carbon_monoxide_co": round(random.uniform(100, 400), 1),
                "carbon_dioxide_co2": round(random.uniform(1000, 4000), 1),
                "tdcg": round(random.uniform(200, 700), 1)
            }
        else:
            return {
                "hydrogen_h2": round(random.uniform(200, 500), 1),
                "methane_ch4": round(random.uniform(100, 200), 1),
                "ethane_c2h6": round(random.uniform(50, 100), 1),
                "ethylene_c2h4": round(random.uniform(100, 200), 1),
                "acetylene_c2h2": round(random.uniform(10, 50), 1),
                "carbon_monoxide_co": round(random.uniform(500, 800), 1),
                "carbon_dioxide_co2": round(random.uniform(5000, 8000), 1),
                "tdcg": round(random.uniform(1000, 2000), 1)
            }
    elif test_type == "PD":
        if is_good:
            return {
                "pd_level_max": round(random.uniform(50, 200), 1),
                "pd_level_avg": round(random.uniform(20, 100), 1),
                "apparent_charge": round(random.uniform(10, 100), 1),
                "repetition_rate": round(random.uniform(10, 50), 1)
            }
        else:
            return {
                "pd_level_max": round(random.uniform(500, 2000), 1),
                "pd_level_avg": round(random.uniform(200, 800), 1),
                "apparent_charge": round(random.uniform(200, 1000), 1),
                "repetition_rate": round(random.uniform(100, 500), 1)
            }
    return {}

# Asset type configurations
ASSET_TYPES = {
    "transformer": {
        "prefix": "TR",
        "names": ["Power Transformer", "Distribution Transformer", "Auto Transformer"],
        "manufacturers": ["ABB", "Siemens", "GE", "Hitachi", "Schneider"],
        "ratings": ["132/33 kV", "33/11 kV", "11/0.4 kV", "220/132 kV"],
        "tests": ["IR", "PI", "DGA"]
    },
    "switchgear": {
        "prefix": "SG",
        "names": ["GIS Bay", "AIS Switchgear", "Ring Main Unit", "Vacuum Circuit Breaker"],
        "manufacturers": ["ABB", "Siemens", "Schneider", "Eaton", "Mitsubishi"],
        "ratings": ["33 kV", "11 kV", "132 kV"],
        "tests": ["IR", "PI", "PD"]
    },
    "motors": {
        "prefix": "MT",
        "names": ["Induction Motor", "Synchronous Motor", "Pump Motor", "Fan Motor"],
        "manufacturers": ["ABB", "WEG", "Siemens", "Toshiba", "Nidec"],
        "ratings": ["500 kW", "250 kW", "100 kW", "50 kW"],
        "tests": ["IR", "PI"]
    },
    "generators": {
        "prefix": "GN",
        "names": ["Diesel Generator", "Gas Turbine Generator", "Emergency Generator"],
        "manufacturers": ["Caterpillar", "Cummins", "MTU", "Perkins"],
        "ratings": ["2 MVA", "1 MVA", "500 kVA", "250 kVA"],
        "tests": ["IR", "PI"]
    },
    "cables": {
        "prefix": "CB",
        "names": ["XLPE Cable", "PILC Cable", "HV Underground Cable"],
        "manufacturers": ["Prysmian", "Nexans", "NKT", "Brugg"],
        "ratings": ["132 kV", "33 kV", "11 kV"],
        "tests": ["IR", "PD"]
    }
}

# ============= INDUSTRY-SPECIFIC CONFIGURATIONS =============

INDUSTRY_CONFIGS = {
    "Power & Utilities": {
        "site_types": ["Substation", "Power Plant", "Distribution Center", "Switching Station"],
        "site_prefix": "Substation",
        "asset_types": {
            "transformer": {
                "prefix": "TR",
                "names": ["Power Transformer", "Distribution Transformer", "Auto Transformer", "Station Service Transformer"],
                "manufacturers": ["ABB", "Siemens", "GE", "Hitachi", "Schneider"],
                "ratings": ["132/33 kV", "33/11 kV", "11/0.4 kV", "220/132 kV"],
                "tests": ["IR", "PI", "DGA"]
            },
            "switchgear": {
                "prefix": "SG",
                "names": ["GIS Bay", "AIS Switchgear", "Ring Main Unit", "Vacuum Circuit Breaker"],
                "manufacturers": ["ABB", "Siemens", "Schneider", "Eaton", "Mitsubishi"],
                "ratings": ["33 kV", "11 kV", "132 kV"],
                "tests": ["IR", "PI", "PD"]
            },
            "motors": {
                "prefix": "MT",
                "names": ["Cooling Fan Motor", "Pump Motor", "Auxiliary Motor"],
                "manufacturers": ["ABB", "WEG", "Siemens", "Toshiba"],
                "ratings": ["500 kW", "250 kW", "100 kW"],
                "tests": ["IR", "PI"]
            },
            "generators": {
                "prefix": "GN",
                "names": ["Emergency Generator", "Standby Generator", "Diesel Generator Set"],
                "manufacturers": ["Caterpillar", "Cummins", "MTU"],
                "ratings": ["2 MVA", "1 MVA", "500 kVA"],
                "tests": ["IR", "PI"]
            },
            "cables": {
                "prefix": "CB",
                "names": ["XLPE Cable", "PILC Cable", "HV Underground Cable"],
                "manufacturers": ["Prysmian", "Nexans", "NKT"],
                "ratings": ["132 kV", "33 kV", "11 kV"],
                "tests": ["IR", "PD"]
            }
        },
        "equipment_prefix": "SS"  # Substation equipment
    },
    "Oil & Gas": {
        "site_types": ["Refinery Unit", "Processing Plant", "Gas Processing Facility", "Tank Farm", "Terminal"],
        "site_prefix": "Plant",
        "asset_types": {
            "compressor": {
                "prefix": "CP",
                "names": ["Gas Compressor", "Refrigeration Compressor", "Booster Compressor", "Reciprocating Compressor", "Centrifugal Compressor"],
                "manufacturers": ["Atlas Copco", "Dresser-Rand", "GE Oil & Gas", "Siemens", "MAN Energy"],
                "ratings": ["5000 HP", "3000 HP", "1500 HP", "750 HP"],
                "tests": ["IR", "PI", "VIB"]
            },
            "pump": {
                "prefix": "PP",
                "names": ["Crude Oil Pump", "Feed Pump", "Reflux Pump", "Transfer Pump", "Injection Pump", "Booster Pump"],
                "manufacturers": ["Flowserve", "Sulzer", "KSB", "Grundfos", "Weir"],
                "ratings": ["1000 GPM", "500 GPM", "250 GPM", "100 GPM"],
                "tests": ["IR", "PI", "VIB"]
            },
            "heat_exchanger": {
                "prefix": "HX",
                "names": ["Shell & Tube Exchanger", "Plate Heat Exchanger", "Air Cooler", "Condenser", "Reboiler", "Preheater"],
                "manufacturers": ["Alfa Laval", "SWEP", "Heatric", "Koch Heat Transfer", "API Heat Transfer"],
                "ratings": ["10 MMBTU/hr", "5 MMBTU/hr", "2 MMBTU/hr"],
                "tests": ["IR", "UT"]
            },
            "reactor": {
                "prefix": "RX",
                "names": ["Catalytic Reactor", "Hydrocracker Reactor", "Reformer Reactor", "Hydrotreater Reactor"],
                "manufacturers": ["UOP", "Axens", "Shell Global Solutions", "Haldor Topsoe"],
                "ratings": ["50000 BPD", "25000 BPD", "10000 BPD"],
                "tests": ["UT", "RT"]
            },
            "vessel": {
                "prefix": "VE",
                "names": ["Separator Vessel", "Flash Drum", "Surge Drum", "Knockout Drum", "Accumulator"],
                "manufacturers": ["Emerson", "Honeywell", "Yokogawa", "ABB"],
                "ratings": ["500 BBL", "250 BBL", "100 BBL"],
                "tests": ["UT", "RT"]
            },
            "column": {
                "prefix": "CL",
                "names": ["Distillation Column", "Fractionator", "Absorber Column", "Stripper Column", "Debutanizer"],
                "manufacturers": ["Koch-Glitsch", "Sulzer Chemtech", "Raschig", "Saint-Gobain"],
                "ratings": ["100 Trays", "50 Trays", "30 Trays"],
                "tests": ["UT", "RT"]
            },
            "motors": {
                "prefix": "MT",
                "names": ["Pump Drive Motor", "Compressor Motor", "Fan Motor", "Agitator Motor"],
                "manufacturers": ["ABB", "WEG", "Siemens", "Toshiba", "Nidec"],
                "ratings": ["2000 HP", "1000 HP", "500 HP", "250 HP"],
                "tests": ["IR", "PI"]
            },
            "generators": {
                "prefix": "GN",
                "names": ["Gas Turbine Generator", "Steam Turbine Generator", "Emergency Generator"],
                "manufacturers": ["GE", "Siemens", "Mitsubishi", "Solar Turbines"],
                "ratings": ["50 MW", "25 MW", "10 MW", "5 MW"],
                "tests": ["IR", "PI"]
            }
        },
        "equipment_prefix": "PU",  # Process Unit equipment
        "process_units": [
            "Crude Distillation Unit (CDU)",
            "Vacuum Distillation Unit (VDU)",
            "Fluid Catalytic Cracker (FCC)",
            "Hydrocracker Unit",
            "Catalytic Reformer",
            "Hydrotreater Unit",
            "Isomerization Unit",
            "Alkylation Unit",
            "Sulfur Recovery Unit",
            "Gas Processing Unit",
            "LPG Recovery Unit",
            "Hydrogen Plant",
            "Utilities Section",
            "Tank Farm",
            "Loading/Unloading Terminal"
        ]
    },
    "Petrochemical": {
        "site_types": ["Process Plant", "Chemical Complex", "Polymer Unit", "Olefins Plant"],
        "site_prefix": "Plant",
        "asset_types": {
            "compressor": {
                "prefix": "CP",
                "names": ["Ethylene Compressor", "Propylene Compressor", "Refrigeration Compressor", "Cracked Gas Compressor"],
                "manufacturers": ["Atlas Copco", "Dresser-Rand", "GE", "MAN"],
                "ratings": ["10000 HP", "5000 HP", "2500 HP"],
                "tests": ["IR", "PI", "VIB"]
            },
            "pump": {
                "prefix": "PP",
                "names": ["Feed Pump", "Reflux Pump", "Quench Pump", "Transfer Pump", "Metering Pump"],
                "manufacturers": ["Flowserve", "Sulzer", "KSB", "Sundyne"],
                "ratings": ["500 GPM", "250 GPM", "100 GPM"],
                "tests": ["IR", "PI", "VIB"]
            },
            "reactor": {
                "prefix": "RX",
                "names": ["Polymerization Reactor", "Cracking Furnace", "Oxidation Reactor", "Hydrogenation Reactor"],
                "manufacturers": ["BASF", "LyondellBasell", "SABIC", "Dow"],
                "ratings": ["100 KTA", "50 KTA", "25 KTA"],
                "tests": ["UT", "RT"]
            },
            "heat_exchanger": {
                "prefix": "HX",
                "names": ["Process Heater", "Quench Exchanger", "Feed/Effluent Exchanger", "Condenser"],
                "manufacturers": ["Alfa Laval", "SWEP", "Heatric"],
                "ratings": ["20 MMBTU/hr", "10 MMBTU/hr", "5 MMBTU/hr"],
                "tests": ["IR", "UT"]
            },
            "column": {
                "prefix": "CL",
                "names": ["Ethylene Splitter", "Propylene Splitter", "Demethanizer", "Depropanizer", "Debutanizer"],
                "manufacturers": ["Koch-Glitsch", "Sulzer Chemtech", "Raschig"],
                "ratings": ["200 Trays", "100 Trays", "50 Trays"],
                "tests": ["UT", "RT"]
            },
            "motors": {
                "prefix": "MT",
                "names": ["Compressor Motor", "Extruder Motor", "Pump Motor", "Agitator Motor"],
                "manufacturers": ["ABB", "Siemens", "WEG", "Toshiba"],
                "ratings": ["5000 HP", "2500 HP", "1000 HP"],
                "tests": ["IR", "PI"]
            }
        },
        "equipment_prefix": "PC",
        "process_units": [
            "Steam Cracker",
            "Ethylene Unit",
            "Propylene Unit",
            "Polyethylene Plant",
            "Polypropylene Plant",
            "Butadiene Unit",
            "Aromatics Complex",
            "Utilities & Offsites"
        ]
    },
    "Mining": {
        "site_types": ["Mine Site", "Processing Plant", "Concentrator", "Smelter"],
        "site_prefix": "Site",
        "asset_types": {
            "crusher": {
                "prefix": "CR",
                "names": ["Primary Crusher", "Secondary Crusher", "Tertiary Crusher", "Cone Crusher", "Jaw Crusher"],
                "manufacturers": ["Metso", "FLSmidth", "Sandvik", "ThyssenKrupp"],
                "ratings": ["5000 TPH", "2500 TPH", "1000 TPH"],
                "tests": ["VIB", "IR"]
            },
            "mill": {
                "prefix": "ML",
                "names": ["SAG Mill", "Ball Mill", "Rod Mill", "Vertical Mill"],
                "manufacturers": ["Metso", "FLSmidth", "Outotec"],
                "ratings": ["20 MW", "10 MW", "5 MW"],
                "tests": ["VIB", "IR"]
            },
            "conveyor": {
                "prefix": "CV",
                "names": ["Overland Conveyor", "Stacker Conveyor", "Reclaimer Conveyor", "Transfer Conveyor"],
                "manufacturers": ["FLSmidth", "Metso", "ThyssenKrupp", "Sandvik"],
                "ratings": ["10000 TPH", "5000 TPH", "2500 TPH"],
                "tests": ["IR", "VIB"]
            },
            "pump": {
                "prefix": "PP",
                "names": ["Slurry Pump", "Tailings Pump", "Process Water Pump", "Dewatering Pump"],
                "manufacturers": ["Weir", "Metso", "KSB", "Flowserve"],
                "ratings": ["5000 GPM", "2500 GPM", "1000 GPM"],
                "tests": ["IR", "PI", "VIB"]
            },
            "motors": {
                "prefix": "MT",
                "names": ["Mill Drive Motor", "Conveyor Motor", "Pump Motor", "Fan Motor"],
                "manufacturers": ["ABB", "Siemens", "WEG", "Toshiba"],
                "ratings": ["15 MW", "10 MW", "5 MW", "2 MW"],
                "tests": ["IR", "PI"]
            },
            "generators": {
                "prefix": "GN",
                "names": ["Mine Power Generator", "Emergency Generator"],
                "manufacturers": ["Caterpillar", "Cummins", "MTU"],
                "ratings": ["5 MW", "2 MW", "1 MW"],
                "tests": ["IR", "PI"]
            }
        },
        "equipment_prefix": "MN",
        "process_units": [
            "Primary Crushing",
            "Secondary Crushing",
            "Grinding Circuit",
            "Flotation Circuit",
            "Thickening & Filtration",
            "Tailings Management",
            "Utilities & Services"
        ]
    },
    "Manufacturing": {
        "site_types": ["Manufacturing Plant", "Assembly Plant", "Production Facility", "Factory"],
        "site_prefix": "Plant",
        "asset_types": {
            "motors": {
                "prefix": "MT",
                "names": ["Production Line Motor", "Conveyor Motor", "Press Motor", "Compressor Motor"],
                "manufacturers": ["ABB", "Siemens", "WEG", "Toshiba", "Nidec"],
                "ratings": ["500 kW", "250 kW", "100 kW", "50 kW"],
                "tests": ["IR", "PI"]
            },
            "compressor": {
                "prefix": "CP",
                "names": ["Air Compressor", "Process Compressor", "Refrigeration Compressor"],
                "manufacturers": ["Atlas Copco", "Ingersoll Rand", "Kaeser", "Sullair"],
                "ratings": ["500 HP", "250 HP", "100 HP"],
                "tests": ["IR", "VIB"]
            },
            "pump": {
                "prefix": "PP",
                "names": ["Coolant Pump", "Hydraulic Pump", "Process Pump", "Transfer Pump"],
                "manufacturers": ["Grundfos", "KSB", "Flowserve", "Sulzer"],
                "ratings": ["100 GPM", "50 GPM", "25 GPM"],
                "tests": ["IR", "VIB"]
            },
            "transformer": {
                "prefix": "TR",
                "names": ["Distribution Transformer", "Rectifier Transformer"],
                "manufacturers": ["ABB", "Siemens", "Schneider"],
                "ratings": ["2500 kVA", "1000 kVA", "500 kVA"],
                "tests": ["IR", "PI", "DGA"]
            },
            "switchgear": {
                "prefix": "SG",
                "names": ["MCC Panel", "Motor Starter", "Distribution Board"],
                "manufacturers": ["ABB", "Siemens", "Schneider", "Eaton"],
                "ratings": ["480V", "400V", "230V"],
                "tests": ["IR", "PI"]
            }
        },
        "equipment_prefix": "MF"
    },
    "Renewable Energy": {
        "site_types": ["Wind Farm", "Solar Park", "Battery Storage Facility", "Hybrid Plant"],
        "site_prefix": "Site",
        "asset_types": {
            "wind_turbine": {
                "prefix": "WT",
                "names": ["Onshore Wind Turbine", "Offshore Wind Turbine"],
                "manufacturers": ["Vestas", "Siemens Gamesa", "GE Renewable", "Nordex"],
                "ratings": ["5 MW", "3 MW", "2 MW"],
                "tests": ["IR", "PI", "VIB"]
            },
            "inverter": {
                "prefix": "INV",
                "names": ["Central Inverter", "String Inverter", "Battery Inverter"],
                "manufacturers": ["SMA", "ABB", "Huawei", "Sungrow"],
                "ratings": ["3 MW", "1 MW", "500 kW"],
                "tests": ["IR", "TH"]
            },
            "transformer": {
                "prefix": "TR",
                "names": ["Step-up Transformer", "Pad Mount Transformer", "Substation Transformer"],
                "manufacturers": ["ABB", "Siemens", "GE", "Schneider"],
                "ratings": ["132/33 kV", "33/0.69 kV", "33/0.4 kV"],
                "tests": ["IR", "PI", "DGA"]
            },
            "battery": {
                "prefix": "BT",
                "names": ["Li-ion Battery Module", "Battery Container", "Energy Storage System"],
                "manufacturers": ["Tesla", "BYD", "Samsung SDI", "LG Chem"],
                "ratings": ["5 MWh", "2 MWh", "1 MWh"],
                "tests": ["IR", "TH"]
            },
            "switchgear": {
                "prefix": "SG",
                "names": ["MV Switchgear", "LV Switchgear", "Ring Main Unit"],
                "manufacturers": ["ABB", "Siemens", "Schneider"],
                "ratings": ["33 kV", "11 kV", "0.69 kV"],
                "tests": ["IR", "PI"]
            }
        },
        "equipment_prefix": "RE"
    },
    "General Industrial": {
        "site_types": ["Industrial Facility", "Plant", "Production Site"],
        "site_prefix": "Site",
        "asset_types": ASSET_TYPES,  # Use default asset types
        "equipment_prefix": "GI"
    }
}

# Function to get industry config with fallback
def get_industry_config(industry: str) -> dict:
    """Get industry-specific configuration with fallback to General Industrial"""
    return INDUSTRY_CONFIGS.get(industry, INDUSTRY_CONFIGS["General Industrial"])

# ============= LLM PARSING =============

async def parse_demo_prompt(prompt: str) -> dict:
    """Use LLM to parse natural language prompt into structured parameters"""
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="LLM API key not configured")
    
    system_message = """You are a demo data configuration parser. Extract structured parameters from user prompts about creating demo companies.

Return a JSON object with these fields:
- company_name: string (extracted or generated company name)
- company_code: string (3-5 letter uppercase code derived from company name)
- industry: string (one of: "Power & Utilities", "Manufacturing", "Oil & Gas", "Mining", "Petrochemical", "Renewable Energy", "General Industrial")
- geographical_area: string (country or region name, e.g., "Saudi Arabia", "UAE", "India", "USA")
- regions: array of objects with {key: string, name: string, cities: array of strings} - create 1-4 regions based on geographical area
- total_sites: integer (number of sites/substations to create, default 10)
- modules: object with boolean flags:
  - asset_performance: boolean (offline testing, asset health tracking)
  - online_monitoring: boolean (real-time sensor data, substations)
  - production_testing: boolean (factory testing)
  
Rules:
1. If company name not specified, generate an appropriate one based on industry
2. Distribute sites evenly across regions
3. Default to enabling asset_performance and online_monitoring unless user specifies otherwise
4. For geographical areas, use realistic city names from that region
5. Always return valid JSON only, no explanations"""

    chat = LlmChat(
        api_key=api_key,
        session_id=f"demo-parser-{uuid.uuid4().hex[:8]}",
        system_message=system_message
    ).with_model("openai", "gpt-4o")
    
    user_message = UserMessage(text=f"Parse this demo company request: {prompt}")
    
    response = await chat.send_message(user_message)
    
    # Parse JSON from response
    import json
    try:
        # Clean response - remove markdown code blocks if present
        clean_response = response.strip()
        if clean_response.startswith("```"):
            clean_response = clean_response.split("```")[1]
            if clean_response.startswith("json"):
                clean_response = clean_response[4:]
        clean_response = clean_response.strip()
        
        params = json.loads(clean_response)
        return params
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse LLM response: {str(e)}")

# ============= DATA GENERATION =============

async def generate_demo_data(params: dict, user_info: dict) -> dict:
    """Generate complete demo company with all data"""
    
    company_id = f"COMP-{uuid.uuid4().hex[:8].upper()}"
    company_name = params.get("company_name", "Demo Company")
    company_code = params.get("company_code", company_name[:3].upper())
    industry = params.get("industry", "Power & Utilities")
    
    modules = params.get("modules", {})
    enable_asset_performance = modules.get("asset_performance", True)
    enable_online_monitoring = modules.get("online_monitoring", True)
    enable_production = modules.get("production_testing", False)
    
    regions = params.get("regions", [
        {"key": "main", "name": "Main Region", "cities": ["City 1", "City 2", "City 3"]}
    ])
    
    total_sites = params.get("total_sites", 10)
    sites_per_region = max(1, total_sites // len(regions))
    
    # Track created data
    summary = {
        "sites": 0,
        "assets": 0,
        "test_records": 0,
        "substations": 0,
        "equipment": 0,
        "cross_module_links": 0
    }
    
    # 1. Create Company
    company = {
        "company_id": company_id,
        "company_name": company_name,
        "company_code": company_code,
        "industry": industry,
        "contact_email": f"contact@{company_code.lower()}-demo.com",
        "subscription": {
            "plan": "enterprise",
            "modules": {
                "asset_management": {"enabled": enable_asset_performance, "tier": "enterprise"},
                "online_monitoring": {"enabled": enable_online_monitoring, "tier": "enterprise"},
                "production_testing": {"enabled": enable_production, "tier": "enterprise"}
            },
            "status": "active"
        },
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
        "source": "demo_generator",
        "generated_by": user_info.get("user_name", "Unknown")
    }
    await db.companies.insert_one(company)
    
    # 2. Create Admin User
    admin_username = f"{company_code}Admin"
    admin_password = "Admin@123"
    
    admin_user = {
        "user_id": generate_id("USER"),
        "username": admin_username,
        "hashed_password": hash_password(admin_password),
        "email": f"admin@{company_code.lower()}-demo.com",
        "full_name": f"{company_name} Administrator",
        "role": "admin",
        "company_id": company_id,
        "company_name": company_name,
        "designation": "System Administrator",
        "is_active": True,
        "regions": [r["key"] for r in regions],
        "site_access": [],
        "created_at": datetime.now(timezone.utc),
        "source": "demo_generator"
    }
    await db.users.insert_one(admin_user)
    
    # 3. Generate Sites, Assets, Substations, Equipment per Region
    site_counter = 0
    city_site_counters = {}
    
    # Get industry-specific configuration
    industry_config = get_industry_config(industry)
    industry_asset_types = industry_config.get("asset_types", ASSET_TYPES)
    site_prefix = industry_config.get("site_prefix", "Site")
    process_units = industry_config.get("process_units", [])
    equipment_prefix = industry_config.get("equipment_prefix", "EQ")
    
    for region in regions:
        region_key = region["key"]
        region_name = region["name"]
        cities = region.get("cities", ["City 1"])
        
        for i in range(sites_per_region):
            site_counter += 1
            city = cities[i % len(cities)]
            
            # Ensure unique site names per city
            if city not in city_site_counters:
                city_site_counters[city] = 0
            city_site_counters[city] += 1
            
            site_id = generate_id("SITE")
            
            # Generate industry-specific site name
            if industry in ["Oil & Gas", "Petrochemical"] and process_units:
                # Use process unit names for Oil & Gas and Petrochemical
                process_unit = process_units[(site_counter - 1) % len(process_units)]
                site_name = f"{city} {process_unit}"
            elif industry == "Mining":
                site_types = ["Mine Site", "Concentrator", "Processing Plant"]
                site_type = site_types[(site_counter - 1) % len(site_types)]
                site_name = f"{city} {site_type} {city_site_counters[city]}"
            elif industry == "Renewable Energy":
                site_types = ["Wind Farm", "Solar Park", "Battery Storage"]
                site_type = site_types[(site_counter - 1) % len(site_types)]
                site_name = f"{city} {site_type} {city_site_counters[city]}"
            elif industry == "Manufacturing":
                site_name = f"{city} Manufacturing Plant {city_site_counters[city]}"
            else:
                # Default for Power & Utilities and others
                site_name = f"{city} {site_prefix} {city_site_counters[city]}"
            
            # Determine asset counts based on industry
            asset_type_keys = list(industry_asset_types.keys())
            asset_counts = {}
            total_assets = 0
            
            for asset_type in asset_type_keys:
                if asset_type in ["transformer", "switchgear"]:
                    count = random.randint(2, 4)
                elif asset_type in ["motors", "pump", "compressor"]:
                    count = random.randint(2, 5)
                elif asset_type in ["generators", "reactor", "column", "vessel"]:
                    count = random.randint(1, 3)
                elif asset_type in ["heat_exchanger", "crusher", "mill", "conveyor"]:
                    count = random.randint(2, 4)
                else:
                    count = random.randint(1, 3)
                asset_counts[asset_type] = count
                total_assets += count
            
            if enable_asset_performance:
                # Create Site with industry-specific asset breakdown
                site = {
                    "site_id": site_id,
                    "company_id": company_id,
                    "site_name": site_name,
                    "location": f"{city}, {region_name}",
                    "region": region_key,
                    "region_name": region_name,
                    "industry": industry,
                    "status": random.choice(["operational", "operational", "operational", "maintenance"]),
                    "total_assets": total_assets,
                    "health_score": random.randint(70, 98),
                    "critical_alerts": random.randint(0, 2),
                    "warning_alerts": random.randint(0, 5),
                    "asset_breakdown": asset_counts,
                    "created_at": datetime.now(timezone.utc),
                    "source": "demo_generator"
                }
                
                # Add industry-specific fields
                if industry == "Power & Utilities":
                    site["voltage_level"] = random.choice(["132 kV", "33 kV", "11 kV"])
                elif industry in ["Oil & Gas", "Petrochemical"]:
                    site["process_type"] = process_unit if process_units else "General Processing"
                    site["capacity"] = random.choice(["50,000 BPD", "25,000 BPD", "100,000 BPD"])
                elif industry == "Mining":
                    site["ore_type"] = random.choice(["Copper", "Gold", "Iron Ore", "Coal"])
                    site["capacity"] = random.choice(["10,000 TPD", "50,000 TPD", "100,000 TPD"])
                elif industry == "Renewable Energy":
                    site["capacity"] = random.choice(["100 MW", "50 MW", "200 MW"])
                
                await db.sites.insert_one(site)
                summary["sites"] += 1
            
            # Create Substation/Facility for Online Monitoring (industry-appropriate naming)
            substation_id = None
            
            # Generate industry-appropriate code prefix
            if industry in ["Oil & Gas", "Petrochemical"]:
                facility_code = f"PU-{company_code}-{site_counter:03d}"  # Process Unit
            elif industry == "Mining":
                facility_code = f"MN-{company_code}-{site_counter:03d}"  # Mine
            elif industry == "Renewable Energy":
                facility_code = f"RE-{company_code}-{site_counter:03d}"  # Renewable Energy
            elif industry == "Manufacturing":
                facility_code = f"MF-{company_code}-{site_counter:03d}"  # Manufacturing
            else:
                facility_code = f"SS-{company_code}-{site_counter:03d}"  # Substation
            
            substation_code = facility_code
            
            if enable_online_monitoring:
                substation = {
                    "substation_id": generate_id("SUB"),
                    "name": site_name,
                    "code": substation_code,
                    "region": region_key,
                    "region_name": region_name,
                    "industry": industry,
                    "latitude": round(random.uniform(20.0, 30.0), 4),
                    "longitude": round(random.uniform(40.0, 55.0), 4),
                    "address": f"{city}, {region_name}",
                    "tenant_id": company_id,
                    "risk_score": random.randint(10, 40),
                    "equipment_count": 0,
                    "status": "active",
                    "created_at": datetime.now(timezone.utc),
                    "source": "demo_generator"
                }
                
                # Add industry-specific fields
                if industry == "Power & Utilities":
                    substation["voltage_level"] = random.choice(["132 kV", "33 kV", "11 kV"])
                elif industry in ["Oil & Gas", "Petrochemical"]:
                    substation["process_type"] = process_unit if process_units else "General"
                    substation["capacity"] = random.choice(["50,000 BPD", "25,000 BPD", "100,000 BPD"])
                elif industry == "Mining":
                    substation["ore_type"] = random.choice(["Copper", "Gold", "Iron Ore"])
                    substation["throughput"] = random.choice(["10,000 TPD", "50,000 TPD"])
                elif industry == "Renewable Energy":
                    substation["capacity"] = random.choice(["100 MW", "50 MW", "200 MW"])
                
                await db.mon_substations.insert_one(substation)
                substation_id = substation["substation_id"]
                summary["substations"] += 1
            
            # Create Assets and Equipment using industry-specific configurations
            equipment_count = 0
            for asset_type, count in asset_counts.items():
                type_config = industry_asset_types.get(asset_type, ASSET_TYPES.get(asset_type, ASSET_TYPES.get("transformer")))
                
                for j in range(count):
                    asset_id = generate_id(f"AST-{type_config['prefix']}")
                    asset_name = f"{random.choice(type_config['names'])} {j+1}"
                    
                    if enable_asset_performance:
                        # Create Asset
                        asset = {
                            "asset_id": asset_id,
                            "company_id": company_id,
                            "site_id": site_id,
                            "site_ids": [site_id],
                            "asset_name": asset_name,
                            "asset_type": asset_type,
                            "manufacturer": random.choice(type_config["manufacturers"]),
                            "model": f"Model-{random.randint(100, 999)}",
                            "serial_number": f"SN-{uuid.uuid4().hex[:10].upper()}",
                            "installation_date": random_date(2015, 2023),
                            "rated_capacity": random.choice(type_config["ratings"]),
                            "status": random.choice(["operational", "operational", "operational", "maintenance"]),
                            "health_score": random.randint(65, 98),
                            "applicable_tests": type_config["tests"],
                            "industry": industry,
                            "created_at": datetime.now(timezone.utc),
                            "source": "demo_generator"
                        }
                        await db.assets.insert_one(asset)
                        summary["assets"] += 1
                        
                        # Create Test Records
                        for test_type in type_config["tests"]:
                            num_tests = random.randint(3, 5)
                            test_dates = sorted([random_date(2024, 2026) for _ in range(num_tests)])
                            
                            for k, test_date in enumerate(test_dates):
                                is_good = random.random() > 0.15
                                status = "Passed" if is_good else random.choice(["Warning", "Failed"])
                                
                                test_record = {
                                    "record_id": generate_id("REC"),
                                    "asset_id": asset_id,
                                    "test_code": f"{test_type}-{test_date.replace('-', '')}-{k+1:03d}",
                                    "test_type": test_type,
                                    "test_name": {
                                        "IR": "Insulation Resistance Test",
                                        "PI": "Polarization Index Test",
                                        "DGA": "Dissolved Gas Analysis",
                                        "PD": "Partial Discharge Test",
                                        "VIB": "Vibration Analysis",
                                        "UT": "Ultrasonic Testing",
                                        "RT": "Radiographic Testing",
                                        "TH": "Thermography"
                                    }.get(test_type, test_type),
                                    "test_date": test_date,
                                    "status": status,
                                    "tested_by": random.choice(["John Smith", "Ahmed Hassan", "Mike Chen", "Sarah Johnson"]),
                                    "parameters": generate_test_parameters(test_type, is_good),
                                    "notes": f"Routine {test_type} test - {status}",
                                    "created_at": datetime.now(timezone.utc),
                                    "source": "demo_generator"
                                }
                                await db.test_records.insert_one(test_record)
                                summary["test_records"] += 1
                    
                    if enable_online_monitoring and substation_id:
                        # Create Equipment with industry-specific type mapping
                        equipment_code = f"{equipment_prefix}-{substation_code}-{equipment_count+1:03d}"
                        
                        # Map asset types to equipment types based on industry
                        equipment_type_mapping = {
                            "transformer": "Transformer",
                            "switchgear": "Circuit Breaker",
                            "motors": "Motor",
                            "generators": "Generator",
                            "cables": "Cable",
                            "compressor": "Compressor",
                            "pump": "Pump",
                            "heat_exchanger": "Heat Exchanger",
                            "reactor": "Reactor",
                            "vessel": "Vessel",
                            "column": "Column",
                            "crusher": "Crusher",
                            "mill": "Mill",
                            "conveyor": "Conveyor",
                            "wind_turbine": "Wind Turbine",
                            "inverter": "Inverter",
                            "battery": "Battery Storage"
                        }
                        equipment_type = equipment_type_mapping.get(asset_type, asset_type.title())
                        
                        equipment = {
                            "equipment_id": generate_id("EQP"),
                            "substation_id": substation_id,
                            "substation_code": substation_code,
                            "equipment_type": equipment_type,
                            "name": asset_name,
                            "code": equipment_code,
                            "rating": random.choice(type_config["ratings"]),
                            "manufacturer": random.choice(type_config["manufacturers"]),
                            "installation_date": random_date(2015, 2023),
                            "health_status": random.choice(["healthy", "healthy", "healthy", "warning"]),
                            "risk_score": random.randint(5, 35),
                            "tenant_id": company_id,
                            "linked_asset_id": asset_id if enable_asset_performance else None,
                            "created_at": datetime.now(timezone.utc),
                            "source": "demo_generator"
                        }
                        await db.mon_equipment.insert_one(equipment)
                        equipment_count += 1
                        summary["equipment"] += 1
                        
                        # Create Cross-Module Link
                        if enable_asset_performance:
                            cross_link = {
                                "link_id": generate_id("LINK"),
                                "equipment_code": equipment_code,
                                "equipment_id": equipment["equipment_id"],
                                "linked_asset_id": asset_id,
                                "company_id": company_id,
                                "created_at": datetime.now(timezone.utc),
                                "source": "demo_generator"
                            }
                            await db.cross_module_links.insert_one(cross_link)
                            summary["cross_module_links"] += 1
            
            # Update substation equipment count
            if enable_online_monitoring and substation_id:
                await db.mon_substations.update_one(
                    {"substation_id": substation_id},
                    {"$set": {"equipment_count": equipment_count}}
                )
    
    return {
        "company_id": company_id,
        "company_name": company_name,
        "company_code": company_code,
        "admin_username": admin_username,
        "admin_password": admin_password,
        "summary": summary,
        "modules_enabled": {
            "asset_performance": enable_asset_performance,
            "online_monitoring": enable_online_monitoring,
            "production_testing": enable_production
        },
        "regions": [r["name"] for r in regions]
    }

# ============= API ENDPOINTS =============

@router.post("/generate-demo-company")
async def generate_demo_company(request: Request, body: DemoGeneratorRequest):
    """
    Generate a demo company with realistic data based on natural language prompt.
    Master Admin only.
    
    Example prompts:
    - "Create a power utility company in Saudi Arabia with 15 substations"
    - "Small manufacturing plant in India with 5 sites, only offline testing"
    - "Oil & Gas company in UAE with 20 sites, all modules enabled"
    """
    # Check if user is master admin
    user_role = request.headers.get("x-user-role", "")
    if user_role != "master":
        raise HTTPException(status_code=403, detail="Only master administrators can generate demo companies")
    
    user_info = {
        "user_id": request.headers.get("x-user-id", "unknown"),
        "user_name": request.headers.get("x-user-name", "Unknown User"),
        "role": user_role
    }
    
    try:
        # Parse prompt with LLM
        params = await parse_demo_prompt(body.prompt)
        
        # Generate demo data
        result = await generate_demo_data(params, user_info)
        
        # Create audit log
        audit_log = {
            "audit_id": generate_id("AUDIT"),
            "action": "DEMO_COMPANY_GENERATED",
            "entity_type": "company",
            "entity_id": result["company_id"],
            "entity_name": result["company_name"],
            "performed_by": user_info,
            "prompt": body.prompt,
            "data_created": result["summary"],
            "timestamp": datetime.now(timezone.utc)
        }
        await db.audit_logs.insert_one(audit_log)
        
        return {
            "success": True,
            "company_id": result["company_id"],
            "company_name": result["company_name"],
            "admin_username": result["admin_username"],
            "admin_password": result["admin_password"],
            "summary": result["summary"],
            "modules_enabled": result["modules_enabled"],
            "regions": result["regions"],
            "message": f"Demo company '{result['company_name']}' created successfully!"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate demo company: {str(e)}")


@router.get("/demo-generator/examples")
async def get_demo_examples():
    """Get example prompts for the demo generator"""
    return {
        "examples": [
            {
                "title": "Power Utility - Full",
                "prompt": "Create a power utility company called 'National Grid Corp' in Saudi Arabia with 20 substations across 4 regions (Central, Eastern, Western, Southern). Enable Asset Performance and Online Monitoring modules.",
                "description": "Complete power utility setup with transformers, switchgear, and regional distribution"
            },
            {
                "title": "Small Manufacturer",
                "prompt": "Create a small manufacturing company 'Precision Parts Ltd' in India with 5 sites. Only enable Asset Performance module for offline testing.",
                "description": "Simple setup with motors, compressors, pumps for offline asset testing"
            },
            {
                "title": "Oil & Gas Refinery",
                "prompt": "Create an oil and gas refinery company 'PetroGulf Refining' in UAE with 12 process units across 3 regions. Include CDU, FCC, Hydrocracker, and other typical refinery units. Enable Asset Performance and Online Monitoring modules.",
                "description": "Full-featured refinery with compressors, pumps, heat exchangers, reactors, columns, and vessels"
            },
            {
                "title": "Petrochemical Plant",
                "prompt": "Create a petrochemical company 'Arabian Petrochemicals' in Saudi Arabia with 8 process units. Include ethylene cracker, polyethylene, and polypropylene plants. Enable all modules.",
                "description": "Petrochemical complex with compressors, reactors, columns, and specialized equipment"
            },
            {
                "title": "Renewable Energy",
                "prompt": "Create a renewable energy company 'GreenPower Solutions' in Germany with 10 wind farm sites across 2 regions. Enable Online Monitoring for real-time sensor data.",
                "description": "Wind turbines, inverters, transformers, and battery storage systems"
            },
            {
                "title": "Mining Operations",
                "prompt": "Create a mining company 'Atlas Mining Corp' in Australia with 8 sites including mine, concentrator, and processing facilities. Enable Asset Performance for equipment health tracking.",
                "description": "Heavy equipment: crushers, mills, conveyors, pumps, and drive motors"
            }
        ],
        "industries": [
            "Power & Utilities",
            "Oil & Gas",
            "Petrochemical",
            "Manufacturing",
            "Renewable Energy",
            "Mining",
            "General Industrial"
        ],
        "note": "Default admin password for all generated companies: Admin@123"
    }
