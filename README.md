<p align="center">
  <h1 align="center">DocIntel</h1>
  <p align="center">
    <strong>AI-Powered Document Intelligence & Compliance Engine for Trade Finance</strong>
  </p>
</p>

<p align="center">
  <a href="#"><img src="https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="#"><img src="https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="#"><img src="https://img.shields.io/badge/OCR-Tesseract-orange?style=flat-square" alt="Tesseract OCR"></a>
  <a href="#"><img src="https://img.shields.io/badge/NLP-spaCy-09A3D5?style=flat-square&logo=spacy&logoColor=white" alt="spaCy"></a>
  <a href="#"><img src="https://img.shields.io/badge/UCP_600-Compliant-green?style=flat-square" alt="UCP 600"></a>
  <a href="#"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT License"></a>
  <a href="#"><img src="https://img.shields.io/badge/docker-ready-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker"></a>
</p>

---

## Overview

**DocIntel** is a production-grade document intelligence platform purpose-built for trade finance compliance. It combines OCR, Named Entity Recognition (NER), and rule-based validation to automate the review of Letters of Credit, invoices, bills of lading, and other trade documents against **UCP 600** (Uniform Customs and Practice for Documentary Credits) standards.

Designed for banks, trade finance departments, and compliance teams that need fast, accurate, and auditable document verification.

---

## Pipeline Architecture

```
                         DocIntel Processing Pipeline
  ============================================================================

  +-------------------+     +-------------------+     +--------------------+
  |                   |     |                   |     |                    |
  |  Document Intake  |---->|    OCR Engine     |---->|  Entity Extractor  |
  |                   |     |                   |     |                    |
  |  PDF / Image /    |     |  Tesseract +      |     |  NER for trade     |
  |  Scanned docs     |     |  preprocessing    |     |  finance fields    |
  +-------------------+     +-------------------+     +--------------------+
                                                              |
                                                              v
  +-------------------+     +-------------------+     +--------------------+
  |                   |     |                   |     |                    |
  |  Report Generator |<----|  Compliance       |<----|  Field Validator   |
  |                   |     |  Engine           |     |                    |
  |  JSON + PDF       |     |  UCP 600 rules    |     |  Cross-field       |
  |  audit reports    |     |  validation       |     |  consistency       |
  +-------------------+     +-------------------+     +--------------------+

  ============================================================================
```

---

## Key Features

### Document Intelligence
- **Multi-format ingestion** -- PDF, PNG, JPG, TIFF, and scanned document support
- **Adaptive OCR** -- Tesseract with automatic deskew, binarization, and noise reduction
- **Trade finance NER** -- Extraction of amounts, currencies, dates, parties, SWIFT codes, Incoterms, and LC-specific fields
- **Confidence scoring** -- Every extracted field carries a confidence metric

### Compliance Engine
- **UCP 600 rule library** -- 20+ validation rules covering Articles 14-30
- **Cross-field validation** -- Consistency checks across document fields (amounts, dates, parties)
- **Discrepancy detection** -- Automatic identification of non-compliant fields with severity levels
- **Extensible rule framework** -- Add custom rules via configuration or Python classes

### Reporting & Integration
- **Structured compliance reports** -- JSON output with full discrepancy details
- **PDF audit summaries** -- Human-readable reports for compliance officers
- **REST API** -- FastAPI backend for seamless integration with existing systems
- **Batch processing** -- Process multiple documents in a single pipeline run

---

## Supported Document Types

| Document Type | Key Fields Extracted |
|---|---|
| **Letter of Credit** | LC number, issuing bank, beneficiary, amount, expiry date, terms |
| **Commercial Invoice** | Invoice number, seller, buyer, line items, total amount, currency |
| **Bill of Lading** | B/L number, shipper, consignee, port of loading/discharge, vessel |
| **Packing List** | Package count, weights, dimensions, marks and numbers |
| **Certificate of Origin** | Country of origin, manufacturer, HS codes |
| **Insurance Certificate** | Policy number, coverage amount, insured party, risks covered |

---

## Installation

### Prerequisites
- Python 3.10+
- Tesseract OCR (`apt install tesseract-ocr` or `brew install tesseract`)
- Redis (optional, for task queue)

### Quick Start

