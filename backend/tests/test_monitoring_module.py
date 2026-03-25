"""
Online Monitoring Module - Backend API Tests
Tests iPEC PD Monitoring for SEC substations
"""

import pytest
import requests
import os
from datetime import datetime

# Base URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# iPEC Admin credentials
IPEC_ADMIN_CREDENTIALS = {
    "username": "iPECAdmin",
    "password": "Test@123"
}
COMPANY_ID = "COMP-IPEC"

# Test markers for organization
class TestAuthentication:
    """Test iPEC Admin login"""
    
    def test_ipec_admin_login_success(self):
        """Test iPEC Admin can login successfully"""
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            json=IPEC_ADMIN_CREDENTIALS,
            headers={"Content-Type": "application/json"}
        )
        print(f"Login response status: {response.status_code}")
        assert response.status_code == 200, f"Login failed: {response.text}"
        
        data = response.json()
        assert "user_id" in data or "user" in data, "Login should return user info"
        print(f"Login successful for iPECAdmin")

    def test_ipec_admin_login_invalid_password(self):
        """Test login fails with wrong password"""
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            json={"username": "iPECAdmin", "password": "WrongPassword"},
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code in [401, 400], "Should reject wrong password"
        print(f"Correctly rejected wrong password")


class TestDashboardAPI:
    """Test Monitoring Dashboard Summary API"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        """Setup headers with iPEC tenant info"""
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }
    
    def test_get_dashboard_summary(self):
        """Test dashboard summary returns all required stats"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/dashboard/summary",
            headers=self.headers
        )
        print(f"Dashboard Summary status: {response.status_code}")
        assert response.status_code == 200, f"Dashboard summary failed: {response.text}"
        
        data = response.json()
        
        # Verify summary structure
        assert "total_substations" in data, "Should have total_substations"
        assert "total_equipment" in data, "Should have total_equipment"
        assert "health_summary" in data, "Should have health_summary"
        assert "alarm_summary" in data, "Should have alarm_summary"
        assert "regions" in data, "Should have regions"
        
        # Verify health summary structure
        health = data["health_summary"]
        assert "healthy" in health, "Health should have healthy count"
        assert "warning" in health, "Health should have warning count"
        assert "critical" in health, "Health should have critical count"
        
        # Verify alarm summary structure
        alarms = data["alarm_summary"]
        assert "critical" in alarms, "Alarms should have critical count"
        assert "warning" in alarms, "Alarms should have warning count"
        
        print(f"Dashboard: {data['total_substations']} substations, {data['total_equipment']} equipment")
        print(f"Health: {health}")
        print(f"Alarms: {alarms}")

    def test_dashboard_has_16_substations(self):
        """Verify 16 substations are seeded (4 regions x 4 avg)"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/dashboard/summary",
            headers=self.headers
        )
        data = response.json()
        
        # Based on seed data: 4 central + 4 eastern + 3 southern + 5 western = 16
        assert data["total_substations"] == 16, f"Expected 16 substations, got {data['total_substations']}"
        print(f"✓ Confirmed 16 substations seeded")


class TestRegionsAPI:
    """Test Regions API"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }
    
    def test_get_all_regions(self):
        """Test regions endpoint returns 4 SEC regions"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/regions",
            headers=self.headers
        )
        print(f"Regions status: {response.status_code}")
        assert response.status_code == 200, f"Regions failed: {response.text}"
        
        data = response.json()
        assert "regions" in data, "Should have regions array"
        
        regions = data["regions"]
        assert len(regions) == 4, f"Expected 4 regions, got {len(regions)}"
        
        region_codes = [r["region"] for r in regions]
        expected = ["central", "eastern", "southern", "western"]
        for exp in expected:
            assert exp in region_codes, f"Missing region: {exp}"
        
        print(f"✓ All 4 SEC regions found: {region_codes}")
        
    def test_region_has_summary_stats(self):
        """Test each region has required summary statistics"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/regions",
            headers=self.headers
        )
        data = response.json()
        
        for region in data["regions"]:
            assert "substation_count" in region, f"Region {region['region']} missing substation_count"
            assert "equipment_count" in region, f"Region {region['region']} missing equipment_count"
            assert "alarm_count" in region, f"Region {region['region']} missing alarm_count"
            print(f"Region {region['region']}: {region['substation_count']} substations, {region['equipment_count']} equipment, {region['alarm_count']} alarms")


