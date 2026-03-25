# DMS Insight - Production Testing Module
## Technical Specification Document

---

## Document Info
- **Created**: January 24, 2026
- **Last Updated**: January 24, 2026
- **Version**: 1.1
- **Status**: Implementation Ready

---

## 1. Executive Summary

### 1.1 Purpose
The Production Testing Module enables **any OEM manufacturer** (cables, transformers, motors, switchgear, etc.) to:
- Capture production test data with camera-based OCR
- Validate readings against tolerance specifications
- Generate professional test certificates
- Maintain complete audit trails
- Work offline on production floors

### 1.2 Target Industries & Product Types

| Industry | Product Types | Example Tests |
|----------|---------------|---------------|
| **Cable Manufacturing** | Power cables, Control cables, LT/HT cables | IR, PD, Tan Delta, HV, Spark |
| **Transformer OEM** | Distribution transformers, Power transformers | Ratio, No-load, Load loss, BDV, HV |
| **Motor Manufacturing** | Induction motors, Slip ring motors | Winding resistance, No-load, Locked rotor, HV |
| **Switchgear OEM** | VCB, ACB, MCCB panels | Contact resistance, Trip test, HV |
| **Any Equipment OEM** | Configurable for any product | Tenant-defined test specifications |

### 1.3 Target Users
| Role | Primary Responsibilities |
|------|-------------------------|
| **Operator** | Execute tests, capture readings |
| **QC Engineer** | Review tests, approve/reject, generate certificates |
| **Supervisor** | Oversee operations, resolve issues |
| **Production Manager** | Configure system, view analytics, manage users |
| **Customer** | View and download certificates for their orders |

### 1.4 Volume Specifications
- **Daily Volume**: 150-300 units (50-100 per shift × 3 shifts)
- **Weekly Volume**: ~1,000-2,100 units
- **Tests per Unit**: 4-8 standard tests (varies by product type)
- **Monthly Test Executions**: ~18,000-50,000
- **Operators**: Multiple, working in parallel
- **Operation**: 24/7 (3 shifts, 7 days)

---

## 2. Product-Agnostic Design

### 2.1 Core Principle
The module is designed to be **product-agnostic**. The term "Cable" or "Transformer" is NOT hardcoded - it's defined by each tenant through the Product Catalog.

### 2.2 How It Works

```
TENANT CONFIGURATION (via UI)
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│  PRODUCT CATALOG                                             │
│  ├── Define product types (Cable, Transformer, Motor, etc.) │
│  ├── Set specifications per product                          │
│  └── Link required tests to each product                    │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│  TEST SPECIFICATIONS                                         │
│  ├── Define test parameters (what to measure)               │
│  ├── Set tolerance limits (pass/fail criteria)              │
│  └── Configure for different product types                  │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│  PRODUCTION WORKFLOW                                         │
│  ├── Create batch → Register serial numbers                 │
│  ├── Execute tests → Capture readings (camera/manual)       │
│  ├── Validate → Auto pass/fail against tolerances           │
│  └── Certify → Generate product-appropriate certificate     │
└─────────────────────────────────────────────────────────────┘
```

### 2.3 Multi-Industry Support

| Tenant | Product Category | Products | Tests |
|--------|------------------|----------|-------|
| ABC Cables | Cable | 33kV XLPE, 11kV XLPE, LT Cable | IR, PD, Tan Delta, HV |
| XYZ Transformers | Transformer | 100KVA DT, 500KVA PT, 2MVA PT | Ratio, No-load, Load loss, HV |
| PQR Motors | Motor | 5HP IM, 50HP IM, 100HP SRM | Winding R, No-load, Locked rotor |

All use the **same database** (`dms_production`) with tenant isolation via `tenant_id`.

---

## 3. Database Specification

### 3.1 Database: dms_production

```javascript
// Connection configuration
const PRODUCTION_DB = {
  name: "dms_production",
  collections: [
    "products",              // Product catalog (cables, transformers, motors, etc.)
    "test_specifications",   // Test definitions with tolerances
    "batches",              // Production orders
    "production_units",     // Serial numbers (generic - any product type)
    "test_executions",      // Test results
    "certificates",         // Generated certificates
    "certificate_templates" // PDF templates
  ]
};
```

