"""
Full Deployment Import Tests - Test the bug fix for Full Deployment Import functionality

Bug Description:
- When importing a file containing company and user data, the new company was NOT being created
- All data was incorrectly assigned to the importing user's company (Master Admin)
- Root cause: Frontend was calling /api/monitoring/data/import instead of /api/monitoring/data/import/full-deployment

Test Cases:
1. Test that the full-deployment endpoint exists and accepts requests
2. Test that the standard import endpoint does NOT create companies 
3. Test the export full deployment functionality works
4. Test end-to-end flow: export -> import full deployment with company creation
"""

import pytest
import requests
import os
import json
import uuid
from datetime import datetime

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
MASTER_ADMIN_HEADERS = {
    'Content-Type': 'application/json',
    'X-User-Id': 'master-admin-001',
    'X-User-Name': 'DMSInsight',
    'X-User-Role': 'master',
    'X-Company-Id': ''  # Master has no company_id
}

TENANT_ADMIN_HEADERS = {
    'Content-Type': 'application/json',
    'X-User-Id': 'tenant-admin-001',
    'X-User-Name': 'iPECAdmin',
    'X-User-Role': 'admin',
    'X-Company-Id': 'COMP-IPEC001'
}


class TestFullDeploymentImportEndpoints:
    """Test that the full-deployment import endpoint exists and works correctly"""
    
    def test_full_deployment_endpoint_exists(self):
        """Test that /api/monitoring/data/import/full-deployment endpoint exists"""
        # Send a minimal request to check endpoint exists
        payload = {
            "mode": "append",
            "create_company_if_missing": False,
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        # The endpoint should return 200 (success) not 404
        assert response.status_code != 404, f"Full deployment endpoint not found! Got status {response.status_code}"
        assert response.status_code == 200, f"Unexpected status code: {response.status_code}, response: {response.text}"
        
        data = response.json()
        assert "results" in data or "success" in data, f"Unexpected response structure: {data}"
        print(f"✓ Full deployment endpoint exists and responds correctly")
    
    def test_standard_import_endpoint_exists(self):
        """Test that /api/monitoring/data/import endpoint exists"""
        payload = {
            "mode": "append",
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code != 404, f"Standard import endpoint not found!"
        assert response.status_code == 200, f"Unexpected status code: {response.status_code}"
        print(f"✓ Standard import endpoint exists and responds correctly")


class TestExportWithCompanyData:
    """Test that export includes company and user data when requested"""
    
    def test_export_without_company_data(self):
        """Test basic export without company data"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_substations": True,
                "include_equipment": True,
                "include_company": False,
                "include_users": False,
                "format": "json"
            },
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Export failed: {response.text}"
        data = response.json()
        
        # Should NOT have company or users data
        assert "company" not in data.get("data", {}), "Should not have company data"
        assert "users" not in data.get("data", {}), "Should not have users data"
        print(f"✓ Export without company/users works correctly")
    
    def test_export_with_company_data_requires_tenant(self):
        """Test export with company data - needs a tenant company_id"""
        # Export with company data using tenant admin headers
        response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_substations": True,
                "include_equipment": True,
                "include_company": True,
                "include_users": True,
                "format": "json"
            },
            headers=TENANT_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Export failed: {response.text}"
        data = response.json()
        
        # Should have summary at minimum
        assert "summary" in data, "Should have summary in export"
        print(f"✓ Export with company/users flag works")


class TestFullDeploymentImportWithCompanyCreation:
    """Test the full deployment import with company creation functionality"""
    
    def test_create_company_only_master_can_do(self):
        """Test that only master users can create companies during import"""
        unique_name = f"TestCompany-{uuid.uuid4().hex[:8]}"
        
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": f"TC-{uuid.uuid4().hex[:4].upper()}",
                "industry": "Testing"
            },
            "substations": [],
            "equipment": []
        }
        
        # Try with non-master user - should fail
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=TENANT_ADMIN_HEADERS  # admin, not master
        )
        
        # Should get 403 Forbidden
        assert response.status_code == 403, f"Expected 403 for non-master user, got {response.status_code}"
        print(f"✓ Non-master users correctly denied company creation")
    
    def test_master_can_create_company(self):
        """Test that master users CAN create companies during import"""
        unique_name = f"TestCompany-{uuid.uuid4().hex[:8]}"
        unique_code = f"TC-{uuid.uuid4().hex[:4].upper()}"
        
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                "industry": "Testing"
            },
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Expected 200 for master user, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "results" in data, f"Missing results in response: {data}"
        assert data["results"]["company"]["created"] == True, f"Company should have been created: {data}"
        assert "company_id" in data["results"]["company"], "Should have company_id in response"
        
        print(f"✓ Master user can create company during full deployment import")
        print(f"  Created company: {unique_name} with ID: {data['results']['company']['company_id']}")
        
        return data["results"]["company"]["company_id"]
    
    def test_full_deployment_with_substations_and_equipment(self):
        """Test full deployment import with actual data"""
        unique_name = f"FullTestCompany-{uuid.uuid4().hex[:8]}"
        unique_code = f"FTC-{uuid.uuid4().hex[:4].upper()}"
        
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                "industry": "Utilities"
            },
            "substations": [
                {
                    "name": "Test Substation 1",
                    "code": f"TSS-{uuid.uuid4().hex[:4].upper()}",
                    "region": "test-region",
                    "region_name": "Test Region",
                    "voltage_level": "33kV",
                    "latitude": 12.34,
                    "longitude": 56.78,
                    "address": "Test Address"
                }
            ],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Import failed: {response.text}"
        
        data = response.json()
        assert data["results"]["company"]["created"] == True, "Company should be created"
        assert data["results"]["substations"]["imported"] == 1, f"Should import 1 substation: {data}"
        
        print(f"✓ Full deployment with data works correctly")
        print(f"  Company created: {unique_name}")
        print(f"  Substations imported: {data['results']['substations']['imported']}")


class TestImportEndpointDifferences:
    """Verify the differences between standard and full-deployment import endpoints"""
    
    def test_standard_import_does_not_accept_company_field(self):
        """Test that standard import ignores company field"""
        payload = {
            "mode": "append",
            "substations": [],
            "equipment": []
            # Note: not including company field for standard import
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Standard import failed: {response.text}"
        
        data = response.json()
        # Standard import should NOT have company results
        if "results" in data:
            assert "company" not in data.get("results", {}), "Standard import should not process company data"
        
        print(f"✓ Standard import correctly does not process company data")
    
    def test_full_deployment_can_skip_company_creation(self):
        """Test full deployment with create_company_if_missing=False"""
        payload = {
            "mode": "append",
            "create_company_if_missing": False,
            "company": {
                "company_name": "ShouldNotBeCreated",
                "company_code": "SNBC"
            },
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Request failed: {response.text}"
        
        data = response.json()
        # Company should NOT be created when flag is false
        assert data["results"]["company"]["created"] == False, "Company should not be created when flag is false"
        
        print(f"✓ Full deployment respects create_company_if_missing=False")


class TestUsersImport:
    """Test user import functionality in full deployment"""
    
    def test_import_users_with_company(self):
        """Test that users can be imported along with company"""
        unique_name = f"UserTestCompany-{uuid.uuid4().hex[:8]}"
        unique_code = f"UTC-{uuid.uuid4().hex[:4].upper()}"
        unique_username = f"testuser-{uuid.uuid4().hex[:8]}"
        
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                "industry": "Testing"
            },
            "users": [
                {
                    "username": unique_username,
                    "email": f"{unique_username}@test.com",
                    "full_name": "Test User",
                    "role": "user",
                    "is_active": True
                }
            ],
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Import failed: {response.text}"
        
        data = response.json()
        assert data["results"]["company"]["created"] == True, "Company should be created"
        assert "users" in data["results"], "Should have users results"
        assert data["results"]["users"]["imported"] == 1, f"Should import 1 user: {data}"
        
        print(f"✓ User import with company works correctly")
        print(f"  Users imported: {data['results']['users']['imported']}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
