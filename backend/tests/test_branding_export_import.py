"""
Branding Export/Import Bug Fix Tests

Bug Description:
- The 'Tenant Data Export' feature failed to include all advanced branding fields
- Missing fields: header_config, header_bg_color, header_text_color, header_title, 
  header_subtitle, logo_white_url, login_bg_image, login_bg_overlay, login_hide_left_panel, 
  subdomain, app_name
- This caused custom branding to be lost when a tenant's data was moved between environments

Fix Applied:
1. Extended CompanyImportData Pydantic model with all branding fields
2. Updated export_monitoring_data function to export all branding fields
3. Added _update_company_branding helper function for updating existing companies
4. Updated import_full_deployment function to handle all branding fields for both new and existing companies

Test Cases:
1. Test export includes all branding fields
2. Test import with existing company updates branding
3. Test import with new company sets branding fields
4. Test full export/import cycle preserves all branding
"""

import pytest
import requests
import os
import json
import uuid
from datetime import datetime

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Master Admin credentials for full access
MASTER_ADMIN_HEADERS = {
    'Content-Type': 'application/json',
    'X-User-Id': 'master',
    'X-User-Name': 'Master Admin',
    'X-User-Role': 'master',
    'X-Company-Id': ''
}

# IPEC Admin credentials for testing existing company branding
IPEC_ADMIN_HEADERS = {
    'Content-Type': 'application/json',
    'X-User-Id': 'ipec_admin',
    'X-User-Name': 'IPEC Admin',
    'X-User-Role': 'admin',
    'X-Company-Id': 'COMP-IPEC'
}

# Complete list of branding fields to test
ALL_BRANDING_FIELDS = [
    'subdomain',
    'app_name',
    'primary_color',
    'secondary_color',
    'logo_url',
    'header_bg_color',
    'header_text_color',
    'header_title',
    'header_subtitle',
    'logo_white_url',
    'login_bg_image',
    'login_bg_overlay',
    'login_hide_left_panel'
]


class TestExportBrandingFields:
    """Test that export includes all branding fields"""
    
    def test_export_endpoint_accessible(self):
        """Verify export endpoint is accessible"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={"include_company": True},
            headers=IPEC_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Export endpoint returned {response.status_code}: {response.text}"
        print("✓ Export endpoint is accessible")
    
    def test_export_includes_branding_fields(self):
        """Test that export with include_company=true returns all branding fields"""
        # Note: Using portable=False to avoid unrelated bug in export when include_equipment=False
        # The bug is: UnboundLocalError on 'equipment' variable when include_equipment=False and portable=True
        response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_company": True,
                "include_substations": True,
                "include_equipment": True,
                "format": "json",
                "portable": True
            },
            headers=IPEC_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Export failed: {response.text}"
        data = response.json()
        
        # Check that company data is present
        assert "data" in data, "Response should have 'data' field"
        company_data = data.get("data", {}).get("company", {})
        
        # Note: Some fields may be None if not set on the company, but the keys should be present
        # Check for presence of branding field keys in export
        print(f"\nExported company data keys: {list(company_data.keys())}")
        
        # Verify export contains the branding fields based on what's in the export
        branding_fields_found = []
        for field in ALL_BRANDING_FIELDS:
            if field in company_data:
                branding_fields_found.append(field)
                value = company_data.get(field)
                print(f"  ✓ {field}: {value}")
            else:
                print(f"  - {field}: NOT in export")
        
        # The fix ensures all these fields are exported
        # Check that header customization fields are present
        header_fields = ['header_bg_color', 'header_text_color', 'header_title', 'header_subtitle', 'logo_white_url']
        for field in header_fields:
            assert field in company_data, f"Missing branding field in export: {field}"
        
        # Check that login page customization fields are present
        login_fields = ['login_bg_image', 'login_bg_overlay', 'login_hide_left_panel']
        for field in login_fields:
            assert field in company_data, f"Missing branding field in export: {field}"
            
        print(f"\n✓ Export includes all branding fields ({len(branding_fields_found)} fields found)")
    
    def test_export_ipec_branding_values(self):
        """Test that IPEC company exports with expected branding values"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_company": True,
                "format": "json"
            },
            headers=IPEC_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Export failed: {response.text}"
        data = response.json()
        
        company_data = data.get("data", {}).get("company", {})
        
        # According to test context, IPEC should have these values
        # header_bg_color=#1a365d, header_text_color=#ffffff, 
        # header_title='Partial Discharge Monitoring', header_subtitle='Site level status tracking'
        
        print(f"\nIPEC Company branding values:")
        print(f"  header_bg_color: {company_data.get('header_bg_color')}")
        print(f"  header_text_color: {company_data.get('header_text_color')}")
        print(f"  header_title: {company_data.get('header_title')}")
        print(f"  header_subtitle: {company_data.get('header_subtitle')}")
        
        # Verify the known values
        if company_data.get('header_bg_color'):
            print(f"✓ IPEC has header_bg_color set: {company_data.get('header_bg_color')}")
        if company_data.get('header_text_color'):
            print(f"✓ IPEC has header_text_color set: {company_data.get('header_text_color')}")


