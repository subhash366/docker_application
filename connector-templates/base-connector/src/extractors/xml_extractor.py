"""
XML Extractor
Extracts data from XML files.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET

import xmltodict

from core.logger import get_logger


class XMLExtractor:
    """
    Extract data from XML files.
    
    Supports both ElementTree parsing and xmltodict conversion.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize XML extractor.
        
        Args:
            config: Connector configuration
        """
        self.config = config
        self.logger = get_logger(__name__)
        
    def extract(
        self,
        file_path: Path,
        handler_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Extract records from an XML file.
        
        Args:
            file_path: Path to the XML file
            handler_config: File handler configuration
            
        Returns:
            List of record dictionaries
        """
        self.logger.info(f"Extracting from XML: {file_path}")
        
        options = handler_config.get("options", {})
        root_element = options.get("root_element", "")
        record_element = options.get("record_element", "")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                xml_content = f.read()
                
            # Parse using xmltodict for easier handling
            data = xmltodict.parse(xml_content)
            
            # Navigate to root element
            if root_element:
                data = self._navigate_path(data, root_element)
                
            # Extract records
            records = []
            if record_element:
                if isinstance(data, dict) and record_element in data:
                    record_data = data[record_element]
                    if isinstance(record_data, list):
                        records = record_data
                    else:
                        records = [record_data]
                elif isinstance(data, list):
                    records = data
            else:
                if isinstance(data, list):
                    records = data
                else:
                    records = [data] if data else []
                    
            # Flatten any nested structures
            records = [self._flatten_record(r) for r in records]
            
            self.logger.info(f"Extracted {len(records)} records from XML")
            
            # Add equipment code
            equipment_mapping = handler_config.get("equipment_mapping", {})
            records = self._add_equipment_code(records, equipment_mapping, file_path)
            
            return records
            
        except Exception as e:
            self.logger.error(f"Failed to read XML: {e}", exc_info=True)
            raise
            
    def _navigate_path(self, data: Any, path: str) -> Any:
        """Navigate to a nested path in the XML structure."""
        parts = path.split('.')
        current = data
        
        for part in parts:
            if not part:
                continue
            if isinstance(current, dict):
                current = current.get(part)
            else:
                raise ValueError(f"Cannot navigate to '{part}'")
                
        return current
        
    def _flatten_record(self, record: Dict, prefix: str = "") -> Dict:
        """
        Flatten a nested dictionary.
        
        Converts nested structures like {"a": {"b": 1}} to {"a.b": 1}
        """
        items = {}
        for key, value in record.items():
            new_key = f"{prefix}{key}" if not prefix else f"{prefix}.{key}"
            
            if isinstance(value, dict):
                items.update(self._flatten_record(value, new_key))
            elif isinstance(value, list):
                # Convert list to string or handle specially
                items[new_key] = value
            else:
                items[new_key] = value
                
        return items if prefix else items
        
    def _add_equipment_code(
        self,
        records: List[Dict],
        mapping: Dict,
        file_path: Path
    ) -> List[Dict]:
        """Add equipment code to records based on mapping configuration."""
        method = mapping.get("method", "from_field")
        
        if method == "from_field":
            field = mapping.get("field", "equipment_code")
            for record in records:
                # Check various common field names
                for possible_field in [field, "EquipmentID", "Equipment_ID", "AssetID"]:
                    if possible_field in record:
                        record["equipment_code"] = record[possible_field]
                        break
                        
        elif method == "from_filename":
            import re
            pattern = mapping.get("filename_pattern", r"(?P<equipment_id>\w+)")
            match = re.search(pattern, file_path.name)
            if match:
                equipment_code = match.group("equipment_id")
                for record in records:
                    record["equipment_code"] = equipment_code
                    
        elif method == "static":
            static_value = mapping.get("static_value", "UNKNOWN")
            for record in records:
                record["equipment_code"] = static_value
                
        return records
        
    def extract_with_xpath(
        self,
        file_path: Path,
        xpath_mappings: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """
        Extract data using XPath expressions.
        
        Args:
            file_path: Path to XML file
            xpath_mappings: Dict mapping field names to XPath expressions
            
        Returns:
            List of extracted records
        """
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        records = []
        record = {}
        
        for field_name, xpath in xpath_mappings.items():
            elements = root.findall(xpath)
            if elements:
                if len(elements) == 1:
                    record[field_name] = elements[0].text
                else:
                    record[field_name] = [e.text for e in elements]
                    
        if record:
            records.append(record)
            
        return records
