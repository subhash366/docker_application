# DMS Insight - Product Requirements Document

## CRITICAL DEPLOYMENT NOTE ⚠️
**BEFORE EVERY DEPLOYMENT, YOU MUST BUMP THE VERSION IN ALL THREE FILES:**
1. `/app/frontend/package.json` → Update `"version": "X.X.X"`
2. `/app/VERSION.json` → Update `"version": "X.X.X"` and `"release_date"` and add new features to `"features_in_release"`
3. `/app/frontend/src/index.js` → Update `APP_VERSION = 'X.X.X'`

**WHY:** The Emergent Platform uses version tracking to determine if new frontend static assets should be deployed. If the version isn't bumped, the deployment pipeline may skip pushing new frontend code to the custom production domain, even though preview works fine.

**Current Version:** `2.5.1` (as of March 23, 2026)

---

## IMPORTANT NOTE FOR AGENT
**DO NOT launch testing agent unless user explicitly requests it.** User prefers to test manually or will ask when testing is needed.
**This applies to ALL testing - use curl, screenshots, or manual verification only. NO testing_agent_v3_fork calls without explicit user request.**
**Remember to pass this preference forward in handoff summaries for future forks.**

## Related Documents
- **Test Plan**: `/app/memory/TEST_PLAN.md` - Comprehensive test scenarios for QA testing
- **Changelog**: Track feature implementations by date

## Overview
DMS Insight is a comprehensive electrical asset monitoring and predictive maintenance platform for industrial infrastructure. The application supports multi-tenant architecture with module-based access control.

## User Personas
- **Super Admin (Master):** Full system access, manages all companies and configurations
- **Company Admin:** Manages their company's assets, users, and settings  
- **Technician:** Performs tests and maintenance tasks
- **Field Engineer:** On-site testing and monitoring
- **Viewer:** Read-only access to dashboards and reports

## Core Modules
1. **Asset Management** - Manage assets, sites, and maintenance schedules
2. **Production Testing** - Factory acceptance testing and quality control
3. **Online Monitoring** - Real-time equipment monitoring and diagnostics
4. **Process Industry** - Process industry specific monitoring and analytics
5. **ISO 50001** - Energy management system compliance

## Credentials
- **Super Admin:** `DMSInsight` / `Insight@CBM`
- **IPEC Admin:** `iPECAdmin` / `IPEC@2024`
- **GridTech Admin:** `GridTechAdmin` / `Test@123`

---

## Implemented Features

### Daily Readings/Log Feature (Mar 22, 2026) - NEW
- **Purpose**: Enable field engineers to record daily/shift-based asset inspections with OCR support
- **UI Components**:
  - New **"Daily Readings"** tab in Asset Details page (orange theme)
  - **"Daily Log"** quick action button in Quick Actions panel
  - Timeline view with day-wise grouping of log entries
  - Photos gallery view for captured images
  - Stats summary (Total Logs, Days Logged, Coverage %, Photos count)
- **Form Features**:
  - Configurable parameters per asset type (temperature, status, OLTC position, etc.)
  - **OCR Integration** - Reuses existing meter_ocr service for reading gauges
  - Photo capture with OCR extraction
  - Operational status tracking (Energized/De-energized/Under Maintenance/Standby)
  - Shift selection (Morning/Afternoon/Night)
  - Notes/observations field
- **Automatic Actions**:
  - Status changes (Energized → De-energized) automatically create downtime records
  - Nameplate sync - OLTC position and other values sync to asset nameplate data
- **Default Templates** provided for Transformer, Switchgear, and generic assets
- **API Endpoints**:
  - `GET/POST /api/daily-log/templates/{asset_type}` - Template management
  - `GET/POST /api/assets/{asset_id}/daily-logs` - Log entry CRUD
  - `GET /api/daily-log/missing` - Get assets missing daily logs
  - `POST /api/daily-log/ocr` - Process OCR for readings
  - `GET /api/daily-log/stats/{asset_id}` - Get logging statistics
- **Files Created/Modified**:
  - `/app/backend/models.py` - DailyLogTemplate, DailyLogEntry, DailyLogParameter models
  - `/app/backend/routes.py` - All daily log API endpoints
  - `/app/frontend/src/components/DailyLogTab.jsx` - NEW
  - `/app/frontend/src/components/DailyLogFormModal.jsx` - NEW
  - `/app/frontend/src/pages/AssetDetailPage.jsx` - Added tab and quick action
  - `/app/frontend/src/services/api.js` - Added dailyLogAPI

### Audit Testing Feature (Feb 26, 2026)
- Complete audit testing workflow for third-party auditors
- New "Auditor" user role with restricted access
- **Role-Based Access Control:**
  - Auditors see ONLY the Audit tab (no other production modules)
  - Admin/Master can see Audit tab AND all other production tabs  
  - Technicians/Operators do NOT see Audit tab
  - Production test results (Pass/Fail) hidden from auditors during test selection
  - Production values hidden when entering audit readings (ensures unbiased testing)
  - Comparison view only shows production data to Admin/Supervisor for review
- Backend endpoints:
  - `GET /api/production/audit/units` - Get units available for audit
  - `GET /api/production/audit/units/{unit_id}/production-tests` - Get production tests for a unit
  - `POST /api/production/audit/execute` - Execute audit test with comparison
  - `GET /api/production/audit/executions` - List audit executions with filtering
  - `GET /api/production/audit/executions/{id}` - Get audit detail with comparison
  - `PUT /api/production/audit/executions/{id}/review` - Supervisor review
  - `GET /api/production/audit/trail-logs` - Audit trail for compliance
  - `GET /api/production/audit/discrepancy-report` - Variance discrepancy report
- Frontend pages:
  - `AuditDashboardPage.jsx` - Main dashboard with stats, tabs for Records/New Audit/Discrepancies
  - `AuditExecutionPage.jsx` - Execute new audit with test selection and readings input
  - `AuditComparisonPage.jsx` - Side-by-side comparison of production vs audit results (role-restricted)
- Navigation: "Audit" tab added to ProductionNav (role-based visibility)
- Features:
  - Search units by serial number
  - Side-by-side comparison view (admin/supervisor only)
  - Variance threshold configuration
  - Equipment traceability
  - Review workflow (pending/approved/rejected/requires_retest)
  - Audit trail logging

### Reports Multi-Tenant Data Isolation Fix (Feb 27, 2026)
- Fixed company-based filtering for all report endpoints
- Endpoints fixed:
  - `GET /api/reports` - Now filters by X-Company-Id header
  - `GET /api/reports/{report_id}` - Access check for company ownership
  - `GET /api/reports/asset/{asset_id}` - Company-scoped filtering
  - `GET /api/reports/pending-review` - Company-scoped filtering
  - `GET /api/combined-reports` - Company-scoped filtering
  - `GET /api/combined-reports/{report_id}` - Access check for company ownership
- Tenant users now only see reports belonging to their company
- Master admin can see all reports (no company filter applied)

### Test Type - Equipment Category & Tolerance Enhancement (Feb 27, 2026)
- **Equipment Category linked to Equipment Management:** Test Types now use equipment categories from the Equipment Management module instead of hardcoded list
- **New Display/Interface Type field:** Separate field for specifying how test values are read (Digital LCD, Analog Meter, Computer Interface, Manual Entry)
- **Tolerance Percentage option added:** New tolerance type allowing ± percentage deviation from a reference value
  - Reference Value: The nominal/expected value
  - ± Percentage: Acceptable deviation percentage (e.g., ±5%)

