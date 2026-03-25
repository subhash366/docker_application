"""
Watermark Manager
Tracks last processed timestamp for incremental syncs.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from .logger import get_logger


class WatermarkManager:
    """
    Manages watermarks for incremental data sync.
    
    A watermark tracks the last processed record (usually by timestamp)
    so subsequent runs only fetch new data.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize watermark manager.
        
        Args:
            config: Sync configuration from connector.yaml
        """
        self.logger = get_logger(__name__)
        self.enabled = config.get("watermark", {}).get("enabled", False)
        self.field = config.get("watermark", {}).get("field", "timestamp")
        self.storage = config.get("watermark", {}).get("storage", "local")
        self.file_path = Path(config.get("watermark", {}).get("file", "./data/watermark.json"))
        
        self._watermark: Optional[str] = None
        
        if self.enabled:
            self._load_watermark()
            
    def _load_watermark(self):
        """Load watermark from storage."""
        if self.storage == "local":
            self._load_from_file()
        # Add other storage types as needed (DMS API, Redis, etc.)
            
    def _load_from_file(self):
        """Load watermark from local file."""
        try:
            if self.file_path.exists():
                with open(self.file_path, 'r') as f:
                    data = json.load(f)
                    self._watermark = data.get("watermark")
                    self.logger.info(f"Loaded watermark: {self._watermark}")
        except Exception as e:
            self.logger.warning(f"Failed to load watermark: {e}")
            
    def _save_watermark(self):
        """Save watermark to storage."""
        if self.storage == "local":
            self._save_to_file()
            
    def _save_to_file(self):
        """Save watermark to local file."""
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, 'w') as f:
                json.dump({
                    "watermark": self._watermark,
                    "field": self.field,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }, f, indent=2)
            self.logger.info(f"Saved watermark: {self._watermark}")
        except Exception as e:
            self.logger.error(f"Failed to save watermark: {e}")
            
    def get_watermark(self) -> Optional[str]:
        """
        Get current watermark value.
        
        Returns:
            Watermark value or None if not set
        """
        return self._watermark
        
    def update_watermark(self, value: Any):
        """
        Update watermark with new value.
        
        Args:
            value: New watermark value
        """
        if not self.enabled:
            return
            
        # Convert datetime to ISO string
        if isinstance(value, datetime):
            value = value.isoformat()
            
        self._watermark = str(value)
        self._save_watermark()
        
    def should_process(self, record_value: Any) -> bool:
        """
        Check if a record should be processed based on watermark.
        
        Args:
            record_value: Value of watermark field in the record
            
        Returns:
            True if record should be processed
        """
        if not self.enabled or self._watermark is None:
            return True
            
        # Convert to comparable format
        if isinstance(record_value, datetime):
            record_value = record_value.isoformat()
            
        return str(record_value) > self._watermark
