# Analytics Engine - Complete Architecture Document

**Document Version:** 1.0  
**Created:** January 2025  
**Status:** ARCHITECTURE FINALIZED - PENDING IMPLEMENTATION

---

## Executive Summary

An independent, containerized Analytics Engine designed as a **standalone microservice** that provides intelligent asset analytics. Built to integrate with DMS Insight via APIs while remaining completely decoupled and reusable by other applications.

**Key Differentiator:** Hybrid intelligence combining Rule-Based Analytics + ML Models + Knowledge-Augmented Insights.

---

## 1. Architecture Decisions Summary

| Component | Decision | Rationale |
|-----------|----------|-----------|
| **Deployment** | Hybrid Docker (Option 3) | Separate compose files, shared external network. Independent management with easy local development |
| **Databases** | MongoDB + TimescaleDB + pgvector | Config/Results + Time-series + Vector embeddings. Right tool for each data type |
| **Authentication** | API Key → JWT (Option D) | Start simple with API Key, architecture supports adding JWT later |
| **Data Contract** | Metadata-driven | Fully configurable parameters, thresholds, weights without code changes |
| **Health Index** | Weighted category scoring | Configurable rules aligned with IEEE/CIGRE standards |
| **AI/ML Strategy** | Hybrid (Rules + ML) | Rules for known patterns, ML for discovery and prediction |
| **Knowledge Base** | RAG-based with pgvector | Global knowledge + site condition modifiers |
| **Knowledge Sources** | All (LinkedIn, IEEE/CIGRE, Case Studies) | Comprehensive knowledge capture |
| **Knowledge Approval** | Auto + SME Review (Option B) | High-credibility auto-approved, others need SME review |
| **Knowledge Scope** | Global + Site Conditions | Shared knowledge with location-specific adjustments |
| **LLM Provider** | Configurable (multiple) | Support OpenAI, Anthropic, Google, self-hosted |
| **Implementation** | Parallel (Rules + Knowledge) | Faster delivery of complete solution |

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        ANALYTICS ENGINE                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         API GATEWAY                                  │   │
│  │   Authentication (API Key/JWT) | Rate Limiting | Versioning         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│          ┌─────────────────────────┼─────────────────────────┐             │
│          ▼                         ▼                         ▼             │
│  ┌───────────────┐      ┌───────────────────┐      ┌───────────────────┐  │
│  │ ANALYTICS API │      │  KNOWLEDGE API    │      │   CONFIG API      │  │
│  │ /analyze      │      │  /knowledge/*     │      │   /config/*       │  │
│  │ /health-index │      │  /insights/*      │      │                   │  │
│  │ /algorithms/* │      │                   │      │                   │  │
│  └───────┬───────┘      └─────────┬─────────┘      └─────────┬─────────┘  │
│          │                        │                          │             │
│          └────────────────────────┼──────────────────────────┘             │
│                                   ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    INTELLIGENCE FUSION LAYER                        │   │
│  │              LLM Reasoning: Data + Rules + Knowledge → Insights     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                   │                                        │
│          ┌────────────────────────┼────────────────────────┐              │
│          ▼                        ▼                        ▼              │
│  ┌───────────────┐      ┌───────────────────┐      ┌───────────────────┐  │
│  │  RULE ENGINE  │      │  KNOWLEDGE BASE   │      │    ML ENGINE      │  │
│  │               │      │                   │      │                   │  │
│  │ • Health Index│      │ • Document Store  │      │ • Anomaly Detect  │  │
│  │ • Thresholds  │      │ • Vector Search   │      │ • Trend Forecast  │  │
│  │ • Algorithms  │      │ • RAG Retrieval   │      │ • Correlation     │  │
│  │               │      │ • Quality Scoring │      │ • Prediction      │  │
│  └───────────────┘      └───────────────────┘      └───────────────────┘  │
│                                   │                                        │
│                                   ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     CONFIGURATION LAYER                             │   │
│  │  System Defaults → Tenant Overrides → Asset Type → Site Conditions  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                   │                                        │
│                                   ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         DATA LAYER                                  │   │
│  │  ┌─────────────┐    ┌─────────────────┐    ┌─────────────────────┐  │   │
│  │  │  MongoDB    │    │  TimescaleDB    │    │  pgvector           │  │   │
│  │  │ Config/Docs │    │  Time-series    │    │  Embeddings         │  │   │
│  │  └─────────────┘    └─────────────────┘    └─────────────────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Deployment Architecture

### Docker Network Strategy (Option 3 - Hybrid)

```
┌──────────────────────────────────┐      ┌──────────────────────────────────┐
│   /deployment/dms-insight/       │      │  /deployment/analytics-engine/   │
│   docker-compose.yml             │      │  docker-compose.yml              │
│                                  │      │                                  │
│  ┌─────────────┐                 │      │       ┌─────────────────┐        │
│  │ DMS Insight │                 │      │       │ Analytics Engine│        │
│  │  Backend    │─────────────────┼──────┼──────►│     :8002       │        │
│  │  :8001      │   REST API      │      │       └────────┬────────┘        │
│  └─────────────┘                 │      │                │                 │
│                                  │      │     ┌──────────┼──────────┐      │
│                                  │      │     ▼          ▼          ▼      │
│                                  │      │ ┌───────┐ ┌─────────┐ ┌───────┐  │
│                                  │      │ │MongoDB│ │Timescale│ │pgvector│ │
│                                  │      │ └───────┘ └─────────┘ └───────┘  │
└──────────────────────────────────┘      └──────────────────────────────────┘
                    │                                       │
                    └───────────────┬───────────────────────┘
                                    │
                    ┌───────────────────────────────┐
                    │  shared-dms-network (external) │
                    └───────────────────────────────┘
```

**Shared Network Setup:**
```bash
docker network create shared-dms-network
```

---

## 4. Database Schema Overview

### 4.1 MongoDB Collections

| Collection | Purpose |
|------------|---------|
| `api_keys` | API authentication keys |
| `parameters` | Parameter definitions (flexible registry) |
| `tenant_configs` | Customer-specific configurations |
| `site_conditions` | Site condition definitions |
| `algorithms` | Algorithm registry |
| `analytics_results` | Computed analysis results |
| `knowledge_documents` | Knowledge base articles |
| `knowledge_validation` | SME validation queue |
| `audit_logs` | System audit trail |

### 4.2 TimescaleDB Tables

| Table | Purpose |
|-------|---------|
| `measurements` | Raw time-series sensor data (hypertable) |
| `aggregations` | Pre-computed rollups (continuous aggregates) |

### 4.3 pgvector Tables

| Table | Purpose |
|-------|---------|
| `knowledge_embeddings` | Vector embeddings for semantic search |

---

## 5. API Endpoints Summary

### 5.1 Analytics APIs
```
POST /api/v1/analyze/asset           # Full asset analysis
POST /api/v1/health-index            # Health index calculation
POST /api/v1/ingest/measurements     # Bulk data ingestion
GET  /api/v1/results/{asset_id}      # Get analysis results
POST /api/v1/algorithms/{algorithm}  # Specific algorithm execution
```

### 5.2 Knowledge APIs
```
POST /api/v1/knowledge/ingest        # Add new knowledge document
GET  /api/v1/knowledge/search        # Search knowledge base
GET  /api/v1/knowledge/{id}          # Get specific document
PUT  /api/v1/knowledge/{id}/validate # SME validation
GET  /api/v1/insights/related        # Get related knowledge for pattern
```

### 5.3 Configuration APIs
```
CRUD /api/v1/config/parameters       # Parameter management
CRUD /api/v1/config/tenants          # Tenant configuration
CRUD /api/v1/config/algorithms       # Algorithm registry
CRUD /api/v1/config/conditions       # Site conditions
GET  /api/v1/config/templates        # Configuration templates
POST /api/v1/config/wizard/*         # Guided setup wizard
POST /api/v1/config/validate         # Configuration validation
```

---

## 6. Health Index Calculation

### 6.1 Formula
```
Health Index = Σ (Category Score × Category Weight)

Where:
• Category Score = Aggregated parameter scores (0-100)
• Category Weight = Importance factor (sum = 1.0)
```

### 6.2 Categories for Power Transformers

| Category | Default Weight | Key Parameters |
|----------|---------------|----------------|
| DGA (Dissolved Gas) | 30% | H2, C2H2, CH4, C2H4, CO, CO2 |
| Oil Quality | 25% | BDV, Moisture, Acidity, IFT |
| Electrical Tests | 25% | IR, Tan Delta, Capacitance |
| Thermal | 20% | Oil Temp, Winding Temp, Hotspot |

### 6.3 Grade Scale

| Score | Grade | Status |
|-------|-------|--------|
| 85-100 | A | Excellent |
| 70-84 | B | Satisfactory |
| 50-69 | C | Fair |
| 30-49 | D | Poor |
| 0-29 | E | Critical |

---

## 7. Knowledge Base System

### 7.1 Knowledge Sources (All Enabled)
- IEEE/CIGRE Papers (Auto-approved, Quality: 0.95)
- Industry Expert Posts (Auto-approved if verified, Quality: 0.80)
- Internal Case Studies (Auto-approved if validated, Quality: 0.85)
- LinkedIn Posts (SME review required, Quality: 0.50 pending)
- General Articles (SME review required, Quality: 0.40 pending)

### 7.2 Knowledge Scope
- **Global Knowledge:** Shared across all tenants
- **Site Condition Modifiers:** Adjust thresholds/recommendations based on location

### 7.3 Site Conditions Supported
| Condition | Impact |
|-----------|--------|
| HIGH_HUMIDITY | Stricter moisture thresholds, breather inspections |
| COASTAL | Corrosion monitoring, salt contamination checks |
| HIGH_ALTITUDE | BDV correction factors, temperature adjustments |
| HIGH_POLLUTION | External insulation monitoring |
| EXTREME_TEMPERATURE | Thermal derating, cooling system focus |

---

## 8. AI/ML Roadmap

### Phase 1: Foundation (Implementation Start)
- Rule-based health index calculation
- Knowledge base with RAG retrieval
- Configurable parameters and thresholds

### Phase 2: Basic ML (3-6 months)
- Statistical trend analysis
- Rate-of-change monitoring
- Basic anomaly detection

### Phase 3: Advanced ML (6-12 months)
- Asset-specific baseline models
- ML-based anomaly detection
- Correlation discovery

### Phase 4: Predictive Intelligence (12-18 months)
- Remaining useful life prediction
- Failure probability scoring
- Fleet-wide pattern recognition

---

## 9. Data Volume Estimates

**Per Transformer (60 parameters):**
- Every 5 min readings: ~5,760/day
- Daily readings: ~30/day
- Monthly readings: ~10/month
- **Total: ~174,000 readings/month per transformer**

**Scaling:**
| Transformers | Readings/Month | Readings/Year |
|--------------|----------------|---------------|
| 10 | 1.7M | 21M |
| 100 | 17M | 210M |
| 500 | 87M | 1B+ |

---

## 10. Security & Authentication

### Phase 1: API Key
```
Header: X-API-Key: ae_live_xxxxxxxxxxxxxxxx

Key stored in MongoDB with:
- client_name
- permissions
- rate_limit
- tenant_id (optional)
```

### Phase 2: JWT (Future)
```
Header: Authorization: Bearer eyJhbGciOiJIUzI1NiIs...

Token contains:
- client_id
- permissions
- tenant_id
- expiry
```

---

## 11. Integration with DMS Insight

### API-First Integration
```
DMS Insight                         Analytics Engine
     │                                    │
     │  POST /api/v1/analyze/asset       │
     │  {asset_id, parameters, ...}      │
     │ ─────────────────────────────────►│
     │                                    │
     │  {health_index, recommendations,  │
     │   ml_insights, knowledge_refs}    │
     │ ◄─────────────────────────────────│
     │                                    │
```

### No Direct Database Coupling
- DMS Insight maintains its own database
- Analytics Engine has independent storage
- All communication via REST APIs

---

## 12. Key Design Principles

1. **Independence:** Can run standalone, not dependent on DMS Insight
2. **Configuration over Code:** Parameters, thresholds, weights are configurable
3. **Extensibility:** New algorithms, parameters, conditions without code changes
4. **Knowledge-Augmented:** AI insights backed by documented knowledge
5. **Multi-Tenant Ready:** Supports multiple customers with isolation
6. **SME-in-the-Loop:** AI suggests, SME validates
7. **Explainable:** All recommendations have citations and reasoning

---

## 13. Next Steps (When Ready)

1. **Review this document** with fresh perspective
2. **Identify any gaps** or additional requirements
3. **Prioritize Phase 1 features** for implementation
4. **Begin parallel development:**
   - Rule Engine + Health Index
   - Knowledge Base Module
5. **Set up development environment:**
   - Docker compose configuration
   - Database initialization
   - Seed data loading

---

## 14. Open Questions for Review

- [ ] Any additional site conditions to support?
- [ ] Specific IEEE/CIGRE standards to pre-load?
- [ ] Initial customer/tenant for pilot?
- [ ] Integration timeline with DMS Insight?
- [ ] ML model training data availability?

---

---

## 15. Implementation Preferences (CONFIRMED)

| Preference | Decision |
|------------|----------|
| **UI Framework** | React (same as DMS Insight for consistency) |
| **Styling** | Similar look to DMS Insight |
| **Project Location** | `/app/analytics-engine/` (same environment) |
| **Future Separation** | Via GitHub when ready for production |

## 16. Target Users (Priority Order)

| User Type | Primary Needs | Phase |
|-----------|---------------|-------|
| **Asset Experts** | View analytics, understand algorithms, fine-tune | Phase 1-2 |
| **Asset Owners** | Dashboard, health status, recommendations | Phase 2 |
| **Integration Engineers** | APIs, documentation, data ingestion | Phase 1-3 |

## 17. Day 1 Must-Haves

1. Configuration system (parameters, thresholds, weights)
2. Knowledge Bank with ingestion and management
3. Analytics/Algorithms dashboard
4. Basic analytics (Health Index) to demonstrate functionality

## 18. Test Asset

**Power Transformers** with:
- DGA parameters (H2, CH4, C2H2, C2H4, C2H6, CO, CO2)
- Oil Quality (BDV, Moisture, Acidity, IFT)
- Thermal (Oil Temp, Winding Temp)
- Electrical (IR, Tan Delta)

## 19. Implementation Phases

### Phase 1: Foundation
- Project structure, Docker setup
- Configuration system (APIs + UI)
- Data ingestion (API, CSV, Excel)
- Basic Configuration Dashboard

### Phase 2: Knowledge & Intelligence
- Knowledge Bank backend (MongoDB + pgvector)
- URL ingestion (LinkedIn, web articles)
- Relevance filtering (reject irrelevant content)
- Reference Library (example images)
- LLM integration (configurable providers)

### Phase 3: Analytics Engine Core
- Rule Engine (scoring, aggregation, HI calculation)
- Algorithms (Duval Triangle, Rogers Ratio, Key Gas)
- Asset Analytics Management (enable/disable, fine-tune)
- Transparent Algorithm Dashboard
- Integration APIs

### Phase 4: Advanced Features
- Backdated data handling (event sourcing + recalculation)
- ML models (anomaly, trends, correlation)
- Advanced data ingestion (DB sync, file watch, MQTT)
- Export/Import for air-gapped deployment

## 20. Key Features Discussed

### Algorithm Transparency
- Show users exactly how algorithms work
- Visual breakdown of scores and weights
- Fine-tuning capability for experts

### Smart Knowledge Ingestion
- Auto-reject irrelevant content with reasons
- Summarize and queue for approval
- URL-based ingestion (LinkedIn, articles)

### Backdated Data Handling
- Event sourcing approach
- Automatic recalculation when backdated data arrives
- Full audit trail maintained

### Multi-Method Data Ingestion
- REST API
- CSV/Excel upload
- Database dump import
- File sharing/watching

---

## 21. Offline / Air-Gapped Deployment Support

### Deployment Modes Supported
| Mode | Description |
|------|-------------|
| **Cloud Connected** | Full internet access, cloud LLMs (OpenAI, Anthropic, Google) |
| **Hybrid** | Local LLM for operations, periodic internet sync for updates |
| **Air-Gapped** | Fully offline, self-hosted LLM, manual knowledge updates |

### Self-Hosted LLM Options
- **Ollama** (Recommended) - Easy Docker deployment
- **vLLM** - High performance, requires GPU
- **llama.cpp** - Lightweight, CPU-optimized

### Recommended Local Models
- Llama 3.1 8B/70B
- Mistral 7B
- Mixtral 8x7B

### Offline Capabilities
| Component | Offline Support |
|-----------|-----------------|
| Rule Engine | ✅ 100% |
| Health Index | ✅ 100% |
| ML Models | ✅ 100% (pre-trained) |
| Knowledge Search | ✅ 100% (local pgvector) |
| LLM Reasoning | ✅ Via self-hosted models |
| Knowledge Updates | ✅ Via secure import packages |
| Model Migration | ✅ Export/Import supported |

### Hardware Requirements (Air-Gapped with Local LLM)
- **Minimum:** 32GB RAM, 8 cores, optional GPU
- **Recommended:** 64GB RAM, 16 cores, NVIDIA RTX 3090/4090
- **Enterprise:** 128GB+ RAM, 32 cores, 2x NVIDIA A100

### Migration Package Support
- Export/Import trained ML models
- Export/Import knowledge documents with embeddings
- Configuration migration
- Checksum verification & audit trail

---

## 16. Architecture Decision: Final Summary

| Decision | Choice |
|----------|--------|
| Deployment | Hybrid Docker (shared network) |
| Databases | MongoDB + TimescaleDB + pgvector |
| Authentication | API Key → JWT |
| Data Contract | Metadata-driven, configurable |
| Health Index | Weighted category scoring |
| AI/ML | Hybrid (Rules + ML) |
| Knowledge Base | RAG with pgvector |
| Knowledge Scope | Global + Site Conditions |
| LLM Provider | Configurable (cloud + local) |
| Offline Support | Full support with self-hosted LLM |
| Vector DB | pgvector |
| Implementation | Parallel (Rules + Knowledge) |

---

**Document Prepared:** Analytics Engine Architecture Discussion  
**Ready for:** Holistic Review  
**Next Action:** Implementation upon approval
