# DMS Insight - Test Plan Document
## Features Implemented on Mar 5, 2026

This document provides comprehensive test scenarios for the features implemented in this session. Use this for thorough QA testing.

---

## Table of Contents
1. [Company Factory Reset Feature](#1-company-factory-reset-feature)
2. [AI Demo Company Generator](#2-ai-demo-company-generator)
3. [Region Risk Heatmap Widget - Dynamic Layout](#3-region-risk-heatmap-widget---dynamic-layout)
4. [GridTech Seed Script Fix](#4-gridtech-seed-script-fix)
5. [Test Credentials](#5-test-credentials)

---

## 1. Company Factory Reset Feature

### Feature Overview
- **Purpose**: Allows Master Admin to clear all operational data for a company while preserving company record and users
- **Access**: Administration → Company Management → Actions column → Factory Reset button (red rotate icon)
- **Availability**: Master Admin only

### Backend Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/companies/{company_id}/data-stats` | GET | Get data counts before deletion |
| `/api/companies/{company_id}/factory-reset` | DELETE | Execute factory reset |

### Data Deleted
- Sites
- Assets
- Test Records
- Substations (Online Monitoring)
- Equipment (Online Monitoring)
- Cross-Module Links
- Readings

### Data Preserved
- Company record
- User accounts

### Test Scenarios

#### TC-FR-001: Access Control - Master Admin Only
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as Company Admin (e.g., GridTechAdmin) | Login successful |
| 2 | Navigate to Company Management | Page loads |
| 3 | Check Actions column | Factory Reset button should NOT be visible |
| 4 | Logout and login as Master Admin (DMSInsight) | Login successful |
| 5 | Navigate to Company Management | Page loads |
| 6 | Check Actions column | Factory Reset button (red rotate icon) should be visible |

#### TC-FR-002: Data Stats Display
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as Master Admin | Login successful |
| 2 | Navigate to Company Management | Page loads |
| 3 | Click Factory Reset button for a company with data | Dialog opens |
| 4 | Verify dialog content | Should show: Company name & ID, Data counts (sites, assets, test records, substations, equipment, cross links), Users count with "will be preserved" note |

#### TC-FR-003: Safety Confirmation - Incorrect Name
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Factory Reset dialog for any company | Dialog opens |
| 2 | Type incorrect company name in confirmation field | "Reset All Data" button remains disabled |
| 3 | Type partial company name | Button remains disabled |
| 4 | Leave field empty | Button remains disabled |

#### TC-FR-004: Safety Confirmation - Correct Name
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Factory Reset dialog for "GridTech Industries" | Dialog opens |
| 2 | Type exactly "GridTech Industries" | "Reset All Data" button becomes enabled |
| 3 | Click "Reset All Data" | Loading spinner appears, then success message |

#### TC-FR-005: Verify Data Deletion
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Note data counts before reset | Record: X sites, Y assets, etc. |
| 2 | Execute factory reset | Success message displayed |
| 3 | Close dialog and refresh page | Company still exists in list |
| 4 | Login as the reset company's admin | Login successful (users preserved) |
| 5 | Check Asset Performance module | 0 sites, 0 assets |
| 6 | Check Online Monitoring module | 0 substations, 0 equipment |

#### TC-FR-006: Audit Log Verification
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Execute factory reset for a company | Reset successful |
| 2 | Check database `audit_logs` collection | New entry with action: "FACTORY_RESET", entity details, performed_by info, data_deleted counts, timestamp |

#### TC-FR-007: Cancel Operation
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Factory Reset dialog | Dialog opens |
| 2 | Click "Cancel" button | Dialog closes |
| 3 | Verify company data | No data was deleted |

---

## 2. AI Demo Company Generator

### Feature Overview
- **Purpose**: Generate realistic demo companies with AI-parsed natural language prompts
- **Access**: Administration → Company Management → "Create Demo Company" button (purple wand icon)
- **Availability**: Master Admin only
- **AI Model**: GPT-4o via Emergent LLM Key

### Backend Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/admin/generate-demo-company` | POST | Generate demo company from prompt |
| `/api/admin/demo-generator/examples` | GET | Get example prompts |

### Generated Data
- Company record
- Admin user (password: Admin@123)
- Sites (Asset Performance)
- Assets with test records
- Substations (Online Monitoring)
- Equipment
- Cross-module links

### Test Scenarios

#### TC-DG-001: Access Control - Master Admin Only
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as Company Admin | Login successful |
| 2 | Navigate to Company Management | Page loads |
| 3 | Check for "Create Demo Company" button | Button should NOT be visible |
| 4 | Login as Master Admin | Login successful |
| 5 | Navigate to Company Management | Button should be visible (purple wand icon) |

#### TC-DG-002: Dialog UI Elements
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Click "Create Demo Company" button | Dialog opens |
| 2 | Verify dialog contains | Title: "AI Demo Company Generator", Password reminder note (Admin@123), Text area for prompt, 5 example prompt buttons, Cancel and Generate buttons |

#### TC-DG-003: Example Prompts Loading
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Demo Generator dialog | Dialog opens |
| 2 | Verify example prompts displayed | 5 examples: Power Utility, Small Manufacturer, Oil & Gas, Renewable Energy, Mining |
| 3 | Click any example prompt | Prompt text fills into the text area |

#### TC-DG-004: Generate - Power Utility (Full)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Click "Power Utility - Full" example | Prompt fills in |
| 2 | Click "Generate Demo Company" | Loading spinner with "Generating..." message |
| 3 | Wait for completion (15-30 seconds) | Success screen displays |
| 4 | Verify success screen | Company name, ID, Admin username, Password (Admin@123), Data summary (sites, assets, test records, substations, equipment, cross links), Modules enabled badges, Regions list |
| 5 | Copy username using copy button | Copied to clipboard toast |
| 6 | Close dialog and verify company list | New company appears in list |

#### TC-DG-005: Generate - Small Manufacturer (Asset Performance Only)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Select "Small Manufacturer" example | Prompt mentions "Only enable Asset Performance" |
| 2 | Generate | Success |
| 3 | Verify modules | Only "Asset Performance" badge shown |
| 4 | Verify data | Substations = 0, Equipment = 0, Cross Links = 0 (Online Monitoring disabled) |

#### TC-DG-006: Generate - Custom Prompt
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Type custom prompt: "Create a renewable energy company called 'SolarMax Corp' in Australia with 8 solar farm sites. Enable Online Monitoring only." | Prompt entered |
| 2 | Generate | Success |
| 3 | Verify | Company name: SolarMax Corp, Industry: Renewable Energy, Regions include Australian locations, Only Online Monitoring enabled |

#### TC-DG-007: Login with Generated Credentials
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Generate any demo company | Note username (e.g., PPLAdmin) |
| 2 | Logout from Master Admin | Logged out |
| 3 | Login with generated username and "Admin@123" | Login successful |
| 4 | Verify company data | Sites, assets visible in enabled modules |

#### TC-DG-008: Empty Prompt Validation
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Demo Generator dialog | Dialog opens |
| 2 | Leave prompt empty | Generate button is disabled |
| 3 | Enter whitespace only | Generate button remains disabled |

#### TC-DG-009: Generate Multiple Companies
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Generate company A | Success, company count increases |
| 2 | Close dialog, reopen | Dialog resets (empty prompt, no result) |
| 3 | Generate company B | Success, company count increases again |
| 4 | Verify both companies exist | Both appear in company list with unique IDs |

---

## 3. Region Risk Heatmap Widget - Dynamic Layout

### Feature Overview
- **Purpose**: Display region-wise risk overview in Online Monitoring Dashboard
- **Location**: Online Monitoring → Dashboard → Left panel "Region Risk Overview"
- **Layout**: Dynamic compass-style grid based on region count

### Layout Patterns
| Region Count | Layout |
|--------------|--------|
| 1-4 regions | Adaptive placement based on compass keywords |
| 5 regions | Cross/Plus shape: N (top), W-C-E (middle), S (bottom) |
| 6-9 regions | 3x3 grid with compass positions |
| 10+ regions | Auto-grid layout |

### Compass Position Mapping
| Position | Keywords Detected |
|----------|-------------------|
| North (N) | north, northern |
| South (S) | south, southern |
| East (E) | east, eastern |
| West (W) | west, western |
| Central (C) | central, center, main |
| North-East (NE) | northeast, north-east |
| North-West (NW) | northwest, north-west |
| South-East (SE) | southeast, south-east |
| South-West (SW) | southwest, south-west |

### Test Scenarios

#### TC-RH-001: 4 Region Layout (GridTech)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as GridTechAdmin | Login successful |
| 2 | Navigate to Online Monitoring Dashboard | Dashboard loads |
| 3 | Locate "Region Risk Overview" widget | Widget visible in left panel |
| 4 | Verify layout | Row 1: Western, Central, Eastern (3 columns), Row 2: Southern (centered) |
| 5 | Verify each region cell | Shows: Region name, Substation count, Risk %, Mini bar chart |

#### TC-RH-002: Region Cell Interaction
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Hover over a bar in mini chart | Tooltip shows: Substation name, Risk %, Equipment count |
| 2 | Click on a bar | Right panel updates to show selected substation details |
| 3 | Verify selected state | Clicked bar has ring/highlight |

#### TC-RH-003: Color Coding by Risk Level
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Observe bar colors in widget | Green (0-15%), Yellow (15-30%), Amber (30-50%), Orange (50-70%), Red (70%+) |

#### TC-RH-004: Footer Statistics
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Check widget footer | Shows: Total substations count, Average risk %, Per-region risk summaries |

#### TC-RH-005: Demo Company with Different Regions
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Generate demo company with prompt: "Power company in India with 15 sites across Northern India, Southern India, Eastern India, Western India regions" | Company created |
| 2 | Login as the new company admin | Login successful |
| 3 | Navigate to Online Monitoring | Dashboard loads |
| 4 | Verify region layout | 4 regions displayed: Northern (top center), Western-Central-Eastern (middle row), Southern (bottom center) |

#### TC-RH-006: Single Region Company
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Create company with single region | Company with 1 region |
| 2 | View Online Monitoring Dashboard | Single region cell displayed, centered |

#### TC-RH-007: Many Regions (10+)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Create company with 12 regions | Company created |
| 2 | View Online Monitoring Dashboard | Auto-grid layout (e.g., 4x3 grid) |
| 3 | Verify all regions visible | All 12 regions displayed with scroll if needed |

#### TC-RH-008: Empty Region Handling
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | View company with region having 0 substations | Region cell shows "No data" message |

---

## 4. GridTech Seed Script Fix

### Feature Overview
- **Purpose**: Generate "GridTech Industries" demo company with realistic data
- **Script**: `/app/seed_gridtech_company.py`
- **Data Generated**: 20 sites, 213 assets, 2000+ test records, 20 substations, 213 equipment

### Test Scenarios

#### TC-GS-001: Unique Site Names
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Run seed script or use AI generator for GridTech-like company | Company created |
| 2 | Navigate to Asset Performance → Sites | All site names are unique |
| 3 | Verify naming pattern | Pattern: "{City} Substation {N}" where N increments per city |

#### TC-GS-002: Region Distribution
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | View sites by region | Sites distributed across 4 regions |
| 2 | Verify region assignment | Each site has correct region_name field |

#### TC-GS-003: Export/Import Cycle
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Export GridTech company (Complete Company Export) | JSON file downloaded |
| 2 | Create new empty company | Company created |
| 3 | Import the exported file | Import successful |
| 4 | Verify imported data | All 20 sites imported (no duplicates skipped), All 213 assets imported, All test records imported |

---

## 5. Test Credentials

### Master Admin
| Field | Value |
|-------|-------|
| Username | DMSInsight |
| Password | Insight@CBM |
| Role | master |
| Access | All features, all companies |

### GridTech Industries Admin
| Field | Value |
|-------|-------|
| Username | GridTechAdmin |
| Password | Test@123 |
| Role | admin |
| Company | GridTech Industries |
| Modules | Asset Performance, Online Monitoring |

### Demo Generated Company Admin
| Field | Value |
|-------|-------|
| Username | {CompanyCode}Admin (e.g., PPLAdmin) |
| Password | Admin@123 |
| Role | admin |
| Company | As specified in prompt |

### Test Company (No Data)
| Field | Value |
|-------|-------|
| Username | NOSITEADMIN |
| Password | Test@123 |
| Role | admin |
| Company | Test company with no site data |

---

## API Testing with cURL

### Factory Reset - Get Data Stats
```bash
curl -X GET "https://{YOUR_URL}/api/companies/{COMPANY_ID}/data-stats" \
  -H "x-user-id: master-admin" \
  -H "x-user-name: DMSInsight" \
  -H "x-user-role: master"
```

### Factory Reset - Execute
```bash
curl -X DELETE "https://{YOUR_URL}/api/companies/{COMPANY_ID}/factory-reset" \
  -H "x-user-id: master-admin" \
  -H "x-user-name: DMSInsight" \
  -H "x-user-role: master"
```

### Demo Generator - Get Examples
```bash
curl -X GET "https://{YOUR_URL}/api/admin/demo-generator/examples"
```

### Demo Generator - Generate Company
```bash
curl -X POST "https://{YOUR_URL}/api/admin/generate-demo-company" \
  -H "Content-Type: application/json" \
  -H "x-user-id: master-admin" \
  -H "x-user-name: DMSInsight" \
  -H "x-user-role: master" \
  -d '{"prompt": "Create a small manufacturing company in Germany with 5 sites"}'
```

---

## Database Collections Affected

| Collection | Factory Reset | Demo Generator |
|------------|---------------|----------------|
| companies | Preserved | Created |
| users | Preserved | Created (admin) |
| sites | Deleted | Created |
| assets | Deleted | Created |
| test_records | Deleted | Created |
| mon_substations | Deleted | Created |
| mon_equipment | Deleted | Created |
| cross_module_links | Deleted | Created |
| mon_readings | Deleted | - |
| audit_logs | Entry added | Entry added |

---

## Known Limitations

1. **Demo Generator**: Requires active internet connection for AI (GPT-4o) calls
2. **Factory Reset**: Cannot be undone - ensure backup before testing
3. **Region Heatmap**: Maximum 10 substations shown per region cell (overflow indicator shown)
4. **Demo Password**: All generated companies use "Admin@123" - change in production

---

## Revision History

| Date | Version | Changes |
|------|---------|---------|
| Mar 5, 2026 | 1.0 | Initial test plan for Factory Reset, Demo Generator, Region Heatmap |
