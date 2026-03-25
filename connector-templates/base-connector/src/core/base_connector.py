"""
Base Connector Class
Abstract base class that all connectors should extend.
"""
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from .config import load_config
from .logger import get_logger
from .watermark import WatermarkManager


class BaseConnector(ABC):
    """
    Abstract base class for DMS Insight connectors.
    
    Subclasses should implement:
    - fetch_source_data(): Retrieve files/data from source
    - process_file(): Process a single file
    - Additional custom logic as needed
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize the connector with configuration.
        
        Args:
            config_path: Path to connector.yaml configuration file
        """
        self.logger = get_logger(__name__)
        
        # Load configuration
        if config_path is None:
            config_path = os.environ.get(
                "CONNECTOR_CONFIG",
                str(Path(__file__).parent.parent.parent / "config" / "connector.yaml")
            )
        self.config = load_config(config_path)
        self.config_path = config_path
        
        # Initialize components
        self.watermark = WatermarkManager(self.config.get("sync", {}))
        
        # Track execution state
        self.last_run_time: Optional[datetime] = None
        self.last_run_status: Optional[str] = None
        self.is_running: bool = False
        
        # Import loaders
        from loaders.dms_client import DMSInsightClient
        
        # Initialize DMS client
        dms_config = self.config.get("dms_insight", {})
        self.dms_client = DMSInsightClient(
            api_url=os.path.expandvars(dms_config.get("api_url", "")),
            api_key=os.path.expandvars(dms_config.get("api_key", "")),
            config=dms_config
        )
        
        # Initialize extractors based on configuration
        self._init_extractors()
        
    def _init_extractors(self):
        """Initialize file extractors based on configuration."""
        from extractors.csv_extractor import CSVExtractor
        from extractors.json_extractor import JSONExtractor
        from extractors.xml_extractor import XMLExtractor
        from extractors.pdf_extractor import PDFExtractor
        
        self.extractors = {
            "csv": CSVExtractor(self.config),
            "json": JSONExtractor(self.config),
            "xml": XMLExtractor(self.config),
            "pdf": PDFExtractor(self.config),
        }
        
    def get_connector_id(self) -> str:
        """Get the connector ID from configuration."""
        return os.path.expandvars(
            self.config.get("connector", {}).get("id", "unknown")
        )
        
    def get_company_code(self) -> str:
        """Get the company code from configuration."""
        return os.path.expandvars(
            self.config.get("connector", {}).get("company_code", "unknown")
        )
        
    def register(self) -> bool:
        """
        Register this connector with DMS Insight.
        
        Returns:
            True if registration successful
        """
        try:
            connector_config = self.config.get("connector", {})
            health_config = self.config.get("health", {})
            
            registration_data = {
                "connector_id": self.get_connector_id(),
                "name": os.path.expandvars(connector_config.get("name", "")),
                "version": connector_config.get("version", "1.0.0"),
                "system_type": connector_config.get("system_type", "unknown"),
                "company_code": self.get_company_code(),
                "description": connector_config.get("description", ""),
                "capabilities": self._get_capabilities(),
                "health_port": health_config.get("port", 8080),
            }
            
            result = self.dms_client.register_connector(registration_data)
            self.logger.info("Connector registered successfully", extra=registration_data)
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to register connector: {e}")
            return False
            
    def _get_capabilities(self) -> List[str]:
        """Determine connector capabilities from configuration."""
        capabilities = []
        for handler in self.config.get("file_handlers", []):
            if handler.get("enabled", True):
                handler_type = handler.get("type", "")
                if handler_type and handler_type not in capabilities:
                    capabilities.append(handler_type)
        return capabilities
        
    def fetch_source_data(self) -> List[Dict[str, Any]]:
        """
        Fetch files/data from the configured source.
        
        Returns:
            List of file info dictionaries
        """
        source_config = self.config.get("source", {})
        source_type = source_config.get("type", "local")
        
        if source_type == "local":
            return self._fetch_local_files(source_config.get("local", {}))
        elif source_type == "ftp":
            return self._fetch_ftp_files(source_config.get("ftp", {}))
        elif source_type == "sftp":
            return self._fetch_sftp_files(source_config.get("ftp", {}))
        elif source_type == "api":
            return self._fetch_api_data(source_config.get("api", {}))
        else:
            raise ValueError(f"Unsupported source type: {source_type}")
            
    def _fetch_local_files(self, config: Dict) -> List[Dict[str, Any]]:
        """Fetch files from local filesystem."""
        input_path = Path(os.path.expandvars(config.get("input_path", "./input")))
        
        if not input_path.exists():
            self.logger.warning(f"Input path does not exist: {input_path}")
            return []
            
        files = []
        file_handlers = self.config.get("file_handlers", [])
        
        for handler in file_handlers:
            if not handler.get("enabled", True):
                continue
                
            pattern = handler.get("pattern", "*")
            for file_path in input_path.glob(pattern):
                if file_path.is_file():
                    files.append({
                        "path": file_path,
                        "name": file_path.name,
                        "handler": handler,
                        "source_type": "local",
                        "size": file_path.stat().st_size,
                        "modified": datetime.fromtimestamp(
                            file_path.stat().st_mtime, tz=timezone.utc
                        )
                    })
                    
        self.logger.info(f"Found {len(files)} files in {input_path}")
        return files
        
    def _fetch_ftp_files(self, config: Dict) -> List[Dict[str, Any]]:
        """Fetch files from FTP server."""
        from utils.ftp_utils import FTPClient
        
        client = FTPClient(
            host=os.path.expandvars(config.get("host", "")),
            port=int(config.get("port", 21)),
            username=os.path.expandvars(config.get("username", "")),
            password=os.path.expandvars(config.get("password", "")),
        )
        
        files = []
        try:
            client.connect()
            base_path = os.path.expandvars(config.get("base_path", "/"))
            
            for handler in self.config.get("file_handlers", []):
                if not handler.get("enabled", True):
                    continue
                    
                pattern = handler.get("pattern", "*")
                remote_files = client.list_files(base_path, pattern)
                
                for remote_file in remote_files:
                    # Download to temp location
                    local_path = client.download_file(remote_file, "./temp/")
                    files.append({
                        "path": Path(local_path),
                        "name": Path(remote_file).name,
                        "handler": handler,
                        "source_type": "ftp",
                        "remote_path": remote_file,
                    })
        finally:
            client.disconnect()
            
        return files
        
    def _fetch_sftp_files(self, config: Dict) -> List[Dict[str, Any]]:
        """Fetch files from SFTP server."""
        # Similar to FTP but using paramiko
        # Implementation details...
        raise NotImplementedError("SFTP support coming soon")
        
    def _fetch_api_data(self, config: Dict) -> List[Dict[str, Any]]:
        """Fetch data from API endpoint."""
        # Implementation for API data fetching
        raise NotImplementedError("API fetching support coming soon")
        
    def process_file(self, file_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a single file.
        
        Args:
            file_info: Dictionary containing file information and handler config
            
        Returns:
            Dictionary with processing results
        """
        handler = file_info.get("handler", {})
        parser_type = handler.get("parser", "csv")
        file_path = file_info.get("path")
        
        self.logger.info(f"Processing file: {file_path} with parser: {parser_type}")
        
        # Get appropriate extractor
        extractor = self.extractors.get(parser_type)
        if not extractor:
            raise ValueError(f"No extractor found for parser type: {parser_type}")
            
        # Extract data from file
        records = extractor.extract(file_path, handler)
        
        # Transform records
        from transformers.field_mapper import FieldMapper
        mapper = FieldMapper(self.config.get("field_mappings", {}))
        transformed_records = mapper.transform_records(records, handler.get("type", "readings"))
        
        # Load to DMS Insight
        results = self._load_records(transformed_records, handler, file_info)
        
        return results
        
    def _load_records(
        self,
        records: List[Dict],
        handler: Dict,
        file_info: Dict
    ) -> Dict[str, Any]:
        """Load transformed records to DMS Insight."""
        record_type = handler.get("type", "readings")
        results = {
            "records_processed": 0,
            "records_failed": 0,
            "errors": []
        }
        
        if record_type == "readings":
            # Push readings
            batch_size = self.config.get("dms_insight", {}).get("batch_size", 100)
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                try:
                    self.dms_client.push_readings(
                        readings=batch,
                        source_file=file_info.get("name", ""),
                        connector_id=self.get_connector_id()
                    )
                    results["records_processed"] += len(batch)
                except Exception as e:
                    self.logger.error(f"Failed to push batch: {e}")
                    results["records_failed"] += len(batch)
                    results["errors"].append(str(e))
                    
        elif record_type == "document":
            # Push document
            try:
                self.dms_client.push_document(
                    file_path=file_info.get("path"),
                    equipment_code=records[0].get("equipment_code") if records else None,
                    document_type=handler.get("name", "report"),
                    metadata={"source_file": file_info.get("name")}
                )
                results["records_processed"] = 1
            except Exception as e:
                self.logger.error(f"Failed to push document: {e}")
                results["records_failed"] = 1
                results["errors"].append(str(e))
                
        elif record_type == "equipment":
            # Push equipment metadata
            for record in records:
                try:
                    self.dms_client.push_equipment(record)
                    results["records_processed"] += 1
                except Exception as e:
                    self.logger.error(f"Failed to push equipment: {e}")
                    results["records_failed"] += 1
                    results["errors"].append(str(e))
                    
        return results
        
    def post_process_file(self, file_info: Dict[str, Any], success: bool):
        """
        Post-process a file after processing (archive/delete).
        
        Args:
            file_info: File information dictionary
            success: Whether processing was successful
        """
        post_config = self.config.get("post_processing", {})
        
        if success:
            action_config = post_config.get("on_success", {})
        else:
            action_config = post_config.get("on_failure", {})
            
        action = action_config.get("action", "none")
        file_path = file_info.get("path")
        
        if action == "move":
            destination = os.path.expandvars(action_config.get("destination", "./archive/"))
            # Replace date placeholders
            now = datetime.now(timezone.utc)
            destination = destination.format(
                year=now.year,
                month=f"{now.month:02d}",
                day=f"{now.day:02d}"
            )
            dest_path = Path(destination)
            dest_path.mkdir(parents=True, exist_ok=True)
            
            import shutil
            shutil.move(str(file_path), str(dest_path / file_path.name))
            self.logger.info(f"Moved file to: {dest_path / file_path.name}")
            
        elif action == "delete":
            file_path.unlink()
            self.logger.info(f"Deleted file: {file_path}")
            
    def report_status(self, results: Dict[str, Any]):
        """Report execution status to DMS Insight."""
        try:
            self.dms_client.report_status(
                connector_id=self.get_connector_id(),
                status=results.get("status", "unknown"),
                records_processed=results.get("records_processed", 0),
                records_failed=results.get("records_failed", 0),
                errors=results.get("errors", [])
            )
            self.last_run_time = datetime.now(timezone.utc)
            self.last_run_status = results.get("status")
        except Exception as e:
            self.logger.error(f"Failed to report status: {e}")
            
    def get_health_status(self) -> Dict[str, Any]:
        """Get current health status for health check endpoint."""
        return {
            "status": "healthy" if not self.is_running else "busy",
            "connector_id": self.get_connector_id(),
            "company_code": self.get_company_code(),
            "last_run_time": self.last_run_time.isoformat() if self.last_run_time else None,
            "last_run_status": self.last_run_status,
            "is_running": self.is_running,
            "version": self.config.get("connector", {}).get("version", "unknown"),
        }