```bash
# Clone the repository
git clone https://github.com/farrukh-aftab/docintel.git
cd docintel

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_lg

# Start the API server
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

---

## API Reference

### Document Processing

#### Upload and Process Document
```http
POST /api/v1/documents/upload
Content-Type: multipart/form-data

file: <binary>
document_type: "letter_of_credit" | "commercial_invoice" | "bill_of_lading" | ...
```

**Response:**
```json
{
  "document_id": "doc_a1b2c3d4",
  "status": "processed",
  "extracted_entities": {
    "lc_number": {"value": "LC-2024-00891", "confidence": 0.96},
    "beneficiary": {"value": "Acme Trading Corp.", "confidence": 0.93},
    "amount": {"value": 250000.00, "currency": "USD", "confidence": 0.98}
  },
  "processing_time_ms": 1240
}
```

#### Get Document Details
```http
GET /api/v1/documents/{document_id}
```

### Compliance Checks

#### Run Compliance Check
```http
POST /api/v1/compliance/check
Content-Type: application/json

{
  "document_id": "doc_a1b2c3d4",
  "ruleset": "ucp600",
  "lc_terms": {
    "amount": 250000.00,
    "currency": "USD",
    "expiry_date": "2024-12-31"
  }
}
```

**Response:**
```json
{
  "compliance_id": "comp_x7y8z9",
  "document_id": "doc_a1b2c3d4",
  "overall_status": "discrepancies_found",
  "discrepancies": [
    {
      "rule_id": "UCP600_ART14_AMOUNT",
      "severity": "critical",
      "field": "amount",
      "expected": 250000.00,
      "found": 249500.00,
      "message": "Invoice amount does not match LC amount (UCP 600 Art. 18(c))"
    }
  ],
  "passed_rules": 18,
  "failed_rules": 2,
  "warnings": 1
}
```

### Reports

#### Generate Compliance Report
```http
POST /api/v1/reports/generate
Content-Type: application/json

{
  "compliance_id": "comp_x7y8z9",
  "format": "pdf"
}
```

#### Download Report
```http
GET /api/v1/reports/{report_id}/download
```

---

## Configuration

DocIntel is configured via environment variables or a `.env` file:

| Variable | Default | Description |
|---|---|---|
| `DOCINTEL_OCR_ENGINE` | `tesseract` | OCR backend |
| `DOCINTEL_TESSERACT_PATH` | `/usr/bin/tesseract` | Path to Tesseract binary |
| `DOCINTEL_SPACY_MODEL` | `en_core_web_lg` | spaCy model for NER |
| `DOCINTEL_CONFIDENCE_THRESHOLD` | `0.75` | Minimum confidence for extracted fields |
| `DOCINTEL_STORAGE_PATH` | `./data/documents` | Document storage directory |
| `DOCINTEL_REDIS_URL` | `redis://localhost:6379` | Redis connection string |
| `DOCINTEL_LOG_LEVEL` | `INFO` | Logging verbosity |

---

## Project Structure

```
docintel/
├── src/
│   ├── api/
│   │   ├── main.py                 # FastAPI application
│   │   └── routes/
│   │       ├── documents.py        # Document upload & processing
│   │       ├── compliance.py       # Compliance check endpoints
│   │       └── reports.py          # Report generation & retrieval
│   ├── pipeline/
│   │   ├── orchestrator.py         # Pipeline orchestration
│   │   ├── ocr_engine.py           # OCR processing
│   │   ├── entity_extractor.py     # NER for trade finance
│   │   ├── report_generator.py     # Report generation
│   │   └── validators/
│   │       ├── base.py             # Validator interface
│   │       ├── ucp600.py           # UCP 600 rules
│   │       └── field_validator.py  # Cross-field checks
│   ├── models/
│   │   ├── schemas.py              # Pydantic models
│   │   └── document_types.py       # Document type definitions
│   └── config/
│       ├── settings.py             # Application settings
│       └── rules.py                # Compliance rule definitions
├── tests/
│   ├── test_pipeline.py
│   └── test_validators.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=term-missing
```

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Author

**Farrukh Aftab Ahmed** -- Senior AI Architect

Specializing in intelligent document processing, trade finance automation, and AI-driven compliance systems.

---

<p align="center"><em>Built with precision for the demands of global trade finance.</em></p>