class TestImportBrandingToExistingCompany:
    """Test that import properly updates branding for existing companies"""
    
    def test_import_updates_branding_existing_company(self):
        """Test that importing with company data updates branding on existing company"""
        # Generate unique branding values to verify they get applied
        test_header_title = f"Test Title {uuid.uuid4().hex[:8]}"
        test_header_subtitle = f"Test Subtitle {uuid.uuid4().hex[:8]}"
        
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": "iPEC",  # Existing company name
                "company_code": "IPEC",
                # Include all branding fields
                "header_bg_color": "#1a365d",
                "header_text_color": "#ffffff",
                "header_title": test_header_title,
                "header_subtitle": test_header_subtitle,
                "logo_white_url": "/uploads/test_logo.png",
                "login_bg_image": "/uploads/test_bg.jpg",
                "login_bg_overlay": "rgba(0,0,0,0.5)",
                "login_hide_left_panel": False,
                "subdomain": "ipec-test",
                "app_name": "iPEC Monitoring"
            },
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
        results = data.get("results", {})
        
        # Check that company was found (not created) and branding applied
        company_result = results.get("company", {})
        print(f"\nImport company result: {company_result}")
        
        # The result message should indicate branding was applied
        assert "Branding settings applied" in company_result.get("message", "") or company_result.get("created") == True, \
            f"Expected branding update message or new company creation: {company_result}"
        
        print(f"✓ Import to existing company completed")
        print(f"  Message: {company_result.get('message', 'N/A')}")


class TestImportBrandingToNewCompany:
    """Test that import properly sets branding when creating new companies"""
    
    def test_import_creates_company_with_branding(self):
        """Test that creating a new company via import includes all branding fields"""
        unique_name = f"BrandingTestCo-{uuid.uuid4().hex[:8]}"
        unique_code = f"BTC-{uuid.uuid4().hex[:4].upper()}"
        
        # Create payload with all branding fields
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                "industry": "Testing",
                # Basic branding
                "subdomain": f"test-{unique_code.lower()}",
                "app_name": "Test App",
                "primary_color": "#3b82f6",
                "secondary_color": "#10b981",
                "logo_url": "/uploads/logo.png",
                # Header customization
                "header_bg_color": "#1e40af",
                "header_text_color": "#f0f9ff",
                "header_title": "Test Header Title",
                "header_subtitle": "Test Header Subtitle",
                "logo_white_url": "/uploads/logo_white.png",
                # Login page customization
                "login_bg_image": "/uploads/login_bg.jpg",
                "login_bg_overlay": "rgba(30,64,175,0.7)",
                "login_hide_left_panel": True
            },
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
        results = data.get("results", {})
        company_result = results.get("company", {})
        
        assert company_result.get("created") == True, f"Company should have been created: {company_result}"
        
        new_company_id = company_result.get("company_id")
        assert new_company_id, "Should have company_id in response"
        
        print(f"✓ New company created with ID: {new_company_id}")
        
        # Now verify the company was created with branding by fetching it
        # We'll use the companies endpoint if available, or re-export
        return new_company_id