**Key Design Decision**: Single database for ALL product types. The `product_category` field differentiates between cables, transformers, motors, etc.

### 3.2 Collection Schemas

#### 3.2.1 Products (Product Catalog - Any Product Type)
```javascript
{
  // Identifiers
  product_id: "PROD-001",              // Unique product identifier
  tenant_id: "company_abc",            // REQUIRED - Tenant isolation
  
  // Product details
  product_name: "33kV XLPE Power Cable",  // Or "100 KVA Distribution Transformer"
  product_code: "33KV-XLPE-500",          // Internal code
  product_category: "Cable",              // Cable, Transformer, Motor, Switchgear, etc.
  
  // Specifications (structure varies by category)
  specifications: {
    // For Cables:
    voltage_rating: "33kV",
    insulation_type: "XLPE",
    conductor_material: "Copper",
    applicable_standard: "IS 7098 Part 2",
    
    // For Transformers (different fields):
    // capacity_kva: 100,
    // primary_voltage: "11kV",
    // secondary_voltage: "433V",
    // vector_group: "Dyn11",
    // cooling_type: "ONAN",
    
    // For Motors (different fields):
    // power_hp: 50,
    // voltage: "415V",
    // speed_rpm: 1480,
    // efficiency_class: "IE3",
    
    custom_fields: {}                  // Tenant-specific fields
  },
  
  // Attributes schema (defines what fields production_units should have)
  unit_attributes_schema: [
    { field: "length_meters", label: "Length (m)", type: "number", required: true },
    { field: "drum_number", label: "Drum Number", type: "text", required: false }
    // For transformers: tank_serial, core_serial, oil_volume, etc.
    // For motors: frame_serial, rotor_serial, etc.
  ],
  
  // Test requirements
  required_tests: ["PD", "HV", "TAN_DELTA", "IR"],
  test_sequence: ["IR", "TAN_DELTA", "PD", "HV"],  // Recommended order
  
  // Certificate
  certificate_template_id: "CERT-TPL-001",
  
  // Status
  is_active: true,
  
  // Audit
  created_at: ISODate("2026-01-24T10:00:00Z"),
  created_by: "user_123",
  updated_at: ISODate("2026-01-24T10:00:00Z"),
  updated_by: "user_123"
}

// Indexes
db.products.createIndex({ tenant_id: 1, product_id: 1 }, { unique: true })
db.products.createIndex({ tenant_id: 1, product_code: 1 })
db.products.createIndex({ tenant_id: 1, product_category: 1, is_active: 1 })
```

#### 2.2.2 Test Specifications
```javascript
{
  // Identifiers
  test_spec_id: "SPEC-PD-33KV",
  tenant_id: "company_abc",
  
  // Test info
  test_code: "PD",                     // Short code
  test_name: "Partial Discharge Test",
  test_category: "electrical",         // electrical, mechanical, visual
  
  // Applicable products
  applicable_products: ["PROD-001", "PROD-002"],  // Or ["*"] for all
  
  // Parameters to capture
  parameters: [
    {
      param_id: "pd_level",
      param_name: "PD Level",
      unit: "pC",
      data_type: "number",             // number, text, boolean, select
      is_required: true,
      
      // Tolerance definition
      tolerance: {
        type: "max",                   // max, min, range, exact
        value: 10,                     // For max/min/exact
        min: null,                     // For range
        max: null,                     // For range
        warning_threshold: 7,          // Optional warning level
        precision: 1                   // Decimal places
      },
      
      // OCR hints
      ocr_hints: {
        expected_format: "numeric",
        value_range: [0, 100],
        common_unit_labels: ["pC", "picocoulombs"]
      }
    },
    {
      param_id: "test_voltage",
      param_name: "Test Voltage",
      unit: "kV",
      data_type: "number",
      is_required: true,
      tolerance: {
        type: "range",
        min: 32,
        max: 34
      }
    },
    {
      param_id: "test_duration",
      param_name: "Test Duration",
      unit: "minutes",
      data_type: "number",
      is_required: true,
      tolerance: {
        type: "min",
        value: 15
      }
    }
  ],
  
  // Test procedure
  test_duration_typical_minutes: 20,
  instructions: "1. Connect cable to PD detector\n2. Apply voltage gradually...",
  safety_notes: "Ensure proper grounding before starting",
  
  // Equipment info (for OCR optimization)
  equipment_type: "digital_lcd",       // digital_lcd, analog_meter, computer_screen
  common_equipment: ["PD Detector Model XYZ", "HV Test Set ABC"],
  
  // Status
  is_active: true,
  version: 1,
  
  // Audit
  created_at: ISODate("2026-01-24T10:00:00Z"),
  created_by: "user_123"
}

// Indexes
db.test_specifications.createIndex({ tenant_id: 1, test_spec_id: 1 }, { unique: true })
db.test_specifications.createIndex({ tenant_id: 1, test_code: 1, is_active: 1 })
db.test_specifications.createIndex({ tenant_id: 1, applicable_products: 1 })
```