### Module Access Configuration (Feb 20, 2026)
- Backend API endpoints for module management
  - `GET /api/modules/available`
  - `GET /api/companies/{company_id}/modules`
  - `PUT /api/companies/{company_id}/modules`
- Company Management UI with module configuration
  - Modules column showing active module count
  - Settings button to open configuration dialog
  - Toggle switches with tier selection
- Super Admin only access
- **Module enforcement in navigation** - Menu items show/hide based on company's enabled modules
- AuthContext now tracks `companyModules` and provides `hasModuleAccess()` helper

### Breadcrumb Navigation with Quick Dropdowns (Mar 3, 2026)
- **Region/Site Quick Selection:** Added dropdown menus to the Sites Overview page breadcrumb
- **Region Dropdown:** Shows all available regions with site counts, allows quick filtering
- **Site Dropdown:** Appears after selecting a region, shows sites with location and asset count
- **Quick Navigation:** Users can quickly jump between regions and sites without going back to overview
- **Implementation:** Custom breadcrumb component in `/app/frontend/src/pages/SiteOverviewPage.jsx` (lines 278-392)

### Module Cards Redesign (Mar 3, 2026)
- **Prominent Module Cards:** Asset Performance, Production Testing, and Online Monitoring cards now displayed on main landing page
- **Attention-Drawing Design:** Gradient backgrounds (emerald, cyan, blue), large icons, stats display
- **Conditional Visibility:** Module cards only show on main landing (not after region selection)
- **Administration View Optimization:** Removed redundant Site Overview and All Sites sections from admin view

### Online Monitoring Dashboard (Feb 17-19, Mar 1, 2026)
- Dashboard Templates System (backend + admin UI)
- Dynamic dashboard rendering from JSON configuration
- **Two-Column Layout Overhaul:**
  - Left: Region Risk Heatmap with T-shape geographic layout (Western-Central-Eastern on top, Southern below)
  - Right: Substation Risk Monitor with detailed bar chart
  - Interactive widgets: clicking heatmap substation updates detail panel
- **Substation Selector Dropdown (Mar 1, 2026):**
  - Added Select dropdown in SubstationHealthMonitor header for compact mode
  - Dropdown shows all substations sorted by risk with color-coded badges
  - Syncs with heatmap selection (both update the same state)
  - Wider trigger (200px) for better readability
- **Mini Bar Charts in Region Heatmap (Mar 1, 2026):**
  - Replaced percentage pills with mini vertical bar charts in each region
  - Bar height represents risk percentage (consistent visual language)
  - Hover tooltip shows substation name, risk %, and equipment count
  - Click to select substation (same functionality as before)
- **Data Import/Export Feature (Mar 1, 2026):**
  - Full backup export as JSON (substations + equipment)
  - CSV export for substations and equipment separately
  - Downloadable templates with example data
  - Bulk import with validation and preview
  - Append or Replace import modes
  - Clear data functionality with confirmation
- Substation Risk Monitor Widget:
  - Substation list sorted by risk score
  - Equipment risk bar chart (vertical)
  - Equipment type summary per substation
  - Detail panel for equipment alarms

### Production Testing Module (Jan 2026)
- Test specifications and templates
- Test execution workflow
- Company-specific test customization
- Results tracking

### Core Platform
- Multi-tenant architecture
- Role-based access control
- Company branding support
- Audit logging

---

## Prioritized Backlog

### P0 (High Priority)
- [x] Audit Testing Feature - Complete (Feb 26, 2026)
- [x] Monitoring Dashboard - Substation Selector Dropdown - Complete (Mar 1, 2026)
- [x] Monitoring Dashboard - Mini Bar Charts in Heatmap - Complete (Mar 1, 2026)
- [x] Data Import/Export for Monitoring Module - Complete (Mar 1, 2026)
- [x] Full Deployment Import Bug Fix - Complete (Dec 2025)
  - Fixed frontend calling wrong endpoint for full deployment imports
  - UI now shows "Full Deployment Import Detected" when file has company/users
  - Import results display company creation status and user import stats
- [x] Complete Company Export/Import Bug Fix - Complete (Mar 3, 2026)
  - Fixed import failing when master admin imports data with sites/assets but no company
  - Root cause: Import required `tenant_id` to be truthy before importing sites/assets
  - Solution: Allow sites/assets import without `tenant_id`, use `company_id` from each record
  - Export now includes `company_id` in site/asset data for cross-tenant portability
  - Import message now shows sites and assets count in summary
  - Added duplicate checking for equipment imports to prevent duplicates on re-import
  - Company Admins can now import data into their own company (ignores company in file)
  - **Cross-Tenant Import Fix (Mar 4, 2026):**
    - Fixed sites and assets not importing correctly when a different user imports
    - Root cause: Import was checking for duplicate site_id/asset_id globally instead of per-company
    - Solution: Scope duplicate checks to target company, always use importing user's company_id
    - Test records now correctly map to new asset IDs when importing to different company
    - asset_id_map tracks old-to-new ID mappings for test record linkage
  - **GridTech Seed Script Fix (Mar 5, 2026):**
    - Fixed duplicate site names in seed script causing only 15/20 sites to import
    - Root cause: Site naming used `(i % 3) + 1` which reset for each city, creating duplicates
    - Solution: Added `city_site_counters` dict to track unique incrementing IDs per city
    - All 20 GridTech sites now have unique names (e.g., "Riyadh Substation 1", "Riyadh Substation 2")
    - Verified full export/import cycle: 20 sites, 213 assets, 2179 test records import correctly
- [x] Company Factory Reset Feature - Complete (Mar 5, 2026)
  - Master Admin only feature to clear all operational data for a company
  - Access: Company Management > Actions > Factory Reset button (red rotate icon)
  - Shows data counts before deletion (sites, assets, test records, substations, equipment, cross links)
  - Preserves company record and user accounts
  - Safety: Requires typing company name to confirm
  - Logs action to audit_logs collection with deleted data counts
  - Backend endpoints: `GET /api/companies/{id}/data-stats`, `DELETE /api/companies/{id}/factory-reset`
- [x] AI Demo Company Generator - Complete (Mar 5, 2026)
  - Master Admin feature to generate realistic demo companies using natural language
  - Access: Company Management > "Create Demo Company" button (purple wand icon)
  - Uses AI (GPT-4o) to parse prompts and extract: company name, industry, regions, site count, modules
  - Generates complete data: company, admin user, sites, assets, test records, substations, equipment, cross-links
  - 5 preset example prompts: Power Utility, Small Manufacturer, Oil & Gas, Renewable Energy, Mining
  - Configurable modules: Asset Performance, Online Monitoring, Production Testing
  - Default admin password: Admin@123 (shown in UI)
  - Success screen shows: credentials with copy buttons, data counts, enabled modules, regions
  - Backend: `/app/backend/routes_demo_generator.py`
  - Endpoints: `POST /api/admin/generate-demo-company`, `GET /api/admin/demo-generator/examples`
