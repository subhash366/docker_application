"""
Master Parameter Library for Asset Types
Provides suggestions for test parameters and nameplate fields
"""

PARAMETER_LIBRARY = {
    "transformer": {
        "test_parameters": [
            {"name": "Winding Resistance", "limit": "As per nameplate", "unit": "Ω"},
            {"name": "Insulation Resistance", "limit": "> 1000", "unit": "MΩ"},
            {"name": "Turns Ratio", "limit": "Within ±0.5%", "unit": "Ratio"},
            {"name": "Oil BDV (Breakdown Voltage)", "limit": "> 30", "unit": "kV"},
            {"name": "Tan Delta", "limit": "< 0.5", "unit": "%"},
            {"name": "Magnetizing Current", "limit": "< 2%", "unit": "A"},
            {"name": "No Load Current", "limit": "As per nameplate", "unit": "A"},
            {"name": "Load Loss", "limit": "As per nameplate", "unit": "W"},
            {"name": "No Load Loss", "limit": "As per nameplate", "unit": "W"},
            {"name": "Vector Group Verification", "limit": "Dyn11 / Yy0", "unit": "-"},
            {"name": "Oil Level", "limit": "Within range", "unit": "-"},
            {"name": "Buchholz Relay Operation", "limit": "Functional", "unit": "-"},
            {"name": "Temperature Indicator", "limit": "Functional", "unit": "°C"},
        ],
        "nameplate_fields": [
            {"name": "Rated Power", "example": "1000", "unit": "kVA"},
            {"name": "Voltage Ratio", "example": "33/11", "unit": "kV"},
            {"name": "Frequency", "example": "50", "unit": "Hz"},
            {"name": "Cooling Type", "example": "ONAN", "unit": "-"},
            {"name": "Vector Group", "example": "Dyn11", "unit": "-"},
            {"name": "Year of Manufacturing", "example": "2020", "unit": "-"},
            {"name": "Impedance", "example": "6.5", "unit": "%"},
            {"name": "Oil Capacity", "example": "1500", "unit": "Liters"},
            {"name": "Tap Range", "example": "±5%", "unit": "-"},
            {"name": "BIL (Basic Insulation Level)", "example": "170", "unit": "kV"},
        ],
        "equipment": [
            "Transformer Turns Ratio Meter",
            "Insulation Resistance Tester (Megger)",
            "Winding Resistance Tester",
            "Oil BDV Test Kit",
            "Tan Delta Test Set",
            "Digital Multimeter",
            "Thermometer",
        ],
        "standards": [
            "IEC 60076 - Power Transformers",
            "IS 2026 - Power Transformers",
            "IEEE C57.12.00 - General Requirements",
            "IEC 60156 - Insulating Liquids",
        ],
        "safety": [
            "Ensure transformer is de-energized and isolated",
            "Verify zero voltage with approved voltage detector",
            "Apply earthing at all incoming feeders",
            "Display 'Men at Work' signage",
            "Wear appropriate PPE (gloves, safety shoes, helmet)",
            "Maintain safe distance from live parts",
        ]
    },
    "switchgear": {
        "test_parameters": [
            {"name": "Contact Resistance", "limit": "< 100", "unit": "µΩ"},
            {"name": "Insulation Resistance", "limit": "> 1000", "unit": "MΩ"},
            {"name": "Circuit Breaker Trip Time", "limit": "30-50", "unit": "ms"},
            {"name": "Closing Time", "limit": "< 100", "unit": "ms"},
            {"name": "Vacuum Level (VCB)", "limit": "> 10⁻⁴", "unit": "mbar"},
            {"name": "SF6 Gas Pressure", "limit": "As per nameplate", "unit": "bar"},
            {"name": "Relay Coordination", "limit": "As per setting", "unit": "-"},
            {"name": "CT Ratio Verification", "limit": "Within ±1%", "unit": "Ratio"},
            {"name": "PT Ratio Verification", "limit": "Within ±1%", "unit": "Ratio"},
            {"name": "Control Circuit Voltage", "limit": "110/220", "unit": "V"},
            {"name": "Auxiliary Contact Functionality", "limit": "Operational", "unit": "-"},
            {"name": "Interlock Testing", "limit": "Functional", "unit": "-"},
        ],
        "nameplate_fields": [
            {"name": "Rated Current", "example": "630", "unit": "A"},
            {"name": "Rated Voltage", "example": "11", "unit": "kV"},
            {"name": "Breaking Capacity", "example": "25", "unit": "kA"},
            {"name": "Frequency", "example": "50", "unit": "Hz"},
            {"name": "Type", "example": "VCB/ACB/SF6", "unit": "-"},
            {"name": "Make", "example": "Schneider/ABB/Siemens", "unit": "-"},
            {"name": "Control Voltage", "example": "110", "unit": "V"},
            {"name": "Year of Manufacturing", "example": "2021", "unit": "-"},
            {"name": "IP Rating", "example": "IP54", "unit": "-"},
        ],
        "equipment": [
            "Circuit Breaker Analyzer",
            "Contact Resistance Tester",
            "Insulation Resistance Tester",
            "Relay Test Set",
            "SF6 Gas Leak Detector",
            "Vacuum Level Tester",
            "Digital Multimeter",
        ],
        "standards": [
            "IEC 62271 - High Voltage Switchgear",
            "IS 13118 - Switchgear and Controlgear",
            "IEEE C37.04 - Switchgear Ratings",
            "IEC 60694 - Common Specifications",
        ],
        "safety": [
            "Ensure switchgear is de-energized",
            "Verify absence of voltage before testing",
            "Use proper earthing procedures",
            "Maintain safe clearance from live parts",
            "Wear insulated gloves and safety gear",
            "Do not bypass interlocks",
        ]
    },
    "motor": {
        "test_parameters": [
            {"name": "Winding Resistance", "limit": "As per nameplate", "unit": "Ω"},
            {"name": "Insulation Resistance", "limit": "> 100", "unit": "MΩ"},
            {"name": "Polarization Index (PI)", "limit": "> 2.0", "unit": "-"},
            {"name": "Vibration Level", "limit": "< 4.5", "unit": "mm/s"},
            {"name": "Bearing Temperature", "limit": "< 80", "unit": "°C"},
            {"name": "Winding Temperature", "limit": "< 100", "unit": "°C"},
            {"name": "No Load Current", "limit": "30-40% of rated", "unit": "A"},
            {"name": "Running Current", "limit": "As per nameplate", "unit": "A"},
            {"name": "Speed", "limit": "As per nameplate", "unit": "RPM"},
            {"name": "Power Factor", "limit": "> 0.85", "unit": "-"},
            {"name": "Noise Level", "limit": "< 85", "unit": "dB"},
            {"name": "Earth Continuity", "limit": "< 0.5", "unit": "Ω"},
        ],
        "nameplate_fields": [
            {"name": "Rated Power", "example": "75", "unit": "kW"},
            {"name": "Rated Voltage", "example": "415", "unit": "V"},
            {"name": "Rated Current", "example": "140", "unit": "A"},
            {"name": "Frequency", "example": "50", "unit": "Hz"},
            {"name": "Speed", "example": "1500", "unit": "RPM"},
            {"name": "Power Factor", "example": "0.85", "unit": "-"},
            {"name": "Efficiency", "example": "94", "unit": "%"},
            {"name": "Connection Type", "example": "Star/Delta", "unit": "-"},
            {"name": "Duty Cycle", "example": "S1 (Continuous)", "unit": "-"},
            {"name": "Frame Size", "example": "280M", "unit": "-"},
            {"name": "Year of Manufacturing", "example": "2019", "unit": "-"},
            {"name": "IP Rating", "example": "IP55", "unit": "-"},
        ],
        "equipment": [
            "Insulation Resistance Tester (Megger)",
            "Vibration Analyzer",
            "Infrared Thermometer",
            "Digital Clamp Meter",
            "Tachometer",
            "Power Quality Analyzer",
            "Sound Level Meter",
        ],
        "standards": [
            "IEC 60034 - Rotating Electrical Machines",
            "IS 325 - Three Phase Induction Motors",
            "NEMA MG 1 - Motors and Generators",
            "ISO 10816 - Vibration Standards",
        ],
        "safety": [
            "Ensure motor is isolated and locked out",
            "Verify zero voltage before testing",
            "Discharge capacitors if present",
            "Ensure proper ventilation during testing",
            "Wear appropriate PPE",
            "Keep clear of rotating parts during run tests",
        ]
    }
}