#### 2.2.3 Batches (Production Orders)
```javascript
{
  // Identifiers
  batch_id: "BATCH-2026-0156",
  tenant_id: "company_abc",
  
  // Batch details
  batch_number: "2026-0156",           // Display number
  product_id: "PROD-001",
  
  // Customer/Order
  customer_id: "CUST-001",
  customer_name: "ABC Industries",
  order_reference: "PO-2026-789",
  
  // Quantities
  quantity_planned: 100,
  quantity_registered: 85,             // Serial numbers created
  quantity_tested: 72,                 // All tests completed
  quantity_passed: 70,
  quantity_failed: 2,
  quantity_pending: 13,
  
  // Timeline
  production_date: ISODate("2026-01-24"),
  target_completion_date: ISODate("2026-01-31"),
  
  // Status
  status: "in_progress",               // draft, in_progress, completed, cancelled
  
  // Notes
  notes: "Priority order - expedite testing",
  
  // Audit
  created_at: ISODate("2026-01-24T06:00:00Z"),
  created_by: "user_123",
  updated_at: ISODate("2026-01-24T14:30:00Z")
}

// Indexes
db.batches.createIndex({ tenant_id: 1, batch_id: 1 }, { unique: true })
db.batches.createIndex({ tenant_id: 1, batch_number: 1 })
db.batches.createIndex({ tenant_id: 1, status: 1, created_at: -1 })
db.batches.createIndex({ tenant_id: 1, customer_id: 1 })
db.batches.createIndex({ tenant_id: 1, product_id: 1 })
```

#### 3.2.4 Production Units (Serial Numbers - Generic for Any Product)
```javascript
{
  // Identifiers
  unit_id: "SN-2026-001234",           // Unique serial number
  tenant_id: "company_abc",
  
  // References
  batch_id: "BATCH-2026-0156",
  product_id: "PROD-001",
  
  // Product info (denormalized for display/filtering)
  product_name: "33kV XLPE Power Cable",
  product_category: "Cable",            // Cable, Transformer, Motor, etc.
  
  // Unit-specific attributes (structure defined by product)
  attributes: {
    // For Cables:
    length_meters: 500,
    drum_number: "DRUM-456",
    
    // For Transformers (when product_category = "Transformer"):
    // tank_serial: "TANK-789",
    // core_serial: "CORE-456",
    // oil_volume_liters: 250,
    // tap_position: "Normal",
    
    // For Motors (when product_category = "Motor"):
    // frame_serial: "FRAME-123",
    // rotor_serial: "ROTOR-456",
    // bearing_de: "6312",
    // bearing_nde: "6310"
  },
  
  // Custom fields (tenant-configurable)
  custom_fields: {},
  
  // Manufacturing info
  manufacturing_date: ISODate("2026-01-23"),
  manufacturing_location: "Plant A",
  
  // Test tracking
  required_tests: ["PD", "HV", "TAN_DELTA", "IR"],
  completed_tests: ["IR", "TAN_DELTA"],
  pending_tests: ["PD", "HV"],
  
  // Status
  test_status: "testing",              // pending, testing, passed, failed, on_hold
  
  // Certificate (if passed)
  certificate_id: null,                // Set when certificate generated
  certificate_number: null,
  
  // QC
  qc_reviewed: false,
  qc_reviewed_by: null,
  qc_reviewed_at: null,
  qc_notes: null,
  
  // Audit
  created_at: ISODate("2026-01-24T06:15:00Z"),
  created_by: "user_operator_1",
  updated_at: ISODate("2026-01-24T10:45:00Z")
}

// Indexes
db.production_units.createIndex({ tenant_id: 1, unit_id: 1 }, { unique: true })
db.production_units.createIndex({ tenant_id: 1, batch_id: 1, test_status: 1 })
db.production_units.createIndex({ tenant_id: 1, product_category: 1, test_status: 1 })
db.production_units.createIndex({ tenant_id: 1, test_status: 1, created_at: -1 })
db.production_units.createIndex({ tenant_id: 1, certificate_id: 1 })
```

