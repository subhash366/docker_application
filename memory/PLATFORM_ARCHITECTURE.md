# DMS Insight - Platform Architecture Overview

> Comprehensive technical architecture documentation for DMS Insight multi-module platform

---

## Document Info
- **Created**: January 24, 2026
- **Last Updated**: January 24, 2026
- **Version**: 1.0
- **Status**: Active

---

## 1. Platform Vision

DMS Insight is evolving into a **multi-module industrial platform** serving diverse industry verticals through specialized modules while maintaining a unified user experience and shared core infrastructure.

```
┌─────────────────────────────────────────────────────────────────────┐
│                      DMS INSIGHT PLATFORM                            │
│                   "From Data to Decisions"                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │   ASSET     │ │ PRODUCTION  │ │   PROCESS   │ │  ISO 50001  │   │
│  │ MANAGEMENT  │ │  TESTING    │ │  INDUSTRY   │ │   ENERGY    │   │
│  │  (Active)   │ │  (Active)   │ │  (Planned)  │ │  (Planned)  │   │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │                     SHARED CORE SERVICES                         ││
│  │  Authentication │ Authorization │ Billing │ Audit │ Notifications││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Module Overview

### 2.1 Asset Management (Current)
**Target**: Power utilities, manufacturing plants, facilities management

| Aspect | Description |
|--------|-------------|
| **Primary Entity** | Asset (Transformer, Motor, Switchgear, etc.) |
| **Grouping** | Site-based (physical locations) |
| **Workflow** | Maintenance → Testing → Health Monitoring |
| **Key Output** | Health scores, trend analysis, maintenance reports |
| **Database** | dms_asset_mgmt |

### 2.2 Production Testing (New)
**Target**: Cable manufacturers, equipment OEMs, quality testing labs

| Aspect | Description |
|--------|-------------|
| **Primary Entity** | Cable/Product (Serial Number) |
| **Grouping** | Batch-based (production orders) |
| **Workflow** | Produce → Test → Certify → Ship |
| **Key Output** | Test certificates, production reports |
| **Database** | dms_production |
| **Special Features** | Camera OCR, offline-first, high volume |

### 2.3 Process Industry (Future)
**Target**: Steel, chemical, pharmaceutical, food processing

| Aspect | Description |
|--------|-------------|
| **Primary Entity** | Process (continuous/batch operations) |
| **Grouping** | Process stages and parameters |
| **Workflow** | Monitor → Control → Optimize |
| **Key Output** | Process reports, SPC charts, alarms |
| **Database** | dms_process |
| **Special Features** | Time-series data, SCADA integration |

### 2.4 ISO 50001 Energy Management (Future)
**Target**: Energy-intensive industries seeking certification

| Aspect | Description |
|--------|-------------|
| **Primary Entity** | Energy Performance Indicator (EnPI) |
| **Grouping** | Significant Energy Uses (SEUs) |
| **Workflow** | Baseline → Monitor → Improve → Audit |
| **Key Output** | Energy reviews, audit reports, EnPI dashboards |
| **Database** | dms_energy |
| **Special Features** | Normalization models, regression analysis |

---

## 3. Database Architecture

### 3.1 Hybrid Multi-Database Approach

```
┌─────────────────────────────────────────────────────────────────────┐
│                    MongoDB Instance                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  dms_core (Shared)                                               ││
│  │  ├── users              → Authentication, profiles               ││
│  │  ├── companies          → Tenant registry, settings              ││
│  │  ├── subscriptions      → Module access, billing, limits         ││
│  │  ├── roles              → Permission definitions                 ││
│  │  ├── audit_logs         → Cross-module audit trail               ││
│  │  └── notifications      → User alerts, messages                  ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  dms_asset_mgmt (Asset Management Module)                        ││
│  │  ├── sites              → Physical locations                     ││
│  │  ├── assets             → Equipment records                      ││
│  │  ├── test_templates     → Maintenance test definitions           ││
│  │  ├── test_executions    → Test results                           ││
│  │  └── reports            → Generated reports                      ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  dms_production (Production Testing Module)                      ││
│  │  ├── products           → Product catalog, specifications        ││
│  │  ├── test_specifications→ Production test definitions            ││
│  │  ├── batches            → Production orders                      ││
│  │  ├── cables             → Serial number registry                 ││
│  │  ├── test_executions    → Production test results                ││
│  │  ├── certificates       → Generated certificates                 ││
│  │  └── certificate_templates → PDF templates                       ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  dms_process (Process Industry Module) [FUTURE]                  ││
│  │  ├── processes          → Process definitions                    ││
│  │  ├── stages             → Process stages                         ││
│  │  ├── parameters         → Measured parameters                    ││
│  │  ├── readings           → Time-series data                       ││
│  │  └── alarms             → Threshold violations                   ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  dms_energy (ISO 50001 Module) [FUTURE]                          ││
│  │  ├── energy_baselines   → EnB definitions                        ││
│  │  ├── energy_indicators  → EnPI definitions                       ││
│  │  ├── significant_uses   → SEUs                                   ││
│  │  ├── energy_targets     → Objectives & targets                   ││
│  │  ├── action_plans       → Improvement actions                    ││
│  │  └── management_reviews → Review records                         ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Multi-Tenancy Implementation