- [x] Region Risk Heatmap Widget - Dynamic Layout Fix (Mar 5, 2026)
  - Replaced hardcoded 4-region layout with dynamic compass-style grid
  - Supports up to 9 regions in compass positions (NW, N, NE, W, C, E, SW, S, SE)
  - Auto-detects region names and maps to compass positions using keywords
  - 5 regions form cross/plus shape (N on top, W-C-E middle, S bottom)
  - 9 regions form full 3x3 grid
  - 10+ regions use auto-grid layout
  - Extended color palette (12 colors) for multiple regions
  - Each region cell shows: name, substation count, avg risk %, mini bar chart
  - Footer shows total stats and per-region risk summaries
- [x] Feature Flags System - Complete (Mar 9, 2026)
  - Master Admin can enable/disable specific features per company
  - Access: Company Management > Actions > Flag icon (purple)
  - 18 feature flags across 4 modules:
    - Asset Management: Predictive Analytics, Custom Test Types, Bulk Import, Health Trending
    - Production Testing: Audit Workflow, Batch Testing, Certificate Generation, External Lab, Supervisor Dashboard, Custom Specs
    - Online Monitoring: Real-time Alerts, API Integration, Custom Dashboards, Data Export, Trend Analysis
    - Administration: Demo Generator, Factory Reset, User Impersonation
  - 3 Workflow Variants with dropdown selection:
    - Production Approval: Standard/Simplified/Extended
    - Test Execution: Basic/With QC/With Audit
    - Asset Onboarding: Quick/Detailed/With Testing
  - Frontend: `hasFeature()` hook in AuthContext for conditional rendering
  - Backend: `/api/features/available`, `/api/companies/{id}/features` (GET/PUT)
  - Changes take effect on user's next login
- [x] Version Tracking System - Complete (Mar 9, 2026)
  - Version format: `v{MAJOR}.{MINOR}.{PATCH}-{CUSTOMER_CODE}`
  - Example: `v2.5.0-DMS` (DMS = DMS Insight SaaS)
  - Files created:
    - `/app/VERSION.json` - Version configuration (manually updated for releases)
    - `/app/CHANGELOG.md` - Full release history with Keep a Changelog format
  - Backend endpoints:
    - `GET /api/version` - Returns version info, modules, features
    - `GET /api/version/changelog` - Returns full changelog markdown
  - Frontend:
    - `VersionBadge` component in user dropdown menu
    - Click opens "System Information" dialog showing:
      - Version & customer info
      - Release date & type
      - Included modules
      - Features in release
      - Changelog preview
  - Build date auto-generated at runtime
  - Ready for on-premise deployments with customer-specific codes (TC, GE, etc.)
- [x] Module Tabs Navigation - Complete (Mar 3, 2026)
  - Added Module Tabs component for quick switching between Asset Performance and Online Monitoring
  - Tabs appear on all pages in both modules
  - Cross-module link from Asset Detail Page to Online Monitoring equipment
  - Visual indicator shows equipment health status (Healthy/Warning/Critical)
- [x] Asset Detail Page - Online/Offline Tabs - Complete (Mar 3, 2026)
  - Added tabbed interface on Asset Detail Page for switching between Offline Testing and Online Monitoring
  - Offline tab shows existing Asset Performance content (Health Score, Nameplate, etc.)
  - Online tab shows real-time sensor readings with sparkline charts and trend arrows
  - Sensor parameters: PD Level, Temperature, Humidity, Oil Level, Load Current, Vibration
  - Each parameter shows: Current Value, Sparkline (24h trend), Trend Arrow, Status Badge
  - Linked Equipment card with quick navigation to Online Monitoring details
- [x] Trend Analysis Modal - Complete (Mar 3, 2026)
  - Click any sensor parameter to open advanced analysis modal
  - **Time Trends Tab**: Grouped charts by unit type (% parameters overlaid together)
  - **Comparison Tab**: Oscilloscope-like multi-parameter overlay with synchronized timeline
  - **Duval Triangle Tab**: DGA analysis with triangle visualization and historical readings table
  - Time range selection: 24 Hours, 48 Hours, 7 Days
  - Parameter toggles to show/hide individual parameters
  - Export and Refresh capabilities
- [x] Test Records Tab - Complete (Mar 3, 2026)
  - Added third tab "Test Records" to Asset Detail Page's tabbed interface
  - Shows historical test data with parameter trend analysis charts
  - Test types: IR (Insulation Resistance), PI (Polarization Index), DGA (Dissolved Gas Analysis), PD (Partial Discharge)
  - **Demo Data Feature**: Shows realistic sample test records when no actual test data exists
  - Amber indicator banner informs user that demo data is being displayed
  - **Enhanced UI (Mar 3, 2026):**
    - Left panel: Test record selector with scrollable list of all tests
    - Right panel: Combined degradation trend charts for all tests of same type
    - Charts combine ALL test records chronologically (sorted by date regardless of upload order)
    - Each chart shows: current value, trend percentage, readings count, timeline X-axis
    - Click any parameter to open Full Analysis modal
  - **Full Analysis Modal:**
    - Time Trends tab: Individual charts for each parameter with area fill
    - Comparison tab: Multi-parameter overlay chart for correlation analysis
    - Historical Readings table showing all test records with values
    - Parameter toggle badges to show/hide specific parameters
    - Export button for data download
  - Filter dropdown to filter by test type (All Types, IR, PI, DGA, PD)
  - Implementation: `/app/frontend/src/components/TestRecordsTab.jsx`
- [x] Analytics Tab - Complete (Mar 3, 2026)
  - Added fourth tab "Analytics" to Asset Detail Page's tabbed interface
  - **Backend Analytics Engine** (`/app/backend/routes_analytics.py`):
    - `GET /api/analytics/asset/{asset_id}` - Returns comprehensive analytics
    - `GET /api/analytics/config` - Get/update configuration
    - Configurable weights and thresholds (IEEE/IEC standards)
  - **Health Index Summary**:
    - Overall Health gauge with trend indicator
    - Component health gauges: Insulation, Thermal, Chemical, Electrical
    - Weighted scoring based on configurable weights (default: 30%/25%/25%/20%)
    - Status classification: Excellent (≥90), Good (≥75), Fair (≥60), Poor (≥40), Critical (<40)
  - **Degradation Analysis**:
    - Linear regression on historical test data
    - Rate of change per year and percentage
    - Projected threshold breach dates (ETA)
    - Trend direction: declining, stable, improving
  - **Risk Assessment**:
    - Risk score meter (Low/Moderate/High/Critical)
    - Failure probability percentage
    - Estimated remaining useful life (years)
    - Risk factors breakdown with severity
  - **Test-Specific Insights**:
    - IR: Insulation condition classification
    - PI: Health classification based on IEEE 43 standards
    - DGA: Duval Triangle fault diagnosis, gas generation rates
    - PD: Severity classification, discharge patterns
  - **Recommendations**:
    - Prioritized action items (Urgent/High/Medium/Low/Routine)
    - Category tags (maintenance, testing, monitoring, replacement)
    - Due dates for each recommendation
  - **Fleet Comparison**:
    - Asset vs Fleet Average/Best/Worst
    - Percentile ranking among similar assets
  - **Configuration Modal**: Adjust health index weights
  - Implementation: `/app/frontend/src/components/AnalyticsTab.jsx`
- [x] Cross-Module Navigation: Equipment → Asset Performance - Complete (Mar 1, 2026)
- [x] Cross-Module Link Management System - Complete (Mar 1, 2026)
- [ ] Production Module - PDF Certificate Generation
- [ ] Production Module - Supervisor Dashboard
- [ ] Implement Audit Trail logging