#### 2.2.5 Test Executions
```javascript
{
  // Identifiers
  execution_id: "EXEC-UUID-12345",     // UUID for offline creation
  tenant_id: "company_abc",
  
  // References
  serial_id: "SN-2026-001234",
  test_spec_id: "SPEC-PD-33KV",
  test_code: "PD",
  
  // Captured image
  captured_image: {
    image_id: "IMG-UUID-67890",
    storage_url: "/storage/images/2026/01/24/IMG-UUID-67890.jpg",
    local_blob_id: "blob_12345",       // For offline reference
    captured_at: ISODate("2026-01-24T10:43:00Z"),
    image_type: "equipment_display",   // equipment_display, document, other
    equipment_model: "PD Detector XYZ"
  },
  
  // Extracted readings
  readings: [
    {
      param_id: "pd_level",
      param_name: "PD Level",
      unit: "pC",
      
      // OCR extraction
      ocr_raw_value: "5.2",            // Raw OCR output
      ocr_confidence: 0.95,            // AI confidence score
      ocr_extracted_at: ISODate("2026-01-24T10:43:05Z"),
      
      // Final values
      final_value: 5.2,                // Used for validation
      was_manually_edited: false,
      edited_by: null,
      edited_at: null,
      edit_reason: null,
      
      // Validation
      tolerance_limit: "< 10 pC",
      tolerance_result: "pass",        // pass, fail, warning
      variance_from_limit: -4.8        // How far from limit
    },
    {
      param_id: "test_voltage",
      param_name: "Test Voltage",
      unit: "kV",
      ocr_raw_value: "33.1",
      ocr_confidence: 0.98,
      final_value: 33.1,
      was_manually_edited: false,
      tolerance_limit: "32-34 kV",
      tolerance_result: "pass"
    }
  ],
  
  // Overall result
  overall_result: "pass",              // pass, fail
  failure_reason: null,                // If failed, why
  
  // Execution metadata
  tested_by: "user_operator_1",
  tested_by_name: "Ram Kumar",
  tested_at: ISODate("2026-01-24T10:45:00Z"),
  test_duration_seconds: 1200,         // 20 minutes
  
  // QC Review
  review_status: "pending",            // pending, approved, rejected
  reviewed_by: null,
  reviewed_at: null,
  review_notes: null,
  
  // Offline sync
  _sync: {
    status: "synced",                  // pending, syncing, synced, conflict, error
    created_offline: true,
    device_id: "DEVICE-TAB-001",
    local_created_at: ISODate("2026-01-24T10:45:00Z"),
    synced_at: ISODate("2026-01-24T10:46:00Z"),
    retry_count: 0,
    last_error: null
  },
  
  // Audit
  created_at: ISODate("2026-01-24T10:45:00Z"),
  updated_at: ISODate("2026-01-24T10:45:00Z")
}

// Indexes
db.test_executions.createIndex({ tenant_id: 1, execution_id: 1 }, { unique: true })
db.test_executions.createIndex({ tenant_id: 1, serial_id: 1, test_code: 1 })
db.test_executions.createIndex({ tenant_id: 1, tested_at: -1 })
db.test_executions.createIndex({ tenant_id: 1, tested_by: 1, tested_at: -1 })
db.test_executions.createIndex({ tenant_id: 1, review_status: 1 })
db.test_executions.createIndex({ tenant_id: 1, "_sync.status": 1 })
db.test_executions.createIndex({ tenant_id: 1, overall_result: 1, tested_at: -1 })
```