Every document in every collection includes `tenant_id`:

```javascript
// Example document structure
{
  _id: ObjectId("..."),
  tenant_id: "company_abc",     // REQUIRED - Tenant identifier
  serial_id: "SN-2026-001234",
  product_id: "PROD-001",
  // ... other fields
  created_at: "2026-01-24T10:00:00Z",
  created_by: "user_123"
}
```

**Indexing Strategy**:
```javascript
// All indexes MUST include tenant_id as first field
db.cables.createIndex({ tenant_id: 1, serial_id: 1 }, { unique: true })
db.cables.createIndex({ tenant_id: 1, batch_id: 1, created_at: -1 })
db.test_executions.createIndex({ tenant_id: 1, serial_id: 1, test_code: 1 })
```

---

## 4. Role-Based Access Control

### 4.1 Production Testing Module Roles

| Role | Test Execution | OCR Override | Approve/Reject | Generate Cert | Dashboard | Configure |
|------|:--------------:|:------------:|:--------------:|:-------------:|:---------:|:---------:|
| **Operator** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **QC Engineer** | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| **Supervisor** | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Production Manager** | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ |
| **Customer** | ❌ | ❌ | ❌ | ❌ | Own Only | ❌ |

### 4.2 Role Configuration
Roles are configurable per tenant to accommodate field requirements:

```javascript
// Collection: dms_core.roles
{
  role_id: "ROLE-PROD-QC",
  tenant_id: "company_abc",
  module: "production_testing",
  role_name: "QC Engineer",
  permissions: {
    execute_tests: true,
    override_ocr_values: true,
    approve_tests: true,
    reject_tests: true,
    generate_certificates: true,
    view_all_batches: true,
    view_dashboard: false,
    configure_products: false,
    manage_users: false
  },
  is_system_role: false,  // Custom role
  created_at: "2026-01-24T10:00:00Z"
}
```

---

## 5. Offline Architecture

### 5.1 Offline-First Design

