# Daily Log Feature - Test Guide for QA Team

## Feature Overview

The **Daily Log** feature allows field engineers to record daily/shift-based operational readings for assets (transformers, switchgear, etc.). It supports manual data entry and OCR-based reading capture from equipment gauges/displays.

### Access Points
1. **"Daily Readings" Tab** - On the Asset Detail page (between "Online Monitoring" and "Test Records")
2. **"Daily Log" Button** - In the Quick Actions panel on the right side of Asset Detail page

### User Roles with Access
- Master Admin
- Company Admin
- Technicians
- Field Engineers

---

## Key Components

| Component | Location | Purpose |
|-----------|----------|---------|
| Daily Readings Tab | Asset Detail Page | View log history, stats, photos gallery |
| Daily Log Form Modal | Opens from tab/button | Create new log entry with readings |
| Template Config | Admin only (gear icon) | Configure tracking parameters per asset type |
| Camera Capture Modal | Inside form | Capture photos and OCR readings |

---

## Inter-Dependencies

### 1. Asset Management
- Requires valid `asset_id`, `asset_type`, `company_id`
- Reads current operational status from asset record
- Updates asset nameplate data when OLTC position changes

### 2. Downtime Module
- **Auto-creates downtime record** when operational status changes from "Energized" to "De-energized"
- Links downtime to the daily log entry

### 3. OCR Service (Meter OCR)
- Reuses existing `/api/meter/ocr` endpoint for reading extraction
- Falls back to Gemini Vision API for complex meters
- File: `/app/backend/services/meter_ocr.py`

### 4. Template System
- Default templates provided for: Transformer, Switchgear, Generic
- Companies can customize templates (adds company-specific override)
- Parameters include: Temperature, Oil Level, OLTC Position, Pressure, etc.

### 5. Photo Storage
- Photos stored as base64 in database
- Associated with specific parameters or as general photos
- Used for OCR processing