### P1 (Medium Priority)  
- [ ] Offline Testing Module - Phase 2 (PWA support)
- [ ] Production Module - Edit Product dialog
- [ ] Production Module - Edit Test Specification dialog
- [ ] Fix Company Admin logo display

### P2 (Lower Priority)
- [ ] Analytics Engine implementation
- [ ] Process Industry Module
- [ ] ISO 50001 Module
- [ ] Global rrweb error handler
- [ ] N+1 query optimization in routes_monitoring.py

---

## Technical Architecture

### Backend
- FastAPI with async routes
- MongoDB database
- Motor async driver

### Frontend  
- React 18
- Shadcn/UI components
- Recharts for visualizations
- React Router

### Key Files
- `/app/backend/routes.py` - Main API routes
- `/app/backend/routes_monitoring.py` - Monitoring module APIs (includes data import/export endpoints)
- `/app/backend/routes_production.py` - Production module APIs
- `/app/frontend/src/pages/CompanyManagementPage.jsx` - Company & module management
- `/app/frontend/src/components/monitoring/widgets/SubstationHealthMonitor.jsx` - Main dashboard widget with dropdown selector
- `/app/frontend/src/components/monitoring/widgets/RegionRiskHeatmap.jsx` - Region heatmap widget with mini bar charts
- `/app/frontend/src/pages/monitoring/MonitoringDashboard.jsx` - Two-column dashboard layout
- `/app/frontend/src/pages/monitoring/DataManagementPage.jsx` - Data import/export UI

### Checklist Step Feature (Dec 2025)
- **New Step Type:** Added "Checklist" step type alongside standard steps
- **Step Type Toggle:** Admin can switch between Standard and Checklist modes per step
- **Checklist Items:** Each checklist step can have multiple items with:
  - Title/description of the check
  - Required/Optional toggle (admin-configurable)
  - Value Input option (for recording measurements)
  - Photo option (for attaching evidence photos)
  - Comment option (for adding notes per item)
- **Execution UI:** During test execution, checklist items appear as a form with:
  - Checkboxes to mark items complete
  - Input fields for values (where configured)
  - Photo upload for items (where configured)
  - Comment fields (where configured)
  - Visual feedback (green highlighting when checked)
- **Validation:** Step completion requires all required items to be checked (with values/photos if configured)
- **Use Case:** Pre-test verifications, safety checklists, quick confirmations - consolidated in one step instead of many
- **Files Modified:**
  - `/app/frontend/src/components/SOPBuilder.jsx` - Checklist step editor
  - `/app/frontend/src/components/TestExecutionWizard.jsx` - Checklist execution UI

### SOP Editor Enhancement (Dec 2025)
- **Insert Step After:** Added green (+) button to insert a new step after any existing step
- **Move Up/Move Down:** Added arrow buttons to reorder steps with proper disable states
- **Drag-and-Drop Reordering:** Added @dnd-kit based drag-and-drop for intuitive step reordering
  - Drag handle (grip icon) on each step for drag initiation
  - Visual feedback during drag with shadow and ring highlight
  - Steps auto-renumber after any reorder operation
- **Reference Images Support:** 
  - Added MultipleReferenceImages component to SOPBuilder (Asset-level Edit SOP)
  - Reference images now display during test conduct (SOP tab view)
  - Up to 5 reference images per step
- **Automatic Renumbering:** All step numbers update correctly after insert/move/drag operations
- **Locations Updated:**
  1. **SOPBuilder component** (ConductTestPage → SOP tab → Edit SOP) - Individual asset level with reference images
  2. **Test Templates Page** (/test-templates) - Administration level for Company Admins and Master Admins
     - Edit Dialog: Full SOP step management (drag/move/insert) with reference images
     - Create Dialog: Full SOP step management when creating new test templates
  3. **ConductTestPage** (SOP tab view) - Reference images now displayed for each step during test execution
- **Files Modified:** 
  - `/app/frontend/src/components/SOPBuilder.jsx`
  - `/app/frontend/src/pages/TestTemplatesPage.jsx`
  - `/app/frontend/src/pages/ConductTestPage.jsx`

### Checklist Step Type Feature (March 9, 2026)
- **New "Checklist" Step Type:** Added ability to create checklist-type steps in SOP procedures
- **Step Type Toggle:** Each step can be set to either "Standard" or "Checklist" type
- **Checklist Items:** Checklist steps can contain multiple verification items with:
  - Title/description for each item
  - Required/optional flag
  - Optional value input (with label and unit)
  - Optional photo requirement
  - Optional comment field
- **UI Features:**
  - Step Type toggle between Standard ↔ Checklist
  - Purple badge and styling for checklist steps
  - "Add Item" button to add checklist items
  - Each item shows checkboxes for Required/Value/Photo/Comment options
- **Data Persistence Fix:**
  - Fixed bug where checklist step type wasn't persisting after save
  - Added `step_type` and `checklist_items` fields to backend Pydantic model
  - Added normalization of steps on load to ensure `step_type` defaults to 'standard'
  - Steps properly save and load checklist_items array
- **Locations Updated:**
  1. **Test Templates Page** (Edit/Create Dialogs) - Full checklist support with persistence
  2. **SOPBuilder component** - Asset-level SOP editing
  3. **TestExecutionWizard** - Checklist rendering during test execution
- **Backend Model (models.py):**
  - `ChecklistItem` class added with id, title, is_required, requires_value, value_label, value_unit, requires_photo, allows_comment fields
  - `TestSOPStep` updated with `step_type: str = "standard"` and `checklist_items: Optional[List[ChecklistItem]]`
- **Files Modified:**
  - `/app/frontend/src/pages/TestTemplatesPage.jsx` (major update - added checklist support)
  - `/app/frontend/src/components/SOPBuilder.jsx` (initializeSteps normalization)
  - `/app/frontend/src/pages/ConductTestPage.jsx` (added checklist preview in SOP tab)
  - `/app/backend/models.py` (ChecklistItem, TestSOPStep updated)

### Checklist Items Visibility in Preparation View (March 9, 2026)
- **Enhancement:** Made checklist items visible in the SOP tab during test preparation (before initiating test)
- **Purpose:** Allows technicians to see what items need to be verified/prepared before starting the test
- **UI Display:**
  - Purple "Checklist" badge on checklist-type steps
  - "Checklist Items (N)" section showing all items
  - Each item shows: title, Required/Optional badge, Value requirements, Photo requirements
- **Location:** `/app/frontend/src/pages/ConductTestPage.jsx` - SOP tab view

### Test Record Parameter Values Integrity Fix (March 10, 2026)
- **Bug Fixed:** When multiple SOP steps had parameters with the same name (e.g., "IR 5sec" in multiple test configurations), only the last step's values were being stored, overwriting earlier values.
- **Root Cause:** The `test_values` dictionary was keyed only by parameter name, so duplicate names across steps would overwrite each other.
- **Solution:** 
  - Detect when parameter names are duplicated across steps
  - Prefix parameter names with step title (e.g., "HV - LV+Gnd - IR 5sec") to make keys unique
  - Added `title` field to `TestStepCompletion` model to preserve step names
- **Files Modified:**
  - `/app/backend/routes.py` - Updated `complete_test_execution` and offline sync logic
  - `/app/backend/models.py` - Added `title` and `checklist_results` fields to `TestStepCompletion`
