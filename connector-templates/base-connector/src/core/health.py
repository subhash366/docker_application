"""
Health Check Server
Provides HTTP endpoints for health monitoring.
"""
from flask import Flask, jsonify
from typing import Dict, Any
import threading

from .logger import get_logger


class HealthServer:
    """
    HTTP server providing health check endpoints.
    
    Endpoints:
    - /health: Basic health check
    - /ready: Readiness check
    - /metrics: Basic metrics
    """
    
    def __init__(self, connector, port: int = 8080):
        """
        Initialize health server.
        
        Args:
            connector: Connector instance
            port: Port to listen on
        """
        self.connector = connector
        self.port = port
        self.logger = get_logger(__name__)
        
        self.app = Flask(__name__)
        self._setup_routes()
        
    def _setup_routes(self):
        """Setup Flask routes."""
        
        @self.app.route('/health')
        def health():
            """Basic health check - is the service running?"""
            status = self.connector.get_health_status()
            http_code = 200 if status.get("status") != "unhealthy" else 503
            return jsonify(status), http_code
            
        @self.app.route('/ready')
        def ready():
            """Readiness check - is the service ready to process?"""
            status = self.connector.get_health_status()
            is_ready = status.get("status") in ["healthy", "idle"]
            
            return jsonify({
                "ready": is_ready,
                "status": status.get("status"),
            }), 200 if is_ready else 503
            
        @self.app.route('/metrics')
        def metrics():
            """Basic metrics endpoint."""
            status = self.connector.get_health_status()
            return jsonify({
                "connector_id": status.get("connector_id"),
                "last_run_time": status.get("last_run_time"),
                "last_run_status": status.get("last_run_status"),
                "is_running": status.get("is_running"),
            })
            
        @self.app.route('/trigger', methods=['POST'])
        def trigger():
            """Trigger a manual run."""
            if self.connector.is_running:
                return jsonify({
                    "status": "error",
                    "message": "Connector is already running"
                }), 409
                
            # Run in background thread
            def run_async():
                self.connector.run_once()
                
            thread = threading.Thread(target=run_async)
            thread.start()
            
            return jsonify({
                "status": "triggered",
                "message": "Manual run started"
            })
            
    def start(self):
        """Start the health server."""
        self.logger.info(f"Starting health server on port {self.port}")
        
        # Use werkzeug directly to avoid Flask dev server warnings
        from werkzeug.serving import make_server
        
        server = make_server('0.0.0.0', self.port, self.app, threaded=True)
        server.serve_forever()
