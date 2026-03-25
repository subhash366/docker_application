"""
DMS Insight Connector - Main Entry Point
"""
import os
import sys
import signal
import threading
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
from core.base_connector import BaseConnector
from core.scheduler import ConnectorScheduler
from core.health import HealthServer
from core.logger import get_logger, setup_logging
from core.config import load_config

# Load environment variables
load_dotenv(Path(__file__).parent.parent / "config" / ".env")


class DMSConnector(BaseConnector):
    """
    Main connector implementation.
    Extend this class to customize for your specific use case.
    """
    
    def __init__(self, config_path: str = None):
        super().__init__(config_path)
        self.logger = get_logger(__name__)
        
    def run_once(self) -> dict:
        """
        Execute a single connector run.
        Returns dict with execution results.
        """
        self.logger.info("Starting connector run", extra={
            "connector_id": self.config.get("connector", {}).get("id"),
            "run_type": "manual"
        })
        
        results = {
            "status": "success",
            "files_processed": 0,
            "records_processed": 0,
            "records_failed": 0,
            "errors": []
        }
        
        try:
            # Step 1: Fetch files/data from source
            files = self.fetch_source_data()
            self.logger.info(f"Found {len(files)} files to process")
            
            # Step 2: Process each file
            for file_info in files:
                try:
                    file_results = self.process_file(file_info)
                    results["files_processed"] += 1
                    results["records_processed"] += file_results.get("records_processed", 0)
                    results["records_failed"] += file_results.get("records_failed", 0)
                    
                    # Post-process (archive/delete)
                    self.post_process_file(file_info, success=True)
                    
                except Exception as e:
                    self.logger.error(f"Error processing file: {file_info}", exc_info=True)
                    results["errors"].append({
                        "file": str(file_info),
                        "error": str(e)
                    })
                    results["records_failed"] += 1
                    self.post_process_file(file_info, success=False)
                    
                    # Check if we should continue on error
                    if not self.config.get("error_handling", {}).get("continue_on_error", True):
                        break
            
            # Step 3: Report status to DMS Insight
            self.report_status(results)
            
            # Update status based on results
            if results["records_failed"] > 0 and results["records_processed"] == 0:
                results["status"] = "failed"
            elif results["records_failed"] > 0:
                results["status"] = "partial"
                
        except Exception as e:
            self.logger.error("Connector run failed", exc_info=True)
            results["status"] = "failed"
            results["errors"].append({"error": str(e)})
            
        self.logger.info("Connector run completed", extra=results)
        return results


def main():
    """Main entry point."""
    # Setup logging
    setup_logging()
    logger = get_logger(__name__)
    
    # Load configuration
    config_path = os.environ.get(
        "CONNECTOR_CONFIG",
        str(Path(__file__).parent.parent / "config" / "connector.yaml")
    )
    
    logger.info(f"Loading configuration from: {config_path}")
    
    # Create connector instance
    connector = DMSConnector(config_path)
    
    # Register with DMS Insight
    connector.register()
    
    # Start health check server in background
    health_config = connector.config.get("health", {})
    if health_config.get("enabled", True):
        health_server = HealthServer(
            connector=connector,
            port=int(health_config.get("port", 8080))
        )
        health_thread = threading.Thread(target=health_server.start, daemon=True)
        health_thread.start()
        logger.info(f"Health server started on port {health_config.get('port', 8080)}")
    
    # Setup signal handlers for graceful shutdown
    shutdown_event = threading.Event()
    
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        shutdown_event.set()
        
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Check if scheduling is enabled
    schedule_config = connector.config.get("schedule", {})
    
    if schedule_config.get("enabled", False):
        # Run with scheduler
        scheduler = ConnectorScheduler(connector, schedule_config)
        
        # Run immediately on startup if configured
        if schedule_config.get("run_on_startup", True):
            logger.info("Running initial execution on startup...")
            connector.run_once()
        
        # Start scheduler
        logger.info(f"Starting scheduler with cron: {schedule_config.get('cron')}")
        scheduler.start(shutdown_event)
    else:
        # Single run mode
        logger.info("Running in single-run mode (scheduling disabled)")
        connector.run_once()
        
    logger.info("Connector shutdown complete")


if __name__ == "__main__":
    main()