```
┌─────────────────────────────────────────────────────────────────────┐
│                      OFFLINE-FIRST FLOW                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────────┐                    ┌─────────────────┐         │
│  │  User Device    │                    │  Cloud Server   │         │
│  │  (Tablet/Mobile)│                    │                 │         │
│  │                 │                    │                 │         │
│  │ ┌─────────────┐ │    Background      │ ┌─────────────┐ │         │
│  │ │ IndexedDB   │ │    Sync            │ │  MongoDB    │ │         │
│  │ │ (Primary)   │ │ ◄────────────────► │ │  (Cloud)    │ │         │
│  │ └─────────────┘ │                    │ └─────────────┘ │         │
│  │                 │                    │                 │         │
│  │  • Instant UI   │                    │  • Persistence  │         │
│  │  • Works offline│                    │  • Cross-device │         │
│  │  • Image cache  │                    │  • Analytics    │         │
│  └─────────────────┘                    └─────────────────┘         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 Sync Strategy

| Data Type | Sync Direction | Priority | Conflict Resolution |
|-----------|---------------|----------|---------------------|
| Products, Test Specs | Server → Client | High | Server wins |
| Batches | Bi-directional | High | Last-write wins |
| Test Executions | Client → Server | Critical | Merge with audit |
| Images | Client → Server | Medium | Retry until success |
| Certificates | Server → Client | Medium | Server wins |

### 5.3 IndexedDB Schema

```javascript
// Production Testing - Offline Database
const offlineSchema = {
  // Reference data (cached from server)
  products: { 
    keyPath: 'product_id',
    indexes: ['tenant_id', 'is_active']
  },
  test_specifications: { 
    keyPath: 'test_spec_id',
    indexes: ['tenant_id', 'product_id']
  },
  batches: { 
    keyPath: 'batch_id',
    indexes: ['tenant_id', 'status', 'created_at']
  },
  
  // Working data (bi-directional sync)
  cables: { 
    keyPath: 'serial_id',
    indexes: ['tenant_id', 'batch_id', 'test_status', '_sync.status']
  },
  test_executions: { 
    keyPath: 'execution_id',
    indexes: ['tenant_id', 'serial_id', 'test_code', '_sync.status']
  },
  
  // Pending uploads
  pending_images: { 
    keyPath: 'image_id',
    indexes: ['execution_id', 'upload_status']
  },
  
  // Sync metadata
  sync_queue: { 
    keyPath: 'queue_id',
    indexes: ['entity_type', 'priority', 'created_at']
  }
};
```

---

## 6. Integration Patterns

### 6.1 Camera OCR Flow (Production Testing)

```
┌─────────────────────────────────────────────────────────────────────┐
│                      CAMERA OCR FLOW                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  1. Operator captures image of equipment display                    │
│                    │                                                 │
│                    ▼                                                 │
│  2. Image stored locally (IndexedDB blob)                           │
│                    │                                                 │
│                    ▼                                                 │
│  3. AI Vision API (Gemini) extracts readings                        │
│     ┌─────────────────────────────────────────┐                     │
│     │ Input: Equipment display image          │                     │
│     │ Output: { "pd_level": 5.2, "unit": "pC" }│                    │
│     └─────────────────────────────────────────┘                     │
│                    │                                                 │
│                    ▼                                                 │
│  4. Auto-validate against tolerance limits                          │
│     ┌─────────────────────────────────────────┐                     │
│     │ Extracted: 5.2 pC                       │                     │
│     │ Limit: < 10 pC                          │                     │
│     │ Result: PASS ✅                         │                     │
│     └─────────────────────────────────────────┘                     │
│                    │                                                 │
│                    ▼                                                 │
│  5. Operator confirms or edits values                               │
│                    │                                                 │
│                    ▼                                                 │
│  6. Test execution saved with image reference                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 6.2 Equipment Types Supported

| Equipment Type | OCR Strategy | Example |
|---------------|--------------|---------|
| Digital LCD | Direct number extraction | PD detector display |
| Analog Meter | Gauge reading + needle position | Voltage meter |
| Computer Screen | Region-based extraction | Test software output |
| Multi-value Display | Labeled field extraction | Multi-parameter tester |

### 6.3 Cross-Module Integration

```
┌─────────────────────────────────────────────────────────────────────┐
│                    CROSS-MODULE INTEGRATION                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Module A                    API Gateway                 Module B   │
│  ┌─────────┐                ┌─────────┐                ┌─────────┐ │
│  │ ISO     │  GET /internal │         │  Query         │ Asset   │ │
│  │ 50001   │ ──────────────▶│ Gateway │ ──────────────▶│ Mgmt    │ │
│  │         │  /assets/{id}  │         │                │         │ │
│  │         │ ◀──────────────│         │ ◀──────────────│         │ │
│  └─────────┘   Asset Data   └─────────┘   Response     └─────────┘ │
│                                                                      │
│  Rules:                                                              │
│  • No direct database access between modules                        │
│  • All cross-module calls via internal API                          │
│  • Caching allowed with event-based invalidation                    │
│  • Graceful degradation if target module unavailable                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 7. Subscription Model

### 7.1 Module-Based Pricing

```
┌─────────────────────────────────────────────────────────────────────┐
│                    SUBSCRIPTION STRUCTURE                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Base Platform Fee (Monthly)                                        │
│  └── Includes: User management, audit logs, support                 │
│                                                                      │
│  + Module Subscriptions (Monthly per module)                        │
│    ├── Asset Management: $X/month                                   │
│    ├── Production Testing: $Y/month                                 │
│    ├── Process Industry: $Z/month                                   │
│    └── ISO 50001: $W/month                                          │
│                                                                      │
│  + Usage-Based Charges (if exceeding limits)                        │
│    ├── Per certificate (Production): $0.10                          │
│    ├── Per GB storage: $0.50                                        │
│    └── Per additional user: $X/month                                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 7.2 Feature Gating