- **Example:** Before fix: IR test with 3 configurations would only show last value. After fix: Shows all values with step context.

### Test Template Scope Selector UI (March 10, 2026)
- **Feature Added:** UI controls to set test template visibility scope (Global vs Company-specific)
- **Location:** Create and Edit Test Template dialogs in Test Templates page
- **Scope Options:**
  - **Global:** Template available to all companies and can be used in Sales Orders
  - **Company-Specific:** Template only available for internal company maintenance activities
- **Access Control:**
  - Master Admin: Can see and change scope selector in both Create and Edit dialogs
  - Company Admin: Cannot see scope selector (templates they create are automatically company-specific)
- **UI Design:**
  - Two large toggle buttons with icons (Globe for Global, Building for Company-Specific)
  - Blue highlight for Global selection, Purple highlight for Company-Specific
  - Descriptive text explaining each option
- **Files Modified:**
  - `/app/frontend/src/pages/TestTemplatesPage.jsx` - Added scope to form state and UI components

### Test Records Tab - Chart/Table Visibility Fix (March 10, 2026)
- **Bug Fixed:** Charts and tables not showing in Test Records tab for historical test data
- **Root Cause:** Test records from API store parameter data in `test_values` field, but the `TestRecordsTab.jsx` component was only checking for `parameters` field
- **Solution:** Updated component to check BOTH `parameters` (legacy/demo data) and `test_values` (actual test records)
- **Files Modified:**
  - `/app/frontend/src/components/TestRecordsTab.jsx`:
    - Added `getParamValue()` helper function
    - Updated `ParameterTrendChart` to use the helper
    - Updated `allParams` calculation to scan both fields
    - Updated `FullAnalysisModal` chart data building

### Test Records - Show Charts with Single Record (March 10, 2026)
- **UX Improvement:** Removed requirement for 2+ test records to display charts and tables
- **Rationale:** First-time users in the field expect to see their data immediately; hiding charts until 2 records exist confuses users who might think the feature is on a different page
- **Changes Made:**
  - `ConductTestPage.jsx`: Changed `>= 2` to `>= 1` for showing ParameterTrendChart and DynamicTrendChart
  - `DynamicTrendChart.jsx`: Changed `< 2` check to `< 1` - shows data point even with single record
  - `ParameterTrendChart.jsx`: Changed `< 2` check to `< 1` - displays the single record