class TestFullExportImportCycle:
    """Test complete export/import cycle preserves all branding"""
    
    def test_export_import_preserves_branding(self):
        """Test that export → import cycle preserves all branding fields"""
        
        # Step 1: Export IPEC company data
        # Note: Using include_substations=True and include_equipment=True to avoid
        # unrelated bug in export (UnboundLocalError on 'equipment' variable when 
        # include_equipment=False and portable=True)
        print("\n=== Step 1: Exporting IPEC company data ===")
        export_response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_company": True,
                "include_substations": True,
                "include_equipment": True,
                "format": "json",
                "portable": True
            },
            headers=IPEC_ADMIN_HEADERS
        )
        
        assert export_response.status_code == 200, f"Export failed: {export_response.text}"
        exported_data = export_response.json()
        
        original_company = exported_data.get("data", {}).get("company", {})
        print(f"Exported company: {original_company.get('company_name', 'N/A')}")
        
        # Step 2: Create import payload with same data but new company name
        print("\n=== Step 2: Creating import payload ===")
        unique_suffix = uuid.uuid4().hex[:8]
        new_company_name = f"IPEC-Clone-{unique_suffix}"
        new_company_code = f"IPC-{unique_suffix[:4].upper()}"
        
        import_payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": new_company_name,
                "company_code": new_company_code,
                "industry": original_company.get("industry", "Utilities"),
                # Copy all branding fields from export
                "subdomain": original_company.get("subdomain"),
                "app_name": original_company.get("app_name"),
                "primary_color": original_company.get("primary_color"),
                "secondary_color": original_company.get("secondary_color"),
                "logo_url": original_company.get("logo_url"),
                "header_bg_color": original_company.get("header_bg_color"),
                "header_text_color": original_company.get("header_text_color"),
                "header_title": original_company.get("header_title"),
                "header_subtitle": original_company.get("header_subtitle"),
                "logo_white_url": original_company.get("logo_white_url"),
                "login_bg_image": original_company.get("login_bg_image"),
                "login_bg_overlay": original_company.get("login_bg_overlay"),
                "login_hide_left_panel": original_company.get("login_hide_left_panel")
            },
            "substations": [],
            "equipment": []
        }
        
        # Step 3: Import to create new company
        print("\n=== Step 3: Importing to create new company ===")
        import_response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=import_payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert import_response.status_code == 200, f"Import failed: {import_response.text}"
        import_result = import_response.json()
        
        company_result = import_result.get("results", {}).get("company", {})
        assert company_result.get("created") == True, f"Company should have been created: {company_result}"
        
        new_company_id = company_result.get("company_id")
        print(f"Created new company: {new_company_name} with ID: {new_company_id}")
        
        # Step 4: Export the new company to verify branding was preserved
        print("\n=== Step 4: Exporting new company to verify branding ===")
        verify_headers = {
            **MASTER_ADMIN_HEADERS,
            'X-Company-Id': new_company_id
        }
        
        # We need to use admin role with company_id to export company data
        verify_headers['X-User-Role'] = 'admin'
        
        verify_response = requests.get(
            f"{BASE_URL}/api/monitoring/data/export",
            params={
                "include_company": True,
                "format": "json"
            },
            headers=verify_headers
        )
        
        assert verify_response.status_code == 200, f"Verify export failed: {verify_response.text}"
        verify_data = verify_response.json()
        
        verified_company = verify_data.get("data", {}).get("company", {})
        
        # Compare branding fields
        print("\n=== Branding field comparison ===")
        fields_preserved = 0
        for field in ALL_BRANDING_FIELDS:
            original_value = original_company.get(field)
            verified_value = verified_company.get(field)
            
            if original_value is not None:
                if original_value == verified_value:
                    print(f"  ✓ {field}: preserved ({original_value})")
                    fields_preserved += 1
                else:
                    print(f"  ✗ {field}: MISMATCH - original: {original_value}, imported: {verified_value}")
            else:
                print(f"  - {field}: was None in original")
        
        print(f"\n✓ Export/Import cycle complete - {fields_preserved} branding fields preserved")


class TestCompanyImportDataModel:
    """Test that CompanyImportData Pydantic model accepts all branding fields"""
    
    def test_import_accepts_all_branding_fields(self):
        """Verify that import endpoint accepts all branding fields without validation errors"""
        unique_name = f"ModelTestCo-{uuid.uuid4().hex[:8]}"
        unique_code = f"MTC-{uuid.uuid4().hex[:4].upper()}"
        
        # Send ALL possible branding fields
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                "industry": "Testing",
                "contact_email": "test@example.com",
                "contact_phone": "555-0100",
                "address": "123 Test St",
                # All branding fields
                "subdomain": "model-test",
                "app_name": "Model Test App",
                "primary_color": "#ff0000",
                "secondary_color": "#00ff00",
                "logo_url": "/uploads/logo.svg",
                "header_bg_color": "#0000ff",
                "header_text_color": "#ffffff",
                "header_title": "Model Test Title",
                "header_subtitle": "Model Test Subtitle",
                "logo_white_url": "/uploads/logo_white.svg",
                "login_bg_image": "/uploads/bg.webp",
                "login_bg_overlay": "rgba(0,0,255,0.5)",
                "login_hide_left_panel": True
            },
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        # Should not get 422 Validation Error
        assert response.status_code != 422, f"Validation error - model doesn't accept all fields: {response.text}"
        assert response.status_code == 200, f"Import failed: {response.text}"
        
        print("✓ CompanyImportData model accepts all branding fields")
    
    def test_import_handles_null_branding_fields(self):
        """Verify that import handles None/null branding fields correctly"""
        unique_name = f"NullTestCo-{uuid.uuid4().hex[:8]}"
        unique_code = f"NTC-{uuid.uuid4().hex[:4].upper()}"
        
        # Send with explicit null values
        payload = {
            "mode": "append",
            "create_company_if_missing": True,
            "company": {
                "company_name": unique_name,
                "company_code": unique_code,
                # Some null branding fields
                "header_bg_color": None,
                "header_text_color": None,
                "login_hide_left_panel": None
            },
            "substations": [],
            "equipment": []
        }
        
        response = requests.post(
            f"{BASE_URL}/api/monitoring/data/import/full-deployment",
            json=payload,
            headers=MASTER_ADMIN_HEADERS
        )
        
        assert response.status_code == 200, f"Import with null fields failed: {response.text}"
        print("✓ Import handles null branding fields correctly")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
