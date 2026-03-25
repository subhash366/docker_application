"""
DMS Insight API Client
Handles communication with DMS Insight ingestion APIs.
"""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
import json

import requests

from core.logger import get_logger


class DMSInsightClient:
    """
    Client for pushing data to DMS Insight Ingestion API.
    """
    
    def __init__(
        self,
        api_url: str,
        api_key: str,
        config: Dict[str, Any] = None
    ):
        """
        Initialize DMS Insight client.
        
        Args:
            api_url: Base URL of DMS Insight API
            api_key: API key for authentication
            config: Additional configuration options
        """
        self.api_url = api_url.rstrip('/')
        self.api_key = api_key
        self.config = config or {}
        self.logger = get_logger(__name__)
        
        self.timeout = self.config.get("timeout_seconds", 30)
        self.retry_attempts = self.config.get("retry_attempts", 3)
        self.retry_delay = self.config.get("retry_delay_seconds", 10)
        
        # Get endpoint paths
        self.endpoints = self.config.get("endpoints", {})
        
    def _get_headers(self) -> Dict[str, str]:
        """Get standard headers for API requests."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Client": "dms-connector",
        }
        
    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Dict = None,
        files: Dict = None,
        retry: bool = True
    ) -> Dict:
        """
        Make an HTTP request to DMS Insight API.
        
        Args:
            method: HTTP method (GET, POST, PUT, etc.)
            endpoint: API endpoint path
            data: Request body data
            files: Files to upload
            retry: Whether to retry on failure
            
        Returns:
            Response data
        """
        url = f"{self.api_url}{endpoint}"
        headers = self._get_headers()
        
        attempts = self.retry_attempts if retry else 1
        last_error = None
        
        for attempt in range(attempts):
            try:
                if files:
                    # Remove Content-Type for multipart
                    headers.pop("Content-Type", None)
                    response = requests.request(
                        method,
                        url,
                        headers=headers,
                        data=data,
                        files=files,
                        timeout=self.timeout
                    )
                else:
                    response = requests.request(
                        method,
                        url,
                        headers=headers,
                        json=data,
                        timeout=self.timeout
                    )
                    
                response.raise_for_status()
                return response.json()
                
            except requests.exceptions.RequestException as e:
                last_error = e
                self.logger.warning(
                    f"Request failed (attempt {attempt + 1}/{attempts}): {e}"
                )
                
                if attempt < attempts - 1:
                    import time
                    time.sleep(self.retry_delay * (attempt + 1))
                    
        raise Exception(f"Request failed after {attempts} attempts: {last_error}")
        
    def push_readings(
        self,
        readings: List[Dict],
        source_file: str = "",
        connector_id: str = ""
    ) -> Dict:
        """
        Push readings to DMS Insight.
        
        Args:
            readings: List of reading records
            source_file: Name of source file
            connector_id: Connector ID
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get("readings", "/api/v1/ingest/readings")
        
        payload = {
            "connector_id": connector_id,
            "batch_id": f"batch-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            "source_file": source_file,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "readings": readings
        }
        
        self.logger.info(f"Pushing {len(readings)} readings to DMS Insight")
        
        return self._make_request("POST", endpoint, data=payload)
        
    def push_document(
        self,
        file_path: Path,
        equipment_code: str = None,
        document_type: str = "report",
        metadata: Dict = None
    ) -> Dict:
        """
        Push a document (PDF, etc.) to DMS Insight.
        
        Args:
            file_path: Path to the document file
            equipment_code: Associated equipment code
            document_type: Type of document
            metadata: Additional metadata
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get("documents", "/api/v1/ingest/documents")
        
        file_path = Path(file_path)
        
        with open(file_path, 'rb') as f:
            files = {
                'file': (file_path.name, f, 'application/pdf')
            }
            
            data = {
                'equipment_code': equipment_code or '',
                'document_type': document_type,
                'document_date': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                'metadata': json.dumps(metadata or {})
            }
            
            self.logger.info(f"Pushing document: {file_path.name}")
            
            return self._make_request("POST", endpoint, data=data, files=files)
            
    def push_equipment(self, equipment_data: Dict) -> Dict:
        """
        Push equipment metadata to DMS Insight.
        
        Args:
            equipment_data: Equipment information
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get("equipment", "/api/v1/ingest/equipment")
        
        self.logger.info(f"Pushing equipment: {equipment_data.get('equipment_code')}")
        
        return self._make_request("POST", endpoint, data=equipment_data)
        
    def register_connector(self, registration_data: Dict) -> Dict:
        """
        Register this connector with DMS Insight.
        
        Args:
            registration_data: Connector registration information
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get("register", "/api/v1/connectors/register")
        
        self.logger.info(f"Registering connector: {registration_data.get('connector_id')}")
        
        try:
            return self._make_request("POST", endpoint, data=registration_data, retry=False)
        except Exception as e:
            self.logger.warning(f"Connector registration failed (will retry later): {e}")
            return {"status": "registration_pending"}
            
    def report_status(
        self,
        connector_id: str,
        status: str,
        records_processed: int = 0,
        records_failed: int = 0,
        errors: List = None
    ) -> Dict:
        """
        Report execution status to DMS Insight.
        
        Args:
            connector_id: Connector ID
            status: Execution status
            records_processed: Number of records processed
            records_failed: Number of records that failed
            errors: List of error messages
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get(
            "status",
            "/api/v1/connectors/{connector_id}/status"
        ).format(connector_id=connector_id)
        
        payload = {
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "records_processed": records_processed,
            "records_failed": records_failed,
            "errors": errors or []
        }
        
        try:
            return self._make_request("POST", endpoint, data=payload, retry=False)
        except Exception as e:
            self.logger.warning(f"Failed to report status: {e}")
            return {"status": "report_failed"}
            
    def send_heartbeat(self, connector_id: str, metrics: Dict = None) -> Dict:
        """
        Send heartbeat to DMS Insight.
        
        Args:
            connector_id: Connector ID
            metrics: Optional metrics data
            
        Returns:
            API response
        """
        endpoint = self.endpoints.get(
            "heartbeat",
            "/api/v1/connectors/{connector_id}/heartbeat"
        ).format(connector_id=connector_id)
        
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **(metrics or {})
        }
        
        try:
            return self._make_request("POST", endpoint, data=payload, retry=False)
        except Exception as e:
            # Heartbeat failures are not critical
            self.logger.debug(f"Heartbeat failed: {e}")
            return {"status": "heartbeat_failed"}
