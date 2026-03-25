"""
Field Mapper
Transforms source data fields to DMS Insight format.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import re

from core.logger import get_logger


class FieldMapper:
    """
    Maps and transforms fields from source format to DMS Insight format.
    """
    
    def __init__(self, mappings: Dict[str, Any]):
        """
        Initialize field mapper.
        
        Args:
            mappings: Field mapping configuration
        """
        self.mappings = mappings
        self.logger = get_logger(__name__)
        
    def transform_records(
        self,
        records: List[Dict],
        record_type: str = "readings"
    ) -> List[Dict]:
        """
        Transform a list of records.
        
        Args:
            records: List of source records
            record_type: Type of record (readings, equipment, document)
            
        Returns:
            List of transformed records
        """
        type_mappings = self.mappings.get(record_type, {})
        
        if not type_mappings:
            self.logger.warning(f"No mappings defined for type: {record_type}")
            return records
            
        transformed = []
        for record in records:
            try:
                transformed_record = self.transform_record(record, type_mappings)
                transformed.append(transformed_record)
            except Exception as e:
                self.logger.error(f"Failed to transform record: {e}")
                # Include original record with error flag
                record["_transform_error"] = str(e)
                transformed.append(record)
                
        return transformed
        
    def transform_record(self, record: Dict, mappings: Dict) -> Dict:
        """
        Transform a single record.
        
        Args:
            record: Source record
            mappings: Field mappings for this record type
            
        Returns:
            Transformed record
        """
        result = {}
        
        # Process standard fields
        for target_field, mapping in mappings.items():
            if target_field == "parameters":
                # Handle parameter mappings specially
                continue
                
            if isinstance(mapping, dict):
                source_field = mapping.get("source")
                if source_field and source_field in record:
                    value = record[source_field]
                    value = self._apply_transform(value, mapping)
                    result[target_field] = value
            elif isinstance(mapping, str):
                # Direct field mapping
                if mapping in record:
                    result[target_field] = record[mapping]
                    
        # Process parameters (for readings)
        if "parameters" in mappings:
            result["parameters"] = {}
            for param_mapping in mappings["parameters"]:
                source = param_mapping.get("source")
                target = param_mapping.get("target")
                
                if source and source in record:
                    value = record[source]
                    value = self._apply_transform(value, param_mapping)
                    result["parameters"][target] = {
                        "value": value,
                        "unit": param_mapping.get("unit", "")
                    }
                    
        # Copy over equipment_code if present
        if "equipment_code" in record and "equipment_code" not in result:
            result["equipment_code"] = record["equipment_code"]
            
        # Add source reference
        result["_source"] = {k: v for k, v in record.items() if not k.startswith("_")}
        
        return result
        
    def _apply_transform(self, value: Any, mapping: Dict) -> Any:
        """
        Apply transformation to a value.
        
        Args:
            value: Original value
            mapping: Mapping configuration with transform type
            
        Returns:
            Transformed value
        """
        transform = mapping.get("transform", "string")
        
        if value is None:
            return None
            
        try:
            if transform == "string":
                return str(value)
                
            elif transform == "float":
                return float(value)
                
            elif transform == "int":
                return int(float(value))  # Handle "123.0" strings
                
            elif transform == "bool":
                if isinstance(value, bool):
                    return value
                return str(value).lower() in ('true', '1', 'yes')
                
            elif transform == "parse_datetime":
                format_str = mapping.get("format", "%Y-%m-%d %H:%M:%S")
                timezone = mapping.get("timezone", "UTC")
                
                if isinstance(value, datetime):
                    return value.isoformat()
                    
                dt = datetime.strptime(str(value), format_str)
                return dt.isoformat()
                
            elif transform == "regex":
                pattern = mapping.get("pattern", ".*")
                match = re.search(pattern, str(value))
                return match.group(0) if match else value
                
            elif transform == "lookup":
                lookup_table = mapping.get("lookup", {})
                return lookup_table.get(str(value), value)
                
            elif transform == "formula":
                # Simple arithmetic formula support
                formula = mapping.get("formula", "x")
                x = float(value)
                return eval(formula, {"x": x, "__builtins__": {}})
                
            else:
                return value
                
        except Exception as e:
            self.logger.warning(f"Transform failed for value '{value}': {e}")
            return value
            
    def validate_record(self, record: Dict, required_fields: List[str]) -> Dict:
        """
        Validate a record has all required fields.
        
        Args:
            record: Record to validate
            required_fields: List of required field names
            
        Returns:
            Validation result
        """
        missing = [f for f in required_fields if f not in record or record[f] is None]
        
        return {
            "valid": len(missing) == 0,
            "missing_fields": missing
        }
