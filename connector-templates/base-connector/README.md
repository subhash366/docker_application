# DMS Insight - Base Connector Template

A template for building data connectors that integrate external systems with DMS Insight platform.

## 🏗️ Architecture

```
External System → Connector → DMS Insight Ingestion API
     (CSV/PDF/      (This        (Receives &
      JSON/API)     Template)     Processes)
```

## 📁 Directory Structure

```
connector-name/
├── Dockerfile                    # Container definition
├── docker-compose.yml            # Local development
├── requirements.txt              # Python dependencies
├── README.md                     # This file
│
├── config/
│   ├── connector.yaml            # Main configuration
│   ├── field_mappings.yaml       # Data field mappings
│   └── .env.example              # Environment variables
│
├── src/
│   ├── main.py                   # Entry point
│   ├── core/
│   │   ├── base_connector.py     # Abstract base class
│   │   ├── scheduler.py          # Job scheduling
│   │   ├── logger.py             # Structured logging
│   │   └── health.py             # Health check server
│   ├── extractors/               # Data extraction modules
│   ├── transformers/             # Data transformation
│   ├── loaders/                  # Push to DMS Insight
│   └── utils/                    # Helper utilities
│
├── tests/                        # Unit tests
└── logs/                         # Runtime logs
```

## 🚀 Quick Start

### 1. Copy Template
```bash
cp -r base-connector my-connector
cd my-connector
```

### 2. Configure
```bash
cp config/.env.example config/.env
# Edit config/connector.yaml with your settings
```

### 3. Install Dependencies
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Run Locally
```bash
python src/main.py
```

### 5. Run with Docker
```bash
docker-compose up --build
```

## ⚙️ Configuration

### Environment Variables (.env)
```
DMS_API_URL=https://your-dms-instance.com/api
DMS_API_KEY=your-api-key
CONNECTOR_ID=my-connector-001
LOG_LEVEL=INFO
```

### Connector Configuration (connector.yaml)
See `config/connector.yaml` for full example.

## 🔌 Supported Extractors

| Extractor | File Types | Use Case |
|-----------|------------|----------|
| CSV | .csv | Tabular sensor data |
| JSON | .json | API responses, structured data |
| XML | .xml | SCADA exports, configurations |
| PDF | .pdf | Reports, certificates (with AI/OCR) |
| API | REST/GraphQL | Real-time API queries |
| Database | SQL/NoSQL | Direct database access |

## 📤 Pushing Data to DMS Insight

The connector uses the DMS Insight Ingestion API:

```python
from loaders.dms_client import DMSInsightClient

client = DMSInsightClient(api_url, api_key)

# Push readings
client.push_readings(equipment_code="EQ-001", readings=[...])

# Push documents
client.push_document(equipment_code="EQ-001", file_path="report.pdf")
```

## 🐳 Docker Deployment

```bash
# Build image
docker build -t my-connector:latest .

# Run container
docker run -d \
  --name my-connector \
  -e DMS_API_URL=https://... \
  -e DMS_API_KEY=xxx \
  -v /data/files:/app/input \
  my-connector:latest
```

## 📊 Monitoring

- Health endpoint: `GET http://localhost:8080/health`
- Metrics endpoint: `GET http://localhost:8080/metrics`
- Logs: `./logs/connector.log`

## 🔒 Security

- Store credentials in environment variables, not in code
- Use encrypted connections (HTTPS/TLS)
- API keys should have minimum required permissions

## 📝 License

Copyright © DMS Insight. All rights reserved.