#### 2.2.6 Certificates
```javascript
{
  // Identifiers
  certificate_id: "CERT-2026-001234",
  certificate_number: "DMS/2026/TC/001234",  // Display number
  tenant_id: "company_abc",
  
  // References
  serial_id: "SN-2026-001234",
  batch_id: "BATCH-2026-0156",
  product_id: "PROD-001",
  template_id: "CERT-TPL-001",
  
  // Cable details (snapshot at certificate time)
  cable_details: {
    serial_number: "SN-2026-001234",
    product_name: "33kV XLPE Power Cable",
    product_code: "33KV-XLPE-500",
    length: "500m",
    drum_number: "DRUM-456",
    manufacturing_date: "2026-01-23",
    customer_name: "ABC Industries",
    order_reference: "PO-2026-789"
  },
  
  // Test summary
  test_summary: [
    {
      test_code: "IR",
      test_name: "Insulation Resistance Test",
      result: "PASS",
      value: "5000 MΩ",
      limit: "> 1000 MΩ",
      tested_at: ISODate("2026-01-24T08:30:00Z"),
      tested_by: "Ram Kumar"
    },
    {
      test_code: "TAN_DELTA",
      test_name: "Tan Delta Test",
      result: "PASS",
      value: "0.002",
      limit: "< 0.005",
      tested_at: ISODate("2026-01-24T09:15:00Z"),
      tested_by: "Shiv Patel"
    },
    {
      test_code: "PD",
      test_name: "Partial Discharge Test",
      result: "PASS",
      value: "5.2 pC",
      limit: "< 10 pC",
      tested_at: ISODate("2026-01-24T10:45:00Z"),
      tested_by: "Ram Kumar"
    },
    {
      test_code: "HV",
      test_name: "High Voltage Test",
      result: "PASS",
      value: "95.1 kV / 15 min",
      limit: "95 kV for 15 min",
      tested_at: ISODate("2026-01-24T11:30:00Z"),
      tested_by: "Shiv Patel"
    }
  ],
  
  // Overall
  overall_verdict: "PASS",
  
  // Approval
  approved_by: "user_qc_1",
  approved_by_name: "Vijay Sharma",
  approved_at: ISODate("2026-01-24T12:00:00Z"),
  approval_notes: "All tests within specification",
  
  // Digital signature (optional)
  digital_signature: {
    signed: true,
    signer_id: "user_qc_1",
    signed_at: ISODate("2026-01-24T12:00:00Z"),
    signature_hash: "sha256:abc123..."
  },
  
  // Files
  pdf_url: "/storage/certificates/2026/01/CERT-2026-001234.pdf",
  pdf_generated_at: ISODate("2026-01-24T12:01:00Z"),
  
  // QR Code for verification
  qr_code_url: "/verify/CERT-2026-001234",
  verification_code: "ABC123XYZ",
  
  // Status
  status: "issued",                    // draft, issued, revoked
  revoked_at: null,
  revoked_by: null,
  revoke_reason: null,
  
  // Audit
  created_at: ISODate("2026-01-24T12:01:00Z"),
  created_by: "user_qc_1"
}

// Indexes
db.certificates.createIndex({ tenant_id: 1, certificate_id: 1 }, { unique: true })
db.certificates.createIndex({ tenant_id: 1, certificate_number: 1 }, { unique: true })
db.certificates.createIndex({ tenant_id: 1, serial_id: 1 })
db.certificates.createIndex({ tenant_id: 1, batch_id: 1 })
db.certificates.createIndex({ tenant_id: 1, created_at: -1 })
db.certificates.createIndex({ tenant_id: 1, verification_code: 1 })
```

