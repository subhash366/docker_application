"""
Connector Scheduler
Handles scheduled execution of connector runs.
"""
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, Any, Optional
import time

from croniter import croniter
from .logger import get_logger


class ConnectorScheduler:
    """
    Scheduler for running connector at specified intervals.
    
    Supports cron expressions for flexible scheduling.
    """
    
    def __init__(self, connector, config: Dict[str, Any]):
        """
        Initialize scheduler.
        
        Args:
            connector: Connector instance with run_once() method
            config: Schedule configuration from connector.yaml
        """
        self.connector = connector
        self.config = config
        self.logger = get_logger(__name__)
        
        self.cron_expr = config.get("cron", "0 * * * *")  # Default: every hour
        self.timezone = config.get("timezone", "UTC")
        
        self._running = False
        self._next_run: Optional[datetime] = None
        
    def start(self, shutdown_event: threading.Event):
        """
        Start the scheduler loop.
        
        Args:
            shutdown_event: Event to signal shutdown
        """
        self.logger.info(f"Starting scheduler with cron: {self.cron_expr}")
        self._running = True
        
        # Initialize cron iterator
        cron = croniter(self.cron_expr, datetime.now(timezone.utc))
        
        while self._running and not shutdown_event.is_set():
            # Get next run time
            self._next_run = cron.get_next(datetime)
            
            self.logger.info(f"Next scheduled run at: {self._next_run}")
            
            # Wait until next run time or shutdown
            while datetime.now(timezone.utc) < self._next_run:
                if shutdown_event.is_set():
                    self.logger.info("Shutdown signal received, stopping scheduler")
                    self._running = False
                    return
                    
                # Sleep in small intervals to allow checking shutdown
                time.sleep(1)
                
            # Execute run
            if self._running:
                self.logger.info("Executing scheduled run")
                try:
                    self.connector.run_once()
                except Exception as e:
                    self.logger.error(f"Scheduled run failed: {e}", exc_info=True)
                    
        self.logger.info("Scheduler stopped")
        
    def stop(self):
        """Stop the scheduler."""
        self._running = False
        
    def get_next_run(self) -> Optional[datetime]:
        """Get the next scheduled run time."""
        return self._next_run
        
    def trigger_now(self) -> Dict[str, Any]:
        """
        Trigger an immediate run outside of schedule.
        
        Returns:
            Run results
        """
        self.logger.info("Triggering manual run")
        return self.connector.run_once()
