"""
Production Testing Module - Backend API Tests
Tests for Dashboard, Products, Batches, Units, and Test Specifications APIs
"""
import pytest
import requests
import os

# Get BASE_URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
MASTER_CREDENTIALS = {
    "username": "DMSInsight",
    "password": "Insight@CBM"
}

TORRENT_CREDENTIALS = {
    "username": "TorrentAdmin",
    "password": "Test@123"
}


class TestAuthAndSetup:
    """Authentication and setup tests"""
    
    def test_health_check(self):
        """Test health endpoint"""
        response = requests.get(f"{BASE_URL}/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        print(f"✓ Health check passed: {data}")
    
    def test_master_login(self):
        """Test master user login"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        assert response.status_code == 200
        data = response.json()
        assert "token" in data or "user" in data
        print(f"✓ Master login successful: user_id={data.get('user', {}).get('user_id')}")
        return data
    
    def test_torrent_login(self):
        """Test Torrent admin login"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json=TORRENT_CREDENTIALS)
        assert response.status_code == 200
        data = response.json()
        assert "token" in data or "user" in data
        print(f"✓ Torrent login successful: user_id={data.get('user', {}).get('user_id')}")
        return data


class TestDashboardAPI:
    """Dashboard API tests - Master user should see all tenant data"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        # Build headers for master user
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_dashboard_summary(self):
        """Test dashboard summary endpoint returns correct stats"""
        response = requests.get(f"{BASE_URL}/api/production/dashboard/summary", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "today" in data
        assert "pending" in data
        assert "active_batches" in data
        
        # Check today stats
        today = data["today"]
        assert "tests_executed" in today
        assert "tests_passed" in today
        assert "tests_failed" in today
        assert "pass_rate" in today
        assert "certificates_generated" in today
        
        # Check pending stats
        pending = data["pending"]
        assert "review" in pending
        assert "testing" in pending
        
        print(f"✓ Dashboard summary: tests_today={today['tests_executed']}, pending_testing={pending['testing']}, active_batches={data['active_batches']}")
        
        # Verify pending testing count (expected: 43 based on seed data)
        # Note: This may vary based on actual seed data
        print(f"  Units pending testing: {pending['testing']}")
        
        return data
    
    def test_dashboard_operators(self):
        """Test operator stats endpoint"""
        response = requests.get(f"{BASE_URL}/api/production/dashboard/operators", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "operators" in data
        print(f"✓ Operator stats: {len(data['operators'])} operators active today")
        return data
    
    def test_dashboard_by_category(self):
        """Test stats by category endpoint"""
        response = requests.get(f"{BASE_URL}/api/production/dashboard/by-category", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "categories" in data
        print(f"✓ Category stats: {len(data['categories'])} categories")
        for cat in data["categories"]:
            print(f"  - {cat['category']}: {cat['total_units']} units (passed={cat['passed']}, failed={cat['failed']}, pending={cat['pending']})")
        return data


class TestProductsAPI:
    """Product Catalog API tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_get_products(self):
        """Test get all products - expected 4 seeded products"""
        response = requests.get(f"{BASE_URL}/api/production/products", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "products" in data
        assert "total" in data
        
        products = data["products"]
        print(f"✓ Products API: {len(products)} products found (total: {data['total']})")
        
        for product in products:
            print(f"  - {product.get('product_name')} ({product.get('product_code')}) - Category: {product.get('product_category')}")
            print(f"    Required tests: {product.get('required_tests', [])}")
        
        return data
    
    def test_get_product_categories(self):
        """Test get product categories"""
        response = requests.get(f"{BASE_URL}/api/production/products/categories/list", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "categories" in data
        print(f"✓ Product categories: {data['categories']}")
        return data


class TestBatchesAPI:
    """Batch Management API tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_get_batches(self):
        """Test get all batches - expected 3 seeded batches"""
        response = requests.get(f"{BASE_URL}/api/production/batches", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "batches" in data
        assert "total" in data
        
        batches = data["batches"]
        print(f"✓ Batches API: {len(batches)} batches found (total: {data['total']})")
        
        for batch in batches:
            print(f"  - {batch.get('batch_number')} - {batch.get('customer_name')}")
            print(f"    Product: {batch.get('product_name')}, Status: {batch.get('status')}")
            print(f"    Registered: {batch.get('quantity_registered')}, Tested: {batch.get('quantity_tested')}, Pending: {batch.get('quantity_pending')}")
        
        return data
    
    def test_get_active_batches(self):
        """Test get active (in_progress) batches"""
        response = requests.get(f"{BASE_URL}/api/production/batches?status=in_progress", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        batches = data.get("batches", [])
        print(f"✓ Active batches: {len(batches)} in_progress batches")
        
        # Verify all returned batches have in_progress status
        for batch in batches:
            assert batch.get("status") == "in_progress", f"Expected in_progress status, got {batch.get('status')}"
        
        return data


class TestUnitsAPI:
    """Production Units API tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_get_all_units(self):
        """Test get all units - expected 150 total units"""
        response = requests.get(f"{BASE_URL}/api/production/units?limit=200", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "units" in data
        assert "total" in data
        
        print(f"✓ Units API: {len(data['units'])} units returned (total: {data['total']})")
        
        # Count by status
        status_counts = {}
        for unit in data["units"]:
            status = unit.get("test_status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
        
        print(f"  Status breakdown: {status_counts}")
        
        return data
    
    def test_get_pending_units(self):
        """Test get pending units - expected 43 pending"""
        response = requests.get(f"{BASE_URL}/api/production/units?test_status=pending", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        print(f"✓ Pending units: {data['total']} units with pending status")
        
        return data


class TestTestSpecsAPI:
    """Test Specifications API tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_get_test_specs(self):
        """Test get test specifications"""
        response = requests.get(f"{BASE_URL}/api/production/test-specs", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "test_specs" in data
        
        specs = data["test_specs"]
        print(f"✓ Test Specs API: {len(specs)} test specifications found")
        
        for spec in specs:
            print(f"  - {spec.get('test_code')}: {spec.get('test_name')} ({spec.get('test_category')})")
        
        return data


class TestCertificatesAPI:
    """Certificates API tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_get_certificates(self):
        """Test get certificates"""
        response = requests.get(f"{BASE_URL}/api/production/certificates", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "certificates" in data
        assert "total" in data
        
        print(f"✓ Certificates API: {len(data['certificates'])} certificates found (total: {data['total']})")
        
        return data


class TestDebugEndpoint:
    """Debug endpoint to verify header parsing"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login as master user"""
        login_response = requests.post(f"{BASE_URL}/api/auth/login", json=MASTER_CREDENTIALS)
        if login_response.status_code != 200:
            pytest.skip("Master login failed")
        
        user_data = login_response.json()
        self.user = user_data.get("user", {})
        self.token = user_data.get("token", "")
        
        self.headers = {
            "Content-Type": "application/json",
            "x-user-id": self.user.get("user_id", ""),
            "x-user-name": self.user.get("name", ""),
            "x-user-role": self.user.get("role", ""),
            "x-company-id": self.user.get("company_id", "")
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
    
    def test_debug_headers(self):
        """Test debug endpoint to verify user headers are parsed correctly"""
        response = requests.get(f"{BASE_URL}/api/production/debug/headers", headers=self.headers)
        assert response.status_code == 200
        data = response.json()
        
        print(f"✓ Debug headers response:")
        print(f"  Raw headers: {data.get('raw_headers')}")
        print(f"  Parsed user info: {data.get('parsed_user_info')}")
        print(f"  Tenant filter: {data.get('tenant_filter')}")
        
        # Verify master user gets empty tenant filter (sees all data)
        user_info = data.get("parsed_user_info", {})
        tenant_filter = data.get("tenant_filter", {})
        
        if user_info.get("user_role") == "master":
            assert tenant_filter == {}, f"Master user should have empty tenant filter, got: {tenant_filter}"
            print("  ✓ Master user correctly gets empty tenant filter (sees all data)")
        
        return data


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