```javascript
// Middleware checks subscription before allowing access
const moduleAccess = async (req, module) => {
  const subscription = await getSubscription(req.tenant_id);
  
  if (!subscription.modules[module]?.enabled) {
    throw new ForbiddenError(`Module ${module} not enabled`);
  }
  
  // Check usage limits
  const usage = subscription.current_period.usage[module];
  const limits = subscription.modules[module].limits;
  
  return { usage, limits };
};
```

---

## 8. Security Architecture

### 8.1 Defense in Depth

```
Layer 1: Authentication (JWT + Refresh Tokens)
    │
    ▼
Layer 2: Tenant Middleware (Extract & Validate tenant_id)
    │
    ▼
Layer 3: Module Access (Check subscription)
    │
    ▼
Layer 4: Role Authorization (Check permissions)
    │
    ▼
Layer 5: Query Filtering (Automatic tenant_id injection)
    │
    ▼
Layer 6: Audit Logging (Record all data access)
```

### 8.2 Data Isolation Guarantees

| Level | Mechanism | Enforcement |
|-------|-----------|-------------|
| **API** | Tenant middleware | All routes |
| **Query** | Automatic tenant_id filter | Database layer |
| **Index** | tenant_id as first field | All indexes |
| **Audit** | Tenant context in all logs | Audit middleware |
| **Backup** | Tenant-tagged backups | Ops procedures |

---

## 9. Deployment Architecture

### 9.1 Current Setup

```
┌─────────────────────────────────────────────────────────────────────┐
│                    DEPLOYMENT ARCHITECTURE                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  Kubernetes Cluster                                              ││
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             ││
│  │  │  Frontend   │  │   Backend   │  │   Workers   │             ││
│  │  │  (React)    │  │  (FastAPI)  │  │  (Celery)   │             ││
│  │  │  Port 3000  │  │  Port 8001  │  │  Background │             ││
│  │  └─────────────┘  └─────────────┘  └─────────────┘             ││
│  └─────────────────────────────────────────────────────────────────┘│
│                              │                                       │
│                              ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  MongoDB Atlas / Self-hosted                                     ││
│  │  • dms_core                                                      ││
│  │  • dms_asset_mgmt                                                ││
│  │  • dms_production                                                ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 10. Future Roadmap

### Phase 1: Production Testing Module (Current)
- [x] Architecture design
- [ ] Database setup
- [ ] Core API structure
- [ ] Product catalog
- [ ] Test execution flow
- [ ] Camera OCR integration
- [ ] Certificate generation
- [ ] Offline sync

### Phase 2: Process Industry Module
- [ ] Architecture design
- [ ] Time-series data model
- [ ] SCADA integration
- [ ] SPC charts
- [ ] Alarm management

### Phase 3: ISO 50001 Module
- [ ] Architecture design
- [ ] EnPI framework
- [ ] Baseline management
- [ ] Energy audits
- [ ] Management review

### Phase 4: Platform Enhancements
- [ ] Advanced analytics
- [ ] Machine learning predictions
- [ ] Mobile native apps
- [ ] API marketplace

---

## Appendix A: Technology Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| Frontend | React 18, Tailwind, Shadcn/UI | User interface |
| Backend | FastAPI (Python) | REST API |
| Database | MongoDB | Primary data store |
| Offline | IndexedDB (Dexie.js) | Client-side storage |
| AI/ML | Gemini Vision API | Camera OCR |
| PDF | jsPDF, html2pdf | Certificate generation |
| Auth | JWT | Authentication |
| Queue | Background workers | Async processing |

---

## Appendix B: Reference Documents

- [Architecture Decision Records (ADRs)](./ARCHITECTURE_DECISION_RECORDS.md)
- [Production Testing Implementation Plan](./ANALYTICS_ENGINE_IMPLEMENTATION_PLAN.md)
- [API Documentation](./API_DOCUMENTATION.md) (TBD)
- [Database Schema Reference](./DATABASE_SCHEMA.md) (TBD)

---

## Change Log

| Date | Version | Change | Author |
|------|---------|--------|--------|
| 2026-01-24 | 1.0 | Initial architecture documentation | System |