def get_suggestions_for_asset_type(asset_type_name: str):
    """
    Get nameplate field suggestions for a given asset type
    Returns only nameplate_fields for Asset Type creation
    """
    asset_type_key = asset_type_name.lower()
    
    # Try to match the asset type
    for key in PARAMETER_LIBRARY.keys():
        if key in asset_type_key or asset_type_key in key:
            return {
                "nameplate_fields": PARAMETER_LIBRARY[key]["nameplate_fields"]
            }
    
    # Return empty structure if no match
    return {
        "nameplate_fields": []
    }


def get_suggestions_for_test_template(asset_type_name: str):
    """
    Get test-related suggestions for Test Template creation
    Returns parameters, equipment, standards, and safety for testing
    """
    asset_type_key = asset_type_name.lower()
    
    # Try to match the asset type
    for key in PARAMETER_LIBRARY.keys():
        if key in asset_type_key or asset_type_key in key:
            return {
                "test_parameters": PARAMETER_LIBRARY[key]["test_parameters"],
                "equipment": PARAMETER_LIBRARY[key]["equipment"],
                "standards": PARAMETER_LIBRARY[key]["standards"],
                "safety": PARAMETER_LIBRARY[key]["safety"]
            }
    
    # Return empty structure if no match
    return {
        "test_parameters": [],
        "equipment": [],
        "standards": [],
        "safety": []
    }


