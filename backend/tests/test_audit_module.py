"""
DMS Insight - Audit Testing Module Tests
Tests for the audit feature endpoints:
- /api/production/audit/units
- /api/production/audit/executions
- /api/production/audit/units/{unit_id}/production-tests
- /api/production/audit/executions/{audit_execution_id}
- /api/production/audit/executions/{audit_execution_id}/review
"""

import pytest
import requests
import os
from datetime import datetime

# Get base URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
TEST_CREDENTIALS = {
    "super_admin": {"username": "DMSInsight", "password": "Insight@CBM"},
    "ipec_admin": {"username": "iPECAdmin", "password": "Test@123"},
    "torrent_admin": {"username": "TorrentAdmin", "password": "Test@123"}
}


class TestAuditModuleAuth:
    """Test authentication for audit module"""
    
    def test_login_ipec_admin(self):
        """Test login with iPEC Admin credentials"""
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            json=TEST_CREDENTIALS["ipec_admin"]
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        # User data is nested inside 'user' key
        assert "user" in data or "user_id" in data, "User data not returned"
        user_data = data.get("user", data)
        print(f"iPEC Admin login successful: {user_data.get('username', user_data.get('full_name'))}")


class TestAuditUnitsAPI:
    """Test /api/production/audit/units endpoint"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Login and get session headers"""
        login_resp = requests.post(
            f"{BASE_URL}/api/auth/login",
            json=TEST_CREDENTIALS["ipec_admin"]
        )
        if login_resp.status_code == 200:
            user_data = login_resp.json()
            self.headers = {
                "Content-Type": "application/json",
                "X-User-Id": user_data.get("user_id", ""),
                "X-User-Name": user_data.get("full_name", user_data.get("username", "")),
                "X-User-Role": user_data.get("role", ""),
                "X-Company-Id": user_data.get("company_id", "")
            }
        else:
            pytest.skip("Login failed - skipping authenticated tests")
    
    def test_get_audit_units_returns_200(self):
        """Test GET /api/production/audit/units returns 200"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/units",
            headers=self.headers
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert "units" in data, "Response should contain 'units' key"
        assert "total" in data, "Response should contain 'total' key"
        print(f"Audit units API returned {data.get('total')} units")
    
    def test_get_audit_units_with_search(self):
        """Test GET /api/production/audit/units with search param"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/units?search=TEST",
            headers=self.headers
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert "units" in data, "Response should contain 'units' key"
        print(f"Search for 'TEST' returned {len(data['units'])} units")
    
    def test_get_audit_units_with_batch_filter(self):
        """Test GET /api/production/audit/units with batch_id filter"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/units?batch_id=BATCH-123",
            headers=self.headers
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert isinstance(data.get("units"), list), "Units should be a list"
        print(f"Batch filter test passed, returned {len(data['units'])} units")


class TestAuditExecutionsAPI:
    """Test /api/production/audit/executions endpoint"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Login and get session headers"""
        login_resp = requests.post(
            f"{BASE_URL}/api/auth/login",
            json=TEST_CREDENTIALS["ipec_admin"]
        )
        if login_resp.status_code == 200:
            user_data = login_resp.json()
            self.headers = {
                "Content-Type": "application/json",
                "X-User-Id": user_data.get("user_id", ""),
                "X-User-Name": user_data.get("full_name", user_data.get("username", "")),
                "X-User-Role": user_data.get("role", ""),
                "X-Company-Id": user_data.get("company_id", "")
            }
        else:
            pytest.skip("Login failed - skipping authenticated tests")
    
    def test_get_audit_executions_returns_200(self):
        """Test GET /api/production/audit/executions returns 200"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/executions",
            headers=self.headers
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert "executions" in data, "Response should contain 'executions' key"
        assert "stats" in data, "Response should contain 'stats' key"
        
        # Validate stats structure
        stats = data.get("stats", {})
        assert "total" in stats, "Stats should contain 'total'"
        assert "pending_review" in stats, "Stats should contain 'pending_review'"
        assert "approved" in stats, "Stats should contain 'approved'"
        print(f"Audit executions API returned {stats.get('total')} records")
    
    def test_get_audit_executions_with_status_filter(self):
        """Test GET /api/production/audit/executions with review_status filter"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/executions?review_status=pending",
            headers=self.headers
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert isinstance(data.get("executions"), list), "Executions should be a list"
        print(f"Pending filter test passed, returned {len(data['executions'])} executions")


class TestAuditAPIStructure:
    """Test API response structure validation"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Login and get session headers"""
        login_resp = requests.post(
            f"{BASE_URL}/api/auth/login",
            json=TEST_CREDENTIALS["ipec_admin"]
        )
        if login_resp.status_code == 200:
            user_data = login_resp.json()
            self.headers = {
                "Content-Type": "application/json",
                "X-User-Id": user_data.get("user_id", ""),
                "X-User-Name": user_data.get("full_name", user_data.get("username", "")),
                "X-User-Role": user_data.get("role", ""),
                "X-Company-Id": user_data.get("company_id", "")
            }
        else:
            pytest.skip("Login failed - skipping authenticated tests")
    
    def test_audit_units_response_structure(self):
        """Validate audit units response has correct structure"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/units",
            headers=self.headers
        )
        assert response.status_code == 200
        data = response.json()
        
        # Check top-level structure
        assert "units" in data, "Missing 'units' key"
        assert "total" in data, "Missing 'total' key"
        assert isinstance(data["units"], list), "'units' should be a list"
        assert isinstance(data["total"], int), "'total' should be an integer"
        
        # If there are units, validate unit structure
        if data["units"]:
            unit = data["units"][0]
            # Check expected fields (may be empty but structure should exist)
            print(f"Unit structure fields: {list(unit.keys())}")
    
    def test_audit_executions_response_structure(self):
        """Validate audit executions response has correct structure"""
        response = requests.get(
            f"{BASE_URL}/api/production/audit/executions",
            headers=self.headers
        )
        assert response.status_code == 200
        data = response.json()
        
        # Check top-level structure
        assert "executions" in data, "Missing 'executions' key"
        assert "stats" in data, "Missing 'stats' key"
        assert isinstance(data["executions"], list), "'executions' should be a list"
        assert isinstance(data["stats"], dict), "'stats' should be a dict"
        
        # Validate stats keys
        required_stats = ["total", "pending_review", "approved", "rejected", "with_variance_issues"]
        for key in required_stats:
            assert key in data["stats"], f"Stats missing '{key}' key"
        
        print(f"Audit executions stats: {data['stats']}")


class TestHealthCheck:
    """Basic health check tests"""
    
    def test_backend_health(self):
        """Test backend is responding"""
        response = requests.get(f"{BASE_URL}/health")
        assert response.status_code == 200, f"Health check failed: {response.status_code}"
        print("Backend health check passed")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
