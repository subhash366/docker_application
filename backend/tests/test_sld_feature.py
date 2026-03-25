"""
Single Line Diagram (SLD) Feature Tests
Tests the SLD functionality including:
- GET SLD data for a site
- POST upload SLD image
- PUT update markers
- Marker navigation to assets
"""

import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Headers for master user
MASTER_HEADERS = {
    "Content-Type": "application/json",
    "x-user-role": "master",
    "x-user-id": "test-master",
    "x-user-name": "Test Master"
}


class TestSLDGetEndpoint:
    """Tests for GET /api/sites/{site_id}/sld endpoint"""
    
    def test_get_sld_for_existing_site_with_data(self):
        """Test: Get SLD data for SITE-001 which has an uploaded SLD image and markers"""
        response = requests.get(
            f"{BASE_URL}/api/sites/SITE-001/sld",
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert "site_id" in data, "Response should contain site_id"
        assert data["site_id"] == "SITE-001"
        assert "image_url" in data, "Response should contain image_url"
        assert "markers" in data, "Response should contain markers"
        
        # Verify the image URL points to the expected location
        assert data["image_url"] is not None, "image_url should not be null for SITE-001"
        assert "/api/uploads/sld/" in data["image_url"], "image_url should be in uploads/sld folder"
        
        print(f"SUCCESS: GET SLD data for SITE-001 - found {len(data.get('markers', []))} markers")
    
    def test_get_sld_markers_structure(self):
        """Test: Verify markers have correct structure"""
        response = requests.get(
            f"{BASE_URL}/api/sites/SITE-001/sld",
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200
        
        data = response.json()
        markers = data.get("markers", [])
        
        # Should have at least 2 markers based on test data
        assert len(markers) >= 2, f"Expected at least 2 markers, got {len(markers)}"
        
        # Verify marker structure
        for marker in markers:
            assert "id" in marker, "Marker should have id"
            assert "asset_id" in marker, "Marker should have asset_id"
            assert "asset_name" in marker, "Marker should have asset_name"
            assert "asset_type" in marker, "Marker should have asset_type"
            assert "x" in marker, "Marker should have x coordinate"
            assert "y" in marker, "Marker should have y coordinate"
            assert "status" in marker, "Marker should have status"
            
            # Verify coordinate values are within valid range (0-100 percent)
            assert 0 <= marker["x"] <= 100, f"x coordinate should be 0-100, got {marker['x']}"
            assert 0 <= marker["y"] <= 100, f"y coordinate should be 0-100, got {marker['y']}"
        
        print(f"SUCCESS: Markers have correct structure with valid coordinates")
    
    def test_get_sld_for_site_without_sld(self):
        """Test: Get SLD data for a site that doesn't have SLD configured"""
        # Use a site that might not have SLD data
        response = requests.get(
            f"{BASE_URL}/api/sites/NONEXISTENT-SITE/sld",
            headers=MASTER_HEADERS
        )
        
        # Should return 200 with empty/null data, not 404
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert data.get("image_url") is None or data.get("markers", []) == [], \
            "Non-existent site should return null image_url or empty markers"
        
        print("SUCCESS: Non-existent site returns empty SLD data gracefully")


class TestSLDUploadEndpoint:
    """Tests for POST /api/sites/{site_id}/sld/upload endpoint"""
    
    def test_upload_sld_image(self):
        """Test: Upload a test SLD image"""
        # Create a simple test PNG (1x1 pixel)
        import io
        from PIL import Image
        
        # Create a simple image for testing
        img = Image.new('RGB', (100, 100), color='white')
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='PNG')
        img_buffer.seek(0)
        
        test_site_id = "SLD-TEST-SITE"
        
        files = {
            'file': ('test_sld.png', img_buffer, 'image/png')
        }
        
        headers = {
            "x-user-role": "master",
            "x-user-id": "test-master",
            "x-user-name": "Test Master"
        }
        
        response = requests.post(
            f"{BASE_URL}/api/sites/{test_site_id}/sld/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "image_url" in data, "Response should contain image_url"
        assert "message" in data, "Response should contain message"
        assert test_site_id in data["image_url"], "image_url should contain site_id"
        
        print(f"SUCCESS: Uploaded SLD image for {test_site_id}")
    
    def test_verify_uploaded_image_accessible(self):
        """Test: Verify uploaded SLD image is accessible via URL"""
        response = requests.get(
            f"{BASE_URL}/api/uploads/sld/SITE-001_sld.png"
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert response.headers.get("content-type") == "image/png", \
            f"Expected image/png, got {response.headers.get('content-type')}"
        
        print("SUCCESS: SLD image is accessible via URL")


class TestSLDMarkersEndpoint:
    """Tests for PUT /api/sites/{site_id}/sld/markers endpoint"""
    
    def test_update_markers(self):
        """Test: Update markers on SLD diagram"""
        test_site_id = "SLD-MARKER-TEST"
        
        # First, ensure the site has SLD data
        initial_markers = [
            {
                "id": "marker-test-1",
                "asset_id": "TEST-ASSET-001",
                "asset_name": "Test Transformer 1",
                "asset_type": "Transformer",
                "x": 30.5,
                "y": 45.2,
                "status": "normal"
            },
            {
                "id": "marker-test-2",
                "asset_id": "TEST-ASSET-002",
                "asset_name": "Test Breaker 1",
                "asset_type": "circuit_breaker",
                "x": 70.0,
                "y": 55.0,
                "status": "warning"
            }
        ]
        
        response = requests.put(
            f"{BASE_URL}/api/sites/{test_site_id}/sld/markers",
            json={"markers": initial_markers},
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "message" in data, "Response should contain message"
        assert data.get("count") == 2, f"Expected count 2, got {data.get('count')}"
        
        print("SUCCESS: Updated markers on SLD diagram")
    
    def test_verify_markers_persisted(self):
        """Test: Verify markers are persisted after update"""
        test_site_id = "SLD-MARKER-TEST"
        
        # Get the SLD data to verify markers were saved
        response = requests.get(
            f"{BASE_URL}/api/sites/{test_site_id}/sld",
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200
        
        data = response.json()
        markers = data.get("markers", [])
        
        assert len(markers) == 2, f"Expected 2 markers, got {len(markers)}"
        
        # Verify marker data is persisted correctly
        marker_ids = [m["id"] for m in markers]
        assert "marker-test-1" in marker_ids
        assert "marker-test-2" in marker_ids
        
        print("SUCCESS: Markers are persisted correctly")
    
    def test_delete_marker(self):
        """Test: Delete a marker by updating with fewer markers"""
        test_site_id = "SLD-MARKER-TEST"
        
        # Update with only one marker (effectively deleting the second)
        updated_markers = [
            {
                "id": "marker-test-1",
                "asset_id": "TEST-ASSET-001",
                "asset_name": "Test Transformer 1",
                "asset_type": "Transformer",
                "x": 30.5,
                "y": 45.2,
                "status": "normal"
            }
        ]
        
        response = requests.put(
            f"{BASE_URL}/api/sites/{test_site_id}/sld/markers",
            json={"markers": updated_markers},
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200
        assert response.json().get("count") == 1
        
        # Verify only one marker remains
        get_response = requests.get(
            f"{BASE_URL}/api/sites/{test_site_id}/sld",
            headers=MASTER_HEADERS
        )
        
        assert len(get_response.json().get("markers", [])) == 1
        
        print("SUCCESS: Marker deleted successfully")


class TestAssetNavigationFromMarker:
    """Tests for verifying asset navigation from markers works correctly"""
    
    def test_asset_exists_for_marker(self):
        """Test: Verify assets referenced by markers exist"""
        # Get SLD data for SITE-001
        sld_response = requests.get(
            f"{BASE_URL}/api/sites/SITE-001/sld",
            headers=MASTER_HEADERS
        )
        
        assert sld_response.status_code == 200
        
        markers = sld_response.json().get("markers", [])
        
        for marker in markers:
            asset_id = marker.get("asset_id")
            
            # Verify the asset exists
            asset_response = requests.get(
                f"{BASE_URL}/api/assets/{asset_id}",
                headers=MASTER_HEADERS
            )
            
            assert asset_response.status_code == 200, \
                f"Asset {asset_id} referenced by marker should exist"
            
            asset_data = asset_response.json()
            assert asset_data.get("asset_id") == asset_id
            
            print(f"SUCCESS: Asset {asset_id} ({marker.get('asset_name')}) exists and is accessible")
    
    def test_marker_asset_type_matches_asset(self):
        """Test: Verify marker asset_type matches actual asset's asset_type"""
        sld_response = requests.get(
            f"{BASE_URL}/api/sites/SITE-001/sld",
            headers=MASTER_HEADERS
        )
        
        markers = sld_response.json().get("markers", [])
        
        for marker in markers:
            asset_id = marker.get("asset_id")
            marker_asset_type = marker.get("asset_type")
            
            asset_response = requests.get(
                f"{BASE_URL}/api/assets/{asset_id}",
                headers=MASTER_HEADERS
            )
            
            if asset_response.status_code == 200:
                actual_asset_type = asset_response.json().get("asset_type")
                # Note: asset_type might be stored differently (lowercase, with spaces, etc.)
                # So we do a case-insensitive comparison
                assert actual_asset_type.lower().replace("_", " ") == marker_asset_type.lower().replace("_", " ") or \
                       actual_asset_type.lower() == marker_asset_type.lower() or \
                       marker_asset_type.lower() in actual_asset_type.lower(), \
                    f"Marker asset_type '{marker_asset_type}' should match asset's type '{actual_asset_type}'"
        
        print("SUCCESS: Marker asset types match actual assets")


class TestSitesForSLD:
    """Test site endpoints that the SLD feature depends on"""
    
    def test_get_site_by_id(self):
        """Test: Get site details needed by SLD page"""
        response = requests.get(
            f"{BASE_URL}/api/sites/SITE-001",
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data.get("site_id") == "SITE-001"
        assert "site_name" in data
        assert data.get("site_name") == "Manufacturing Plant A"
        
        print(f"SUCCESS: Site SITE-001 accessible - {data.get('site_name')}")
    
    def test_get_assets_for_site(self):
        """Test: Get assets for a site (used to show unmapped assets)"""
        response = requests.get(
            f"{BASE_URL}/api/assets?site_id=SITE-001",
            headers=MASTER_HEADERS
        )
        
        assert response.status_code == 200
        
        assets = response.json()
        assert isinstance(assets, list)
        assert len(assets) > 0, "SITE-001 should have assets"
        
        # Verify asset structure
        for asset in assets[:5]:  # Check first 5 assets
            assert "asset_id" in asset
            assert "asset_name" in asset
            assert "asset_type" in asset
        
        print(f"SUCCESS: Retrieved {len(assets)} assets for SITE-001")


# Run pytest discovery
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