---

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/daily-log/templates/{asset_type}` | Get template for asset type |
| POST | `/api/daily-log/templates` | Create/update custom template |
| GET | `/api/daily-log/templates?company_id=X` | List all templates for company |
| POST | `/api/assets/{asset_id}/daily-logs` | Create new log entry |
| GET | `/api/assets/{asset_id}/daily-logs` | Get log history (with date filters) |
| GET | `/api/assets/{asset_id}/daily-logs/{log_id}` | Get single log entry |
| DELETE | `/api/assets/{asset_id}/daily-logs/{log_id}` | Delete log entry |
| GET | `/api/daily-log/stats/{asset_id}` | Get logging statistics |
| GET | `/api/daily-log/missing` | Get assets missing daily logs |
| POST | `/api/daily-log/ocr` | Process image for OCR reading |
| GET | `/api/daily-log/history/{asset_id}?date=YYYY-MM-DD` | Get logs for specific date |

---

## High-Level Test Cases

### TC-01: View Daily Readings Tab
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as Admin/Technician | Successful login |
| 2 | Navigate to any Transformer asset | Asset Detail page loads |
| 3 | Click "Daily Readings" tab | Tab content displays with stats, timeline |
| 4 | Verify stats section | Shows: Total Logs, Days Logged, Coverage %, Photos |

### TC-02: Create Basic Daily Log Entry
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Click "Daily Log" button in Quick Actions | Form modal opens |
| 2 | Verify template loads | Parameters displayed based on asset type |
| 3 | Select Shift (Morning/Afternoon/Night) | Dropdown works |
| 4 | Enter temperature reading (e.g., 45°C) | Value accepted |
| 5 | Select operational status | Status dropdown works |
| 6 | Add notes | Text area accepts input |
| 7 | Click "Save Log" | Success toast, modal closes, log appears in timeline |

### TC-03: Create Log with Photo Capture
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Daily Log form | Form loads |
| 2 | Click "Capture" button next to a parameter | Camera modal opens |
| 3 | Allow camera permission | Live camera feed displays |
| 4 | Click "Capture Photo" | Photo taken, preview shown |
| 5 | Click "Use Photo" | Photo attached, OCR processes if applicable |
| 6 | Save the log | Log saved with photo attached |

### TC-04: OCR Reading Extraction
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open Daily Log form for Transformer | Template with temperature/oil level params |
| 2 | Click capture for temperature reading | Camera opens |
| 3 | Capture image of temperature gauge | Photo captured |
| 4 | Observe OCR processing | Loading indicator, then extracted value appears |
| 5 | Verify extracted value | Value auto-filled in form field |
| 6 | Manually adjust if needed | Field is editable |

### TC-05: Operational Status Change (Triggers Downtime)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Open asset that is currently "Energized" | Status shows Energized |
| 2 | Open Daily Log form | Current status pre-selected |
| 3 | Change status to "De-energized" | Reason field appears |
| 4 | Enter reason (e.g., "Scheduled maintenance") | Reason captured |
| 5 | Save the log | Success message |
| 6 | Check Downtime module | New downtime record created automatically |

### TC-06: View Log History (Timeline View)
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Navigate to Daily Readings tab | Tab loads |
| 2 | Select date filter (7d, 30d, 90d, 1y) | Logs filtered by date range |
| 3 | Click on a day group | Expands to show entries |
| 4 | Click on specific log entry | Details expand with readings |
| 5 | Verify all readings displayed | Parameters, values, photos shown |

### TC-07: Photos Gallery View
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | On Daily Readings tab, click "Photos" view | Gallery view displays |
| 2 | View thumbnail grid | All captured photos shown |
| 3 | Click on a photo | Photo enlarges/preview opens |
| 4 | Verify photo metadata | Shows date, parameter name, log reference |

### TC-08: Admin Template Configuration
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Login as Admin/Master | Successful login |
| 2 | Go to Transformer asset Daily Readings | Tab loads |
| 3 | Click gear icon (Template Config) | Config modal opens |
| 4 | Add new parameter | New parameter row appears |
| 5 | Set label, type, category | Values saved |
| 6 | Reorder parameters (drag & drop) | Order changes |
| 7 | Save template | Success message |
| 8 | Open Daily Log form | New parameter appears |

### TC-09: Delete Log Entry
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | View existing log in timeline | Log visible |
| 2 | Click delete icon on log entry | Confirmation prompt |
| 3 | Confirm deletion | Log removed from list |
| 4 | Verify in database/API | Log no longer returned |

### TC-10: Missing Logs Report
| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | Call API `/api/daily-log/missing?days=7` | Returns list of assets |
| 2 | Verify assets without recent logs | Assets with no logs in 7 days listed |
| 3 | Filter by site_id | Results filtered |

---

## Test Data Requirements

### Default Templates Available
- **Transformer**: Temperature (Top Oil, Winding), Oil Level, OLTC Position, Pressure, Buchholz Status
- **Switchgear**: Temperature, Contact Condition, SF6 Pressure, Mechanism Status
- **Generic**: Temperature, Status, Notes

### Test Credentials
- **Admin**: `iPECAdmin` / `IPEC@2024`
- **Master**: `DMSInsight` / `Insight@CBM`

### Sample Assets
- Navigate to Asset Performance > Transformer > Select any transformer
- Or use direct URL: `/assets/Transformer/ASSET-0001`

---

## Edge Cases to Test

1. **Empty template** - Asset type with no configured template
2. **Large photos** - Upload/capture high-resolution images
3. **Invalid OCR** - Blurry or unreadable gauge images
4. **Concurrent entries** - Two users logging same asset simultaneously
5. **Offline scenario** - Form behavior when network drops
6. **Special characters** - Notes with unicode/special characters
7. **Date boundary** - Logs at midnight (timezone handling)
8. **Status rapid changes** - Multiple status changes in single day

---

## Known Limitations

1. OCR accuracy varies based on image quality and gauge type
2. Camera capture requires HTTPS and browser camera permissions
3. Maximum ~5MB per photo (base64 storage)
4. Template changes apply to new logs only (existing logs retain old template)

---

## Files Reference (for Developers)

**Frontend:**
- `/app/frontend/src/components/DailyLogTab.jsx`
- `/app/frontend/src/components/DailyLogFormModal.jsx`
- `/app/frontend/src/components/DailyLogTemplateConfig.jsx`
- `/app/frontend/src/pages/AssetDetailPage.jsx`
- `/app/frontend/src/services/api.js` (dailyLogAPI section)

**Backend:**
- `/app/backend/routes.py` (lines 8768-9300+)
- `/app/backend/models.py` (DailyLogTemplate, DailyLogEntry, DailyLogParameter)
- `/app/backend/services/meter_ocr.py`

**Database Collections:**
- `daily_log_templates`
- `daily_log_entries`

---

*Document Version: 1.0 | Feature Version: 2.5.1 | Date: March 23, 2026*