#### 2.2.7 Certificate Templates
```javascript
{
  // Identifiers
  template_id: "CERT-TPL-001",
  tenant_id: "company_abc",
  
  // Template info
  template_name: "Standard Test Certificate",
  description: "Default certificate template for power cables",
  
  // Applicable products
  applicable_products: ["*"],          // All products, or specific IDs
  
  // Template content
  template_type: "html",               // html, json (for Canva-style)
  template_content: "<html>...</html>",
  
  // Or structured template
  template_structure: {
    header: {
      logo_url: "/storage/logos/company_abc.png",
      company_name: "ABC Cable Industries",
      address: "123 Industrial Area, City",
      title: "TEST CERTIFICATE"
    },
    sections: [
      { type: "cable_details", title: "Cable Information" },
      { type: "test_results", title: "Test Results" },
      { type: "verdict", title: "Certification" },
      { type: "signatures", title: "Approved By" }
    ],
    footer: {
      qr_code: true,
      disclaimer: "This certificate is valid only...",
      page_numbers: true
    }
  },
  
  // Page settings
  page_settings: {
    size: "A4",
    orientation: "portrait",
    margins: { top: 20, right: 15, bottom: 20, left: 15 }
  },
  
  // Status
  is_default: true,
  is_active: true,
  version: 1,
  
  // Audit
  created_at: ISODate("2026-01-24T10:00:00Z"),
  created_by: "user_123",
  updated_at: ISODate("2026-01-24T10:00:00Z")
}

// Indexes
db.certificate_templates.createIndex({ tenant_id: 1, template_id: 1 }, { unique: true })
db.certificate_templates.createIndex({ tenant_id: 1, is_default: 1, is_active: 1 })
```

---

## 4. API Specification

### 4.1 Route Structure
```
/api/production/
├── products/              # Product catalog (any product type)
├── test-specs/            # Test specifications
├── batches/               # Production batches
├── units/                 # Production units (serial numbers - generic)
├── tests/                 # Test executions
├── certificates/          # Certificates
└── dashboard/             # Analytics
```

### 4.2 Key Endpoints

#### Products
```
GET    /api/production/products                 # List products
POST   /api/production/products                 # Create product
GET    /api/production/products/:id             # Get product
PUT    /api/production/products/:id             # Update product
DELETE /api/production/products/:id             # Soft delete

GET    /api/production/products/:id/test-specs  # Get applicable test specs
GET    /api/production/products/categories      # List distinct categories (Cable, Transformer, etc.)
```

#### Batches
```
GET    /api/production/batches                  # List batches
POST   /api/production/batches                  # Create batch
GET    /api/production/batches/:id              # Get batch with stats
PUT    /api/production/batches/:id              # Update batch
POST   /api/production/batches/:id/register     # Bulk register serial numbers

GET    /api/production/batches/:id/units        # List units in batch
GET    /api/production/batches/:id/progress     # Get testing progress
```

#### Production Units (Generic - replaces /cables)
```
GET    /api/production/units                    # List production units
POST   /api/production/units                    # Register single unit
GET    /api/production/units/:unit_id           # Get unit details
PUT    /api/production/units/:unit_id           # Update unit

GET    /api/production/units/:unit_id/tests     # Get test executions
GET    /api/production/units/:unit_id/status    # Get test completion status
```

#### Test Executions
```
GET    /api/production/tests                    # List test executions
POST   /api/production/tests                    # Create test execution
GET    /api/production/tests/:id                # Get test execution
PUT    /api/production/tests/:id                # Update (edit values)

POST   /api/production/tests/:id/review         # QC review (approve/reject)
POST   /api/production/tests/ocr                # OCR extraction from image
POST   /api/production/tests/sync               # Bulk sync from offline
```

#### Certificates
```
GET    /api/production/certificates             # List certificates
POST   /api/production/certificates             # Generate certificate
GET    /api/production/certificates/:id         # Get certificate
GET    /api/production/certificates/:id/pdf     # Download PDF

POST   /api/production/certificates/:id/revoke  # Revoke certificate
GET    /api/production/certificates/verify/:code # Public verification
```

#### Dashboard
```
GET    /api/production/dashboard/summary        # Today's summary
GET    /api/production/dashboard/shift/:shift   # Shift-wise stats
GET    /api/production/dashboard/operators      # Operator performance
GET    /api/production/dashboard/failures       # Failure analysis
GET    /api/production/dashboard/by-category    # Stats by product category
```

---

## 5. Standard Test Specifications by Product Category

### 5.1 Cable Tests

| Test Code | Test Name | Parameters | Typical Tolerance |
|-----------|-----------|------------|-------------------|
| IR | Insulation Resistance | Resistance (MΩ) | > 1000 MΩ/km |
| TAN_DELTA | Tan Delta | Tan δ value | < 0.005 |
| PD | Partial Discharge | PD level (pC), Voltage (kV) | < 10 pC |
| HV | High Voltage | Voltage (kV), Duration (min) | Per standard |
| SPARK | Spark Test | Pass/Fail | No breakdown |
| CONDUCTOR_R | Conductor Resistance | Resistance (Ω/km) | Per spec |

