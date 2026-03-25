"""
JSON Extractor
Extracts data from JSON files.
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.logger import get_logger


class JSONExtractor:
    """
    Extract data from JSON files.
    
    Supports nested JSON structures using JSONPath-like syntax.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize JSON extractor.
        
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
        Extract records from a JSON file.
        
        Args:
            file_path: Path to the JSON file
            handler_config: File handler configuration
            
        Returns:
            List of record dictionaries
        """
        self.logger.info(f"Extracting from JSON: {file_path}")
        
        options = handler_config.get("options", {})
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Navigate to root path if specified
            root_path = options.get("root_path", "")
            if root_path:
                data = self._navigate_path(data, root_path)
                
            # Ensure we have a list
            if isinstance(data, dict):
                data = [data]
            elif not isinstance(data, list):
                data = [{"value": data}]
                
            self.logger.info(f"Extracted {len(data)} records from JSON")
            
            # Add equipment code based on mapping
            equipment_mapping = handler_config.get("equipment_mapping", {})
            records = self._add_equipment_code(data, equipment_mapping, file_path)
            
            return records
            
        except Exception as e:
            self.logger.error(f"Failed to read JSON: {e}", exc_info=True)
            raise
            
    def _navigate_path(self, data: Any, path: str) -> Any:
        """
        Navigate to a nested path in the JSON structure.
        
        Args:
            data: JSON data
            path: Dot-separated path (e.g., "data.readings")
            
        Returns:
            Data at the specified path
        """
        parts = path.split('.')
        current = data
        
        for part in parts:
            if not part:
                continue
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list) and part.isdigit():
                current = current[int(part)]
            else:
                raise ValueError(f"Cannot navigate to '{part}' in {type(current)}")
                
        return current
        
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
            # Equipment code is already in the record - just ensure it's named correctly
            for record in records:
                if field in record and field != "equipment_code":
                    record["equipment_code"] = record[field]
                    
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
        
    def extract_from_string(self, json_string: str, root_path: str = "") -> List[Dict]:
        """
        Extract records from a JSON string (useful for API responses).
        
        Args:
            json_string: JSON string
            root_path: Path to navigate to
            
        Returns:
            List of record dictionaries
        """
        data = json.loads(json_string)
        
        if root_path:
            data = self._navigate_path(data, root_path)
            
        if isinstance(data, dict):
            return [data]
        elif isinstance(data, list):
            return data
        else:
            return [{"value": data}]
