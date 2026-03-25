"""
CSV Extractor
Extracts data from CSV files.
"""
import csv
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from core.logger import get_logger


class CSVExtractor:
    """
    Extract data from CSV files.
    
    Uses pandas for robust CSV parsing with support for various formats.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize CSV extractor.
        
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
        Extract records from a CSV file.
        
        Args:
            file_path: Path to the CSV file
            handler_config: File handler configuration
            
        Returns:
            List of record dictionaries
        """
        self.logger.info(f"Extracting from CSV: {file_path}")
        
        options = handler_config.get("options", {})
        
        # Read CSV with pandas
        try:
            df = pd.read_csv(
                file_path,
                delimiter=options.get("delimiter", ","),
                encoding=options.get("encoding", "utf-8"),
                skiprows=options.get("skip_rows", 0),
                header=0 if options.get("has_header", True) else None,
            )
            
            self.logger.info(f"Read {len(df)} rows from CSV")
            
            # Convert to list of dictionaries
            records = df.to_dict(orient='records')
            
            # Add equipment code based on mapping method
            equipment_mapping = handler_config.get("equipment_mapping", {})
            records = self._add_equipment_code(records, equipment_mapping, file_path)
            
            return records
            
        except Exception as e:
            self.logger.error(f"Failed to read CSV: {e}", exc_info=True)
            raise
            
    def _add_equipment_code(
        self,
        records: List[Dict],
        mapping: Dict,
        file_path: Path
    ) -> List[Dict]:
        """Add equipment code to records based on mapping configuration."""
        method = mapping.get("method", "from_column")
        
        if method == "from_column":
            column = mapping.get("column", "Equipment_ID")
            # Equipment code is already in the record
            for record in records:
                if column in record:
                    record["equipment_code"] = record[column]
                    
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
        
    def validate_schema(
        self,
        file_path: Path,
        expected_columns: List[str]
    ) -> Dict[str, Any]:
        """
        Validate CSV file has expected columns.
        
        Args:
            file_path: Path to CSV file
            expected_columns: List of required column names
            
        Returns:
            Validation result dictionary
        """
        try:
            # Read just the header
            df = pd.read_csv(file_path, nrows=0)
            actual_columns = df.columns.tolist()
            
            missing = set(expected_columns) - set(actual_columns)
            extra = set(actual_columns) - set(expected_columns)
            
            return {
                "valid": len(missing) == 0,
                "actual_columns": actual_columns,
                "missing_columns": list(missing),
                "extra_columns": list(extra),
            }
            
        except Exception as e:
            return {
                "valid": False,
                "error": str(e)
            }
