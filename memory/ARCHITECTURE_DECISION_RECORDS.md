# DMS Insight - Architecture Decision Records (ADRs)

> This document captures key architectural decisions, their context, rationale, and implications.
> All future architectural changes MUST be evaluated against these decisions.

---

## Document Info
- **Created**: January 24, 2026
- **Last Updated**: January 24, 2026
- **Status**: Active
- **Stakeholders**: Development Team, Product Management

---

## Table of Contents
1. [ADR-001: Hybrid Database Architecture](#adr-001-hybrid-database-architecture)
2. [ADR-002: Multi-Tenancy Strategy](#adr-002-multi-tenancy-strategy)
3. [ADR-003: Module Separation Pattern](#adr-003-module-separation-pattern)
4. [ADR-004: Offline-First Architecture](#adr-004-offline-first-architecture)
5. [ADR-005: Subscription & Billing Model](#adr-005-subscription--billing-model)
6. [ADR-006: Cross-Module Integration](#adr-006-cross-module-integration)

---

## ADR-001: Hybrid Database Architecture

### Status
**ACCEPTED** - January 24, 2026

### Context
DMS Insight is evolving from a single-purpose asset management application to a multi-module platform serving different industry verticals:
- Asset Management (current)
- Production Testing (cable manufacturers)
- Process Industry (future)
- ISO 50001 Energy Management (future)

We needed to decide how to structure databases to support this growth while maintaining:
- Data isolation between modules
- Independent scaling capabilities
- Clean domain boundaries
- Cost effectiveness
- Operational simplicity

### Options Considered

| Option | Description | Evaluation |
|--------|-------------|------------|
| **A: Single DB, Shared Collections** | All modules share one database with tenant_id filtering | ❌ No module isolation, schema conflicts |
| **B: Database per Tenant** | Each tenant gets their own database | ❌ Too many databases, complex management |
| **C: Separate MongoDB Instances** | Different MongoDB instances per module | ❌ High cost, user sync complexity |
| **D: Hybrid (Chosen)** | Single instance, separate DB per module, shared core | ✅ Best balance of isolation and simplicity |

### Decision
**Adopt Hybrid Architecture (Option D)**

```
Single MongoDB Instance
├── dms_core           → Users, Companies, Roles, Subscriptions, Audit
├── dms_asset_mgmt     → Sites, Assets, Maintenance Tests, Reports
├── dms_production     → Products, Cables, Production Tests, Certificates
├── dms_process        → Processes, Stages, Parameters, Readings (Future)
└── dms_energy         → EnPI, Baselines, SEUs, Energy Audits (Future)
```

### Rationale
1. **Module Independence**: Each module can evolve its schema without affecting others
2. **Selective Provisioning**: Tenants only access databases for modules they subscribe to
3. **Clean Boundaries**: Domain-driven design with clear collection ownership
4. **Operational Simplicity**: Single MongoDB instance to manage
5. **Cost Effective**: No duplicate infrastructure
6. **Backup Flexibility**: Can backup/restore modules independently
7. **Future Ready**: Easy to add new modules as separate databases

### Consequences
- **Positive**:
  - Clear separation of concerns
  - Independent module scaling
  - Easier compliance (data isolation)
  - Simplified per-module migrations
  
- **Negative**:
  - Cross-module queries require API layer (not direct joins)
  - Multiple database connections to manage
  - Need consistent tenant_id across all databases

### Compliance Requirements
1. Every new module MUST have its own database (dms_<module_name>)
2. Shared entities (users, companies, roles) MUST remain in dms_core
3. Module databases MUST NOT directly reference collections in other module databases
4. Cross-module data access MUST go through the API layer

---

## ADR-002: Multi-Tenancy Strategy

### Status
**ACCEPTED** - January 24, 2026

### Context
DMS Insight serves multiple organizations (tenants) who must have complete data isolation. We needed a multi-tenancy approach that balances:
- Data security and isolation
- Query performance
- Operational complexity
- Cost efficiency

### Options Considered

| Option | Description | Evaluation |
|--------|-------------|------------|
| **Database per Tenant** | Each tenant gets dedicated databases | ❌ Thousands of databases, unmanageable |
| **Schema per Tenant** | Separate schemas within database | ❌ MongoDB doesn't support schemas |
| **Collection per Tenant** | Separate collections per tenant | ❌ Index explosion, hard to manage |
| **Row-Level (tenant_id)** | All tenants share collections, filtered by tenant_id | ✅ Simple, proven, performant |

### Decision
**Adopt Row-Level Multi-Tenancy with tenant_id field**

```javascript
// Every document in every collection includes:
{
  tenant_id: "company_abc",    // REQUIRED - enforced at middleware level
  // ... other fields
}

// Every query automatically includes tenant filter:
db.collection.find({ tenant_id: currentUser.company_id, ...userQuery })
```

### Implementation Requirements

#### 1. Middleware Enforcement
```javascript
// Backend middleware - MUST be applied to all routes
const tenantMiddleware = (req, res, next) => {
  if (!req.user?.company_id) {
    return res.status(401).json({ error: "Tenant context required" });
  }
  
  req.tenant_id = req.user.company_id;
  req.tenantFilter = { tenant_id: req.tenant_id };
  req.tenantData = { tenant_id: req.tenant_id };
  
  next();
};
```

#### 2. Index Strategy
```javascript
// All collection indexes MUST include tenant_id as first field
db.collection.createIndex({ tenant_id: 1, ...otherFields })

// Examples:
db.cables.createIndex({ tenant_id: 1, serial_id: 1 }, { unique: true })
db.test_executions.createIndex({ tenant_id: 1, created_at: -1 })
```

#### 3. Query Pattern
```javascript
// CORRECT - Always include tenant filter
const cables = await db.cables.find({ 
  tenant_id: req.tenant_id,  // REQUIRED
  batch_id: batchId 
});

// WRONG - Never query without tenant filter
const cables = await db.cables.find({ batch_id: batchId }); // SECURITY RISK!
```

### Rationale
1. **Proven Pattern**: Used by major SaaS platforms (Salesforce, Slack, etc.)
2. **Simple Implementation**: No complex connection management
3. **Efficient Queries**: Compound indexes with tenant_id perform well
4. **Easy Debugging**: Can query any tenant's data with proper auth
5. **Flexible**: Supports tenant-specific customizations via tenant settings

### Consequences
- **Positive**:
  - Simple to implement and maintain
  - Single codebase serves all tenants
  - Easy to add new tenants (just create company record)
  
- **Negative**:
  - Must be vigilant about including tenant_id in ALL queries
  - A bug could potentially expose data across tenants
  - Very large tenants share resources with small ones

### Security Controls
1. **Middleware**: Automatic tenant_id injection at API layer
2. **Code Review**: All database queries must be reviewed for tenant filtering
3. **Testing**: Automated tests to verify tenant isolation
4. **Audit Logging**: Log all data access with tenant context

---

## ADR-003: Module Separation Pattern

### Status
**ACCEPTED** - January 24, 2026

### Context
DMS Insight platform serves different industry verticals with distinct needs:

| Module | Industry | Primary Entity | Key Workflow |
|--------|----------|----------------|--------------|
| Asset Management | Utilities, Manufacturing | Asset | Maintenance → Health Monitoring |
| Production Testing | Cable/Equipment OEMs | Serial Number | Produce → Test → Certify |
| Process Industry | Chemical, Steel, Pharma | Process | Monitor → Control → Optimize |
| ISO 50001 | Any (Energy Intensive) | Energy Use | Baseline → Monitor → Improve |

### Decision
**Each module is a self-contained domain with its own database, API routes, and UI sections**

### Module Structure Pattern
```
/app
├── backend/
│   ├── routes.py                    # Existing asset management routes
│   ├── routes_production.py         # Production testing routes
│   ├── routes_process.py            # Process industry routes (future)
│   ├── routes_energy.py             # ISO 50001 routes (future)
│   └── core/
│       ├── tenant_middleware.py     # Shared tenant handling
│       ├── auth_middleware.py       # Shared authentication
│       └── database.py              # Multi-database connections
│
├── frontend/
│   └── src/
│       ├── modules/
│       │   ├── asset-management/    # Existing module
│       │   ├── production-testing/  # New module
│       │   ├── process-industry/    # Future module
│       │   └── iso-50001/           # Future module
│       └── core/
│           ├── auth/                # Shared authentication
│           ├── layout/              # Shared layout components
│           └── common/              # Shared utilities
```

### Module Independence Rules
1. **No Direct Database Access**: Module A cannot directly query Module B's database
2. **API Communication**: Cross-module data exchange via internal APIs only
3. **Shared Core Only**: Only dms_core entities (users, companies) are shared
4. **Independent Deployment**: Each module should be deployable independently (future)
5. **Feature Flags**: Modules enabled/disabled via subscription configuration

### Rationale
1. **Domain-Driven Design**: Each module reflects a distinct business domain
2. **Team Scalability**: Different teams can own different modules
3. **Customer Flexibility**: Customers subscribe only to needed modules
4. **Risk Isolation**: Bug in one module doesn't affect others
5. **Technology Flexibility**: Modules could potentially use different tech stacks

---

## ADR-004: Offline-First Architecture

### Status
**ACCEPTED** - January 24, 2026

### Context
Production Testing module operates on factory floors where:
- Internet connectivity may be unreliable
- 150-300 tests per day across 3 shifts
- Multiple operators working in parallel
- Test data includes captured images (5-10 MB each)
- Production cannot stop due to connectivity issues

### Decision
**Implement Offline-First architecture using IndexedDB with background sync**

### Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    OFFLINE-FIRST FLOW                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  User Action (Test Execution)                                │
│         │                                                    │
│         ▼                                                    │
│  ┌─────────────────┐                                        │
│  │   IndexedDB     │  ← Always write locally first          │
│  │   (Primary)     │                                        │
│  └────────┬────────┘                                        │
│           │                                                  │
│           ▼                                                  │
│  ┌─────────────────┐     ┌─────────────────┐               │
│  │  Sync Manager   │────▶│  Cloud MongoDB  │               │
│  │  (Background)   │◀────│  (Secondary)    │               │
│  └─────────────────┘     └─────────────────┘               │
│                                                              │
│  Conflict Resolution: Last-Write-Wins with audit trail      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### IndexedDB Structure (Per Module)
```javascript
// Production Testing - Offline Schema
const offlineDB = {
  // Cached reference data (read-only, synced from server)
  products: { keyPath: 'product_id' },
  test_specifications: { keyPath: 'test_spec_id' },
  batches: { keyPath: 'batch_id' },
  
  // Working data (read-write, synced bi-directionally)
  cables: { keyPath: 'serial_id', indexes: ['batch_id', 'sync_status'] },
  test_executions: { keyPath: 'execution_id', indexes: ['serial_id', 'sync_status'] },
  
  // Pending uploads (images, large files)
  pending_uploads: { keyPath: 'upload_id', indexes: ['execution_id'] },
  
  // Sync metadata
  sync_log: { keyPath: 'sync_id', indexes: ['timestamp'] }
};
```

### Sync Status Model
```javascript
{
  execution_id: "EXEC-12345",
  // ... test data
  
  _sync: {
    status: "pending",        // pending, syncing, synced, conflict, error
    created_offline: true,    // Was this created while offline?
    local_created_at: "2026-01-24T10:45:00Z",
    local_updated_at: "2026-01-24T10:45:00Z",
    server_synced_at: null,
    retry_count: 0,
    last_error: null
  }
}
```

### Sync Rules
1. **Local-First**: All writes go to IndexedDB immediately
2. **Background Sync**: Service worker syncs when online
3. **Image Handling**: Images stored as blobs, uploaded separately
4. **Conflict Resolution**: Server timestamp wins, local copy preserved in audit
5. **Retry Logic**: Exponential backoff for failed syncs

### Rationale
1. **Production Continuity**: Testing never stops due to network issues
2. **User Experience**: Instant response, no loading spinners
3. **Data Integrity**: Local storage ensures no data loss
4. **Bandwidth Efficiency**: Batch sync reduces network calls

---

## ADR-005: Subscription & Billing Model

### Status
**ACCEPTED** - January 24, 2026

### Context
DMS Insight is a multi-tenant SaaS platform with multiple modules. We need a subscription model that:
- Allows flexible module selection
- Supports different pricing tiers
- Tracks usage for billing
- Enables/disables features dynamically

### Decision
**Monthly subscription with module-based pricing and usage tracking**

### Subscription Schema
```javascript
// Collection: dms_core.subscriptions
{
  subscription_id: "SUB-001",
  tenant_id: "company_abc",
  company_name: "ABC Cable Industries",
  
  // Plan details
  plan: "professional",           // starter, professional, enterprise
  billing_cycle: "monthly",       // monthly, annual
  billing_start_date: "2026-01-01",
  
  // Module access
  modules: {
    asset_management: {
      enabled: false,
      tier: null
    },
    production_testing: {
      enabled: true,
      tier: "professional",
      activated_at: "2026-01-01",
      limits: {
        max_products: 50,
        max_operators: 20,
        max_certificates_per_month: 10000,
        max_storage_gb: 100
      }
    },
    process_industry: {
      enabled: false,
      tier: null
    },
    iso_50001: {
      enabled: false,
      tier: null
    }
  },
  
  // Usage tracking
  current_period: {
    start: "2026-01-01",
    end: "2026-01-31",
    usage: {
      production_testing: {
        certificates_generated: 2847,
        tests_executed: 11388,
        storage_used_gb: 12.5,
        active_operators: 15
      }
    }
  },
  
  // Billing
  billing: {
    monthly_base_amount: 999,
    currency: "USD",
    overage_rates: {
      per_certificate: 0.10,
      per_gb_storage: 0.50
    },
    payment_method_id: "pm_xxx",
    next_billing_date: "2026-02-01"
  },
  
  status: "active"  // active, past_due, cancelled, trial
}
```

### Feature Gating Pattern
```javascript
// Backend middleware for feature access
const moduleAccessMiddleware = (moduleName) => async (req, res, next) => {
  const subscription = await db.subscriptions.findOne({ 
    tenant_id: req.tenant_id 
  });
  
  if (!subscription?.modules[moduleName]?.enabled) {
    return res.status(403).json({ 
      error: "Module not enabled",
      upgrade_url: "/settings/subscription"
    });
  }
  
  // Check limits
  const limits = subscription.modules[moduleName].limits;
  const usage = subscription.current_period.usage[moduleName];
  
  req.subscription = subscription;
  req.moduleLimits = limits;
  req.moduleUsage = usage;
  
  next();
};

// Usage in routes
router.post('/production/certificates', 
  moduleAccessMiddleware('production_testing'),
  async (req, res) => {
    // Check certificate limit
    if (req.moduleUsage.certificates_generated >= req.moduleLimits.max_certificates_per_month) {
      return res.status(429).json({ error: "Monthly certificate limit reached" });
    }
    // ... generate certificate
  }
);
```

### Rationale
1. **Flexibility**: Customers pay only for modules they use
2. **Scalability**: Usage-based pricing for high-volume customers
3. **Predictability**: Base subscription provides revenue stability
4. **Transparency**: Clear limits and usage tracking

---

## ADR-006: Cross-Module Integration

### Status
**ACCEPTED** - January 24, 2026

### Context
While modules are independent, certain use cases require data from multiple modules:
- ISO 50001 needs asset information for SEU (Significant Energy Use) tracking
- Process Industry may correlate with Production Quality
- Unified dashboards may show data from multiple modules

### Decision
**Cross-module integration via internal API layer only - no direct database access**

### Integration Patterns

#### Pattern 1: Reference by ID
```javascript
// dms_energy.significant_energy_uses
{
  seu_id: "SEU-001",
  tenant_id: "company_xyz",
  seu_name: "Compressed Air System",
  
  // Reference to assets in different module
  linked_asset_ids: ["ASSET-COMP-001", "ASSET-COMP-002"],  // IDs only
  
  // Cached summary (denormalized for performance)
  linked_assets_summary: [
    { asset_id: "ASSET-COMP-001", asset_name: "Compressor 1", last_synced: "2026-01-24" },
    { asset_id: "ASSET-COMP-002", asset_name: "Compressor 2", last_synced: "2026-01-24" }
  ]
}
```

#### Pattern 2: Internal API Calls
```javascript
// When ISO 50001 module needs asset details
const getLinkedAssets = async (assetIds, tenantId) => {
  // Internal API call to asset management module
  const response = await internalAPI.get('/internal/assets/batch', {
    params: { ids: assetIds.join(',') },
    headers: { 'X-Tenant-ID': tenantId, 'X-Internal-Call': 'true' }
  });
  return response.data;
};
```

#### Pattern 3: Event-Based Sync
```javascript
// When asset is updated in asset management module
eventBus.publish('asset.updated', {
  tenant_id: "company_xyz",
  asset_id: "ASSET-COMP-001",
  changes: { name: "Compressor 1 - Updated" }
});

// ISO 50001 module subscribes to update cached data
eventBus.subscribe('asset.updated', async (event) => {
  await db.significant_energy_uses.updateMany(
    { tenant_id: event.tenant_id, "linked_asset_ids": event.asset_id },
    { $set: { "linked_assets_summary.$[elem].asset_name": event.changes.name } },
    { arrayFilters: [{ "elem.asset_id": event.asset_id }] }
  );
});
```

### Integration Rules
1. **No Direct DB Access**: Module A MUST NOT query Module B's database directly
2. **Internal APIs**: Cross-module data access via designated internal endpoints
3. **Caching Allowed**: Modules may cache frequently-accessed cross-module data
4. **Cache Invalidation**: Event-based updates to keep cached data fresh
5. **Graceful Degradation**: If Module B is unavailable, Module A should handle gracefully

### Rationale
1. **Loose Coupling**: Modules can be deployed/updated independently
2. **Clear Contracts**: Internal APIs define explicit data contracts
3. **Security**: Access control can be applied at API layer
4. **Auditability**: All cross-module access is logged

---

## Appendix: Architecture Principles

### Core Principles
1. **Tenant Isolation**: Data from different tenants MUST never be mixed
2. **Module Independence**: Modules SHOULD be deployable independently
3. **Offline Resilience**: Critical operations MUST work without internet
4. **Audit Trail**: All data changes MUST be logged with user context
5. **Graceful Degradation**: System SHOULD remain functional when components fail

### Security Principles
1. **Defense in Depth**: Multiple layers of tenant isolation (middleware, queries, indexes)
2. **Least Privilege**: Users access only modules/data they're authorized for
3. **Encryption**: Data encrypted in transit (TLS) and at rest (MongoDB encryption)
4. **Audit Logging**: All access logged for compliance and debugging

### Performance Principles
1. **Tenant-Aware Indexing**: All indexes include tenant_id for efficient queries
2. **Local-First**: User-facing operations should feel instant
3. **Background Processing**: Heavy operations (sync, reports) run asynchronously
4. **Caching Strategy**: Cache reference data, not transactional data

---

## Change Log

| Date | Version | Change | Author |
|------|---------|--------|--------|
| 2026-01-24 | 1.0 | Initial ADR document created | System |

---

## Review Schedule
- **Quarterly Review**: Architecture team reviews all ADRs
- **Trigger Review**: Any new module addition triggers review
- **Exception Process**: Deviations require written justification and approval
