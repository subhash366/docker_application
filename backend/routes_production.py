"""
DMS Insight - Production Testing Module Routes
Handles production line testing for OEM manufacturers (Cables, Transformers, Motors, etc.)
"""

from fastapi import APIRouter, HTTPException, Request, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from bson import ObjectId
from pathlib import Path
import uuid
import os
import base64
import logging

# Configure logger
logger = logging.getLogger("production_module")

# Import OCR service
from services.meter_ocr import extract_meter_reading, match_readings_to_parameters
from services.image_storage import save_test_image, get_image_path, get_image_url, UPLOAD_DIR

# Router for production testing module
router = APIRouter(prefix="/api/production", tags=["Production Testing"])

# Database references (will be initialized)
db_core = None  # dms_core (or current db for now)
db_production = None  # dms_production

def init_production_routes(database):
    """Initialize routes with database connection"""
    global db_core, db_production
    # For now, use the same database with collection prefixes
    # In future, these can be separate databases
    db_core = database
    db_production = database

# ============= HELPER FUNCTIONS =============

def get_user_from_headers(request: Request) -> dict:
    """Extract user info from request headers"""
    return {
        "user_id": request.headers.get("x-user-id", "unknown"),
        "user_name": request.headers.get("x-user-name", "Unknown User"),
        "user_role": request.headers.get("x-user-role", "user"),
        "company_id": request.headers.get("x-company-id", "")
    }

def get_tenant_filter(user_info: dict) -> dict:
    """Get tenant filter for queries - Master users see all data"""
    # Master users have role 'master' and can see all tenants
    if user_info.get("user_role") == "master":
        return {}  # No filter - see all data
    tenant_id = user_info.get("company_id", "")
    if tenant_id:
        return {"tenant_id": tenant_id}
    return {"tenant_id": ""}  # Empty tenant if not set

def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable format"""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(d) for d in doc]
    if isinstance(doc, dict):
        result = {}
        for key, value in doc.items():
            if key == '_id':
                continue  # Skip _id field
            elif isinstance(value, ObjectId):
                result[key] = str(value)
            elif isinstance(value, datetime):
                result[key] = value.isoformat()
            elif isinstance(value, dict):
                result[key] = serialize_doc(value)
            elif isinstance(value, list):
                result[key] = serialize_doc(value)
            else:
                result[key] = value
        return result
    return doc

async def create_audit_log(
    user_id: str,
    user_name: str,
    user_role: str,
    entity_type: str,
    entity_id: str,
    entity_name: str,
    company_id: str,
    action: str,
    summary: str,
    details: dict = None
):
    """Create an audit log entry"""
    audit_entry = {
        "audit_id": f"AUDIT-{uuid.uuid4().hex[:12].upper()}",
        "timestamp": datetime.now(timezone.utc),
        "user_id": user_id,
        "user_name": user_name,
        "user_role": user_role,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entity_name": entity_name,
        "company_id": company_id,
        "action": action,
        "summary": summary,
        "details": details or {},
        "module": "production_testing"
    }
    await db_core.audit_logs.insert_one(audit_entry)

# ============= PYDANTIC MODELS =============

class ProductCreate(BaseModel):
    product_name: str
    product_code: str
    product_category: str = "Cable"  # Cable, Transformer, Motor, Switchgear, etc.
    specifications: Dict[str, Any] = {}
    unit_attributes_schema: List[Dict[str, Any]] = []
    required_tests: List[str] = []
    test_sequence: List[str] = []
    certificate_template_id: Optional[str] = None

class TestSpecCreate(BaseModel):
    test_code: str
    test_name: str
    test_category: str = "electrical"
    applicable_products: List[str] = ["*"]
    parameters: List[Dict[str, Any]] = []
    test_duration_typical_minutes: int = 15
    instructions: Optional[str] = None
    safety_notes: Optional[str] = None
    equipment_type: str = "digital_lcd"

class BatchCreate(BaseModel):
    batch_number: str
    product_id: str
    customer_name: str
    customer_id: Optional[str] = None
    order_reference: Optional[str] = None
    quantity_planned: int
    production_date: Optional[str] = None
    target_completion_date: Optional[str] = None
    notes: Optional[str] = None

class ProductionUnitCreate(BaseModel):
    unit_id: str
    batch_id: str
    product_id: str
    attributes: Dict[str, Any] = {}
    custom_fields: Dict[str, Any] = {}
    manufacturing_date: Optional[str] = None
    manufacturing_location: Optional[str] = None

class BulkUnitRegister(BaseModel):
    batch_id: str
    product_id: str
    serial_prefix: str
    start_number: int
    count: int
    attributes_template: Dict[str, Any] = {}

class ReadingEntryMethod:
    """Constants for tracking how readings were entered"""
    MANUAL = "manual"
    AI_OCR = "ai_ocr"
    AI_CORRECTED = "ai_corrected"

class TestExecutionCreate(BaseModel):
    unit_id: str
    test_spec_id: str
    test_code: str
    readings: List[Dict[str, Any]] = []  # Each reading should include entry_method
    captured_image_base64: Optional[str] = None  # Base64 image to be saved
    notes: Optional[str] = None
    equipment_used: List[str] = []  # List of equipment_ids for traceability

class TestExecutionUpdate(BaseModel):
    """For updating/editing completed test executions"""
    readings: List[Dict[str, Any]] = []
    notes: Optional[str] = None
    edit_reason: str  # Required justification for edit

class TestReview(BaseModel):
    action: str  # approve, reject, override_pass, override_fail
    notes: Optional[str] = None
    override_justification: Optional[str] = None  # Required for override actions

class WorkflowSettingsUpdate(BaseModel):
    """Configurable workflow settings per tenant"""
    require_supervisor_approval: bool = True  # If false, auto-approve on submission
    supervisor_override_tolerance_percent: float = 10.0  # Max % deviation supervisor can override
    manager_override_tolerance_percent: float = 25.0  # Max % deviation manager can override
    track_submitted_by: bool = True  # Always track who submitted

class SerialOCRRequest(BaseModel):
    """For OCR-based serial number identification"""
    image_base64: str

class CertificateCreate(BaseModel):
    unit_id: str
    approval_notes: Optional[str] = None

# ============= PRODUCT ENDPOINTS =============

@router.get("/products")
async def get_products(
    request: Request,
    category: Optional[str] = None,
    is_active: bool = True,
    skip: int = 0,
    limit: int = 100
):
    """Get all products for the tenant"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if category:
        query["product_category"] = category
    if is_active is not None:
        query["is_active"] = is_active
    
    products = await db_production.prod_products.find(query).skip(skip).limit(limit).to_list(length=limit)
    total = await db_production.prod_products.count_documents(query)
    
    return {
        "products": serialize_doc(products),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.post("/products")
async def create_product(request: Request, product: ProductCreate):
    """Create a new product"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Generate product ID
    product_id = f"PROD-{uuid.uuid4().hex[:8].upper()}"
    
    doc = {
        "product_id": product_id,
        "tenant_id": tenant_id,
        "product_name": product.product_name,
        "product_code": product.product_code,
        "product_category": product.product_category,
        "specifications": product.specifications,
        "unit_attributes_schema": product.unit_attributes_schema,
        "required_tests": product.required_tests,
        "test_sequence": product.test_sequence or product.required_tests,
        "certificate_template_id": product.certificate_template_id,
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id"),
        "updated_at": datetime.now(timezone.utc),
        "updated_by": user_info.get("user_id")
    }
    
    await db_production.prod_products.insert_one(doc)
    
    await create_audit_log(
        user_id=user_info.get("user_id"),
        user_name=user_info.get("user_name"),
        user_role=user_info.get("user_role"),
        entity_type="product",
        entity_id=product_id,
        entity_name=product.product_name,
        company_id=tenant_id,
        action="CREATE_PRODUCT",
        summary=f"Created product: {product.product_name} ({product.product_category})"
    )
    
    return serialize_doc(doc)

@router.get("/products/{product_id}")
async def get_product(request: Request, product_id: str):
    """Get a specific product"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    product = await db_production.prod_products.find_one({
        "product_id": product_id,
        "tenant_id": tenant_id
    })
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return serialize_doc(product)

@router.put("/products/{product_id}")
async def update_product(request: Request, product_id: str, product: ProductCreate):
    """Update a product"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    existing = await db_production.prod_products.find_one({
        "product_id": product_id,
        "tenant_id": tenant_id
    })
    
    if not existing:
        raise HTTPException(status_code=404, detail="Product not found")
    
    update_data = {
        "product_name": product.product_name,
        "product_code": product.product_code,
        "product_category": product.product_category,
        "specifications": product.specifications,
        "unit_attributes_schema": product.unit_attributes_schema,
        "required_tests": product.required_tests,
        "test_sequence": product.test_sequence or product.required_tests,
        "certificate_template_id": product.certificate_template_id,
        "updated_at": datetime.now(timezone.utc),
        "updated_by": user_info.get("user_id")
    }
    
    await db_production.prod_products.update_one(
        {"product_id": product_id, "tenant_id": tenant_id},
        {"$set": update_data}
    )
    
    return {"message": "Product updated", "product_id": product_id}

@router.get("/products/categories/list")
async def get_product_categories(request: Request):
    """Get distinct product categories for the tenant"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    categories = await db_production.prod_products.distinct(
        "product_category",
        tenant_filter
    )
    
    return {"categories": categories}

# ============= TEST SPECIFICATION ENDPOINTS =============

@router.get("/test-specs")
async def get_test_specs(
    request: Request,
    product_id: Optional[str] = None,
    test_code: Optional[str] = None,
    is_active: bool = True
):
    """Get test specifications"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if test_code:
        query["test_code"] = test_code
    if is_active is not None:
        query["is_active"] = is_active
    
    specs = await db_production.prod_test_specs.find(query).to_list(length=100)
    
    # Filter by product if specified
    if product_id:
        specs = [s for s in specs if "*" in s.get("applicable_products", []) or product_id in s.get("applicable_products", [])]
    
    return {"test_specs": serialize_doc(specs)}

@router.post("/test-specs")
async def create_test_spec(request: Request, spec: TestSpecCreate):
    """Create a test specification"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    spec_id = f"SPEC-{spec.test_code}-{uuid.uuid4().hex[:6].upper()}"
    
    doc = {
        "test_spec_id": spec_id,
        "tenant_id": tenant_id,
        "test_code": spec.test_code,
        "test_name": spec.test_name,
        "test_category": spec.test_category,
        "applicable_products": spec.applicable_products,
        "parameters": spec.parameters,
        "test_duration_typical_minutes": spec.test_duration_typical_minutes,
        "instructions": spec.instructions,
        "safety_notes": spec.safety_notes,
        "equipment_type": spec.equipment_type,
        "is_active": True,
        "version": 1,
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id")
    }
    
    await db_production.prod_test_specs.insert_one(doc)
    
    return serialize_doc(doc)

@router.get("/test-specs/{spec_id}")
async def get_test_spec(request: Request, spec_id: str):
    """Get a specific test specification"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    spec = await db_production.prod_test_specs.find_one({
        "test_spec_id": spec_id,
        **tenant_filter
    })
    
    if not spec:
        raise HTTPException(status_code=404, detail="Test specification not found")
    
    return serialize_doc(spec)

@router.put("/test-specs/{spec_id}")
async def update_test_spec(request: Request, spec_id: str, spec: TestSpecCreate):
    """Update a test specification"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    existing = await db_production.prod_test_specs.find_one({
        "test_spec_id": spec_id,
        "tenant_id": tenant_id
    })
    
    if not existing:
        raise HTTPException(status_code=404, detail="Test specification not found")
    
    update_data = {
        "test_code": spec.test_code.upper(),
        "test_name": spec.test_name,
        "parameters": [p.dict() for p in spec.parameters] if spec.parameters else [],
        "applicable_products": spec.applicable_products or ["*"],
        "test_duration_typical_minutes": spec.test_duration_typical_minutes,
        "instructions": spec.instructions,
        "safety_notes": spec.safety_notes,
        "equipment_type": spec.equipment_type,
        "updated_at": datetime.now(timezone.utc),
        "updated_by": user_info.get("user_id")
    }
    
    await db_production.prod_test_specs.update_one(
        {"test_spec_id": spec_id},
        {"$set": update_data}
    )
    
    updated = await db_production.prod_test_specs.find_one({"test_spec_id": spec_id})
    return serialize_doc(updated)