class TestSubstationsAPI:
    """Test Substations CRUD API"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }
    
    def test_get_all_substations(self):
        """Test get all substations returns list"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/substations",
            headers=self.headers
        )
        print(f"Substations status: {response.status_code}")
        assert response.status_code == 200, f"Substations failed: {response.text}"
        
        data = response.json()
        assert "substations" in data, "Should have substations array"
        assert "total" in data, "Should have total count"
        
        substations = data["substations"]
        assert len(substations) == 16, f"Expected 16 substations, got {len(substations)}"
        
        print(f"✓ Retrieved {len(substations)} substations")

    def test_filter_substations_by_region(self):
        """Test filtering substations by region"""
        # Test Central region (4 substations)
        response = requests.get(
            f"{BASE_URL}/api/monitoring/substations?region=central",
            headers=self.headers
        )
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["substations"]) == 4, f"Central should have 4 substations, got {len(data['substations'])}"
        
        # Verify all returned substations are in central region
        for ss in data["substations"]:
            assert ss["region"] == "central", f"Substation {ss['name']} should be in central region"
        
        print(f"✓ Central region filter works: {len(data['substations'])} substations")

    def test_substation_has_required_fields(self):
        """Test substation has all required fields"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/substations",
            headers=self.headers
        )
        data = response.json()
        
        substation = data["substations"][0]
        required_fields = ["substation_id", "name", "code", "region", "region_name", 
                          "voltage_level", "status", "equipment_count", "alarm_count"]
        
        for field in required_fields:
            assert field in substation, f"Substation missing field: {field}"
        
        print(f"✓ Substation has all required fields")

    def test_get_substation_by_id(self):
        """Test get single substation by ID"""
        # First get a substation ID
        response = requests.get(
            f"{BASE_URL}/api/monitoring/substations",
            headers=self.headers
        )
        substations = response.json()["substations"]
        substation_id = substations[0]["substation_id"]
        
        # Get single substation
        response = requests.get(
            f"{BASE_URL}/api/monitoring/substations/{substation_id}",
            headers=self.headers
        )
        print(f"Get substation {substation_id} status: {response.status_code}")
        assert response.status_code == 200, f"Get substation failed: {response.text}"
        
        data = response.json()
        assert data["substation_id"] == substation_id
        assert "equipment" in data, "Single substation should include equipment list"
        assert "active_alarms" in data, "Single substation should include active alarms"
        
        print(f"✓ Retrieved substation: {data['name']} with {len(data.get('equipment', []))} equipment")


class TestEquipmentAPI:
    """Test Equipment CRUD API"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }
    
    def test_get_all_equipment(self):
        """Test get all equipment"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment",
            headers=self.headers
        )
        print(f"Equipment status: {response.status_code}")
        assert response.status_code == 200, f"Equipment failed: {response.text}"
        
        data = response.json()
        assert "equipment" in data, "Should have equipment array"
        assert "total" in data, "Should have total count"
        
        equipment_list = data["equipment"]
        assert len(equipment_list) > 0, "Should have equipment items"
        
        print(f"✓ Retrieved {len(equipment_list)} equipment items, total: {data['total']}")

    def test_equipment_has_pd_readings(self):
        """Test equipment has PD level readings"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment",
            headers=self.headers
        )
        data = response.json()
        
        equipment = data["equipment"][0]
        assert "current_readings" in equipment, "Equipment should have current_readings"
        
        readings = equipment["current_readings"]
        assert "pd_level_pc" in readings, "Readings should have pd_level_pc"
        assert "temperature_c" in readings, "Readings should have temperature_c"
        
        print(f"✓ Equipment {equipment['name']}: PD={readings['pd_level_pc']} pC, Temp={readings['temperature_c']}°C")

    def test_filter_equipment_by_health_status(self):
        """Test filtering equipment by health status"""
        # Filter for critical equipment
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment?health_status=critical",
            headers=self.headers
        )
        assert response.status_code == 200
        
        data = response.json()
        # Verify all returned equipment are critical
        for eq in data["equipment"]:
            assert eq["health_status"] == "critical", f"Equipment {eq['name']} should be critical"
        
        print(f"✓ Critical filter works: {len(data['equipment'])} critical equipment")

    def test_filter_equipment_by_region(self):
        """Test filtering equipment by region"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment?region=eastern",
            headers=self.headers
        )
        assert response.status_code == 200
        
        data = response.json()
        for eq in data["equipment"]:
            assert eq["region"] == "eastern", f"Equipment should be in eastern region"
        
        print(f"✓ Eastern region filter works: {len(data['equipment'])} equipment")

    def test_get_equipment_detail(self):
        """Test get equipment detail with readings"""
        # First get an equipment ID
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment",
            headers=self.headers
        )
        equipment_list = response.json()["equipment"]
        equipment_id = equipment_list[0]["equipment_id"]
        
        # Get equipment detail
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment/{equipment_id}",
            headers=self.headers
        )
        print(f"Get equipment {equipment_id} status: {response.status_code}")
        assert response.status_code == 200, f"Get equipment detail failed: {response.text}"
        
        data = response.json()
        assert data["equipment_id"] == equipment_id
        assert "recent_readings" in data, "Should include recent_readings"
        assert "alarms" in data, "Should include alarms history"
        assert "thresholds" in data, "Should include thresholds"
        
        print(f"✓ Equipment detail: {data['name']}, {len(data.get('recent_readings', []))} readings")

    def test_get_equipment_readings(self):
        """Test get equipment historical readings"""
        # First get an equipment ID
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment",
            headers=self.headers
        )
        equipment_list = response.json()["equipment"]
        equipment_id = equipment_list[0]["equipment_id"]
        
        # Get readings for last 24 hours
        response = requests.get(
            f"{BASE_URL}/api/monitoring/equipment/{equipment_id}/readings?hours=24",
            headers=self.headers
        )
        print(f"Equipment readings status: {response.status_code}")
        assert response.status_code == 200, f"Equipment readings failed: {response.text}"
        
        data = response.json()
        assert "readings" in data, "Should have readings array"
        assert "count" in data, "Should have count"
        
        print(f"✓ Retrieved {data['count']} readings for {data.get('equipment_name', equipment_id)}")


class TestAlarmsAPI:
    """Test Alarms CRUD and Actions API"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }
    
    def test_get_all_alarms(self):
        """Test get all alarms"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms",
            headers=self.headers
        )
        print(f"Alarms status: {response.status_code}")
        assert response.status_code == 200, f"Alarms failed: {response.text}"
        
        data = response.json()
        assert "alarms" in data, "Should have alarms array"
        assert "total" in data, "Should have total count"
        
        print(f"✓ Retrieved {len(data['alarms'])} alarms, total: {data['total']}")

    def test_get_active_alarms(self):
        """Test get active alarms endpoint"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms/active",
            headers=self.headers
        )
        print(f"Active alarms status: {response.status_code}")
        assert response.status_code == 200, f"Active alarms failed: {response.text}"
        
        data = response.json()
        assert "alarms" in data, "Should have alarms array"
        assert "count" in data, "Should have count"
        
        # Verify all returned alarms are active or acknowledged (not resolved)
        for alarm in data["alarms"]:
            assert alarm["status"] in ["active", "acknowledged"], f"Active endpoint should not return resolved alarms"
        
        print(f"✓ Retrieved {data['count']} active/acknowledged alarms")

    def test_filter_alarms_by_severity(self):
        """Test filtering alarms by severity"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms?severity=critical",
            headers=self.headers
        )
        assert response.status_code == 200
        
        data = response.json()
        for alarm in data["alarms"]:
            assert alarm["severity"] == "critical", f"Alarm should be critical"
        
        print(f"✓ Critical alarms filter works: {len(data['alarms'])} critical alarms")

    def test_filter_alarms_by_status(self):
        """Test filtering alarms by status"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms?status=active",
            headers=self.headers
        )
        assert response.status_code == 200
        
        data = response.json()
        for alarm in data["alarms"]:
            assert alarm["status"] == "active", f"Alarm should be active"
        
        print(f"✓ Active status filter works: {len(data['alarms'])} active alarms")

    def test_alarm_has_required_fields(self):
        """Test alarm has all required fields"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms",
            headers=self.headers
        )
        data = response.json()
        
        if len(data["alarms"]) > 0:
            alarm = data["alarms"][0]
            required_fields = ["alarm_id", "equipment_id", "equipment_name", "substation_id", 
                             "substation_name", "severity", "status", "message", "created_at"]
            
            for field in required_fields:
                assert field in alarm, f"Alarm missing field: {field}"
            
            print(f"✓ Alarm has all required fields")
        else:
            print("⚠ No alarms to verify fields")

    def test_acknowledge_alarm(self):
        """Test acknowledging an active alarm"""
        # First get an active alarm
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms?status=active",
            headers=self.headers
        )
        data = response.json()
        
        if len(data["alarms"]) == 0:
            pytest.skip("No active alarms to acknowledge")
        
        alarm_id = data["alarms"][0]["alarm_id"]
        
        # Acknowledge the alarm
        response = requests.post(
            f"{BASE_URL}/api/monitoring/alarms/{alarm_id}/acknowledge",
            headers=self.headers,
            json={"notes": "Test acknowledgement from pytest"}
        )
        print(f"Acknowledge alarm status: {response.status_code}")
        assert response.status_code == 200, f"Acknowledge failed: {response.text}"
        
        result = response.json()
        assert "message" in result, "Should have success message"
        
        print(f"✓ Acknowledged alarm {alarm_id}")

    def test_resolve_alarm(self):
        """Test resolving an acknowledged/active alarm"""
        # First get an acknowledged or active alarm
        response = requests.get(
            f"{BASE_URL}/api/monitoring/alarms?status=acknowledged",
            headers=self.headers
        )
        data = response.json()
        
        if len(data["alarms"]) == 0:
            # Try active alarms
            response = requests.get(
                f"{BASE_URL}/api/monitoring/alarms?status=active",
                headers=self.headers
            )
            data = response.json()
            if len(data["alarms"]) == 0:
                pytest.skip("No alarms to resolve")
        
        alarm_id = data["alarms"][0]["alarm_id"]
        
        # Resolve the alarm
        response = requests.post(
            f"{BASE_URL}/api/monitoring/alarms/{alarm_id}/resolve",
            headers=self.headers,
            json={"resolution_notes": "Test resolution from pytest - issue fixed"}
        )
        print(f"Resolve alarm status: {response.status_code}")
        assert response.status_code == 200, f"Resolve failed: {response.text}"
        
        result = response.json()
        assert "message" in result, "Should have success message"
        
        print(f"✓ Resolved alarm {alarm_id}")


class TestAnalyticsAPI:
    """Test Analytics endpoints"""
    
    @pytest.fixture(autouse=True)
    def setup_headers(self):
        self.headers = {
            "Content-Type": "application/json",
            "X-User-Id": "USER-IPEC-ADMIN",
            "X-User-Name": "Ahmed Al-Rashid",
            "X-User-Role": "admin",
            "X-Company-Id": COMPANY_ID
        }

    def test_get_pd_trends(self):
        """Test PD trends analytics endpoint"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/analytics/trends?days=7",
            headers=self.headers
        )
        print(f"PD Trends status: {response.status_code}")
        assert response.status_code == 200, f"PD Trends failed: {response.text}"
        
        data = response.json()
        assert "daily_trends" in data, "Should have daily_trends"
        assert "period_days" in data, "Should have period_days"
        
        print(f"✓ Retrieved {len(data['daily_trends'])} days of trend data")

    def test_get_health_distribution(self):
        """Test health distribution analytics endpoint"""
        response = requests.get(
            f"{BASE_URL}/api/monitoring/analytics/health-distribution",
            headers=self.headers
        )
        print(f"Health Distribution status: {response.status_code}")
        assert response.status_code == 200, f"Health Distribution failed: {response.text}"
        
        data = response.json()
        assert "by_health_status" in data, "Should have by_health_status"
        assert "by_equipment_type" in data, "Should have by_equipment_type"
        
        print(f"✓ Health distribution: {data['by_health_status']}")


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
