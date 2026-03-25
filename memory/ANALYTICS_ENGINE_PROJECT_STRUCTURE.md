# Analytics Engine - Project Structure Reference

**Quick reference for implementation**

---

## Complete Project Structure

```
/analytics-engine/
│
├── docker-compose.yml              # Main compose file
├── Dockerfile                      # Application container
├── .env.example                    # Environment template
├── requirements.txt                # Python dependencies
├── README.md                       # Documentation
│
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application entry
│   │
│   ├── api/                        # API Endpoints
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py           # Main router
│   │       ├── analyze.py          # /analyze endpoints
│   │       ├── health_index.py     # /health-index endpoints
│   │       ├── ingest.py           # /ingest endpoints
│   │       ├── results.py          # /results endpoints
│   │       └── algorithms.py       # /algorithms/* endpoints
│   │
│   ├── knowledge/                  # Knowledge Base Module
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── ingest.py           # /knowledge/ingest
│   │   │   ├── search.py           # /knowledge/search
│   │   │   ├── validate.py         # /knowledge/validate
│   │   │   └── insights.py         # /insights/related
│   │   │
│   │   ├── ingestion/
│   │   │   ├── __init__.py
│   │   │   ├── pipeline.py         # Main ingestion pipeline
│   │   │   ├── extractors/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py         # Base extractor
│   │   │   │   ├── linkedin.py     # LinkedIn post extractor
│   │   │   │   ├── pdf.py          # PDF/Paper extractor
│   │   │   │   ├── web.py          # General web extractor
│   │   │   │   └── manual.py       # Manual entry handler
│   │   │   │
│   │   │   └── enrichers/
│   │   │       ├── __init__.py
│   │   │       ├── tagger.py       # Auto-tagging
│   │   │       ├── linker.py       # Related doc linking
│   │   │       └── scorer.py       # Quality scoring
│   │   │
│   │   ├── retrieval/
│   │   │   ├── __init__.py
│   │   │   ├── rag.py              # RAG implementation
│   │   │   ├── vector_search.py    # Vector similarity search
│   │   │   ├── keyword_search.py   # Keyword/filter search
│   │   │   └── reranker.py         # Result re-ranking
│   │   │
│   │   ├── validation/
│   │   │   ├── __init__.py
│   │   │   ├── auto_approve.py     # Auto-approval rules
│   │   │   └── sme_workflow.py     # SME review workflow
│   │   │
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── document.py         # Knowledge document model
│   │       └── quality.py          # Quality scoring model
│   │
│   ├── config_api/                 # Configuration Management
│   │   ├── __init__.py
│   │   ├── parameters.py           # Parameter CRUD
│   │   ├── tenants.py              # Tenant config CRUD
│   │   ├── algorithms.py           # Algorithm registry
│   │   ├── templates.py            # Config templates
│   │   ├── conditions.py           # Site conditions CRUD
│   │   ├── wizard.py               # Guided setup wizard
│   │   └── validator.py            # Config validation
│   │
│   ├── algorithms/                 # Algorithm Implementations
│   │   ├── __init__.py
│   │   ├── base.py                 # BaseAlgorithm class
│   │   ├── registry.py             # Algorithm auto-discovery
│   │   ├── health_index/
│   │   │   ├── __init__.py
│   │   │   ├── v1.py               # Health Index v1
│   │   │   └── v2.py               # Health Index v2
│   │   ├── dga/
│   │   │   ├── __init__.py
│   │   │   ├── duval_triangle.py
│   │   │   └── rogers_ratio.py
│   │   └── risk/
│   │       ├── __init__.py
│   │       └── assessment_v1.py
│   │
│   ├── rules/                      # Rule Engine
│   │   ├── __init__.py
│   │   ├── engine.py               # Main rule engine
│   │   ├── evaluator.py            # Threshold evaluation
│   │   ├── scorer.py               # Parameter scoring
│   │   └── aggregator.py           # Category aggregation
│   │
│   ├── ml/                         # ML Engine (Phase 2+)
│   │   ├── __init__.py
│   │   ├── anomaly/
│   │   │   ├── __init__.py
│   │   │   └── detector.py
│   │   ├── forecasting/
│   │   │   ├── __init__.py
│   │   │   └── trend.py
│   │   └── correlation/
│   │       ├── __init__.py
│   │       └── analyzer.py
│   │
│   ├── fusion/                     # Intelligence Fusion Layer
│   │   ├── __init__.py
│   │   ├── engine.py               # Main fusion engine
│   │   ├── llm_reasoning.py        # LLM integration
│   │   └── output_generator.py     # Final output formatting
│   │
│   ├── conditions/                 # Site Condition System
│   │   ├── __init__.py
│   │   ├── models.py               # Condition models
│   │   ├── detector.py             # Auto-detection
│   │   ├── applicator.py           # Apply conditions to config
│   │   └── registry.py             # Condition definitions
│   │
│   ├── config/                     # Configuration Resolution
│   │   ├── __init__.py
│   │   ├── resolver.py             # Config layer resolution
│   │   ├── schema.py               # Pydantic schemas
│   │   └── defaults.py             # System defaults
│   │
│   ├── auth/                       # Authentication
│   │   ├── __init__.py
│   │   ├── middleware.py           # Auth middleware
│   │   ├── context.py              # AuthContext
│   │   ├── api_key.py              # API Key handler
│   │   └── jwt.py                  # JWT handler (Phase 2)
│   │
│   ├── db/                         # Database Connections
│   │   ├── __init__.py
│   │   ├── mongodb.py              # MongoDB client
│   │   ├── timescale.py            # TimescaleDB client
│   │   └── vector.py               # Vector store client
│   │
│   └── core/                       # Core Utilities
│       ├── __init__.py
│       ├── config.py               # App configuration
│       ├── logging.py              # Logging setup
│       └── exceptions.py           # Custom exceptions
│
├── seed_data/                      # Initial Setup Data
│   ├── parameters/
│   │   ├── transformer.json
│   │   ├── oltc.json
│   │   └── common.json
│   ├── templates/
│   │   ├── power_transformer_standard.json
│   │   └── oltc_standard.json
│   ├── algorithms/
│   │   └── defaults.json
│   ├── conditions/
│   │   ├── high_humidity.json
│   │   ├── coastal.json
│   │   ├── high_altitude.json
│   │   └── high_pollution.json
│   └── knowledge/
│       └── ieee_standards_base.json
│
├── tests/
│   ├── __init__.py
│   ├── test_health_index.py
│   ├── test_knowledge.py
│   ├── test_conditions.py
│   └── test_api.py
│
└── docs/
    ├── api/
    │   └── openapi.yaml            # API specification
    ├── architecture.md
    ├── configuration_guide.md
    ├── knowledge_base_guide.md
    └── deployment_guide.md
```