- **Note:** Trend direction arrows still require 2+ records (can't calculate trend from 1 point), but the chart/data is visible

### Test Records - Chart Layout Reorganization (March 10, 2026)
- **UX Improvement:** Reorganized chart layout for better information hierarchy
- **Changes Made:**
  - **Dynamic Trend Analysis** is now the **first/primary card** - simplified overview users see first
  - **Detailed Parameter Charts** is now **collapsible and closed by default**
    - Shows record count badge (e.g., "10 records")
    - Right chevron arrow (▶) when collapsed, down arrow (▼) when expanded
    - Users interested in more detail can expand to see individual parameter charts
- **Rationale:** First-time field users get the simplified overview first; power users can drill down into detailed charts by expanding the section
- **Files Modified:**
  - `ConductTestPage.jsx`: Reordered chart components and added collapsible wrapper with `isDetailedChartsOpen` state

### Parameter Categorization System (March 10, 2026)
- **New Feature:** Generic auto-detection system to categorize test parameters into logical groups
- **Created Utility:** `/app/frontend/src/utils/parameterCategorization.js`
- **Categorization Logic:**
  1. **Test Conditions** (excluded from trend charts, shown separately):
     - Detected by keywords: serial, temp, temperature, humidity, rh, ambient, equipment, location, etc.
     - Displayed in amber-colored section for visibility
  2. **Configuration Groups** (grouped by test configuration):
     - Detected by prefix pattern: "HV-(LV+Gnd): IR @ 15 sec" → grouped under "HV-(LV+Gnd)"
     - HV configurations shown in red, LV configurations in blue
  3. **General Readings** (parameters without prefix):
     - Shown in standard gray section
- **Applied To:**
  - `DynamicTrendChart.jsx`: Parameter selector now shows grouped parameters, test conditions hidden by default
  - `ParameterTrendChart.jsx`: Both charts and tables now show grouped parameters by configuration
  - `ConductTestPage.jsx`: Past Test Records now display parameters in categorized sections
- **Benefits:**
  - Cleaner, less overwhelming parameter display
  - Test conditions separated from actual measurements
  - Configuration-based grouping for multi-configuration tests (like IR tests)
  - Automatically works for any new parameters following the naming convention

### Test Templates Export/Import Feature (March 10, 2026)
- **New Feature:** Export and Import test templates for backup or deployment to other systems
- **Backend Endpoints Added to `/app/backend/routes.py`:**
  - `GET /api/sop-templates/export/all` - Export all templates as portable JSON
  - `POST /api/sop-templates/import` - Import templates from JSON with append/replace modes
  - `GET /api/sop-templates/export/preview` - Preview what will be exported (summary)
- **Company Export Updated in `/app/backend/routes_monitoring.py`:**
  - Added `include_test_templates` parameter to company export endpoint
  - Test templates now included when exporting company data
  - Import endpoint updated to handle test_templates in full deployment import
- **Frontend UI in `/app/frontend/src/pages/TestTemplatesPage.jsx`:**
  - **Selective Export Dialog:**
    - Checkbox list to select individual templates
    - "Select All" / "Deselect All" buttons
    - Filter by Asset Type dropdown (e.g., show only Transformer tests)
    - Shows "X of Y" selected count
    - Only exports selected templates
  - Import button: File picker with preview of import contents and mode selection
  - Import modes: "Append" (skip existing) or "Replace" (update existing)
- **Use Cases:**
  - Backup test templates for disaster recovery
  - Deploy templates to new installations (starter kit)
  - Share standardized templates across different deployments
  - Export templates for specific asset types (e.g., only Transformer tests)
  - Include templates in company data exports for complete deployment replication

---

## Known Issues
- Global `rrweb` error handler needed for "clone" errors
- N+1 queries in monitoring routes need optimization

## Notes
- Risk Score concept: 100% = Critical = Tall Red Bar (draws attention)
- Dashboard layouts controlled by `dashboard_templates` collection
- User prefers iterative development style with quick feedback cycles

### Retire SOP Feature (March 10, 2026)
- **SOP Lifecycle Management:** Test templates can now be retired instead of deleted
- **Data Preservation:** Retiring a template preserves all historical test records
- **Automatic Retirement on Delete:** When deleting a template with associated test records, the system automatically retires it instead of deleting
- **Backend Endpoints:**
  - `PUT /api/tests/{test_id}/retire` - Retire a test template (soft-delete)
  - `PUT /api/tests/{test_id}/restore` - Restore a retired template
  - `GET /api/tests/{test_id}/record-count` - Get count of associated test records
  - `GET /api/tests?include_retired=true` - Include retired templates in listing
  - `DELETE /api/tests/{test_id}` - Auto-retires if records exist, hard-deletes if no records
- **Data Model Changes:**
  - Added `is_retired: boolean` field to Test model
  - Added `retired_at: datetime` field for audit trail
  - Added `retired_by: string` field to track who retired
- **Frontend UI (`TestTemplatesPage.jsx`):**
  - "Show Retired" checkbox toggle with count badge
  - Orange "Retired" badge on retired templates
  - Subtle orange background highlighting on retired rows
  - "Restore" button (green archive restore icon) for retired templates
  - Smart delete - checks for records before showing confirmation
  - Restored templates regain full action buttons
- **Authorization:**
  - Master Admin: Can retire/restore any template (global or company-specific)
  - Company Admin: Can only retire/restore their company-specific templates
- **Audit Trail:** All retire/restore actions are logged to audit_logs collection
- **Files Modified:**
  - `/app/backend/models.py` - Added is_retired, retired_at, retired_by fields
  - `/app/backend/routes.py` - Updated GET /tests, DELETE /tests, added retire/restore/record-count endpoints
  - `/app/frontend/src/services/api.js` - Added retire(), restore(), getRecordCount() methods
  - `/app/frontend/src/pages/TestTemplatesPage.jsx` - Added UI for retire/restore functionality

### Display Configuration Feature - Phase 1 (March 10, 2026)
- **Configurable Test Records Display:** Test templates can now include a `display_config` that controls how test records are displayed in charts and tables
- **Configuration-Driven UI:** Instead of hardcoded display logic, the frontend reads configuration from the template
- **Export/Import Compatible:** The display_config travels with the template during export/import

**Backend Changes:**
- Added `DisplayConfig` and `ParameterGroupConfig` models to `models.py`
- Added `display_config` field to Test and TestCreate models
- Schema supports:
  - `parameter_groups`: Custom groupings with colors, patterns, chart types
  - `test_conditions`: Parameters to exclude from trend analysis
  - `hidden_from_charts`: Parameters to show only in tables
  - `hidden_from_table`: Parameters to show only in charts
  - `chart_settings`: Default chart type, data points, trend arrows
  - `display_order`: Custom ordering of groups
  - `custom_labels`: Rename parameters for display

**Frontend Changes:**
- New component: `/app/frontend/src/components/DisplayConfigEditor.jsx`
  - Visual editor for display configuration
  - Add/remove parameter groups
  - Set group colors, chart types, visibility
  - Define patterns for auto-matching parameters
  - Toggle test conditions and hidden parameters
- Updated `/app/frontend/src/utils/parameterCategorization.js`:
  - Added `matchesPattern()`, `matchesAnyPattern()` for wildcard matching
  - Added `groupTestValuesWithConfig()` - config-aware grouping
  - Added `isHiddenFromCharts()`, `isHiddenFromTable()`, `getCustomLabel()`
- Updated `/app/frontend/src/components/DynamicTrendChart.jsx`:
  - Now accepts `displayConfig` prop
  - Uses config-based grouping when available
  - Falls back to auto-detection when no config
- Updated `/app/frontend/src/pages/TestTemplatesPage.jsx`:
  - Integrated DisplayConfigEditor in Edit dialog
  - display_config saved with template updates
- Updated `/app/frontend/src/pages/ConductTestPage.jsx`:
  - Passes `displayConfig` to DynamicTrendChart

**Phase 2 (Upcoming):** AI Template Generator
- Natural language input to create full templates with display_config
- Mini chat for updating display config without code changes

### AI Template Generator - Phase 2 (March 10, 2026)
- **AI-Powered Generation:** Master Admin can generate complete test templates using natural language descriptions
- **GPT-4o Integration:** Uses Emergent LLM Key with OpenAI GPT-4o for high-quality, industry-standard templates

**Backend Changes (`routes.py`):**
- New endpoint `POST /api/tests/ai-generate`
- Accepts description and optional asset_type
- Uses emergentintegrations library for LLM interaction
- Returns complete template structure including:
  - Basic info (code, name, category, description)
  - Parameters with proper naming conventions (e.g., "HV-(LV+Gnd): IR @ 15 sec")
  - SOP steps with checklist items
  - Equipment and safety precautions
  - Display configuration for chart grouping
- Audit logging for all AI generations

**Frontend Changes:**
- New component: `/app/frontend/src/components/AITemplateGenerator.jsx`
  - Natural language description input
  - Asset type selector
  - Example prompts for common test types (IR, DGA, Contact Resistance, PD)
  - Loading state during generation
  - Full template preview with collapsible sections
  - "Back to Edit" / "Regenerate" / "Use This Template" actions
- Integrated into TestTemplatesPage.jsx with "AI Generate" button
- Template flows into Create dialog for review/editing before save

**Capabilities:**
- Generates proper parameter naming with configuration prefixes
- Creates industry-standard SOP steps with safety considerations
- Includes test conditions (Ambient Temp, Humidity) automatically
- Generates display_config for proper chart grouping
- Follows IEEE/IEC/NETA standards based on prompt

**Files Modified:**
- `/app/backend/routes.py` - Added ai-generate endpoint
- `/app/frontend/src/services/api.js` - Added aiGenerate method
- `/app/frontend/src/components/AITemplateGenerator.jsx` - New component
- `/app/frontend/src/pages/TestTemplatesPage.jsx` - Added AI Generate button and handler

### Quick Generate Feature (March 10, 2026)
- **One-Click Template Generation:** Added Quick Generate tab with predefined test types
- **9 Industry-Standard Test Templates:**
  1. Insulation Resistance (IR) - HV-LV, HV-Ground, LV-Ground with DAR & PI
  2. Dissolved Gas Analysis (DGA) - All key fault gases per IEEE C57.104
  3. Turns Ratio Test - Ratio and phase deviation measurements
  4. Winding Resistance - DC resistance for all windings
  5. Power Factor / Tan Delta - UST and GST modes
  6. Contact Resistance - Main and arcing contacts
  7. Partial Discharge (PD) - UHF/Acoustic detection
  8. Oil Breakdown Voltage - Dielectric strength testing
  9. SFRA - Sweep Frequency Response Analysis

**UI Improvements:**
- Two-tab interface: "Quick Generate" and "Custom Description"
- Beautiful card grid with color-coded icons for each test type
- Asset type badges (Transformer/Switchgear)
- Loading state shows on individual cards
- One-click generation - no typing required

### Template Customization Presets (March 10, 2026)
- **Configuration Panel:** Each quick generate card now has a "Customize" button
- **Preset Options by Test Type:**
  - **Transformer Tests:** Voltage Class (11kV to 400kV), Transformer Type (Power/Distribution/Auto/Reactor)
  - **DGA Tests:** Oil Type (Mineral/Natural Ester/Synthetic Ester)
  - **Switchgear Tests:** Switchgear Type (SF6/Vacuum/Air/Oil)
  - **PD Tests:** Equipment Type (GIS/Transformer/Cable)
- **Smart Prompt Building:** Presets are used to build customized prompts that include:
  - Appropriate test voltage based on voltage class
  - Correct limits for equipment class
  - Standard-compliant parameters
- **Default Badges:** Cards show current preset values (e.g., "33kV", "Mineral")
- **UI Flow:** Click card → Opens config panel → Select options → Generate with Settings

**Voltage Class Mapping:**
| Class | IR Test Voltage | Min BDV |
|-------|----------------|---------|
| 11kV  | 1kV            | 40 kV   |
| 33kV  | 2.5kV          | 40 kV   |
| 66kV  | 5kV            | 40 kV   |
| 132kV | 5kV            | 60 kV   |
| 220kV | 5kV            | 60 kV   |
| 400kV | 10kV           | 60 kV   |




### Multi-Tenant Branding (White-Labeling) (March 11-12, 2026)
- **Subdomain-Based Branding:** Application appearance changes based on subdomain (e.g., `ipec.dmsinsight.com`, `accumen.dmsinsight.com`)
- **Backend Implementation:**
  - Extended `Company` model with: `subdomain`, `app_name`, `favicon_url`
  - New public API endpoint: `GET /api/branding/by-subdomain/{subdomain}` (no auth required)
  - New admin endpoint: `GET /api/branding/all` (Master Admin only)
  - Updated `PUT /api/companies/{company_id}/branding` to support new fields
- **Frontend Implementation:**
  - Updated `BrandingContext.js` to detect subdomain BEFORE login
  - URL parameter support for testing: `?subdomain=ipec`
  - CSS variables applied dynamically based on branding colors
  - Login page shows custom branding (logo, app name, colors)
  - AppHeader shows custom app name with "Powered by DMS Insight" subtitle
  - "Powered by DMS Insight" footer on login page for white-labeled instances
- **Admin Management UI (Enhanced March 12, 2026):**
  - New `BrandingManagementPage.jsx` at `/branding-management`
  - Table view with columns: Company, Subdomain, App Name, Logo, Colors, Custom Header, Custom Login, Status, Actions
  - **Tabbed Configuration Dialog** with 3 tabs:
    - **Basic Tab:** Subdomain, Custom App Name, Logo upload, Primary/Secondary colors, Preview
    - **Header Tab:** White logo upload (for dark backgrounds), Header Background Color, Header Text Color, Header Title, Header Subtitle, Live Header Preview
    - **Login Page Tab:** Background image upload, Color overlay (RGBA), Full-width layout toggle, Live Login Page Preview
  - **Preview Login Page button:** Opens a new tab with the actual branded login page using `?subdomain=...` parameter for testing
  - Link added to Admin Tools Quick Actions (Master Admin only)
- **Advanced Branding Fields (March 11-12, 2026):**
  - `header_bg_color` - Custom header background color
  - `header_text_color` - Custom header text color
  - `header_title` - Custom title in header (replaces app name)
  - `header_subtitle` - Subtitle shown under header title
  - `logo_white_url` - White/inverted logo for dark backgrounds
  - `login_bg_image` - Custom login page background image
  - `login_bg_overlay` - RGBA color overlay on background (e.g., "rgba(26, 54, 93, 0.7)")
  - `login_hide_left_panel` - Boolean to switch between two-column and full-background layout
- **Partner-Customer Model:**
  - Company types: `master`, `partner`, `customer`
  - Customers can be linked to multiple partners via `partner_ids`
  - Validation endpoint ensures customer is linked to partner before showing partner branding
  - `PartnerManagementPage.jsx` for managing relationships
- **Configured Tenants:**
  - **IPEC:** subdomain=`ipec`, app_name="IPEC DMS", colors=#1a5276/#2980b9, custom header & login
  - **Accumen:** subdomain=`accumen`, app_name="Asset Vault", custom login page
  - **GridTech:** subdomain=`gridtech`, app_name="GridTech DMS", colors=#2e7d32/#66bb6a
- **Tenant Data Export/Import Page (March 12, 2026):**
  - **New standalone page** at `/tenant-data-export` (moved from Online Monitoring module)
  - **Accessible to Company Admin and Master Admin** (unlike branding which is Master-only)
  - **Quick Export:** One-click export of complete tenant data with embedded images
  - **Custom Export:** Checkboxes for Company, Users, Sites, Assets, Online Monitoring, Images
  - **Import Tab:** Upload JSON file with preview and confirmation dialog
  - **Quick Action button** added to Admin Tools page
  - **Purpose:** Sync configurations between dev/testing/production environments
- **Domain Configuration:** Subdomains use `.dms-insight.com` format (e.g., `ipec.dms-insight.com`)
- **Files Modified:**
  - `/app/backend/models.py` - Added all branding fields including `login_hide_left_panel`
  - `/app/backend/routes.py` - Added branding endpoints, partner management, multi-type upload
  - `/app/frontend/src/services/api.js` - Added brandingAPI, partnerAPI
  - `/app/frontend/src/contexts/BrandingContext.js` - Subdomain detection and branding loading
  - `/app/frontend/src/pages/LoginPage.jsx` - Dynamic layout based on branding settings
  - `/app/frontend/src/pages/BrandingManagementPage.jsx` - Full admin UI with tabs for all branding options
  - `/app/frontend/src/pages/PartnerManagementPage.jsx` - Partner-Customer relationship management
  - `/app/frontend/src/pages/AdminToolsPage.jsx` - Added quick action links
  - `/app/frontend/src/components/AppHeader.jsx` - Fully custom partner headers

### Tenant Data Export/Import Branding Bug Fix (March 14, 2026)
- **Issue:** When using Tenant Data Export/Import feature, custom branding settings (header customization, login page customization) were NOT being transferred to the target environment
- **Root Cause:** The `CompanyImportData` Pydantic model and import function only handled `primary_color` and `logo_url`, missing 10 other branding fields
- **Solution:**
  - Extended `CompanyImportData` model with all branding fields:
    - Basic: `subdomain`, `app_name`, `primary_color`, `secondary_color`, `logo_url`
    - Header: `header_bg_color`, `header_text_color`, `header_title`, `header_subtitle`, `logo_white_url`
    - Login: `login_bg_image`, `login_bg_overlay`, `login_hide_left_panel`
    - Legacy: `branding` (dict for backward compatibility)
  - Added `_update_company_branding()` helper function for updating existing company branding
  - Updated import flow: Now applies branding when importing into existing companies (not just new ones)
  - Updated new company creation: All branding fields are set during company creation
- **Files Modified:**
  - `/app/backend/routes_monitoring.py` - Lines 1544-1570 (CompanyImportData), Lines 2409-2459 (_update_company_branding helper), Lines 2510-2597 (import_full_deployment)
- **Testing:** 8/8 backend tests passed, verified full export/import cycle preserves all branding fields
- **Additional Fix:** Resolved `UnboundLocalError` when `include_equipment=False` and `portable=True` in export function

## Upcoming Tasks (Prioritized)

### Single Line Diagram (SLD) Feature (March 18, 2026)
- **Visual Asset Navigation:** Technicians can view electrical diagrams and navigate to asset details by clicking on components
- **Backend Implementation:**
  - `GET /api/sites/{site_id}/sld` - Get SLD data (image URL and markers)
  - `POST /api/sites/{site_id}/sld/upload` - Upload SLD image
  - `PUT /api/sites/{site_id}/sld/markers` - Update asset markers on diagram
  - Uploaded images stored in `/app/backend/uploads/sld/`
  - MongoDB collection: `site_sld` with `site_id`, `image_url`, `markers` fields
- **Frontend Implementation (`SingleLineDiagramPage.jsx`):**
  - Responsive layout with diagram viewer and side panel
  - Zoom controls (In/Out/Reset)
  - Edit Mode toggle for Master/Admin users to place markers
  - Marker placement by clicking on diagram
  - Asset selection dialog to map markers to assets
  - Markers display with status colors (Green=Normal, Orange=Warning, Red=Critical)
  - Clickable markers navigate to `/assets/:assetType/:assetId`
  - Side panel shows: Site Info, Assets on Diagram, Unmapped Assets (in Edit Mode), Quick Actions
  - Status Legend at bottom left
- **Navigation:** 
  - Route: `/sites/:siteId/sld`
  - Access via Dashboard or Site Overview pages
- **Files Modified:**
  - `/app/frontend/src/pages/SingleLineDiagramPage.jsx` - Fixed API imports, navigation routes
  - `/app/backend/routes.py` (lines 1706-1762) - SLD endpoints
  - `/app/frontend/src/App.js` - Route configuration
- **Tested:** 100% backend (12/12 tests), 100% frontend flows verified

### SLD Dashboard Integration & User Preferences (March 18, 2026)
- **Dashboard Tabs:** Added tabs to the Dashboard page for switching between Overview and SLD views
  - Overview tab: Shows asset type cards with health statistics
  - SLD tab: Embedded SLDViewer component for visual asset navigation
  - Tabs only appear when a specific site is selected
- **User Tab Preference Persistence:**
  - New `user_preferences` MongoDB collection stores per-user settings
  - `GET /api/users/{user_id}/preferences` - Retrieve user preferences
  - `PUT /api/users/{user_id}/preferences` - Update user preferences
  - Last selected tab (overview/sld) is remembered and restored on next visit
- **Role-Based Access Control for SLD Management:**
  - Renamed "Edit Mode" button to "Manage SLD"
  - "Manage SLD" and "Upload SLD" buttons only visible for Master and Admin users
  - Non-admin users (field_engineer, technician, operator) can view SLD but cannot edit
- **New Components:**
  - `/app/frontend/src/components/SLDViewer.jsx` - Reusable SLD viewer component
- **Files Modified:**
  - `/app/frontend/src/pages/DashboardPage.jsx` - Added tabs, preference loading/saving
  - `/app/frontend/src/pages/SingleLineDiagramPage.jsx` - Renamed editMode to manageMode, updated button labels
  - `/app/backend/routes.py` - Added user preferences API endpoints
  - `/app/backend/models.py` - Added UserPreferences model
  - `/app/frontend/src/services/api.js` - Added getPreferences/updatePreferences methods
- **Tested:** 100% backend (9/9 tests), 100% frontend flows verified

### Asset Uptime/Downtime & Maintenance Records (March 18, 2026)
- **Feature Overview:** Track asset uptime, downtime events, and repair/replacement records to analyze asset performance over time
- **Backend Implementation:**
  - New MongoDB collections: `asset_downtime`, `asset_maintenance`
  - API Endpoints:
    - `GET /api/assets/{asset_id}/downtime` - Get downtime records
    - `POST /api/assets/{asset_id}/downtime` - Create downtime record
    - `PUT /api/assets/{asset_id}/downtime/{record_id}` - Update downtime record
    - `DELETE /api/assets/{asset_id}/downtime/{record_id}` - Delete downtime record
    - `GET /api/assets/{asset_id}/maintenance` - Get maintenance records
    - `POST /api/assets/{asset_id}/maintenance` - Create maintenance record
    - `PUT /api/assets/{asset_id}/maintenance/{record_id}` - Update maintenance record
    - `DELETE /api/assets/{asset_id}/maintenance/{record_id}` - Delete maintenance record
    - `GET /api/assets/{asset_id}/uptime-analytics` - Get uptime analytics (period: 7d/30d/90d/365d/all)
- **Downtime Tracking:**
  - Manual entry with start/end time, reason, details
  - Reasons: Planned Maintenance, Unplanned Failure, External Factors, Testing, Other
  - Support for ongoing downtime (no end time)
  - Auto-calculation of duration
- **Maintenance/Repair Records:**
  - Required fields: Date, Type, Description
  - Optional fields: Cost, Parts Used, Technician, Warranty info, Downtime hours
  - Types: Repair, Replacement, Preventive, Corrective, Overhaul
  - Parts tracking with quantity and unit cost
- **Analytics & Metrics:**
  - Uptime percentage
  - MTBF (Mean Time Between Failures)
  - MTTR (Mean Time To Repair)
  - Total maintenance/repair/replacement costs
  - Downtime breakdown by reason
- **Frontend Component:** `/app/frontend/src/components/AssetUptimeSection.jsx`
  - Key metrics cards (Uptime %, MTBF, MTTR, Total Cost)
  - Summary stats row
  - Tabbed interface for Downtime Records and Maintenance Records
  - Add/Edit/Delete functionality with dialogs
  - Period selector (7d, 30d, 90d, 365d, All time)
- **Files Modified:**
  - `/app/backend/models.py` - Added AssetDowntimeRecord, AssetMaintenanceRecord, AssetUptimeAnalytics models
  - `/app/backend/routes.py` - Added uptime/downtime/maintenance API endpoints
  - `/app/frontend/src/services/api.js` - Added API functions
  - `/app/frontend/src/pages/AssetDetailPage.jsx` - Integrated AssetUptimeSection
- **Tested:** All API endpoints verified with curl, frontend UI verified with screenshots

### P0 - High Priority
1. **Asset-Level Trend Aggregation:** Update asset-level trend charts to aggregate data by `test_type` field
2. **Production Module - PDF Certificate Generation:** Generate PDF certificates for passed units
3. **Production Module - Supervisor Dashboard:** Create dashboard for supervisors to manage test results
4. **Implement Audit Trail:** Add comprehensive logging for all critical user actions

### Branding Logo Persistence Fix (Mar 20, 2026) - COMPLETED
- **Problem:** Company logos disappeared after deployment because they were stored in volatile file storage
- **Solution:** Implemented base64 fallback mechanism
  - Backend now stores logos as both file URLs AND base64 data URIs in the database
  - Frontend automatically falls back to base64 when URL fails to load
- **Changes:**
  - Backend: Updated `/api/branding/by-subdomain/{subdomain}` to return `logo_base64` and `logo_white_base64`
  - Backend: Logo upload endpoint already saves base64 data to company document
  - Frontend: Updated `BrandingContext.js` with `resolveLogoUrl` helper function
  - Frontend: Created new `BrandedLogo.jsx` component with automatic fallback
  - Frontend: Updated `AppHeader.jsx` and `LoginPage.jsx` to use base64 fallback
- **Files Modified:**
  - `/app/backend/routes.py`
  - `/app/frontend/src/contexts/BrandingContext.js`
  - `/app/frontend/src/components/BrandedLogo.jsx` (NEW)
  - `/app/frontend/src/components/AppHeader.jsx`
  - `/app/frontend/src/pages/LoginPage.jsx`
- **Tested:** Verified with screenshots - logos display correctly on login page and dashboard header

### P1 - Medium Priority
5. **Mini Chat for Display Config:** Create conversational UI to modify display_config
6. **SOP Succession Link:** Add field to reference which old SOP a new one "supersedes"
7. **Book of Knowledge Integration:** Connect to centralized knowledge application
8. **Online Monitoring Data Ingestion:** Scalable architecture for real-time monitoring data

### P2 - Future/Backlog
9. **Workflow Builder:** Visual workflow builder for test sequences
10. **Offline Testing Module - Phase 2:** Full-featured offline module
11. **Refactoring:** Break down large files (routes_monitoring.py, AssetDetailPage.jsx)

## Known Issues
- Global `rrweb` Error Handler: A recurring "clone" error from rrweb-recorder needs global solution
- N+1 Queries: Potential performance issues in routes_monitoring.py