# ============= BATCH ENDPOINTS =============

@router.get("/batches")
async def get_batches(
    request: Request,
    status: Optional[str] = None,
    product_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get production batches"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if status:
        query["status"] = status
    if product_id:
        query["product_id"] = product_id
    
    batches = await db_production.prod_batches.find(query).sort("created_at", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db_production.prod_batches.count_documents(query)
    
    return {
        "batches": serialize_doc(batches),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.post("/batches")
async def create_batch(request: Request, batch: BatchCreate):
    """Create a production batch"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Get product details
    product = await db_production.prod_products.find_one({
        "product_id": batch.product_id,
        "tenant_id": tenant_id
    })
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    batch_id = f"BATCH-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    
    doc = {
        "batch_id": batch_id,
        "tenant_id": tenant_id,
        "batch_number": batch.batch_number,
        "product_id": batch.product_id,
        "product_name": product.get("product_name"),
        "product_category": product.get("product_category"),
        "customer_id": batch.customer_id,
        "customer_name": batch.customer_name,
        "order_reference": batch.order_reference,
        "quantity_planned": batch.quantity_planned,
        "quantity_registered": 0,
        "quantity_tested": 0,
        "quantity_passed": 0,
        "quantity_failed": 0,
        "quantity_pending": 0,
        "production_date": batch.production_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "target_completion_date": batch.target_completion_date,
        "status": "draft",
        "notes": batch.notes,
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id"),
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_batches.insert_one(doc)
    
    await create_audit_log(
        user_id=user_info.get("user_id"),
        user_name=user_info.get("user_name"),
        user_role=user_info.get("user_role"),
        entity_type="batch",
        entity_id=batch_id,
        entity_name=batch.batch_number,
        company_id=tenant_id,
        action="CREATE_BATCH",
        summary=f"Created batch {batch.batch_number} for {batch.customer_name}"
    )
    
    return serialize_doc(doc)

@router.get("/batches/{batch_id}")
async def get_batch(request: Request, batch_id: str):
    """Get batch details with statistics"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Build query with tenant filter (allows master users to view any batch)
    query = {"batch_id": batch_id, **tenant_filter}
    batch = await db_production.prod_batches.find_one(query)
    
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    # Use batch's tenant_id for aggregation
    batch_tenant_id = batch["tenant_id"]
    
    # Get unit counts by status
    pipeline = [
        {"$match": {"batch_id": batch_id, "tenant_id": batch_tenant_id}},
        {"$group": {"_id": "$test_status", "count": {"$sum": 1}}}
    ]
    status_counts = await db_production.prod_units.aggregate(pipeline).to_list(length=10)
    
    status_map = {item["_id"]: item["count"] for item in status_counts}
    
    result = serialize_doc(batch)
    result["status_breakdown"] = status_map
    
    return result

@router.put("/batches/{batch_id}")
async def update_batch(request: Request, batch_id: str, batch: BatchCreate):
    """Update a batch"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {"batch_id": batch_id, **tenant_filter}
    existing = await db_production.prod_batches.find_one(query)
    
    if not existing:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    update_data = {
        "batch_number": batch.batch_number,
        "customer_name": batch.customer_name,
        "customer_id": batch.customer_id,
        "order_reference": batch.order_reference,
        "quantity_planned": batch.quantity_planned,
        "target_completion_date": batch.target_completion_date,
        "notes": batch.notes,
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_batches.update_one(
        {"batch_id": batch_id, "tenant_id": existing["tenant_id"]},
        {"$set": update_data}
    )
    
    return {"message": "Batch updated", "batch_id": batch_id}

@router.post("/batches/{batch_id}/start")
async def start_batch(request: Request, batch_id: str):
    """Start a batch (change status from draft to in_progress)"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {"batch_id": batch_id, "status": "draft", **tenant_filter}
    result = await db_production.prod_batches.update_one(
        query,
        {"$set": {"status": "in_progress", "updated_at": datetime.now(timezone.utc)}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=400, detail="Batch not found or already started")
    
    return {"message": "Batch started", "batch_id": batch_id}

# ============= PRODUCTION UNIT ENDPOINTS =============

@router.get("/units")
async def get_units(
    request: Request,
    batch_id: Optional[str] = None,
    product_id: Optional[str] = None,
    test_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
):
    """Get production units"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if batch_id:
        query["batch_id"] = batch_id
    if product_id:
        query["product_id"] = product_id
    if test_status:
        query["test_status"] = test_status
    
    units = await db_production.prod_units.find(query).sort("created_at", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db_production.prod_units.count_documents(query)
    
    return {
        "units": serialize_doc(units),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.post("/units")
async def create_unit(request: Request, unit: ProductionUnitCreate):
    """Register a single production unit"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Check if unit_id already exists
    existing = await db_production.prod_units.find_one({
        "unit_id": unit.unit_id,
        "tenant_id": tenant_id
    })
    
    if existing:
        raise HTTPException(status_code=400, detail=f"Unit {unit.unit_id} already exists")
    
    # Get product and batch details
    product = await db_production.prod_products.find_one({
        "product_id": unit.product_id,
        "tenant_id": tenant_id
    })
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    batch = await db_production.prod_batches.find_one({
        "batch_id": unit.batch_id,
        "tenant_id": tenant_id
    })
    
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    doc = {
        "unit_id": unit.unit_id,
        "tenant_id": tenant_id,
        "batch_id": unit.batch_id,
        "product_id": unit.product_id,
        "product_name": product.get("product_name"),
        "product_category": product.get("product_category"),
        "attributes": unit.attributes,
        "custom_fields": unit.custom_fields,
        "manufacturing_date": unit.manufacturing_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "manufacturing_location": unit.manufacturing_location,
        "required_tests": product.get("required_tests", []),
        "completed_tests": [],
        "pending_tests": product.get("required_tests", []).copy(),
        "test_status": "pending",
        "certificate_id": None,
        "certificate_number": None,
        "qc_reviewed": False,
        "qc_reviewed_by": None,
        "qc_reviewed_at": None,
        "qc_notes": None,
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id"),
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_units.insert_one(doc)
    
    # Update batch counts
    await db_production.prod_batches.update_one(
        {"batch_id": unit.batch_id, "tenant_id": tenant_id},
        {
            "$inc": {"quantity_registered": 1, "quantity_pending": 1},
            "$set": {"updated_at": datetime.now(timezone.utc)}
        }
    )
    
    return serialize_doc(doc)

@router.post("/units/bulk-register")
async def bulk_register_units(request: Request, bulk: BulkUnitRegister):
    """Bulk register production units"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Get product details
    product = await db_production.prod_products.find_one({
        "product_id": bulk.product_id,
        "tenant_id": tenant_id
    })
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    batch = await db_production.prod_batches.find_one({
        "batch_id": bulk.batch_id,
        "tenant_id": tenant_id
    })
    
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    created = []
    errors = []
    
    for i in range(bulk.count):
        serial_num = bulk.start_number + i
        unit_id = f"{bulk.serial_prefix}{str(serial_num).zfill(6)}"
        
        # Check if exists
        existing = await db_production.prod_units.find_one({
            "unit_id": unit_id,
            "tenant_id": tenant_id
        })
        
        if existing:
            errors.append({"unit_id": unit_id, "error": "Already exists"})
            continue
        
        doc = {
            "unit_id": unit_id,
            "tenant_id": tenant_id,
            "batch_id": bulk.batch_id,
            "product_id": bulk.product_id,
            "product_name": product.get("product_name"),
            "product_category": product.get("product_category"),
            "attributes": bulk.attributes_template.copy(),
            "custom_fields": {},
            "manufacturing_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "manufacturing_location": None,
            "required_tests": product.get("required_tests", []),
            "completed_tests": [],
            "pending_tests": product.get("required_tests", []).copy(),
            "test_status": "pending",
            "certificate_id": None,
            "certificate_number": None,
            "qc_reviewed": False,
            "created_at": datetime.now(timezone.utc),
            "created_by": user_info.get("user_id"),
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db_production.prod_units.insert_one(doc)
        created.append(unit_id)
    
    # Update batch counts
    if created:
        await db_production.prod_batches.update_one(
            {"batch_id": bulk.batch_id, "tenant_id": tenant_id},
            {
                "$inc": {"quantity_registered": len(created), "quantity_pending": len(created)},
                "$set": {"status": "in_progress", "updated_at": datetime.now(timezone.utc)}
            }
        )
    
    return {
        "message": f"Registered {len(created)} units",
        "created": created,
        "errors": errors
    }

@router.get("/units/{unit_id}")
async def get_unit(request: Request, unit_id: str):
    """Get production unit details"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Build query with tenant filter
    query = {"unit_id": unit_id, **tenant_filter}
    
    unit = await db_production.prod_units.find_one(query)
    
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    # Get test executions for this unit (use unit's tenant_id for consistency)
    executions = await db_production.prod_test_executions.find({
        "unit_id": unit_id,
        "tenant_id": unit["tenant_id"]
    }).sort("tested_at", -1).to_list(length=20)
    
    result = serialize_doc(unit)
    result["test_executions"] = serialize_doc(executions)
    
    return result

@router.get("/units/{unit_id}/status")
async def get_unit_status(request: Request, unit_id: str):
    """Get test completion status for a unit"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Build query with tenant filter
    query = {"unit_id": unit_id, **tenant_filter}
    
    unit = await db_production.prod_units.find_one(query)
    
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    return {
        "unit_id": unit_id,
        "test_status": unit.get("test_status"),
        "required_tests": unit.get("required_tests", []),
        "completed_tests": unit.get("completed_tests", []),
        "pending_tests": unit.get("pending_tests", []),
        "qc_reviewed": unit.get("qc_reviewed", False),
        "certificate_id": unit.get("certificate_id")
    }

# ============= TEST EXECUTION ENDPOINTS =============

@router.get("/tests")
async def get_test_executions(
    request: Request,
    unit_id: Optional[str] = None,
    test_code: Optional[str] = None,
    overall_result: Optional[str] = None,
    review_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
):
    """Get test executions"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if unit_id:
        query["unit_id"] = unit_id
    if test_code:
        query["test_code"] = test_code
    if overall_result:
        query["overall_result"] = overall_result
    if review_status:
        query["review_status"] = review_status
    
    executions = await db_production.prod_test_executions.find(query).sort("tested_at", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db_production.prod_test_executions.count_documents(query)
    
    return {
        "executions": serialize_doc(executions),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.post("/tests")
async def create_test_execution(request: Request, execution: TestExecutionCreate):
    """Create a test execution"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Get unit with tenant filter (allows master users to create tests for any tenant)
    unit_query = {"unit_id": execution.unit_id, **tenant_filter}
    unit = await db_production.prod_units.find_one(unit_query)
    
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    # Use unit's tenant_id for all subsequent operations
    unit_tenant_id = unit["tenant_id"]
    
    # Get test spec (use unit's tenant for consistency)
    spec = await db_production.prod_test_specs.find_one({
        "test_spec_id": execution.test_spec_id,
        "tenant_id": unit_tenant_id
    })
    
    if not spec:
        raise HTTPException(status_code=404, detail="Test specification not found")
    
    # Save captured image if provided
    captured_image_info = None
    if execution.captured_image_base64:
        image_result = save_test_image(
            image_base64=execution.captured_image_base64,
            tenant_id=unit_tenant_id,
            unit_id=execution.unit_id,
            test_code=execution.test_code,
            image_type="meter_reading"
        )
        if image_result.get("success"):
            captured_image_info = {
                "file_path": image_result.get("relative_path"),
                "file_name": image_result.get("file_name"),
                "size_bytes": image_result.get("size_bytes"),
                "captured_at": image_result.get("saved_at"),
                "image_url": get_image_url(image_result.get("relative_path"))
            }
    
    # Validate readings against tolerances and track entry methods
    validated_readings = []
    overall_pass = True
    entry_method_stats = {"manual": 0, "ai_ocr": 0, "ai_corrected": 0}
    
    for reading in execution.readings:
        param_id = reading.get("param_id")
        final_value = reading.get("final_value")
        entry_method = reading.get("entry_method", "manual")  # Default to manual
        
        # Track entry method stats
        if entry_method in entry_method_stats:
            entry_method_stats[entry_method] += 1
        
        # Find parameter spec
        param_spec = next((p for p in spec.get("parameters", []) if p.get("param_id") == param_id), None)
        
        tolerance_result = "pass"
        tolerance_limit = ""
        
        if param_spec and param_spec.get("tolerance"):
            tol = param_spec["tolerance"]
            tol_type = tol.get("type")
            
            if tol_type == "max":
                tolerance_limit = f"< {tol.get('value')} {param_spec.get('unit', '')}"
                if final_value is not None and final_value > tol.get("value"):
                    tolerance_result = "fail"
                    overall_pass = False
                elif tol.get("warning_threshold") and final_value is not None and final_value > tol.get("warning_threshold"):
                    tolerance_result = "warning"
            elif tol_type == "min":
                tolerance_limit = f"> {tol.get('value')} {param_spec.get('unit', '')}"
                if final_value is not None and final_value < tol.get("value"):
                    tolerance_result = "fail"
                    overall_pass = False
            elif tol_type == "range":
                tolerance_limit = f"{tol.get('min')} - {tol.get('max')} {param_spec.get('unit', '')}"
                if final_value is not None and (final_value < tol.get("min") or final_value > tol.get("max")):
                    tolerance_result = "fail"
                    overall_pass = False
        
        validated_readings.append({
            **reading,
            "entry_method": entry_method,
            "tolerance_result": tolerance_result,
            "tolerance_limit": tolerance_limit
        })
    
    execution_id = f"EXEC-{uuid.uuid4().hex[:12].upper()}"
    
    doc = {
        "execution_id": execution_id,
        "tenant_id": unit_tenant_id,
        "unit_id": execution.unit_id,
        "test_spec_id": execution.test_spec_id,
        "test_code": execution.test_code,
        "test_name": spec.get("test_name"),
        "captured_image": captured_image_info,
        "readings": validated_readings,
        "entry_method_stats": entry_method_stats,  # Track AI vs manual stats
        "equipment_used": execution.equipment_used,  # Equipment traceability
        "overall_result": "pass" if overall_pass else "fail",
        "failure_reason": None if overall_pass else "One or more parameters outside tolerance",
        "tested_by": user_info.get("user_id"),
        "tested_by_name": user_info.get("user_name"),
        "tested_at": datetime.now(timezone.utc),
        "review_status": "pending",
        "reviewed_by": None,
        "reviewed_at": None,
        "review_notes": None,
        "notes": execution.notes,
        "_sync": {
            "status": "synced",
            "created_offline": False,
            "synced_at": datetime.now(timezone.utc)
        },
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_test_executions.insert_one(doc)
    
    # Update unit
    update_ops = {
        "$addToSet": {"completed_tests": execution.test_code},
        "$pull": {"pending_tests": execution.test_code},
        "$set": {"updated_at": datetime.now(timezone.utc)}
    }
    
    # Check if all tests completed
    updated_unit = await db_production.prod_units.find_one_and_update(
        {"unit_id": execution.unit_id, "tenant_id": unit_tenant_id},
        update_ops,
        return_document=True
    )
    
    if updated_unit:
        # Determine new status
        if len(updated_unit.get("pending_tests", [])) == 0:
            # All tests done, check results
            all_executions = await db_production.prod_test_executions.find({
                "unit_id": execution.unit_id,
                "tenant_id": unit_tenant_id
            }).to_list(length=20)
            
            all_passed = all(e.get("overall_result") == "pass" for e in all_executions)
            new_status = "passed" if all_passed else "failed"
            
            await db_production.prod_units.update_one(
                {"unit_id": execution.unit_id, "tenant_id": unit_tenant_id},
                {"$set": {"test_status": new_status}}
            )
            
            # Update batch counts
            if new_status == "passed":
                await db_production.prod_batches.update_one(
                    {"batch_id": unit.get("batch_id"), "tenant_id": unit_tenant_id},
                    {"$inc": {"quantity_tested": 1, "quantity_passed": 1, "quantity_pending": -1}}
                )
            else:
                await db_production.prod_batches.update_one(
                    {"batch_id": unit.get("batch_id"), "tenant_id": unit_tenant_id},
                    {"$inc": {"quantity_tested": 1, "quantity_failed": 1, "quantity_pending": -1}}
                )
        else:
            # Still testing
            await db_production.prod_units.update_one(
                {"unit_id": execution.unit_id, "tenant_id": unit_tenant_id},
                {"$set": {"test_status": "testing"}}
            )
    
    return serialize_doc(doc)

@router.get("/tests/{execution_id}")
async def get_test_execution(request: Request, execution_id: str):
    """Get a specific test execution"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {"execution_id": execution_id, **tenant_filter}
    execution = await db_production.prod_test_executions.find_one(query)
    
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    return serialize_doc(execution)

@router.post("/tests/{execution_id}/review")
async def review_test_execution(request: Request, execution_id: str, review: TestReview):
    """QC review of a test execution - supports approve, reject, and override actions"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    user_role = user_info.get("user_role", "")
    
    valid_actions = ["approve", "reject", "override_pass", "override_fail"]
    if review.action not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action. Must be one of: {valid_actions}")
    
    # Override actions require supervisor or higher role
    if review.action in ["override_pass", "override_fail"]:
        if user_role not in ["prod_supervisor", "prod_manager", "admin", "master"]:
            raise HTTPException(status_code=403, detail="Override actions require Supervisor or Manager role")
        if not review.override_justification:
            raise HTTPException(status_code=400, detail="Override justification is required")
    
    execution = await db_production.prod_test_executions.find_one({
        "execution_id": execution_id,
        "tenant_id": tenant_id
    })
    
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    # Determine new status and result
    if review.action == "approve":
        new_review_status = "approved"
        new_result = execution.get("overall_result")  # Keep original result
    elif review.action == "reject":
        new_review_status = "rejected"
        new_result = execution.get("overall_result")
    elif review.action == "override_pass":
        new_review_status = "approved_override"
        new_result = "pass"
    elif review.action == "override_fail":
        new_review_status = "rejected_override"
        new_result = "fail"
    
    update_data = {
        "review_status": new_review_status,
        "overall_result": new_result,
        "reviewed_by": user_info.get("user_id"),
        "reviewed_by_name": user_info.get("user_name"),
        "reviewed_at": datetime.now(timezone.utc),
        "review_notes": review.notes,
        "override_justification": review.override_justification,
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_test_executions.update_one(
        {"execution_id": execution_id, "tenant_id": tenant_id},
        {"$set": update_data}
    )
    
    # Create audit log for review action
    await create_audit_log(
        user_id=user_info.get("user_id"),
        user_name=user_info.get("user_name"),
        user_role=user_role,
        entity_type="test_execution",
        entity_id=execution_id,
        entity_name=f"{execution.get('test_code')} - {execution.get('unit_id')}",
        company_id=tenant_id,
        action=f"REVIEW_{review.action.upper()}",
        summary=f"Test {review.action}: {execution.get('test_code')} for unit {execution.get('unit_id')}",
        details={
            "original_result": execution.get("overall_result"),
            "new_result": new_result,
            "notes": review.notes,
            "override_justification": review.override_justification
        }
    )
    
    return {
        "message": f"Test execution {review.action}",
        "execution_id": execution_id,
        "new_status": new_review_status,
        "new_result": new_result
    }

@router.put("/tests/{execution_id}")
async def update_test_execution(request: Request, execution_id: str, update: TestExecutionUpdate):
    """Update/edit a completed test execution - requires approval"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    user_role = user_info.get("user_role", "")
    
    execution = await db_production.prod_test_executions.find_one({
        "execution_id": execution_id,
        "tenant_id": tenant_id
    })
    
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    # Store edit history
    edit_history = execution.get("edit_history", [])
    edit_history.append({
        "edited_at": datetime.now(timezone.utc).isoformat(),
        "edited_by": user_info.get("user_id"),
        "edited_by_name": user_info.get("user_name"),
        "edit_reason": update.edit_reason,
        "previous_readings": execution.get("readings"),
        "previous_notes": execution.get("notes")
    })
    
    # Validate readings against tolerances (same logic as create)
    spec = await db_production.prod_test_specs.find_one({
        "test_spec_id": execution.get("test_spec_id"),
        "tenant_id": tenant_id
    })
    
    validated_readings = []
    overall_pass = True
    
    for reading in update.readings:
        param_id = reading.get("param_id")
        final_value = reading.get("final_value")
        
        param_spec = next((p for p in spec.get("parameters", []) if p.get("param_id") == param_id), None) if spec else None
        
        tolerance_result = "pass"
        tolerance_limit = ""
        
        if param_spec and param_spec.get("tolerance"):
            tol = param_spec["tolerance"]
            tol_type = tol.get("type")
            
            if tol_type == "max":
                tolerance_limit = f"< {tol.get('value')} {param_spec.get('unit', '')}"
                if final_value > tol.get("value"):
                    tolerance_result = "fail"
                    overall_pass = False
            elif tol_type == "min":
                tolerance_limit = f"> {tol.get('value')} {param_spec.get('unit', '')}"
                if final_value < tol.get("value"):
                    tolerance_result = "fail"
                    overall_pass = False
            elif tol_type == "range":
                tolerance_limit = f"{tol.get('min')} - {tol.get('max')} {param_spec.get('unit', '')}"
                if final_value < tol.get("min") or final_value > tol.get("max"):
                    tolerance_result = "fail"
                    overall_pass = False
        
        validated_readings.append({
            **reading,
            "tolerance_result": tolerance_result,
            "tolerance_limit": tolerance_limit
        })
    
    update_data = {
        "readings": validated_readings,
        "notes": update.notes,
        "overall_result": "pass" if overall_pass else "fail",
        "review_status": "pending_re_review",  # Requires re-review after edit
        "edit_history": edit_history,
        "last_edited_at": datetime.now(timezone.utc),
        "last_edited_by": user_info.get("user_id"),
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db_production.prod_test_executions.update_one(
        {"execution_id": execution_id, "tenant_id": tenant_id},
        {"$set": update_data}
    )
    
    # Audit log
    await create_audit_log(
        user_id=user_info.get("user_id"),
        user_name=user_info.get("user_name"),
        user_role=user_role,
        entity_type="test_execution",
        entity_id=execution_id,
        entity_name=f"{execution.get('test_code')} - {execution.get('unit_id')}",
        company_id=tenant_id,
        action="EDIT_TEST_EXECUTION",
        summary=f"Edited test {execution.get('test_code')} for unit {execution.get('unit_id')}: {update.edit_reason}",
        details={"edit_reason": update.edit_reason}
    )
    
    return {
        "message": "Test execution updated - pending re-review",
        "execution_id": execution_id,
        "new_result": "pass" if overall_pass else "fail"
    }

# ============= WORKFLOW SETTINGS ENDPOINTS =============

@router.get("/settings/workflow")
async def get_workflow_settings(request: Request):
    """Get workflow settings for tenant"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    settings = await db_production.prod_workflow_settings.find_one({"tenant_id": tenant_id})
    
    if not settings:
        # Return defaults
        return {
            "tenant_id": tenant_id,
            "require_supervisor_approval": True,
            "supervisor_override_tolerance_percent": 10.0,
            "manager_override_tolerance_percent": 25.0,
            "track_submitted_by": True,
            "auto_approve_pass_results": False
        }
    
    return serialize_doc(settings)

@router.put("/settings/workflow")
async def update_workflow_settings(request: Request, settings: WorkflowSettingsUpdate):
    """Update workflow settings - Admin/Manager only"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    user_role = user_info.get("user_role", "")
    
    if user_role not in ["prod_manager", "admin", "master"]:
        raise HTTPException(status_code=403, detail="Only Managers or Admins can update workflow settings")
    
    settings_doc = {
        "tenant_id": tenant_id,
        "require_supervisor_approval": settings.require_supervisor_approval,
        "supervisor_override_tolerance_percent": settings.supervisor_override_tolerance_percent,
        "manager_override_tolerance_percent": settings.manager_override_tolerance_percent,
        "track_submitted_by": settings.track_submitted_by,
        "updated_at": datetime.now(timezone.utc),
        "updated_by": user_info.get("user_id")
    }
    
    await db_production.prod_workflow_settings.update_one(
        {"tenant_id": tenant_id},
        {"$set": settings_doc},
        upsert=True
    )
    
    return {"message": "Workflow settings updated", "settings": settings_doc}

# ============= SERIAL NUMBER OCR ENDPOINT =============

@router.post("/ocr/identify-serial")
async def identify_serial_from_image(request: Request, ocr_request: SerialOCRRequest):
    """
    Identify production unit serial number from an image of the label/plate.
    Returns matching unit if found.
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Use Gemini Vision to extract serial number
    from services.meter_ocr import EMERGENT_LLM_KEY
    from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContent
    
    if not EMERGENT_LLM_KEY:
        return {"success": False, "error": "OCR service not configured"}
    
    try:
        # System prompt for serial number extraction
        serial_ocr_prompt = """You are an expert at reading serial numbers, part numbers, and identification labels from industrial equipment.

Your task is to analyze the image and extract any visible serial numbers, model numbers, or identification codes.

Look for:
- Serial number labels or plates
- Alphanumeric codes (may include special characters like -, /, etc.)
- Model numbers, batch numbers, or lot numbers
- Any printed or embossed identification text

Return ONLY a JSON response in this format:
{
  "success": true/false,
  "serial_numbers": ["SN-001", "SN-002"],  // List of all serial numbers found
  "primary_serial": "SN-001",  // The most prominent/likely main serial number
  "confidence": "high/medium/low",
  "notes": "any observations"
}

If no serial number is found, return success: false with an appropriate error message."""

        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"serial_ocr_{uuid.uuid4().hex[:8]}",
            system_message=serial_ocr_prompt
        ).with_model("gemini", "gemini-2.5-flash")
        
        # Determine content type
        content_type = "image/jpeg"
        image_b64 = ocr_request.image_base64
        if image_b64.startswith('/9j/'):
            content_type = "image/jpeg"
        elif image_b64.startswith('iVBORw'):
            content_type = "image/png"
        
        file_content = FileContent(
            content_type=content_type,
            file_content_base64=image_b64
        )
        
        user_message = UserMessage(
            text="Extract the serial number(s) from this label/plate image.",
            file_contents=[file_content]
        )
        
        response = await chat.send_message(user_message)
        
        # Parse response
        import json
        import re
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            result = json.loads(json_match.group())
            
            if result.get("success") and result.get("primary_serial"):
                # Try to find matching unit
                serial = result["primary_serial"]
                
                # Search for unit with this serial (partial match)
                unit = await db_production.prod_units.find_one({
                    "tenant_id": tenant_id,
                    "unit_id": {"$regex": serial, "$options": "i"}
                })
                
                if unit:
                    result["matched_unit"] = serialize_doc(unit)
                    result["match_found"] = True
                else:
                    # Try looser search
                    units = await db_production.prod_units.find({
                        "tenant_id": tenant_id
                    }).to_list(length=500)
                    
                    # Find best match
                    for u in units:
                        if serial.lower() in u.get("unit_id", "").lower():
                            result["matched_unit"] = serialize_doc(u)
                            result["match_found"] = True
                            break
                    
                    if "matched_unit" not in result:
                        result["match_found"] = False
                        result["suggested_units"] = []
                        # Suggest similar units
                        for u in units[:10]:  # Return first 10 as suggestions
                            result["suggested_units"].append({
                                "unit_id": u.get("unit_id"),
                                "product_name": u.get("product_name"),
                                "test_status": u.get("test_status")
                            })
            
            return result
        
        return {"success": False, "error": "Could not parse OCR response"}
        
    except Exception as e:
        logger.error(f"Serial OCR error: {str(e)}")
        return {"success": False, "error": f"OCR processing error: {str(e)}"}

# ============= FAILURE ANALYSIS ENDPOINTS =============

@router.get("/analytics/failures")
async def get_failure_analysis(
    request: Request,
    test_code: Optional[str] = None,
    product_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    days: int = 30
):
    """Get failure analysis data for supervisors/managers"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    user_role = user_info.get("user_role", "")
    
    # Only supervisors and above can access failure analysis
    if user_role not in ["prod_supervisor", "prod_manager", "admin", "master"]:
        raise HTTPException(status_code=403, detail="Access denied. Supervisor role or higher required.")
    
    # Calculate date range
    from_date = datetime.now(timezone.utc) - timedelta(days=days)
    
    query = {
        "tenant_id": tenant_id,
        "overall_result": "fail",
        "tested_at": {"$gte": from_date}
    }
    
    if test_code:
        query["test_code"] = test_code
    if batch_id:
        query["batch_id"] = batch_id
    
    # Get failed tests
    failures = await db_production.prod_test_executions.find(query).sort("tested_at", -1).to_list(length=500)
    
    # Aggregate by test code
    failure_by_test = {}
    failure_by_product = {}
    failure_by_operator = {}
    
    for f in failures:
        # By test
        tc = f.get("test_code", "Unknown")
        if tc not in failure_by_test:
            failure_by_test[tc] = {"count": 0, "test_name": f.get("test_name", tc)}
        failure_by_test[tc]["count"] += 1
        
        # By product (from unit)
        unit = await db_production.prod_units.find_one({"unit_id": f.get("unit_id"), "tenant_id": tenant_id})
        if unit:
            pn = unit.get("product_name", "Unknown")
            if pn not in failure_by_product:
                failure_by_product[pn] = 0
            failure_by_product[pn] += 1
        
        # By operator
        op = f.get("tested_by_name", "Unknown")
        if op not in failure_by_operator:
            failure_by_operator[op] = 0
        failure_by_operator[op] += 1
    
    return {
        "total_failures": len(failures),
        "period_days": days,
        "failure_by_test": failure_by_test,
        "failure_by_product": failure_by_product,
        "failure_by_operator": failure_by_operator,
        "recent_failures": serialize_doc(failures[:20])
    }

# ============= IMAGE SERVING ENDPOINT =============

@router.get("/images/{file_path:path}")
async def serve_test_image(request: Request, file_path: str):
    """Serve a stored test image"""
    user_info = get_user_from_headers(request)
    
    # Construct full path
    full_path = UPLOAD_DIR / file_path
    
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    
    # Security: Ensure path is within upload directory
    try:
        full_path.resolve().relative_to(UPLOAD_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return FileResponse(
        path=str(full_path),
        media_type="image/jpeg",
        filename=full_path.name
    )

# ============= AI EFFICIENCY ANALYTICS (Manager+ only) =============

@router.get("/analytics/ai-efficiency")
async def get_ai_efficiency_metrics(
    request: Request,
    days: int = 30,
    test_code: Optional[str] = None
):
    """
    Get AI OCR efficiency metrics - Manager and above only.
    Shows accuracy rate, correction rate, and usage trends.
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    user_role = user_info.get("user_role", "")
    
    # Role check - Manager and above only
    if user_role not in ["prod_manager", "admin", "master"]:
        raise HTTPException(
            status_code=403, 
            detail="Access denied. Manager role or higher required."
        )
    
    # Calculate date range
    from_date = datetime.now(timezone.utc) - timedelta(days=days)
    
    query = {
        "tenant_id": tenant_id,
        "tested_at": {"$gte": from_date}
    }
    
    if test_code:
        query["test_code"] = test_code
    
    # Get test executions with entry method stats
    executions = await db_production.prod_test_executions.find(query).to_list(length=5000)
    
    # Aggregate stats
    total_readings = 0
    manual_entries = 0
    ai_ocr_entries = 0
    ai_corrected_entries = 0
    tests_with_images = 0
    tests_with_ai = 0
    
    daily_stats = {}
    test_code_stats = {}
    operator_stats = {}
    
    for exec in executions:
        stats = exec.get("entry_method_stats", {})
        manual = stats.get("manual", 0)
        ai_ocr = stats.get("ai_ocr", 0)
        ai_corrected = stats.get("ai_corrected", 0)
        
        total_readings += manual + ai_ocr + ai_corrected
        manual_entries += manual
        ai_ocr_entries += ai_ocr
        ai_corrected_entries += ai_corrected
        
        if exec.get("captured_image"):
            tests_with_images += 1
        
        if ai_ocr > 0 or ai_corrected > 0:
            tests_with_ai += 1
        
        # Daily aggregation
        test_date = exec.get("tested_at")
        if test_date:
            day_key = test_date.strftime("%Y-%m-%d")
            if day_key not in daily_stats:
                daily_stats[day_key] = {"manual": 0, "ai_ocr": 0, "ai_corrected": 0, "total_tests": 0}
            daily_stats[day_key]["manual"] += manual
            daily_stats[day_key]["ai_ocr"] += ai_ocr
            daily_stats[day_key]["ai_corrected"] += ai_corrected
            daily_stats[day_key]["total_tests"] += 1
        
        # By test code
        tc = exec.get("test_code", "Unknown")
        if tc not in test_code_stats:
            test_code_stats[tc] = {"manual": 0, "ai_ocr": 0, "ai_corrected": 0}
        test_code_stats[tc]["manual"] += manual
        test_code_stats[tc]["ai_ocr"] += ai_ocr
        test_code_stats[tc]["ai_corrected"] += ai_corrected
        
        # By operator
        op = exec.get("tested_by_name", "Unknown")
        if op not in operator_stats:
            operator_stats[op] = {"manual": 0, "ai_ocr": 0, "ai_corrected": 0, "tests": 0}
        operator_stats[op]["manual"] += manual
        operator_stats[op]["ai_ocr"] += ai_ocr
        operator_stats[op]["ai_corrected"] += ai_corrected
        operator_stats[op]["tests"] += 1
    
    # Calculate percentages
    ai_total = ai_ocr_entries + ai_corrected_entries
    ai_accuracy_rate = (ai_ocr_entries / ai_total * 100) if ai_total > 0 else 0
    ai_correction_rate = (ai_corrected_entries / ai_total * 100) if ai_total > 0 else 0
    ai_usage_rate = (ai_total / total_readings * 100) if total_readings > 0 else 0
    image_capture_rate = (tests_with_images / len(executions) * 100) if len(executions) > 0 else 0
    
    return {
        "period_days": days,
        "total_tests": len(executions),
        "total_readings": total_readings,
        
        "summary": {
            "manual_entries": manual_entries,
            "ai_ocr_entries": ai_ocr_entries,
            "ai_corrected_entries": ai_corrected_entries,
            "tests_with_images": tests_with_images,
            "tests_using_ai": tests_with_ai
        },
        
        "efficiency_metrics": {
            "ai_accuracy_rate": round(ai_accuracy_rate, 1),  # % of AI entries not corrected
            "ai_correction_rate": round(ai_correction_rate, 1),  # % of AI entries that needed correction
            "ai_usage_rate": round(ai_usage_rate, 1),  # % of readings entered via AI
            "image_capture_rate": round(image_capture_rate, 1)  # % of tests with captured images
        },
        
        "daily_trend": [
            {"date": k, **v} for k, v in sorted(daily_stats.items())
        ],
        
        "by_test_code": [
            {"test_code": k, **v} for k, v in test_code_stats.items()
        ],
        
        "by_operator": [
            {"operator": k, **v} for k, v in operator_stats.items()
        ]
    }


# ============= CERTIFICATE ENDPOINTS =============

@router.get("/certificates")
async def get_certificates(
    request: Request,
    batch_id: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get certificates"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    query = {"tenant_id": tenant_id}
    if batch_id:
        query["batch_id"] = batch_id
    if status:
        query["status"] = status
    
    certs = await db_production.prod_certificates.find(query).sort("created_at", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db_production.prod_certificates.count_documents(query)
    
    return {
        "certificates": serialize_doc(certs),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.post("/certificates")
async def generate_certificate(request: Request, cert_data: CertificateCreate):
    """Generate a test certificate for a unit"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Get unit
    unit = await db_production.prod_units.find_one({
        "unit_id": cert_data.unit_id,
        "tenant_id": tenant_id
    })
    
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    if unit.get("test_status") != "passed":
        raise HTTPException(status_code=400, detail="Unit has not passed all tests")
    
    if unit.get("certificate_id"):
        raise HTTPException(status_code=400, detail="Certificate already exists for this unit")
    
    # Get batch
    batch = await db_production.prod_batches.find_one({
        "batch_id": unit.get("batch_id"),
        "tenant_id": tenant_id
    })
    
    # Get all test executions
    executions = await db_production.prod_test_executions.find({
        "unit_id": cert_data.unit_id,
        "tenant_id": tenant_id
    }).to_list(length=20)
    
    # Build test summary
    test_summary = []
    for exec in executions:
        # Get primary reading value
        readings = exec.get("readings", [])
        value_str = ""
        if readings:
            primary = readings[0]
            value_str = f"{primary.get('final_value')} {primary.get('unit', '')}"
            if len(readings) > 1:
                value_str += f" (+{len(readings)-1} more)"
        
        test_summary.append({
            "test_code": exec.get("test_code"),
            "test_name": exec.get("test_name"),
            "result": exec.get("overall_result", "").upper(),
            "value": value_str,
            "limit": readings[0].get("tolerance_limit", "") if readings else "",
            "tested_at": exec.get("tested_at"),
            "tested_by": exec.get("tested_by_name")
        })
    
    # Generate certificate ID and number
    cert_id = f"CERT-{uuid.uuid4().hex[:12].upper()}"
    cert_number = f"DMS/{datetime.now().year}/TC/{uuid.uuid4().hex[:6].upper()}"
    verification_code = uuid.uuid4().hex[:8].upper()
    
    doc = {
        "certificate_id": cert_id,
        "certificate_number": cert_number,
        "tenant_id": tenant_id,
        "unit_id": cert_data.unit_id,
        "batch_id": unit.get("batch_id"),
        "product_id": unit.get("product_id"),
        "unit_details": {
            "serial_number": cert_data.unit_id,
            "product_name": unit.get("product_name"),
            "product_category": unit.get("product_category"),
            "attributes": unit.get("attributes", {}),
            "manufacturing_date": unit.get("manufacturing_date"),
            "customer_name": batch.get("customer_name") if batch else None,
            "order_reference": batch.get("order_reference") if batch else None
        },
        "test_summary": test_summary,
        "overall_verdict": "PASS",
        "approved_by": user_info.get("user_id"),
        "approved_by_name": user_info.get("user_name"),
        "approved_at": datetime.now(timezone.utc),
        "approval_notes": cert_data.approval_notes,
        "digital_signature": {
            "signed": True,
            "signer_id": user_info.get("user_id"),
            "signed_at": datetime.now(timezone.utc)
        },
        "pdf_url": None,  # Will be set when PDF is generated
        "qr_code_url": f"/verify/{cert_id}",
        "verification_code": verification_code,
        "status": "issued",
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id")
    }
    
    await db_production.prod_certificates.insert_one(doc)
    
    # Update unit with certificate info
    await db_production.prod_units.update_one(
        {"unit_id": cert_data.unit_id, "tenant_id": tenant_id},
        {
            "$set": {
                "certificate_id": cert_id,
                "certificate_number": cert_number,
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )
    
    await create_audit_log(
        user_id=user_info.get("user_id"),
        user_name=user_info.get("user_name"),
        user_role=user_info.get("user_role"),
        entity_type="certificate",
        entity_id=cert_id,
        entity_name=cert_number,
        company_id=tenant_id,
        action="GENERATE_CERTIFICATE",
        summary=f"Generated certificate {cert_number} for {cert_data.unit_id}"
    )
    
    return serialize_doc(doc)

@router.get("/certificates/{cert_id}")
async def get_certificate(request: Request, cert_id: str):
    """Get certificate details"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    cert = await db_production.prod_certificates.find_one({
        "certificate_id": cert_id,
        "tenant_id": tenant_id
    })
    
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    
    return serialize_doc(cert)

@router.get("/certificates/verify/{verification_code}")
async def verify_certificate(verification_code: str):
    """Public endpoint to verify a certificate"""
    cert = await db_production.prod_certificates.find_one({
        "verification_code": verification_code,
        "status": "issued"
    })
    
    if not cert:
        return {"valid": False, "message": "Certificate not found or revoked"}
    
    return {
        "valid": True,
        "certificate_number": cert.get("certificate_number"),
        "unit_id": cert.get("unit_id"),
        "product_name": cert.get("unit_details", {}).get("product_name"),
        "overall_verdict": cert.get("overall_verdict"),
        "issued_at": cert.get("created_at").isoformat() if cert.get("created_at") else None,
        "approved_by": cert.get("approved_by_name")
    }

# ============= DASHBOARD ENDPOINTS =============

@router.get("/dashboard/summary")
async def get_dashboard_summary(request: Request):
    """Get production dashboard summary"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Today's stats
    today_tested = await db_production.prod_test_executions.count_documents({
        **tenant_filter,
        "tested_at": {"$gte": today}
    })
    
    today_passed = await db_production.prod_test_executions.count_documents({
        **tenant_filter,
        "tested_at": {"$gte": today},
        "overall_result": "pass"
    })
    
    today_failed = await db_production.prod_test_executions.count_documents({
        **tenant_filter,
        "tested_at": {"$gte": today},
        "overall_result": "fail"
    })
    
    pending_review = await db_production.prod_test_executions.count_documents({
        **tenant_filter,
        "review_status": "pending"
    })
    
    # Certificates today
    certs_today = await db_production.prod_certificates.count_documents({
        **tenant_filter,
        "created_at": {"$gte": today}
    })
    
    # Active batches
    active_batches = await db_production.prod_batches.count_documents({
        **tenant_filter,
        "status": "in_progress"
    })
    
    # Units pending testing
    units_pending = await db_production.prod_units.count_documents({
        **tenant_filter,
        "test_status": {"$in": ["pending", "testing"]}
    })
    
    return {
        "today": {
            "tests_executed": today_tested,
            "tests_passed": today_passed,
            "tests_failed": today_failed,
            "pass_rate": round(today_passed / today_tested * 100, 1) if today_tested > 0 else 0,
            "certificates_generated": certs_today
        },
        "pending": {
            "review": pending_review,
            "testing": units_pending
        },
        "active_batches": active_batches,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@router.get("/dashboard/operators")
async def get_operator_stats(request: Request):
    """Get operator performance stats"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    
    match_query = {**tenant_filter, "tested_at": {"$gte": today}}
    
    pipeline = [
        {"$match": match_query},
        {"$group": {
            "_id": "$tested_by_name",
            "tests_count": {"$sum": 1},
            "passed": {"$sum": {"$cond": [{"$eq": ["$overall_result", "pass"]}, 1, 0]}},
            "failed": {"$sum": {"$cond": [{"$eq": ["$overall_result", "fail"]}, 1, 0]}}
        }},
        {"$sort": {"tests_count": -1}}
    ]
    
    results = await db_production.prod_test_executions.aggregate(pipeline).to_list(length=20)
    
    return {
        "operators": [
            {
                "name": r["_id"],
                "tests_count": r["tests_count"],
                "passed": r["passed"],
                "failed": r["failed"],
                "pass_rate": round(r["passed"] / r["tests_count"] * 100, 1) if r["tests_count"] > 0 else 0
            }
            for r in results if r["_id"]
        ]
    }

@router.get("/dashboard/by-category")
async def get_stats_by_category(request: Request):
    """Get stats grouped by product category"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    pipeline = [
        {"$match": tenant_filter},
        {"$group": {
            "_id": "$product_category",
            "total_units": {"$sum": 1},
            "passed": {"$sum": {"$cond": [{"$eq": ["$test_status", "passed"]}, 1, 0]}},
            "failed": {"$sum": {"$cond": [{"$eq": ["$test_status", "failed"]}, 1, 0]}},
            "pending": {"$sum": {"$cond": [{"$in": ["$test_status", ["pending", "testing"]]}, 1, 0]}}
        }}
    ]
    
    results = await db_production.prod_units.aggregate(pipeline).to_list(length=10)
    
    return {
        "categories": [
            {
                "category": r["_id"],
                "total_units": r["total_units"],
                "passed": r["passed"],
                "failed": r["failed"],
                "pending": r["pending"]
            }
            for r in results if r["_id"]
        ]
    }


# ============= OCR ENDPOINTS =============

class OCRExtractRequest(BaseModel):
    image_base64: str
    test_spec_id: Optional[str] = None
    context: Optional[str] = None

@router.post("/ocr/extract-reading")
async def extract_reading_from_image(request: Request, ocr_request: OCRExtractRequest):
    """
    Extract meter readings from an uploaded image using Gemini Vision AI.
    
    Expects a base64-encoded image. Optionally provide test_spec_id to get
    readings matched to expected parameters.
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Get expected parameters if test_spec_id provided
    expected_params = None
    if ocr_request.test_spec_id:
        spec = await db_production.prod_test_specs.find_one({
            "test_spec_id": ocr_request.test_spec_id,
            "tenant_id": tenant_id
        })
        if spec:
            expected_params = spec.get("parameters", [])
    
    # Call OCR service
    result = await extract_meter_reading(
        image_base64=ocr_request.image_base64,
        expected_parameters=expected_params,
        context=ocr_request.context
    )
    
    # If we have expected parameters, try to match readings
    if result.get("success") and expected_params and result.get("readings"):
        matched = await match_readings_to_parameters(
            readings=result["readings"],
            parameters=expected_params
        )
        result["matched_parameters"] = matched
    
    # Log the OCR attempt
    logger.info(f"OCR extraction for tenant {tenant_id}: success={result.get('success')}, readings={len(result.get('readings', []))}")
    
    return result



# ============= TEST EQUIPMENT MANAGEMENT =============

# Pre-configured equipment categories
EQUIPMENT_CATEGORIES = [
    "HV Tester",
    "Megger",
    "PD Analyzer",
    "Tan Delta Tester",
    "Transformer Ratio Tester",
    "Winding Resistance Tester",
    "Oil Test Kit",
    "Multimeter",
    "Oscilloscope",
    "Power Analyzer",
    "Temperature Recorder",
    "Humidity Meter",
    "Other"
]

# Equipment status options
EQUIPMENT_STATUS = ["active", "under_calibration", "out_of_service", "retired"]

# Pydantic models for Equipment
class EquipmentCreate(BaseModel):
    name: str
    model: str
    serial_number: str
    manufacturer: Optional[str] = None
    category: str
    purchase_date: Optional[str] = None
    location: Optional[str] = None
    status: str = "active"
    notes: Optional[str] = None

class EquipmentUpdate(BaseModel):
    name: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    manufacturer: Optional[str] = None
    category: Optional[str] = None
    purchase_date: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None

class CalibrationCreate(BaseModel):
    calibration_date: str
    due_date: str
    agency_name: str
    certificate_number: str
    result: str = "pass"  # pass, fail
    notes: Optional[str] = None

class SpotCheckConfigCreate(BaseModel):
    equipment_category: str
    frequency_days: int = 7
    checklist_items: List[str] = []
    is_active: bool = True

class SpotCheckEntryCreate(BaseModel):
    checklist_results: Dict[str, bool] = {}
    notes: Optional[str] = None
    result: str = "pass"  # pass, fail

class EquipmentAssignmentCreate(BaseModel):
    assignment_type: str  # "operator" or "batch"
    target_id: str  # operator user_id or batch_id
    equipment_ids: List[str]


@router.get("/equipment/categories")
async def get_equipment_categories():
    """Get list of equipment categories"""
    return {"categories": EQUIPMENT_CATEGORIES, "statuses": EQUIPMENT_STATUS}


@router.get("/equipment")
async def get_equipment_list(
    request: Request,
    status: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None
):
    """Get all equipment for the company"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    if not company_id:
        raise HTTPException(status_code=400, detail="Company ID required")
    
    # Build query
    query = {"company_id": company_id}
    if status:
        query["status"] = status
    if category:
        query["category"] = category
    
    equipment_list = await db_production.test_equipment.find(query, {"_id": 0}).to_list(length=500)
    
    # Search filter
    if search:
        search_lower = search.lower()
        equipment_list = [
            eq for eq in equipment_list 
            if search_lower in eq.get("name", "").lower() 
            or search_lower in eq.get("serial_number", "").lower()
            or search_lower in eq.get("model", "").lower()
        ]
    
    # Get latest calibration for each equipment
    for eq in equipment_list:
        latest_cal = await db_production.equipment_calibrations.find_one(
            {"equipment_id": eq["equipment_id"]},
            {"_id": 0},
            sort=[("calibration_date", -1)]
        )
        eq["latest_calibration"] = latest_cal
        
        # Calculate calibration status
        if latest_cal and latest_cal.get("due_date"):
            due_date_str = latest_cal["due_date"]
            # Handle both ISO format with and without timezone
            try:
                if "T" in due_date_str:
                    due_date = datetime.fromisoformat(due_date_str.replace("Z", "+00:00"))
                else:
                    # Date only format
                    due_date = datetime.strptime(due_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                
                # Ensure timezone-aware
                if due_date.tzinfo is None:
                    due_date = due_date.replace(tzinfo=timezone.utc)
                    
                now = datetime.now(timezone.utc)
                days_until_due = (due_date - now).days
                
                if days_until_due < 0:
                    eq["calibration_status"] = "expired"
                elif days_until_due <= 30:
                    eq["calibration_status"] = "expiring_soon"
                else:
                    eq["calibration_status"] = "valid"
            except Exception as e:
                print(f"Error parsing due_date: {e}")
                eq["calibration_status"] = "no_calibration"
        else:
            eq["calibration_status"] = "no_calibration"
    
    return {"equipment": equipment_list, "total": len(equipment_list)}


@router.post("/equipment")
async def create_equipment(request: Request, equipment: EquipmentCreate):
    """Create new equipment"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    if not company_id:
        raise HTTPException(status_code=400, detail="Company ID required")
    
    # Check for duplicate serial number
    existing = await db_production.test_equipment.find_one({
        "company_id": company_id,
        "serial_number": equipment.serial_number
    })
    if existing:
        raise HTTPException(status_code=400, detail="Equipment with this serial number already exists")
    
    equipment_id = f"EQ-{uuid.uuid4().hex[:8].upper()}"
    
    equipment_doc = {
        "equipment_id": equipment_id,
        "company_id": company_id,
        "name": equipment.name,
        "model": equipment.model,
        "serial_number": equipment.serial_number,
        "manufacturer": equipment.manufacturer,
        "category": equipment.category,
        "purchase_date": equipment.purchase_date,
        "location": equipment.location,
        "status": equipment.status,
        "notes": equipment.notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "created_by": user.get("user_id")
    }
    
    await db_production.test_equipment.insert_one(equipment_doc)
    
    # Remove MongoDB _id before returning
    equipment_doc.pop("_id", None)
    
    return {"message": "Equipment created successfully", "equipment": equipment_doc}


@router.get("/equipment/{equipment_id}")
async def get_equipment_details(request: Request, equipment_id: str):
    """Get equipment details with calibration and spot check history"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    equipment = await db_production.test_equipment.find_one(
        {"equipment_id": equipment_id, "company_id": company_id},
        {"_id": 0}
    )
    
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Get calibration history
    calibrations = await db_production.equipment_calibrations.find(
        {"equipment_id": equipment_id},
        {"_id": 0}
    ).sort("calibration_date", -1).to_list(length=50)
    
    # Get spot check history
    spot_checks = await db_production.equipment_spot_checks.find(
        {"equipment_id": equipment_id},
        {"_id": 0}
    ).sort("check_date", -1).to_list(length=50)
    
    # Get assignments
    assignments = await db_production.equipment_assignments.find(
        {"equipment_ids": equipment_id, "company_id": company_id},
        {"_id": 0}
    ).to_list(length=50)
    
    return {
        "equipment": equipment,
        "calibrations": calibrations,
        "spot_checks": spot_checks,
        "assignments": assignments
    }


@router.put("/equipment/{equipment_id}")
async def update_equipment(request: Request, equipment_id: str, equipment: EquipmentUpdate):
    """Update equipment details"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    existing = await db_production.test_equipment.find_one({
        "equipment_id": equipment_id,
        "company_id": company_id
    })
    
    if not existing:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    update_data = {k: v for k, v in equipment.dict().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db_production.test_equipment.update_one(
        {"equipment_id": equipment_id},
        {"$set": update_data}
    )
    
    updated = await db_production.test_equipment.find_one(
        {"equipment_id": equipment_id},
        {"_id": 0}
    )
    
    return {"message": "Equipment updated successfully", "equipment": updated}


@router.delete("/equipment/{equipment_id}")
async def delete_equipment(request: Request, equipment_id: str):
    """Delete equipment (soft delete by setting status to retired)"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    result = await db_production.test_equipment.update_one(
        {"equipment_id": equipment_id, "company_id": company_id},
        {"$set": {"status": "retired", "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    return {"message": "Equipment retired successfully"}


# ============= CALIBRATION ENDPOINTS =============

@router.get("/equipment/{equipment_id}/calibrations")
async def get_calibrations(request: Request, equipment_id: str):
    """Get calibration history for equipment"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Verify equipment belongs to company
    equipment = await db_production.test_equipment.find_one({
        "equipment_id": equipment_id,
        "company_id": company_id
    })
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    calibrations = await db_production.equipment_calibrations.find(
        {"equipment_id": equipment_id},
        {"_id": 0}
    ).sort("calibration_date", -1).to_list(length=100)
    
    return {"calibrations": calibrations}


@router.post("/equipment/{equipment_id}/calibrations")
async def add_calibration(request: Request, equipment_id: str, calibration: CalibrationCreate):
    """Add calibration record for equipment"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Verify equipment belongs to company
    equipment = await db_production.test_equipment.find_one({
        "equipment_id": equipment_id,
        "company_id": company_id
    })
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    calibration_id = f"CAL-{uuid.uuid4().hex[:8].upper()}"
    
    calibration_doc = {
        "calibration_id": calibration_id,
        "equipment_id": equipment_id,
        "company_id": company_id,
        "calibration_date": calibration.calibration_date,
        "due_date": calibration.due_date,
        "agency_name": calibration.agency_name,
        "certificate_number": calibration.certificate_number,
        "certificate_url": None,  # Will be set when certificate is uploaded
        "result": calibration.result,
        "notes": calibration.notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": user.get("user_id"),
        "created_by_name": user.get("user_name")
    }
    
    await db_production.equipment_calibrations.insert_one(calibration_doc)
    
    # Update equipment status if needed
    if calibration.result == "pass":
        await db_production.test_equipment.update_one(
            {"equipment_id": equipment_id},
            {"$set": {"status": "active", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
    
    calibration_doc.pop("_id", None)
    
    return {"message": "Calibration record added successfully", "calibration": calibration_doc}


@router.post("/equipment/{equipment_id}/calibrations/{calibration_id}/certificate")
async def upload_calibration_certificate(
    request: Request,
    equipment_id: str,
    calibration_id: str,
    file: UploadFile = File(...)
):
    """Upload calibration certificate PDF"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Verify calibration exists
    calibration = await db_production.equipment_calibrations.find_one({
        "calibration_id": calibration_id,
        "equipment_id": equipment_id,
        "company_id": company_id
    })
    if not calibration:
        raise HTTPException(status_code=404, detail="Calibration record not found")
    
    # Save file
    file_ext = file.filename.split(".")[-1] if "." in file.filename else "pdf"
    file_name = f"calibration_{calibration_id}.{file_ext}"
    file_path = Path(UPLOAD_DIR) / "calibrations" / company_id
    file_path.mkdir(parents=True, exist_ok=True)
    
    full_path = file_path / file_name
    
    content = await file.read()
    with open(full_path, "wb") as f:
        f.write(content)
    
    # Update calibration record with certificate URL
    certificate_url = f"/api/production/calibrations/files/{company_id}/{file_name}"
    
    await db_production.equipment_calibrations.update_one(
        {"calibration_id": calibration_id},
        {"$set": {"certificate_url": certificate_url}}
    )
    
    return {"message": "Certificate uploaded successfully", "certificate_url": certificate_url}


@router.get("/calibrations/files/{company_id}/{file_name}")
async def get_calibration_certificate(company_id: str, file_name: str):
    """Serve calibration certificate file"""
    file_path = Path(UPLOAD_DIR) / "calibrations" / company_id / file_name
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Certificate file not found")
    
    return FileResponse(file_path, media_type="application/pdf")


# ============= SPOT CHECK CONFIGURATION & ENTRIES =============

@router.get("/spot-check-configs")
async def get_spot_check_configs(request: Request):
    """Get spot check configurations for the company"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    configs = await db_production.spot_check_configs.find(
        {"company_id": company_id},
        {"_id": 0}
    ).to_list(length=100)
    
    return {"configs": configs}


@router.post("/spot-check-configs")
async def create_spot_check_config(request: Request, config: SpotCheckConfigCreate):
    """Create or update spot check configuration for equipment category"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    config_id = f"SCC-{uuid.uuid4().hex[:8].upper()}"
    
    # Upsert config for this category
    config_doc = {
        "config_id": config_id,
        "company_id": company_id,
        "equipment_category": config.equipment_category,
        "frequency_days": config.frequency_days,
        "checklist_items": config.checklist_items,
        "is_active": config.is_active,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "updated_by": user.get("user_id")
    }
    
    await db_production.spot_check_configs.update_one(
        {"company_id": company_id, "equipment_category": config.equipment_category},
        {"$set": config_doc},
        upsert=True
    )
    
    return {"message": "Spot check configuration saved", "config": config_doc}


@router.post("/equipment/{equipment_id}/spot-checks")
async def add_spot_check(request: Request, equipment_id: str, spot_check: SpotCheckEntryCreate):
    """Record a spot check for equipment"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Verify equipment
    equipment = await db_production.test_equipment.find_one({
        "equipment_id": equipment_id,
        "company_id": company_id
    })
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    spot_check_id = f"SC-{uuid.uuid4().hex[:8].upper()}"
    
    spot_check_doc = {
        "spot_check_id": spot_check_id,
        "equipment_id": equipment_id,
        "company_id": company_id,
        "check_date": datetime.now(timezone.utc).isoformat(),
        "performed_by": user.get("user_id"),
        "performed_by_name": user.get("user_name"),
        "checklist_results": spot_check.checklist_results,
        "result": spot_check.result,
        "notes": spot_check.notes
    }
    
    await db_production.equipment_spot_checks.insert_one(spot_check_doc)
    spot_check_doc.pop("_id", None)
    
    return {"message": "Spot check recorded", "spot_check": spot_check_doc}


# ============= EQUIPMENT ASSIGNMENT =============

@router.get("/equipment-assignments")
async def get_equipment_assignments(
    request: Request,
    assignment_type: Optional[str] = None,
    target_id: Optional[str] = None
):
    """Get equipment assignments"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    query = {"company_id": company_id}
    if assignment_type:
        query["assignment_type"] = assignment_type
    if target_id:
        query["target_id"] = target_id
    
    assignments = await db_production.equipment_assignments.find(query, {"_id": 0}).to_list(length=200)
    
    # Enrich with equipment details
    for assignment in assignments:
        equipment_details = []
        for eq_id in assignment.get("equipment_ids", []):
            eq = await db_production.test_equipment.find_one({"equipment_id": eq_id}, {"_id": 0})
            if eq:
                equipment_details.append(eq)
        assignment["equipment_details"] = equipment_details
    
    return {"assignments": assignments}


@router.post("/equipment-assignments")
async def create_equipment_assignment(request: Request, assignment: EquipmentAssignmentCreate):
    """Assign equipment to operator or batch"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    assignment_id = f"EA-{uuid.uuid4().hex[:8].upper()}"
    
    # Verify all equipment exists
    for eq_id in assignment.equipment_ids:
        eq = await db_production.test_equipment.find_one({
            "equipment_id": eq_id,
            "company_id": company_id
        })
        if not eq:
            raise HTTPException(status_code=400, detail=f"Equipment {eq_id} not found")
    
    assignment_doc = {
        "assignment_id": assignment_id,
        "company_id": company_id,
        "assignment_type": assignment.assignment_type,
        "target_id": assignment.target_id,
        "equipment_ids": assignment.equipment_ids,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": user.get("user_id")
    }
    
    # Upsert to replace existing assignment for same target
    await db_production.equipment_assignments.update_one(
        {
            "company_id": company_id,
            "assignment_type": assignment.assignment_type,
            "target_id": assignment.target_id
        },
        {"$set": assignment_doc},
        upsert=True
    )
    
    return {"message": "Equipment assigned successfully", "assignment": assignment_doc}


@router.delete("/equipment-assignments/{assignment_id}")
async def delete_equipment_assignment(request: Request, assignment_id: str):
    """Remove equipment assignment"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    result = await db_production.equipment_assignments.delete_one({
        "assignment_id": assignment_id,
        "company_id": company_id
    })
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    return {"message": "Assignment removed successfully"}


# ============= EQUIPMENT VALIDATION FOR TESTING =============

@router.get("/equipment/validate-for-test")
async def validate_equipment_for_test(
    request: Request,
    equipment_ids: str  # Comma-separated equipment IDs
):
    """Validate equipment can be used for testing (calibration not expired)"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    eq_ids = [eq_id.strip() for eq_id in equipment_ids.split(",")]
    
    validation_results = []
    all_valid = True
    
    for eq_id in eq_ids:
        equipment = await db_production.test_equipment.find_one({
            "equipment_id": eq_id,
            "company_id": company_id
        }, {"_id": 0})
        
        if not equipment:
            validation_results.append({
                "equipment_id": eq_id,
                "valid": False,
                "reason": "Equipment not found"
            })
            all_valid = False
            continue
        
        # Check status
        if equipment.get("status") != "active":
            validation_results.append({
                "equipment_id": eq_id,
                "equipment_name": equipment.get("name"),
                "valid": False,
                "reason": f"Equipment status is '{equipment.get('status')}'. Only active equipment can be used for testing."
            })
            all_valid = False
            continue
        
        # Check calibration
        latest_cal = await db_production.equipment_calibrations.find_one(
            {"equipment_id": eq_id},
            {"_id": 0},
            sort=[("calibration_date", -1)]
        )
        
        if not latest_cal:
            validation_results.append({
                "equipment_id": eq_id,
                "equipment_name": equipment.get("name"),
                "valid": False,
                "reason": f"No calibration record found for '{equipment.get('name')}'. Equipment must be calibrated before use."
            })
            all_valid = False
            continue
        
        # Check calibration expiry
        due_date = datetime.fromisoformat(latest_cal["due_date"].replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        
        if due_date < now:
            days_expired = (now - due_date).days
            validation_results.append({
                "equipment_id": eq_id,
                "equipment_name": equipment.get("name"),
                "valid": False,
                "reason": f"⚠️ CALIBRATION EXPIRED: '{equipment.get('name')}' (S/N: {equipment.get('serial_number')}) calibration expired on {latest_cal['due_date'][:10]} ({days_expired} days ago). Please select calibrated equipment or contact supervisor.",
                "calibration_due_date": latest_cal["due_date"],
                "days_expired": days_expired
            })
            all_valid = False
            continue
        
        # Valid
        days_until_due = (due_date - now).days
        validation_results.append({
            "equipment_id": eq_id,
            "equipment_name": equipment.get("name"),
            "serial_number": equipment.get("serial_number"),
            "valid": True,
            "calibration_due_date": latest_cal["due_date"],
            "days_until_due": days_until_due,
            "warning": f"Calibration expires in {days_until_due} days" if days_until_due <= 30 else None
        })
    
    return {
        "all_valid": all_valid,
        "validation_results": validation_results,
        "can_proceed": all_valid
    }


@router.get("/equipment/recommended")
async def get_recommended_equipment(
    request: Request,
    operator_id: Optional[str] = None,
    batch_id: Optional[str] = None
):
    """Get recommended equipment based on assignments"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Use current user if no operator specified
    if not operator_id:
        operator_id = user.get("user_id")
    
    recommended = []
    
    # Get operator assignment
    operator_assignment = await db_production.equipment_assignments.find_one({
        "company_id": company_id,
        "assignment_type": "operator",
        "target_id": operator_id
    }, {"_id": 0})
    
    if operator_assignment:
        for eq_id in operator_assignment.get("equipment_ids", []):
            eq = await db_production.test_equipment.find_one({"equipment_id": eq_id}, {"_id": 0})
            if eq:
                eq["assignment_source"] = "operator"
                recommended.append(eq)
    
    # Get batch assignment if batch_id provided
    if batch_id:
        batch_assignment = await db_production.equipment_assignments.find_one({
            "company_id": company_id,
            "assignment_type": "batch",
            "target_id": batch_id
        }, {"_id": 0})
        
        if batch_assignment:
            for eq_id in batch_assignment.get("equipment_ids", []):
                # Avoid duplicates
                if not any(r["equipment_id"] == eq_id for r in recommended):
                    eq = await db_production.test_equipment.find_one({"equipment_id": eq_id}, {"_id": 0})
                    if eq:
                        eq["assignment_source"] = "batch"
                        recommended.append(eq)
    
    # Add calibration status to each
    for eq in recommended:
        latest_cal = await db_production.equipment_calibrations.find_one(
            {"equipment_id": eq["equipment_id"]},
            {"_id": 0},
            sort=[("calibration_date", -1)]
        )
        eq["latest_calibration"] = latest_cal
        
        if latest_cal and latest_cal.get("due_date"):
            due_date = datetime.fromisoformat(latest_cal["due_date"].replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            days_until_due = (due_date - now).days
            
            if days_until_due < 0:
                eq["calibration_status"] = "expired"
            elif days_until_due <= 30:
                eq["calibration_status"] = "expiring_soon"
            else:
                eq["calibration_status"] = "valid"
        else:
            eq["calibration_status"] = "no_calibration"
    
    return {"recommended_equipment": recommended}


# ============= CALIBRATION EXPIRY ALERTS =============

@router.get("/equipment/expiring-calibrations")
async def get_expiring_calibrations(
    request: Request,
    days_ahead: int = 30
):
    """Get equipment with calibrations expiring soon (for alerts)"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Get all active equipment
    equipment_list = await db_production.test_equipment.find({
        "company_id": company_id,
        "status": "active"
    }, {"_id": 0}).to_list(length=500)
    
    expiring = []
    expired = []
    
    now = datetime.now(timezone.utc)
    threshold_date = now + timedelta(days=days_ahead)
    
    for eq in equipment_list:
        latest_cal = await db_production.equipment_calibrations.find_one(
            {"equipment_id": eq["equipment_id"]},
            {"_id": 0},
            sort=[("calibration_date", -1)]
        )
        
        if latest_cal and latest_cal.get("due_date"):
            due_date_str = latest_cal["due_date"]
            try:
                if "T" in due_date_str:
                    due_date = datetime.fromisoformat(due_date_str.replace("Z", "+00:00"))
                else:
                    due_date = datetime.strptime(due_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                
                if due_date.tzinfo is None:
                    due_date = due_date.replace(tzinfo=timezone.utc)
                    
                days_until_due = (due_date - now).days
                
                eq["latest_calibration"] = latest_cal
                eq["days_until_due"] = days_until_due
                
                if due_date < now:
                    eq["status_message"] = f"Expired {abs(days_until_due)} days ago"
                    expired.append(eq)
                elif due_date <= threshold_date:
                    eq["status_message"] = f"Expires in {days_until_due} days"
                    expiring.append(eq)
            except Exception as e:
                print(f"Error parsing due_date in expiring check: {e}")
    
    return {
        "expired": expired,
        "expiring_soon": expiring,
        "total_expired": len(expired),
        "total_expiring": len(expiring),
        "threshold_days": days_ahead
    }



# ============= AUDIT TESTING MODULE =============

# Audit Test Models
class AuditTestCreate(BaseModel):
    unit_id: str
    test_spec_id: str
    test_code: str
    readings: List[Dict[str, Any]] = []
    captured_image_base64: Optional[str] = None
    notes: Optional[str] = None
    equipment_used: List[str] = []
    # Audit specific fields
    audit_agency: str
    audit_reference: str
    auditor_name: str
    variance_threshold: float = 5.0  # Default 5% variance threshold

class AuditReview(BaseModel):
    review_status: str  # approved, rejected, requires_retest
    review_notes: Optional[str] = None

# Audit Trail Logger
async def log_audit_trail(
    company_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    user_id: str,
    user_name: str,
    details: Dict[str, Any] = None
):
    """Log audit actions for compliance tracking"""
    log_entry = {
        "log_id": f"ALOG-{uuid.uuid4().hex[:8].upper()}",
        "company_id": company_id,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "user_id": user_id,
        "user_name": user_name,
        "details": details or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ip_address": None  # Can be populated from request if needed
    }
    await db_production.audit_trail_logs.insert_one(log_entry)
    return log_entry


@router.get("/audit/units")
async def get_units_for_audit(
    request: Request,
    batch_id: Optional[str] = None,
    search: Optional[str] = None
):
    """Get units available for audit (units with completed production tests)"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Get units that have at least one completed test
    pipeline = [
        {"$match": {"tenant_id": company_id}},
        {"$lookup": {
            "from": "prod_test_executions",
            "localField": "unit_id",
            "foreignField": "unit_id",
            "as": "test_executions"
        }},
        {"$match": {"test_executions": {"$ne": []}}},
        {"$project": {
            "_id": 0,
            "unit_id": 1,
            "serial_number": 1,
            "batch_id": 1,
            "product_id": 1,
            "product_name": 1,
            "status": 1,
            "tests_completed": {"$size": "$test_executions"},
            "created_at": 1
        }}
    ]
    
    if batch_id:
        pipeline[0]["$match"]["batch_id"] = batch_id
    
    units = await db_production.prod_units.aggregate(pipeline).to_list(length=500)
    
    # Apply search filter
    if search:
        search_lower = search.lower()
        units = [u for u in units if search_lower in u.get("serial_number", "").lower()]
    
    # Log the audit trail
    await log_audit_trail(
        company_id=company_id,
        action="VIEW_AUDIT_UNITS",
        entity_type="audit",
        entity_id="list",
        user_id=user.get("user_id"),
        user_name=user.get("user_name"),
        details={"filters": {"batch_id": batch_id, "search": search}, "count": len(units)}
    )
    
    return {"units": units, "total": len(units)}


@router.get("/audit/units/{unit_id}/production-tests")
async def get_production_tests_for_audit(request: Request, unit_id: str):
    """Get all production tests performed on a unit for audit comparison"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Get unit details
    unit = await db_production.prod_units.find_one(
        {"unit_id": unit_id, "tenant_id": company_id},
        {"_id": 0}
    )
    
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    # Get all production test executions for this unit
    executions = await db_production.prod_test_executions.find(
        {"unit_id": unit_id, "tenant_id": company_id},
        {"_id": 0}
    ).sort("tested_at", -1).to_list(length=100)
    
    # Get existing audit tests for this unit
    existing_audits = await db_production.audit_test_executions.find(
        {"unit_id": unit_id, "company_id": company_id},
        {"_id": 0}
    ).to_list(length=100)
    
    # Create a map of which tests have been audited
    audited_tests = {a["production_execution_id"]: a for a in existing_audits}
    
    # Enrich executions with audit status
    for exec in executions:
        exec_id = exec.get("execution_id")
        if exec_id in audited_tests:
            exec["audit_status"] = audited_tests[exec_id].get("review_status", "pending")
            exec["audit_execution_id"] = audited_tests[exec_id].get("audit_execution_id")
        else:
            exec["audit_status"] = "not_audited"
    
    return {
        "unit": unit,
        "production_tests": executions,
        "total_tests": len(executions),
        "audited_count": len(existing_audits)
    }


@router.post("/audit/execute")
async def execute_audit_test(request: Request, audit_data: AuditTestCreate):
    """Execute an audit test and compare with production test"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    # Validate unit exists
    unit = await db_production.prod_units.find_one(
        {"unit_id": audit_data.unit_id, "tenant_id": company_id},
        {"_id": 0}
    )
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    
    # Find the production test to compare against
    production_test = await db_production.prod_test_executions.find_one(
        {
            "unit_id": audit_data.unit_id,
            "test_code": audit_data.test_code,
            "tenant_id": company_id
        },
        {"_id": 0},
        sort=[("tested_at", -1)]  # Get the latest production test
    )
    
    if not production_test:
        raise HTTPException(status_code=404, detail="No production test found for this test code on this unit")
    
    # Get test spec for validation
    spec = await db_production.test_specs.find_one(
        {"test_spec_id": audit_data.test_spec_id},
        {"_id": 0}
    )
    if not spec:
        raise HTTPException(status_code=404, detail="Test specification not found")
    
    # Process and validate audit readings
    validated_readings = []
    comparison_results = []
    overall_pass = True
    has_variance_issues = False
    
    prod_readings_map = {r["param_id"]: r for r in production_test.get("readings", [])}
    
    for reading in audit_data.readings:
        param_id = reading.get("param_id")
        audit_value = float(reading.get("final_value", 0))
        
        # Find matching production reading
        prod_reading = prod_readings_map.get(param_id, {})
        prod_value = float(prod_reading.get("final_value", 0)) if prod_reading else None
        
        # Find spec limits
        spec_param = next((p for p in spec.get("parameters", []) if p["param_id"] == param_id), None)
        
        # Calculate pass/fail for audit reading
        reading_pass = True
        if spec_param:
            min_val = spec_param.get("min_value")
            max_val = spec_param.get("max_value")
            if min_val is not None and audit_value < min_val:
                reading_pass = False
            if max_val is not None and audit_value > max_val:
                reading_pass = False
        
        if not reading_pass:
            overall_pass = False
        
        # Calculate variance from production value
        variance_percent = 0
        variance_status = "ok"
        if prod_value is not None and prod_value != 0:
            variance_percent = abs((audit_value - prod_value) / prod_value) * 100
            if variance_percent > audit_data.variance_threshold:
                variance_status = "exceeds_threshold"
                has_variance_issues = True
        
        validated_reading = {
            "param_id": param_id,
            "param_name": reading.get("param_name"),
            "unit": reading.get("unit"),
            "audit_value": audit_value,
            "production_value": prod_value,
            "variance_percent": round(variance_percent, 2),
            "variance_status": variance_status,
            "audit_result": "pass" if reading_pass else "fail",
            "production_result": prod_reading.get("result", "unknown"),
            "min_value": spec_param.get("min_value") if spec_param else None,
            "max_value": spec_param.get("max_value") if spec_param else None
        }
        validated_readings.append(validated_reading)
        
        comparison_results.append({
            "param_name": reading.get("param_name"),
            "production_value": prod_value,
            "audit_value": audit_value,
            "variance_percent": round(variance_percent, 2),
            "threshold": audit_data.variance_threshold,
            "within_threshold": variance_status == "ok"
        })
    
    # Handle image capture
    captured_image_info = None
    if audit_data.captured_image_base64:
        try:
            image_data = base64.b64decode(audit_data.captured_image_base64)
            image_filename = f"audit_{uuid.uuid4().hex[:8]}.jpg"
            image_path = Path(UPLOAD_DIR) / "audit_images" / company_id
            image_path.mkdir(parents=True, exist_ok=True)
            full_path = image_path / image_filename
            
            with open(full_path, "wb") as f:
                f.write(image_data)
            
            captured_image_info = {
                "filename": image_filename,
                "path": f"audit_images/{company_id}/{image_filename}",
                "captured_at": datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            print(f"Error saving audit image: {e}")
    
    audit_execution_id = f"AUDIT-{uuid.uuid4().hex[:8].upper()}"
    
    # Create audit execution document
    audit_doc = {
        "audit_execution_id": audit_execution_id,
        "company_id": company_id,
        "unit_id": audit_data.unit_id,
        "serial_number": unit.get("serial_number"),
        "batch_id": unit.get("batch_id"),
        "product_name": unit.get("product_name"),
        "test_spec_id": audit_data.test_spec_id,
        "test_code": audit_data.test_code,
        "test_name": spec.get("test_name"),
        "production_execution_id": production_test.get("execution_id"),
        "production_tested_at": production_test.get("tested_at"),
        "production_tested_by": production_test.get("tested_by_name"),
        "production_result": production_test.get("overall_result"),
        "audit_readings": validated_readings,
        "comparison_results": comparison_results,
        "captured_image": captured_image_info,
        "equipment_used": audit_data.equipment_used,
        "audit_result": "pass" if overall_pass else "fail",
        "has_variance_issues": has_variance_issues,
        "variance_threshold": audit_data.variance_threshold,
        "audit_agency": audit_data.audit_agency,
        "audit_reference": audit_data.audit_reference,
        "auditor_name": audit_data.auditor_name,
        "executed_by": user.get("user_id"),
        "executed_by_name": user.get("user_name"),
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "notes": audit_data.notes,
        "review_status": "pending",  # pending, approved, rejected, requires_retest
        "reviewed_by": None,
        "reviewed_by_name": None,
        "reviewed_at": None,
        "review_notes": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db_production.audit_test_executions.insert_one(audit_doc)
    
    # Log audit trail
    await log_audit_trail(
        company_id=company_id,
        action="EXECUTE_AUDIT_TEST",
        entity_type="audit_execution",
        entity_id=audit_execution_id,
        user_id=user.get("user_id"),
        user_name=user.get("user_name"),
        details={
            "unit_id": audit_data.unit_id,
            "serial_number": unit.get("serial_number"),
            "test_code": audit_data.test_code,
            "production_execution_id": production_test.get("execution_id"),
            "audit_result": "pass" if overall_pass else "fail",
            "has_variance_issues": has_variance_issues,
            "auditor_name": audit_data.auditor_name,
            "audit_agency": audit_data.audit_agency
        }
    )
    
    # Remove _id before returning
    audit_doc.pop("_id", None)
    
    return {
        "message": "Audit test executed successfully",
        "audit_execution": audit_doc,
        "comparison_summary": {
            "audit_result": "pass" if overall_pass else "fail",
            "production_result": production_test.get("overall_result"),
            "has_variance_issues": has_variance_issues,
            "parameters_compared": len(comparison_results),
            "parameters_within_threshold": len([c for c in comparison_results if c["within_threshold"]])
        }
    }


@router.get("/audit/executions")
async def get_audit_executions(
    request: Request,
    batch_id: Optional[str] = None,
    review_status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    auditor_name: Optional[str] = None
):
    """Get list of audit test executions"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    query = {"company_id": company_id}
    
    if batch_id:
        query["batch_id"] = batch_id
    if review_status:
        query["review_status"] = review_status
    if auditor_name:
        query["auditor_name"] = {"$regex": auditor_name, "$options": "i"}
    if date_from:
        query["executed_at"] = {"$gte": date_from}
    if date_to:
        if "executed_at" in query:
            query["executed_at"]["$lte"] = date_to
        else:
            query["executed_at"] = {"$lte": date_to}
    
    executions = await db_production.audit_test_executions.find(
        query,
        {"_id": 0}
    ).sort("executed_at", -1).to_list(length=500)
    
    # Get summary stats
    stats = {
        "total": len(executions),
        "pending_review": len([e for e in executions if e.get("review_status") == "pending"]),
        "approved": len([e for e in executions if e.get("review_status") == "approved"]),
        "rejected": len([e for e in executions if e.get("review_status") == "rejected"]),
        "with_variance_issues": len([e for e in executions if e.get("has_variance_issues")])
    }
    
    return {"executions": executions, "stats": stats}


@router.get("/audit/executions/{audit_execution_id}")
async def get_audit_execution_detail(request: Request, audit_execution_id: str):
    """Get detailed audit execution with full comparison view"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    audit = await db_production.audit_test_executions.find_one(
        {"audit_execution_id": audit_execution_id, "company_id": company_id},
        {"_id": 0}
    )
    
    if not audit:
        raise HTTPException(status_code=404, detail="Audit execution not found")
    
    # Get the original production test for full comparison
    production_test = await db_production.prod_test_executions.find_one(
        {"execution_id": audit.get("production_execution_id")},
        {"_id": 0}
    )
    
    # Get equipment details if used
    equipment_details = []
    if audit.get("equipment_used"):
        for eq_id in audit["equipment_used"]:
            eq = await db_production.test_equipment.find_one(
                {"equipment_id": eq_id},
                {"_id": 0, "name": 1, "serial_number": 1, "category": 1}
            )
            if eq:
                equipment_details.append(eq)
    
    # Log access
    await log_audit_trail(
        company_id=company_id,
        action="VIEW_AUDIT_DETAIL",
        entity_type="audit_execution",
        entity_id=audit_execution_id,
        user_id=user.get("user_id"),
        user_name=user.get("user_name"),
        details={"serial_number": audit.get("serial_number")}
    )
    
    return {
        "audit": audit,
        "production_test": production_test,
        "equipment_details": equipment_details
    }


@router.put("/audit/executions/{audit_execution_id}/review")
async def review_audit_execution(
    request: Request,
    audit_execution_id: str,
    review: AuditReview
):
    """Supervisor review of audit test execution"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    user_role = user.get("role")
    
    # Only admin/supervisor can review
    if user_role not in ["admin", "master", "supervisor"]:
        raise HTTPException(status_code=403, detail="Only supervisors can review audit tests")
    
    audit = await db_production.audit_test_executions.find_one(
        {"audit_execution_id": audit_execution_id, "company_id": company_id}
    )
    
    if not audit:
        raise HTTPException(status_code=404, detail="Audit execution not found")
    
    # Update review status
    update_data = {
        "review_status": review.review_status,
        "review_notes": review.review_notes,
        "reviewed_by": user.get("user_id"),
        "reviewed_by_name": user.get("user_name"),
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db_production.audit_test_executions.update_one(
        {"audit_execution_id": audit_execution_id},
        {"$set": update_data}
    )
    
    # Log audit trail
    await log_audit_trail(
        company_id=company_id,
        action="REVIEW_AUDIT_TEST",
        entity_type="audit_execution",
        entity_id=audit_execution_id,
        user_id=user.get("user_id"),
        user_name=user.get("user_name"),
        details={
            "review_status": review.review_status,
            "review_notes": review.review_notes,
            "serial_number": audit.get("serial_number"),
            "previous_status": audit.get("review_status")
        }
    )
    
    return {
        "message": f"Audit review updated to '{review.review_status}'",
        "audit_execution_id": audit_execution_id,
        "review_status": review.review_status
    }


@router.get("/audit/trail-logs")
async def get_audit_trail_logs(
    request: Request,
    entity_type: Optional[str] = None,
    action: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 100
):
    """Get audit trail logs for compliance reporting"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    query = {"company_id": company_id}
    
    if entity_type:
        query["entity_type"] = entity_type
    if action:
        query["action"] = action
    if date_from:
        query["timestamp"] = {"$gte": date_from}
    if date_to:
        if "timestamp" in query:
            query["timestamp"]["$lte"] = date_to
        else:
            query["timestamp"] = {"$lte": date_to}
    
    logs = await db_production.audit_trail_logs.find(
        query,
        {"_id": 0}
    ).sort("timestamp", -1).to_list(length=limit)
    
    return {"logs": logs, "total": len(logs)}


@router.get("/audit/discrepancy-report")
async def get_audit_discrepancy_report(
    request: Request,
    batch_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None
):
    """Get report of audits with discrepancies (variance issues)"""
    user = get_user_from_headers(request)
    company_id = user.get("company_id")
    
    query = {
        "company_id": company_id,
        "has_variance_issues": True
    }
    
    if batch_id:
        query["batch_id"] = batch_id
    
    discrepancies = await db_production.audit_test_executions.find(
        query,
        {"_id": 0}
    ).sort("executed_at", -1).to_list(length=500)
    
    # Group by test code
    by_test = {}
    for d in discrepancies:
        test_code = d.get("test_code")
        if test_code not in by_test:
            by_test[test_code] = []
        by_test[test_code].append(d)
    
    return {
        "discrepancies": discrepancies,
        "total": len(discrepancies),
        "by_test_code": {k: len(v) for k, v in by_test.items()}
    }