### 5.2 Transformer Tests

| Test Code | Test Name | Parameters | Typical Tolerance |
|-----------|-----------|------------|-------------------|
| IR | Insulation Resistance | HV-LV, HV-E, LV-E (MΩ) | > Min per class |
| RATIO | Turns Ratio | Ratio per tap, % Error | ± 0.5% |
| MAG_BAL | Magnetic Balance | Current per phase (%) | < 2% deviation |
| NO_LOAD | No Load Loss | Loss (W), Current (%) | Per design |
| LOAD_LOSS | Load Loss / Impedance | Loss (W), Impedance (%) | Per design ± 10% |
| HV | High Voltage (Applied) | Voltage (kV), Duration (min) | Per standard |
| INDUCED_OV | Induced Overvoltage | Voltage (kV), Duration, Freq | 2x rated, 1 min |
| BDV | Oil Breakdown Voltage | BDV (kV) | > 50 kV (new oil) |
| WINDING_R | Winding Resistance | R per phase (mΩ) | < 2% unbalance |

### 5.3 Motor Tests

| Test Code | Test Name | Parameters | Typical Tolerance |
|-----------|-----------|------------|-------------------|
| IR | Insulation Resistance | Phase-E, Phase-Phase (MΩ) | > 1 MΩ per kV + 1 |
| WINDING_R | Winding Resistance | R1, R2, R3 (Ω), Unbalance (%) | < 2% unbalance |
| NO_LOAD | No Load Test | Current (A), Power (W) | Per design |
| LOCKED_ROTOR | Locked Rotor | Current (A), Power (W), PF | Per design |
| HV | High Voltage | Voltage (kV), Duration, Leakage | 2kV + 1kV/kV rated |
| VIBRATION | Vibration | DE level, NDE level (mm/s) | < 2.8 mm/s (Class B) |
| BEARING_TEMP | Bearing Temperature Rise | DE temp, NDE temp (°C) | < 40°C rise |

### 5.4 Switchgear Tests

| Test Code | Test Name | Parameters | Typical Tolerance |
|-----------|-----------|------------|-------------------|
| CONTACT_R | Contact Resistance | Resistance (µΩ) | < 100 µΩ |
| IR | Insulation Resistance | Phase-E, Phase-Phase (MΩ) | > 1000 MΩ |
| HV | High Voltage / Dielectric | Voltage (kV), Duration | Per voltage class |
| TRIP_TEST | Trip Test | Trip time (ms), Current | Per relay settings |
| MECH_OP | Mechanical Operation | Open/Close cycles | Per spec |
| TIMING | CB Timing | Open time, Close time (ms) | Per design |

---

## 6. Implementation Phases

### Phase 1: Foundation (Week 1-2)
- [ ] Database setup (dms_production)
- [ ] Tenant middleware integration
- [ ] Product catalog CRUD
- [ ] Test specifications CRUD
- [ ] Batch management
- [ ] Serial number registration
- [ ] Basic UI scaffolding

### Phase 2: Test Execution (Week 3-4)
- [ ] Manual test entry flow
- [ ] Tolerance validation engine
- [ ] Test status tracking
- [ ] QC review workflow
- [ ] Test execution UI

### Phase 3: Camera OCR (Week 5-6)
- [ ] Camera capture integration
- [ ] Gemini Vision OCR
- [ ] Multi-display support
- [ ] Value editing/override
- [ ] Image storage

### Phase 4: Certificates (Week 7)
- [ ] Certificate generation
- [ ] PDF creation
- [ ] QR code verification
- [ ] Certificate templates

### Phase 5: Offline & Sync (Week 8)
- [ ] IndexedDB setup
- [ ] Offline test execution
- [ ] Background sync
- [ ] Conflict resolution

### Phase 6: Dashboard & Polish (Week 9-10)
- [ ] Production dashboard
- [ ] Analytics & reports
- [ ] Performance optimization
- [ ] Testing & QA

---

## 5. Change Log

| Date | Version | Change | Author |
|------|---------|--------|--------|
| 2026-01-24 | 1.0 | Initial specification | System |
