"""
Nameplate Parameter Library
Standard nameplate parameters for different asset types to ensure consistency across analytics
"""

# Standard nameplate parameters for each asset type
NAMEPLATE_PARAMETERS = {
    "transformer": [
        {
            "key": "rated_power",
            "label": "Rated Power",
            "example": "1000 kVA",
            "category": "Electrical"
        },
        {
            "key": "primary_voltage",
            "label": "Primary Voltage",
            "example": "66 kV",
            "category": "Electrical"
        },
        {
            "key": "secondary_voltage",
            "label": "Secondary Voltage",
            "example": "11 kV",
            "category": "Electrical"
        },
        {
            "key": "frequency",
            "label": "Frequency",
            "example": "50 Hz",
            "category": "Electrical"
        },
        {
            "key": "vector_group",
            "label": "Vector Group",
            "example": "Dyn11",
            "category": "Electrical"
        },
        {
            "key": "impedance",
            "label": "Impedance",
            "example": "5.5%",
            "category": "Electrical"
        },
        {
            "key": "tap_changer",
            "label": "Tap Changer",
            "example": "OLTC ±10%",
            "category": "Electrical"
        },
        {
            "key": "cooling_type",
            "label": "Cooling Type",
            "example": "ONAN / OFAF",
            "category": "Physical"
        },
        {
            "key": "insulation_class",
            "label": "Insulation Class",
            "example": "Class A",
            "category": "Physical"
        },
        {
            "key": "weight",
            "label": "Weight",
            "example": "3600 kg",
            "category": "Physical"
        },
        {
            "key": "oil_volume",
            "label": "Oil Volume",
            "example": "1200 liters",
            "category": "Physical"
        },
        {
            "key": "year_of_manufacture",
            "label": "Year of Manufacture",
            "example": "2020",
            "category": "General"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "ABB",
            "category": "General"
        },
        {
            "key": "model",
            "label": "Model",
            "example": "HV-2000",
            "category": "General"
        },
        {
            "key": "serial_number",
            "label": "Serial Number",
            "example": "SN123456",
            "category": "General"
        }
    ],
    "switchgear": [
        {
            "key": "rated_voltage",
            "label": "Rated Voltage",
            "example": "33 kV",
            "category": "Electrical"
        },
        {
            "key": "rated_current",
            "label": "Rated Current",
            "example": "630 A",
            "category": "Electrical"
        },
        {
            "key": "short_circuit_rating",
            "label": "Short Circuit Rating",
            "example": "25 kA",
            "category": "Electrical"
        },
        {
            "key": "breaking_capacity",
            "label": "Breaking Capacity",
            "example": "25 kA",
            "category": "Electrical"
        },
        {
            "key": "frequency",
            "label": "Frequency",
            "example": "50 Hz",
            "category": "Electrical"
        },
        {
            "key": "insulation_level",
            "label": "Insulation Level",
            "example": "BIL 170 kV",
            "category": "Electrical"
        },
        {
            "key": "panel_type",
            "label": "Panel Type",
            "example": "GIS / AIS",
            "category": "Physical"
        },
        {
            "key": "arc_rating",
            "label": "Arc Rating",
            "example": "IAC AFL 25 kA 1s",
            "category": "Safety"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "Siemens",
            "category": "General"
        },
        {
            "key": "model",
            "label": "Model",
            "example": "8DJH",
            "category": "General"
        },
        {
            "key": "year_of_manufacture",
            "label": "Year of Manufacture",
            "example": "2020",
            "category": "General"
        }
    ],
    "motors": [
        {
            "key": "rated_power",
            "label": "Rated Power",
            "example": "100 kW",
            "category": "Electrical"
        },
        {
            "key": "rated_voltage",
            "label": "Rated Voltage",
            "example": "415 V",
            "category": "Electrical"
        },
        {
            "key": "rated_current",
            "label": "Rated Current",
            "example": "180 A",
            "category": "Electrical"
        },
        {
            "key": "rated_speed",
            "label": "Rated Speed",
            "example": "1480 RPM",
            "category": "Mechanical"
        },
        {
            "key": "frequency",
            "label": "Frequency",
            "example": "50 Hz",
            "category": "Electrical"
        },
        {
            "key": "power_factor",
            "label": "Power Factor",
            "example": "0.85",
            "category": "Electrical"
        },
        {
            "key": "efficiency",
            "label": "Efficiency",
            "example": "92%",
            "category": "Electrical"
        },
        {
            "key": "insulation_class",
            "label": "Insulation Class",
            "example": "Class F",
            "category": "Physical"
        },
        {
            "key": "enclosure_type",
            "label": "Enclosure Type",
            "example": "IP55",
            "category": "Physical"
        },
        {
            "key": "mounting_type",
            "label": "Mounting Type",
            "example": "Foot / Flange",
            "category": "Physical"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "Siemens",
            "category": "General"
        },
        {
            "key": "model",
            "label": "Model",
            "example": "1LA7",
            "category": "General"
        }
    ],
    "generators": [
        {
            "key": "rated_power",
            "label": "Rated Power",
            "example": "500 kVA",
            "category": "Electrical"
        },
        {
            "key": "rated_voltage",
            "label": "Rated Voltage",
            "example": "415 V",
            "category": "Electrical"
        },
        {
            "key": "rated_current",
            "label": "Rated Current",
            "example": "720 A",
            "category": "Electrical"
        },
        {
            "key": "frequency",
            "label": "Frequency",
            "example": "50 Hz",
            "category": "Electrical"
        },
        {
            "key": "power_factor",
            "label": "Power Factor",
            "example": "0.8",
            "category": "Electrical"
        },
        {
            "key": "rated_speed",
            "label": "Rated Speed",
            "example": "1500 RPM",
            "category": "Mechanical"
        },
        {
            "key": "excitation_type",
            "label": "Excitation Type",
            "example": "Brushless",
            "category": "Electrical"
        },
        {
            "key": "fuel_type",
            "label": "Fuel Type",
            "example": "Diesel",
            "category": "General"
        },
        {
            "key": "cooling_type",
            "label": "Cooling Type",
            "example": "Radiator Cooled",
            "category": "Physical"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "Cummins",
            "category": "General"
        },
        {
            "key": "model",
            "label": "Model",
            "example": "C500D5",
            "category": "General"
        }
    ],
    "cables": [
        {
            "key": "cable_type",
            "label": "Cable Type",
            "example": "XLPE / PVC",
            "category": "Physical"
        },
        {
            "key": "conductor_material",
            "label": "Conductor Material",
            "example": "Copper / Aluminum",
            "category": "Physical"
        },
        {
            "key": "conductor_size",
            "label": "Conductor Size",
            "example": "240 sq.mm",
            "category": "Physical"
        },
        {
            "key": "number_of_cores",
            "label": "Number of Cores",
            "example": "3.5 Core",
            "category": "Physical"
        },
        {
            "key": "rated_voltage",
            "label": "Rated Voltage",
            "example": "11 kV",
            "category": "Electrical"
        },
        {
            "key": "current_rating",
            "label": "Current Rating",
            "example": "400 A",
            "category": "Electrical"
        },
        {
            "key": "cable_length",
            "label": "Cable Length",
            "example": "500 m",
            "category": "Physical"
        },
        {
            "key": "installation_method",
            "label": "Installation Method",
            "example": "Underground / Overhead",
            "category": "General"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "Polycab",
            "category": "General"
        }
    ],
    "ups": [
        {
            "key": "rated_power",
            "label": "Rated Power",
            "example": "100 kVA",
            "category": "Electrical"
        },
        {
            "key": "input_voltage",
            "label": "Input Voltage",
            "example": "415 V",
            "category": "Electrical"
        },
        {
            "key": "output_voltage",
            "label": "Output Voltage",
            "example": "415 V",
            "category": "Electrical"
        },
        {
            "key": "frequency",
            "label": "Frequency",
            "example": "50 Hz",
            "category": "Electrical"
        },
        {
            "key": "backup_time",
            "label": "Backup Time",
            "example": "30 minutes",
            "category": "Performance"
        },
        {
            "key": "battery_type",
            "label": "Battery Type",
            "example": "VRLA / Lithium",
            "category": "Physical"
        },
        {
            "key": "battery_capacity",
            "label": "Battery Capacity",
            "example": "200 Ah",
            "category": "Physical"
        },
        {
            "key": "efficiency",
            "label": "Efficiency",
            "example": "95%",
            "category": "Performance"
        },
        {
            "key": "topology",
            "label": "Topology",
            "example": "Online / Line Interactive",
            "category": "General"
        },
        {
            "key": "manufacturer",
            "label": "Manufacturer",
            "example": "APC / Eaton",
            "category": "General"
        }
    ]
}

def get_nameplate_parameters(asset_type: str):
    """Get standard nameplate parameters for an asset type"""
    return NAMEPLATE_PARAMETERS.get(asset_type.lower(), [])

def get_all_parameters():
    """Get all nameplate parameters across all asset types"""
    return NAMEPLATE_PARAMETERS