def get_default_suggestions():
    """
    Get default/common suggestions that apply across all asset types.
    Useful when creating a test template before selecting an asset type.
    """
    # Common test parameters used across different equipment types
    common_parameters = [
        {"name": "Insulation Resistance", "limit": "> 1000", "unit": "MΩ"},
        {"name": "Voltage", "limit": "As per rating", "unit": "kV"},
        {"name": "Current", "limit": "As per rating", "unit": "A"},
        {"name": "Temperature", "limit": "< 65°C rise", "unit": "°C"},
        {"name": "Power Factor", "limit": "0.8 - 1.0", "unit": "-"},
        {"name": "Earth Resistance", "limit": "< 1", "unit": "Ω"},
        {"name": "Continuity Test", "limit": "< 0.5", "unit": "Ω"},
        {"name": "Frequency", "limit": "50 ± 0.5", "unit": "Hz"},
        {"name": "THD (Total Harmonic Distortion)", "limit": "< 5%", "unit": "%"},
        {"name": "Vibration Level", "limit": "< 2.5", "unit": "mm/s"},
        {"name": "Noise Level", "limit": "< 85", "unit": "dB"},
        {"name": "Oil Level", "limit": "Within marks", "unit": "-"},
        {"name": "Visual Inspection", "limit": "No defects", "unit": "-"},
    ]
    
    # Common equipment used in electrical testing
    common_equipment = [
        "Digital Multimeter",
        "Insulation Resistance Tester (Megger)",
        "Clamp Meter",
        "Earth Tester",
        "Power Quality Analyzer",
        "Infrared Thermometer",
        "Thermal Imaging Camera",
        "Phase Rotation Meter",
        "Voltage Detector",
        "Current Transformer",
        "Partial Discharge Detector",
        "Oscilloscope",
    ]
    
    # Common standards for electrical testing
    common_standards = [
        "IEC 60060 - High Voltage Test Techniques",
        "IEC 62271 - High Voltage Switchgear",
        "IEEE 43 - Testing Insulation Resistance",
        "IEEE 81 - Measuring Earth Resistance",
        "IS 732 - Code of Practice for Electrical Wiring",
        "IS 3043 - Earthing Code of Practice",
        "NFPA 70E - Electrical Safety",
        "OSHA 29 CFR 1910.269 - Electric Power Standards",
    ]
    
    # Common safety precautions for electrical work
    common_safety = [
        "Ensure equipment is de-energized and isolated before testing",
        "Verify zero voltage using approved voltage detector",
        "Apply proper earthing/grounding before work",
        "Display 'Men at Work' and 'Danger' signage",
        "Wear appropriate PPE (insulating gloves, safety shoes, helmet, goggles)",
        "Maintain safe approach distance from live equipment",
        "Follow Lock-Out/Tag-Out (LOTO) procedures",
        "Have a rescue plan and first aid kit available",
        "Work with a safety observer/attendant",
        "Check weather conditions - avoid work in rain/lightning",
        "Ensure proper ventilation in enclosed spaces",
        "Keep fire extinguisher readily accessible",
    ]
    
    return {
        "test_parameters": common_parameters,
        "equipment": common_equipment,
        "standards": common_standards,
        "safety": common_safety
    }