---

## Docker Compose Template

```yaml
version: '3.8'

services:
  analytics-engine:
    build: .
    container_name: analytics-engine
    ports:
      - "8002:8002"
    environment:
      - MONGO_URL=${MONGO_URL}
      - TIMESCALE_URL=${TIMESCALE_URL}
      - VECTOR_DB_URL=${VECTOR_DB_URL}
      - LLM_PROVIDER=${LLM_PROVIDER}
      - LLM_API_KEY=${LLM_API_KEY}
    depends_on:
      - mongodb
      - timescaledb
    networks:
      - shared-dms-network
    restart: unless-stopped

  mongodb:
    image: mongo:6
    container_name: analytics-mongodb
    volumes:
      - mongodb_data:/data/db
    networks:
      - shared-dms-network
    restart: unless-stopped

  timescaledb:
    image: timescale/timescaledb:latest-pg15
    container_name: analytics-timescaledb
    environment:
      - POSTGRES_USER=${POSTGRES_USER}
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
      - POSTGRES_DB=analytics
    volumes:
      - timescale_data:/var/lib/postgresql/data
    networks:
      - shared-dms-network
    restart: unless-stopped

volumes:
  mongodb_data:
  timescale_data:

networks:
  shared-dms-network:
    external: true
```

---

## Environment Variables Template

```env
# Analytics Engine Configuration
APP_ENV=development
APP_PORT=8002
LOG_LEVEL=INFO

# MongoDB
MONGO_URL=mongodb://analytics-mongodb:27017/analytics

# TimescaleDB (includes pgvector)
TIMESCALE_URL=postgresql://user:password@analytics-timescaledb:5432/analytics
POSTGRES_USER=analytics
POSTGRES_PASSWORD=secure_password

# LLM Configuration (Configurable)
LLM_PROVIDER=openai  # openai, anthropic, google, ollama
LLM_API_KEY=your_api_key_here
LLM_MODEL=gpt-4

# Authentication
API_KEY_HEADER=X-API-Key
JWT_SECRET=your_jwt_secret  # For Phase 2

# Feature Flags
ENABLE_ML_ENGINE=false
ENABLE_KNOWLEDGE_BASE=true
```

---

## Key Data Models

### Parameter Definition
```json
{
  "code": "OIL_TEMP",
  "name": "Oil Temperature",
  "data_type": "numeric",
  "unit": "°C",
  "default_thresholds": {
    "normal": {"max": 75},
    "warning": {"max": 85},
    "critical": {"max": null}
  },
  "asset_types": ["power_transformer"],
  "tags": ["thermal", "real-time"]
}
```

### Site Condition
```json
{
  "condition_code": "HIGH_HUMIDITY",
  "threshold_adjustments": [
    {
      "parameter": "MOISTURE_OIL",
      "adjustment_type": "multiply",
      "factor": 0.8
    }
  ],
  "additional_recommendations": [
    {
      "trigger": "always",
      "recommendation": "Inspect silica gel breather every 3 months"
    }
  ]
}
```

### Knowledge Document
```json
{
  "source_type": "ieee_paper",
  "author": "Dr. John Smith",
  "quality_score": 0.95,
  "auto_approved": true,
  "extracted_knowledge": {
    "asset_types": ["power_transformer"],
    "parameters": ["CO", "CO2"],
    "key_insight": "CO/CO2 ratio > 0.1 indicates paper degradation"
  },
  "embeddings": [...]
}
```
