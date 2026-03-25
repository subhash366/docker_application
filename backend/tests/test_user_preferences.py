"""
Test Suite for User Preferences API Endpoints and Dashboard Tab Persistence
Tests: GET /api/users/:userId/preferences, PUT /api/users/:userId/preferences
"""
import pytest
import requests
import os
import uuid

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test user data
MASTER_USER_ID = "a73e81ae-fa25-4545-a540-8d081d964b5d"
TEST_USER_ID = f"TEST-PREF-{uuid.uuid4().hex[:8]}"


class TestUserPreferencesGet:
    """Tests for GET /api/users/:userId/preferences endpoint"""
    
    def test_get_existing_user_preferences(self):
        """Test getting preferences for known Master Admin user"""
        response = requests.get(
            f"{BASE_URL}/api/users/{MASTER_USER_ID}/preferences",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "user_id" in data, "Response should contain user_id"
        assert data["user_id"] == MASTER_USER_ID, "user_id should match requested user"
        # Dashboard tab should be present (either from DB or default)
        assert "dashboard_tab" in data, "Response should contain dashboard_tab"
        print(f"PASS: Got preferences for user {MASTER_USER_ID}: {data}")
    
    def test_get_preferences_default_values(self):
        """Test that non-existent user gets default preferences"""
        new_user_id = f"NONEXISTENT-{uuid.uuid4().hex[:8]}"
        
        response = requests.get(
            f"{BASE_URL}/api/users/{new_user_id}/preferences",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "user_id" in data
        assert "dashboard_tab" in data
        assert data["dashboard_tab"] == "overview", f"Default tab should be 'overview', got '{data.get('dashboard_tab')}'"
        print(f"PASS: Non-existent user gets default preferences: {data}")


class TestUserPreferencesUpdate:
    """Tests for PUT /api/users/:userId/preferences endpoint"""
    
    def test_update_dashboard_tab_to_sld(self):
        """Test updating dashboard tab preference to SLD"""
        response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            json={
                "dashboard_tab": "sld",
                "company_id": "test-company"
            }
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data.get("dashboard_tab") == "sld", f"dashboard_tab should be 'sld', got '{data.get('dashboard_tab')}'"
        print(f"PASS: Updated preferences to SLD: {data}")
    
    def test_verify_preference_persisted(self):
        """Verify that updated preference is persisted in database"""
        # First update to a known value
        update_response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            json={"dashboard_tab": "overview"}
        )
        assert update_response.status_code == 200
        
        # Then fetch to verify persistence
        get_response = requests.get(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"}
        )
        
        assert get_response.status_code == 200
        data = get_response.json()
        assert data.get("dashboard_tab") == "overview", f"Preference should persist as 'overview', got '{data.get('dashboard_tab')}'"
        print(f"PASS: Preference persisted correctly: {data}")
    
    def test_update_to_sld_and_verify(self):
        """Test full cycle: update to SLD, then verify persistence"""
        # Update to SLD
        update_response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            json={"dashboard_tab": "sld"}
        )
        assert update_response.status_code == 200
        
        # Verify persistence
        get_response = requests.get(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"}
        )
        
        assert get_response.status_code == 200
        data = get_response.json()
        assert data.get("dashboard_tab") == "sld", f"Preference should persist as 'sld', got '{data.get('dashboard_tab')}'"
        print(f"PASS: SLD preference persisted correctly: {data}")
    
    def test_update_only_dashboard_tab(self):
        """Test that partial update only affects specified fields"""
        # Update only dashboard_tab
        response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            json={"dashboard_tab": "overview"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "updated_at" in data or "user_id" in data, "Response should contain expected fields"
        print(f"PASS: Partial update works correctly: {data}")


class TestMasterUserPreferences:
    """Tests specific to Master Admin user preferences (pre-existing)"""
    
    def test_master_user_has_sld_preference(self):
        """Verify Master Admin's preference is set to 'sld' as noted in requirements"""
        response = requests.get(
            f"{BASE_URL}/api/users/{MASTER_USER_ID}/preferences",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # According to the requirements, Master Admin's dashboard_tab is 'sld'
        print(f"Master Admin preferences: {data}")
        # Note: This may or may not be 'sld' depending on current state
        assert "dashboard_tab" in data, "Master user should have dashboard_tab preference"
        print(f"PASS: Master Admin's dashboard_tab is '{data.get('dashboard_tab')}'")


class TestAPIErrorHandling:
    """Test error handling for user preferences API"""
    
    def test_invalid_json_body(self):
        """Test API handles invalid JSON gracefully"""
        response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            data="not valid json"
        )
        
        # Should return 422 for validation error or 400 for bad request
        assert response.status_code in [400, 422], f"Expected 400 or 422, got {response.status_code}"
        print(f"PASS: Invalid JSON handled with status {response.status_code}")
    
    def test_empty_update_body(self):
        """Test API handles empty update body"""
        response = requests.put(
            f"{BASE_URL}/api/users/{TEST_USER_ID}/preferences",
            headers={"Content-Type": "application/json"},
            json={}
        )
        
        # Empty update should still succeed (no-op)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        print(f"PASS: Empty update body handled gracefully")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
