"""
DMS Insight - Online Monitoring Module Routes
Handles real-time PD monitoring for substations and equipment
"""

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from bson import ObjectId
import uuid
import logging
import base64
import os
from pathlib import Path

# Configure logger
logger = logging.getLogger("monitoring_module")

# Router for online monitoring module
router = APIRouter(prefix="/api/monitoring", tags=["Online Monitoring"])

# Database reference
db = None

def init_monitoring_routes(database):
    """Initialize routes with database connection"""
    global db
    db = database

# ============= HELPER FUNCTIONS =============

# Upload directory for assets
UPLOAD_DIR = Path("/app/backend/uploads/asset_photos")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def encode_image_to_base64(image_url: str) -> dict:
    """
    Read an image file and encode it to base64.
    Returns dict with base64 data, filename, and mime type.
    """
    if not image_url:
        return None
    
    try:
        # Handle relative URLs (e.g., /uploads/asset_photos/image.jpg)
        if image_url.startswith('/uploads/') or image_url.startswith('uploads/'):
            # Convert URL to file path
            relative_path = image_url.lstrip('/')
            file_path = Path('/app/backend') / relative_path
        elif image_url.startswith('/api/uploads/'):
            relative_path = image_url.replace('/api/uploads/', 'uploads/')
            file_path = Path('/app/backend') / relative_path
        else:
            # External URL - can't embed, just return the URL
            return {"external_url": image_url}
        
        if not file_path.exists():
            logger.warning(f"Image file not found: {file_path}")
            return None
        
        # Read and encode
        with open(file_path, 'rb') as f:
            image_data = f.read()
        
        # Determine mime type
        extension = file_path.suffix.lower()
        mime_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.webp': 'image/webp',
            '.svg': 'image/svg+xml'
        }
        mime_type = mime_types.get(extension, 'application/octet-stream')
        
        return {
            "filename": file_path.name,
            "mime_type": mime_type,
            "data": base64.b64encode(image_data).decode('utf-8'),
            "size_bytes": len(image_data)
        }
    except Exception as e:
        logger.error(f"Error encoding image {image_url}: {e}")
        return None

def decode_base64_to_image(image_data: dict, asset_id: str) -> str:
    """
    Decode base64 image data and save to uploads folder.
    Returns the new image URL.
    """
    if not image_data:
        return None
    
    try:
        # Handle external URLs (just return as-is)
        if "external_url" in image_data:
            return image_data["external_url"]
        
        # Decode base64
        if "data" not in image_data:
            return None
        
        image_bytes = base64.b64decode(image_data["data"])
        
        # Generate filename
        original_filename = image_data.get("filename", "image.jpg")
        extension = Path(original_filename).suffix or '.jpg'
        new_filename = f"{asset_id}_{uuid.uuid4().hex[:8]}{extension}"
        
        # Save to uploads folder
        file_path = UPLOAD_DIR / new_filename
        with open(file_path, 'wb') as f:
            f.write(image_bytes)
        
        # Return the URL path
        return f"/uploads/asset_photos/{new_filename}"
    
    except Exception as e:
        logger.error(f"Error decoding image for asset {asset_id}: {e}")
        return None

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
    if user_info.get("user_role") == "master":
        return {}
    tenant_id = user_info.get("company_id", "")
    if tenant_id:
        return {"tenant_id": tenant_id}
    return {"tenant_id": ""}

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
                continue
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

# ============= PYDANTIC MODELS =============

class SubstationCreate(BaseModel):
    name: str
    code: str
    region: str
    region_name: str
    voltage_level: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None

class EquipmentCreate(BaseModel):
    substation_id: str
    equipment_type: str
    name: str
    code: str
    rating: Optional[str] = None
    manufacturer: Optional[str] = None
    installation_date: Optional[str] = None

class AlarmAcknowledge(BaseModel):
    notes: Optional[str] = None

class AlarmResolve(BaseModel):
    resolution_notes: str

class ThresholdUpdate(BaseModel):
    pd_warning_pc: Optional[float] = None
    pd_critical_pc: Optional[float] = None
    temp_warning_c: Optional[float] = None
    temp_critical_c: Optional[float] = None

# ============= DASHBOARD ENDPOINTS =============

@router.get("/dashboard/summary")
async def get_dashboard_summary(request: Request):
    """Get overall monitoring dashboard summary"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Get substation counts by region
    substations = await db.mon_substations.find(tenant_filter).to_list(length=100)
    
    # Get equipment health summary
    equipment_pipeline = [
        {"$match": tenant_filter},
        {"$group": {
            "_id": "$health_status",
            "count": {"$sum": 1}
        }}
    ]
    health_counts = await db.mon_equipment.aggregate(equipment_pipeline).to_list(length=10)
    health_summary = {item["_id"]: item["count"] for item in health_counts}
    
    # Get active alarms by severity
    alarm_pipeline = [
        {"$match": {**tenant_filter, "status": {"$in": ["active", "acknowledged"]}}},
        {"$group": {
            "_id": "$severity",
            "count": {"$sum": 1}
        }}
    ]
    alarm_counts = await db.mon_alarms.aggregate(alarm_pipeline).to_list(length=10)
    alarm_summary = {item["_id"]: item["count"] for item in alarm_counts}
    
    # Get regional summary
    region_pipeline = [
        {"$match": tenant_filter},
        {"$group": {
            "_id": {"region": "$region", "region_name": "$region_name"},
            "substation_count": {"$sum": 1},
            "equipment_count": {"$sum": "$equipment_count"},
            "alarm_count": {"$sum": "$alarm_count"},
            "critical_count": {"$sum": "$critical_count"},
            "warning_count": {"$sum": "$warning_count"}
        }},
        {"$project": {
            "_id": 0,
            "region": "$_id.region",
            "region_name": "$_id.region_name",
            "substation_count": 1,
            "equipment_count": 1,
            "alarm_count": 1,
            "critical_count": 1,
            "warning_count": 1
        }}
    ]
    region_stats = await db.mon_substations.aggregate(region_pipeline).to_list(length=10)
    
    # Total equipment
    total_equipment = await db.mon_equipment.count_documents(tenant_filter)
    
    return {
        "total_substations": len(substations),
        "total_equipment": total_equipment,
        "health_summary": {
            "healthy": health_summary.get("healthy", 0),
            "warning": health_summary.get("warning", 0),
            "critical": health_summary.get("critical", 0)
        },
        "alarm_summary": {
            "critical": alarm_summary.get("critical", 0),
            "warning": alarm_summary.get("warning", 0),
            "total_active": sum(alarm_summary.values())
        },
        "regions": serialize_doc(region_stats),
        "last_updated": datetime.now(timezone.utc).isoformat()
    }

@router.get("/dashboard/regional/{region}")
async def get_regional_dashboard(request: Request, region: str):
    """Get dashboard data for a specific region"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter, "region": region}
    
    # Get substations in region
    substations = await db.mon_substations.find(query).to_list(length=50)
    
    # Get equipment stats for region
    equipment_query = {**tenant_filter, "region": region}
    equipment = await db.mon_equipment.find(equipment_query).to_list(length=500)
    
    # Health breakdown
    health_breakdown = {"healthy": 0, "warning": 0, "critical": 0}
    for eq in equipment:
        status = eq.get("health_status", "healthy")
        if status in health_breakdown:
            health_breakdown[status] += 1
    
    # Get recent alarms for region
    alarm_query = {**tenant_filter, "region": region, "status": {"$in": ["active", "acknowledged"]}}
    alarms = await db.mon_alarms.find(alarm_query).sort("created_at", -1).limit(10).to_list(length=10)
    
    return {
        "region": region,
        "substations": serialize_doc(substations),
        "equipment_count": len(equipment),
        "health_breakdown": health_breakdown,
        "recent_alarms": serialize_doc(alarms)
    }

# ============= SUBSTATION ENDPOINTS =============

@router.get("/substations")
async def get_substations(
    request: Request,
    region: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get all substations"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if region:
        query["region"] = region
    if status:
        query["status"] = status
    
    substations = await db.mon_substations.find(query).sort("name", 1).skip(skip).limit(limit).to_list(length=limit)
    total = await db.mon_substations.count_documents(query)
    
    return {
        "substations": serialize_doc(substations),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.get("/substations/{substation_id}")
async def get_substation(request: Request, substation_id: str):
    """Get substation details with equipment"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {"substation_id": substation_id, **tenant_filter}
    substation = await db.mon_substations.find_one(query)
    
    if not substation:
        raise HTTPException(status_code=404, detail="Substation not found")
    
    # Get equipment for this substation
    equipment = await db.mon_equipment.find({
        **tenant_filter,
        "substation_id": substation_id
    }).to_list(length=100)
    
    # Get active alarms for this substation
    alarms = await db.mon_alarms.find({
        **tenant_filter,
        "substation_id": substation_id,
        "status": {"$in": ["active", "acknowledged"]}
    }).sort("created_at", -1).to_list(length=20)
    
    result = serialize_doc(substation)
    result["equipment"] = serialize_doc(equipment)
    result["active_alarms"] = serialize_doc(alarms)
    
    return result

@router.post("/substations")
async def create_substation(request: Request, substation_data: SubstationCreate):
    """Create a new substation"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    substation_id = f"SS-{substation_data.code}"
    
    existing = await db.mon_substations.find_one({"substation_id": substation_id, "tenant_id": tenant_id})
    if existing:
        raise HTTPException(status_code=400, detail="Substation already exists")
    
    doc = {
        "substation_id": substation_id,
        "tenant_id": tenant_id,
        "name": substation_data.name,
        "code": substation_data.code,
        "region": substation_data.region,
        "region_name": substation_data.region_name,
        "voltage_level": substation_data.voltage_level,
        "location": {
            "latitude": substation_data.latitude,
            "longitude": substation_data.longitude,
            "address": substation_data.address
        },
        "status": "operational",
        "equipment_count": 0,
        "alarm_count": 0,
        "warning_count": 0,
        "critical_count": 0,
        "connectivity_status": "online",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }
    
    await db.mon_substations.insert_one(doc)
    return serialize_doc(doc)

# ============= EQUIPMENT ENDPOINTS =============

@router.get("/equipment")
async def get_equipment(
    request: Request,
    substation_id: Optional[str] = None,
    region: Optional[str] = None,
    equipment_type: Optional[str] = None,
    health_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
):
    """Get all equipment with filters"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if substation_id:
        query["substation_id"] = substation_id
    if region:
        query["region"] = region
    if equipment_type:
        query["equipment_type"] = equipment_type
    if health_status:
        query["health_status"] = health_status
    
    equipment = await db.mon_equipment.find(query).sort("health_status", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db.mon_equipment.count_documents(query)
    
    return {
        "equipment": serialize_doc(equipment),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.get("/equipment/{equipment_id}")
async def get_equipment_detail(request: Request, equipment_id: str):
    """Get equipment details with recent readings"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {"equipment_id": equipment_id, **tenant_filter}
    equipment = await db.mon_equipment.find_one(query)
    
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Get recent readings (last 24 hours)
    readings_query = {
        **tenant_filter,
        "equipment_id": equipment_id,
        "timestamp": {"$gte": datetime.now(timezone.utc) - timedelta(hours=24)}
    }
    readings = await db.mon_readings.find(readings_query).sort("timestamp", -1).limit(96).to_list(length=96)
    
    # Get alarms for this equipment
    alarms = await db.mon_alarms.find({
        **tenant_filter,
        "equipment_id": equipment_id
    }).sort("created_at", -1).limit(10).to_list(length=10)
    
    result = serialize_doc(equipment)
    result["recent_readings"] = serialize_doc(readings)
    result["alarms"] = serialize_doc(alarms)
    
    return result

@router.get("/equipment/{equipment_id}/readings")
async def get_equipment_readings(
    request: Request,
    equipment_id: str,
    hours: int = 24,
    interval: str = "15min"
):
    """Get historical readings for equipment"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Validate equipment exists
    equipment = await db.mon_equipment.find_one({
        "equipment_id": equipment_id,
        **tenant_filter
    })
    
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Get readings
    readings_query = {
        **tenant_filter,
        "equipment_id": equipment_id,
        "timestamp": {"$gte": datetime.now(timezone.utc) - timedelta(hours=hours)}
    }
    
    readings = await db.mon_readings.find(readings_query).sort("timestamp", 1).to_list(length=5000)
    
    return {
        "equipment_id": equipment_id,
        "equipment_name": equipment.get("name"),
        "period_hours": hours,
        "readings": serialize_doc(readings),
        "count": len(readings)
    }

@router.put("/equipment/{equipment_id}/thresholds")
async def update_equipment_thresholds(
    request: Request,
    equipment_id: str,
    thresholds: ThresholdUpdate
):
    """Update alarm thresholds for equipment"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    equipment = await db.mon_equipment.find_one({
        "equipment_id": equipment_id,
        **tenant_filter
    })
    
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    update_data = {"updated_at": datetime.now(timezone.utc)}
    
    if thresholds.pd_warning_pc is not None:
        update_data["thresholds.pd_warning_pc"] = thresholds.pd_warning_pc
    if thresholds.pd_critical_pc is not None:
        update_data["thresholds.pd_critical_pc"] = thresholds.pd_critical_pc
    if thresholds.temp_warning_c is not None:
        update_data["thresholds.temp_warning_c"] = thresholds.temp_warning_c
    if thresholds.temp_critical_c is not None:
        update_data["thresholds.temp_critical_c"] = thresholds.temp_critical_c
    
    await db.mon_equipment.update_one(
        {"equipment_id": equipment_id},
        {"$set": update_data}
    )
    
    return {"message": "Thresholds updated", "equipment_id": equipment_id}

# ============= ALARM ENDPOINTS =============

@router.get("/alarms")
async def get_alarms(
    request: Request,
    substation_id: Optional[str] = None,
    region: Optional[str] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get alarms with filters"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if substation_id:
        query["substation_id"] = substation_id
    if region:
        query["region"] = region
    if severity:
        query["severity"] = severity
    if status:
        query["status"] = status
    
    alarms = await db.mon_alarms.find(query).sort("created_at", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db.mon_alarms.count_documents(query)
    
    return {
        "alarms": serialize_doc(alarms),
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.get("/alarms/active")
async def get_active_alarms(request: Request, region: Optional[str] = None):
    """Get all active alarms (not resolved)"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {
        **tenant_filter,
        "status": {"$in": ["active", "acknowledged"]}
    }
    if region:
        query["region"] = region
    
    alarms = await db.mon_alarms.find(query).sort([
        ("severity", -1),
        ("created_at", -1)
    ]).to_list(length=100)
    
    return {
        "alarms": serialize_doc(alarms),
        "count": len(alarms)
    }

@router.post("/alarms/{alarm_id}/acknowledge")
async def acknowledge_alarm(request: Request, alarm_id: str, ack_data: AlarmAcknowledge):
    """Acknowledge an alarm"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    alarm = await db.mon_alarms.find_one({
        "alarm_id": alarm_id,
        **tenant_filter
    })
    
    if not alarm:
        raise HTTPException(status_code=404, detail="Alarm not found")
    
    if alarm.get("status") != "active":
        raise HTTPException(status_code=400, detail="Alarm is not in active state")
    
    await db.mon_alarms.update_one(
        {"alarm_id": alarm_id},
        {"$set": {
            "status": "acknowledged",
            "acknowledged_by": user_info.get("user_id"),
            "acknowledged_by_name": user_info.get("user_name"),
            "acknowledged_at": datetime.now(timezone.utc),
            "acknowledge_notes": ack_data.notes,
            "updated_at": datetime.now(timezone.utc)
        }}
    )
    
    return {"message": "Alarm acknowledged", "alarm_id": alarm_id}

@router.post("/alarms/{alarm_id}/resolve")
async def resolve_alarm(request: Request, alarm_id: str, resolve_data: AlarmResolve):
    """Resolve an alarm"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    alarm = await db.mon_alarms.find_one({
        "alarm_id": alarm_id,
        **tenant_filter
    })
    
    if not alarm:
        raise HTTPException(status_code=404, detail="Alarm not found")
    
    if alarm.get("status") == "resolved":
        raise HTTPException(status_code=400, detail="Alarm is already resolved")
    
    await db.mon_alarms.update_one(
        {"alarm_id": alarm_id},
        {"$set": {
            "status": "resolved",
            "resolved_by": user_info.get("user_id"),
            "resolved_by_name": user_info.get("user_name"),
            "resolved_at": datetime.now(timezone.utc),
            "resolution_notes": resolve_data.resolution_notes,
            "updated_at": datetime.now(timezone.utc)
        }}
    )
    
    # Update substation alarm counts
    if alarm.get("severity") == "critical":
        await db.mon_substations.update_one(
            {"substation_id": alarm.get("substation_id")},
            {"$inc": {"critical_count": -1, "alarm_count": -1}}
        )
    else:
        await db.mon_substations.update_one(
            {"substation_id": alarm.get("substation_id")},
            {"$inc": {"warning_count": -1, "alarm_count": -1}}
        )
    
    return {"message": "Alarm resolved", "alarm_id": alarm_id}

# ============= ANALYTICS ENDPOINTS =============

@router.get("/analytics/trends")
async def get_pd_trends(
    request: Request,
    region: Optional[str] = None,
    substation_id: Optional[str] = None,
    days: int = 7
):
    """Get PD trend analytics"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    match_query = {
        **tenant_filter,
        "timestamp": {"$gte": datetime.now(timezone.utc) - timedelta(days=days)}
    }
    
    if region:
        match_query["region"] = region
    if substation_id:
        match_query["substation_id"] = substation_id
    
    # Aggregate daily averages
    pipeline = [
        {"$match": match_query},
        {"$group": {
            "_id": {
                "date": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
                "equipment_id": "$equipment_id"
            },
            "avg_pd": {"$avg": "$readings.pd_level_pc"},
            "max_pd": {"$max": "$readings.pd_level_pc"},
            "avg_temp": {"$avg": "$readings.temperature_c"},
            "reading_count": {"$sum": 1}
        }},
        {"$group": {
            "_id": "$_id.date",
            "overall_avg_pd": {"$avg": "$avg_pd"},
            "overall_max_pd": {"$max": "$max_pd"},
            "overall_avg_temp": {"$avg": "$avg_temp"},
            "equipment_count": {"$sum": 1},
            "total_readings": {"$sum": "$reading_count"}
        }},
        {"$sort": {"_id": 1}}
    ]
    
    daily_trends = await db.mon_readings.aggregate(pipeline).to_list(length=30)
    
    return {
        "period_days": days,
        "daily_trends": [
            {
                "date": item["_id"],
                "avg_pd_level": round(item["overall_avg_pd"], 2),
                "max_pd_level": round(item["overall_max_pd"], 2),
                "avg_temperature": round(item["overall_avg_temp"], 1),
                "equipment_monitored": item["equipment_count"],
                "readings_count": item["total_readings"]
            }
            for item in daily_trends
        ]
    }

@router.get("/analytics/health-distribution")
async def get_health_distribution(request: Request, region: Optional[str] = None):
    """Get equipment health distribution analytics"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    match_query = {**tenant_filter}
    if region:
        match_query["region"] = region
    
    # By health status
    health_pipeline = [
        {"$match": match_query},
        {"$group": {
            "_id": "$health_status",
            "count": {"$sum": 1}
        }}
    ]
    health_dist = await db.mon_equipment.aggregate(health_pipeline).to_list(length=10)
    
    # By equipment type
    type_pipeline = [
        {"$match": match_query},
        {"$group": {
            "_id": {"type": "$equipment_type", "status": "$health_status"},
            "count": {"$sum": 1}
        }}
    ]
    type_dist = await db.mon_equipment.aggregate(type_pipeline).to_list(length=50)
    
    # Format results
    by_type = {}
    for item in type_dist:
        eq_type = item["_id"]["type"]
        status = item["_id"]["status"]
        if eq_type not in by_type:
            by_type[eq_type] = {"healthy": 0, "warning": 0, "critical": 0}
        by_type[eq_type][status] = item["count"]
    
    return {
        "by_health_status": {item["_id"]: item["count"] for item in health_dist},
        "by_equipment_type": by_type
    }

# ============= REGIONS ENDPOINT =============

@router.get("/regions")
async def get_regions(request: Request):
    """Get all regions with summary stats"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    pipeline = [
        {"$match": tenant_filter},
        {"$group": {
            "_id": {"region": "$region", "region_name": "$region_name"},
            "substation_count": {"$sum": 1},
            "equipment_count": {"$sum": "$equipment_count"},
            "alarm_count": {"$sum": "$alarm_count"},
            "critical_count": {"$sum": "$critical_count"},
            "warning_count": {"$sum": "$warning_count"}
        }},
        {"$project": {
            "_id": 0,
            "region": "$_id.region",
            "region_name": "$_id.region_name",
            "substation_count": 1,
            "equipment_count": 1,
            "alarm_count": 1,
            "critical_count": 1,
            "warning_count": 1
        }}
    ]
    
    regions = await db.mon_substations.aggregate(pipeline).to_list(length=10)
    
    return {"regions": regions}

# ============= FIELD TESTING (OFFLINE) ENDPOINTS =============

class FieldTestCreate(BaseModel):
    """Model for creating a new field test"""
    equipment_id: str
    equipment_name: str
    substation_id: str
    substation_name: str
    test_type: str  # pd_measurement, insulation_resistance, tan_delta, contact_resistance, visual_inspection
    test_date: str
    technician_name: str
    test_results: Dict[str, Any] = {}
    overall_status: str = "pending"  # pending, pass, fail, inconclusive
    notes: str = ""
    photos: List[str] = []  # Base64 encoded photos or URLs
    offline_id: Optional[str] = None  # For syncing offline tests
    weather_conditions: Optional[str] = None
    ambient_temperature: Optional[float] = None

class FieldTestUpdate(BaseModel):
    """Model for updating a field test"""
    test_results: Optional[Dict[str, Any]] = None
    overall_status: Optional[str] = None
    notes: Optional[str] = None
    photos: Optional[List[str]] = None

class FieldTestSync(BaseModel):
    """Model for syncing multiple offline tests"""
    tests: List[FieldTestCreate]

# Test type definitions with their expected result fields
TEST_TYPE_DEFINITIONS = {
    "pd_measurement": {
        "name": "Partial Discharge Measurement",
        "fields": [
            {"key": "pd_level_pc", "label": "PD Level (pC)", "type": "number", "unit": "pC"},
            {"key": "prpd_pattern", "label": "PRPD Pattern", "type": "select", "options": ["corona", "surface", "internal", "contact"]},
            {"key": "max_magnitude", "label": "Max Magnitude (pC)", "type": "number", "unit": "pC"},
            {"key": "repetition_rate", "label": "Repetition Rate (pps)", "type": "number", "unit": "pps"},
        ],
        "pass_criteria": {"pd_level_pc": {"max": 10}}
    },
    "insulation_resistance": {
        "name": "Insulation Resistance Test",
        "fields": [
            {"key": "test_voltage", "label": "Test Voltage (kV)", "type": "number", "unit": "kV"},
            {"key": "ir_value", "label": "IR Value (MΩ)", "type": "number", "unit": "MΩ"},
            {"key": "pi_ratio", "label": "Polarization Index", "type": "number", "unit": ""},
            {"key": "dar_ratio", "label": "DAR (60s/15s)", "type": "number", "unit": ""},
        ],
        "pass_criteria": {"ir_value": {"min": 1000}, "pi_ratio": {"min": 2}}
    },
    "tan_delta": {
        "name": "Tan Delta / Power Factor Test",
        "fields": [
            {"key": "test_voltage", "label": "Test Voltage (kV)", "type": "number", "unit": "kV"},
            {"key": "tan_delta", "label": "Tan Delta (%)", "type": "number", "unit": "%"},
            {"key": "capacitance", "label": "Capacitance (pF)", "type": "number", "unit": "pF"},
            {"key": "power_factor", "label": "Power Factor (%)", "type": "number", "unit": "%"},
        ],
        "pass_criteria": {"tan_delta": {"max": 0.5}}
    },
    "contact_resistance": {
        "name": "Contact Resistance Test",
        "fields": [
            {"key": "test_current", "label": "Test Current (A)", "type": "number", "unit": "A"},
            {"key": "resistance_a", "label": "Phase A (μΩ)", "type": "number", "unit": "μΩ"},
            {"key": "resistance_b", "label": "Phase B (μΩ)", "type": "number", "unit": "μΩ"},
            {"key": "resistance_c", "label": "Phase C (μΩ)", "type": "number", "unit": "μΩ"},
        ],
        "pass_criteria": {"resistance_a": {"max": 100}, "resistance_b": {"max": 100}, "resistance_c": {"max": 100}}
    },
    "visual_inspection": {
        "name": "Visual Inspection",
        "fields": [
            {"key": "oil_level", "label": "Oil Level", "type": "select", "options": ["normal", "low", "high"]},
            {"key": "leakage", "label": "Oil Leakage", "type": "select", "options": ["none", "minor", "major"]},
            {"key": "corrosion", "label": "Corrosion", "type": "select", "options": ["none", "minor", "moderate", "severe"]},
            {"key": "physical_damage", "label": "Physical Damage", "type": "select", "options": ["none", "minor", "major"]},
        ],
        "pass_criteria": {}
    }
}

@router.get("/field-tests/templates")
async def get_test_templates():
    """Get available test type templates with their field definitions"""
    return {"templates": TEST_TYPE_DEFINITIONS}

@router.get("/field-tests")
async def get_field_tests(
    request: Request,
    equipment_id: Optional[str] = None,
    substation_id: Optional[str] = None,
    test_type: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get field tests with optional filters"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    query = {**tenant_filter}
    if equipment_id:
        query["equipment_id"] = equipment_id
    if substation_id:
        query["substation_id"] = substation_id
    if test_type:
        query["test_type"] = test_type
    if status:
        query["overall_status"] = status
    
    tests = await db.mon_field_tests.find(query).sort("test_date", -1).skip(skip).limit(limit).to_list(length=limit)
    total = await db.mon_field_tests.count_documents(query)
    
    return {
        "tests": [serialize_doc(t) for t in tests],
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.get("/field-tests/{test_id}")
async def get_field_test(request: Request, test_id: str):
    """Get a specific field test by ID"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    test = await db.mon_field_tests.find_one({"test_id": test_id, **tenant_filter})
    if not test:
        raise HTTPException(status_code=404, detail="Field test not found")
    
    return serialize_doc(test)

@router.post("/field-tests")
async def create_field_test(request: Request, test_data: FieldTestCreate):
    """Create a new field test record"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    # Generate test ID
    test_id = test_data.offline_id or f"FT-{uuid.uuid4().hex[:8].upper()}"
    
    # Check if offline test already synced
    if test_data.offline_id:
        existing = await db.mon_field_tests.find_one({"offline_id": test_data.offline_id, **tenant_filter})
        if existing:
            return {"message": "Test already synced", "test_id": existing.get("test_id"), "synced": False}
    
    # Determine pass/fail based on test type criteria
    overall_status = test_data.overall_status
    if overall_status == "pending" and test_data.test_results:
        template = TEST_TYPE_DEFINITIONS.get(test_data.test_type, {})
        criteria = template.get("pass_criteria", {})
        passed = True
        for field, limits in criteria.items():
            value = test_data.test_results.get(field)
            if value is not None:
                if "min" in limits and value < limits["min"]:
                    passed = False
                if "max" in limits and value > limits["max"]:
                    passed = False
        overall_status = "pass" if passed else "fail"
    
    doc = {
        "test_id": test_id,
        "tenant_id": tenant_filter.get("tenant_id", user_info.get("company_id", "")),
        "equipment_id": test_data.equipment_id,
        "equipment_name": test_data.equipment_name,
        "substation_id": test_data.substation_id,
        "substation_name": test_data.substation_name,
        "test_type": test_data.test_type,
        "test_type_name": TEST_TYPE_DEFINITIONS.get(test_data.test_type, {}).get("name", test_data.test_type),
        "test_date": test_data.test_date,
        "technician_name": test_data.technician_name,
        "technician_id": user_info.get("user_id"),
        "test_results": test_data.test_results,
        "overall_status": overall_status,
        "notes": test_data.notes,
        "photos": test_data.photos,
        "offline_id": test_data.offline_id,
        "weather_conditions": test_data.weather_conditions,
        "ambient_temperature": test_data.ambient_temperature,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "synced_at": datetime.now(timezone.utc) if test_data.offline_id else None
    }
    
    await db.mon_field_tests.insert_one(doc)
    
    return {"message": "Field test created successfully", "test_id": test_id, "overall_status": overall_status, "synced": True}

@router.put("/field-tests/{test_id}")
async def update_field_test(request: Request, test_id: str, update_data: FieldTestUpdate):
    """Update an existing field test"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    test = await db.mon_field_tests.find_one({"test_id": test_id, **tenant_filter})
    if not test:
        raise HTTPException(status_code=404, detail="Field test not found")
    
    update_doc = {"updated_at": datetime.now(timezone.utc)}
    if update_data.test_results is not None:
        update_doc["test_results"] = update_data.test_results
    if update_data.overall_status is not None:
        update_doc["overall_status"] = update_data.overall_status
    if update_data.notes is not None:
        update_doc["notes"] = update_data.notes
    if update_data.photos is not None:
        update_doc["photos"] = update_data.photos
    
    await db.mon_field_tests.update_one({"test_id": test_id}, {"$set": update_doc})
    
    return {"message": "Field test updated successfully", "test_id": test_id}

@router.post("/field-tests/sync")
async def sync_offline_tests(request: Request, sync_data: FieldTestSync):
    """Sync multiple offline tests at once"""
    user_info = get_user_from_headers(request)
    
    results = []
    for test_data in sync_data.tests:
        try:
            result = await create_field_test(request, test_data)
            results.append({"offline_id": test_data.offline_id, "status": "success", **result})
        except Exception as e:
            results.append({"offline_id": test_data.offline_id, "status": "error", "error": str(e)})
    
    synced_count = sum(1 for r in results if r.get("status") == "success" and r.get("synced"))
    
    return {
        "message": f"Synced {synced_count} of {len(sync_data.tests)} tests",
        "results": results
    }

@router.get("/field-tests/equipment/{equipment_id}/history")
async def get_equipment_test_history(request: Request, equipment_id: str):
    """Get test history for a specific equipment"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    tests = await db.mon_field_tests.find(
        {"equipment_id": equipment_id, **tenant_filter}
    ).sort("test_date", -1).to_list(length=100)
    
    # Get equipment details
    equipment = await db.mon_equipment.find_one({"equipment_id": equipment_id, **tenant_filter})
    
    # Calculate statistics
    total_tests = len(tests)
    passed = sum(1 for t in tests if t.get("overall_status") == "pass")
    failed = sum(1 for t in tests if t.get("overall_status") == "fail")
    
    return {
        "equipment": serialize_doc(equipment) if equipment else None,
        "tests": [serialize_doc(t) for t in tests],
        "statistics": {
            "total_tests": total_tests,
            "passed": passed,
            "failed": failed,
            "pass_rate": round(passed / total_tests * 100, 1) if total_tests > 0 else 0
        }
    }


# ============= DASHBOARD TEMPLATES SYSTEM =============

class DashboardWidgetConfig(BaseModel):
    """Configuration for a single dashboard widget"""
    widget_id: str
    widget_type: str  # summary_cards, regional_overview, alarm_list, trend_chart, equipment_table, map_view, etc.
    title: str
    position: Dict[str, int] = {"row": 0, "col": 0, "width": 1, "height": 1}
    config: Dict[str, Any] = {}
    is_visible: bool = True

class DashboardSectionConfig(BaseModel):
    """Configuration for a dashboard section"""
    section_id: str
    section_type: str
    title: str
    order: int = 0
    widgets: List[Dict[str, Any]] = []
    config: Dict[str, Any] = {}
    is_visible: bool = True

class DashboardTemplateCreate(BaseModel):
    """Model for creating a dashboard template"""
    name: str
    description: str = ""
    template_type: str = "monitoring"  # monitoring, production, custom
    thumbnail: Optional[str] = None
    is_default: bool = False
    is_active: bool = True
    sections: List[Dict[str, Any]] = []
    layout_config: Dict[str, Any] = {}
    color_scheme: Optional[str] = "default"

class DashboardTemplateUpdate(BaseModel):
    """Model for updating a dashboard template"""
    name: Optional[str] = None
    description: Optional[str] = None
    thumbnail: Optional[str] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None
    sections: Optional[List[Dict[str, Any]]] = None
    layout_config: Optional[Dict[str, Any]] = None
    color_scheme: Optional[str] = None

class CompanyDashboardAssignment(BaseModel):
    """Model for assigning a dashboard template to a company"""
    template_id: str
    module: str = "monitoring"  # monitoring, production

# Default dashboard template sections
DEFAULT_MONITORING_TEMPLATE = {
    "name": "Operations Focus",
    "description": "Substation health monitoring dashboard with equipment drill-down",
    "template_type": "monitoring",
    "is_default": True,
    "is_active": True,
    "color_scheme": "default",
    "sections": [
        {
            "section_id": "summary",
            "section_type": "summary_cards",
            "title": "Overview",
            "order": 1,
            "is_visible": True,
            "widgets": [
                {"widget_id": "substations_count", "widget_type": "kpi_card", "title": "Substations", "config": {"metric": "substations"}},
                {"widget_id": "equipment_count", "widget_type": "kpi_card", "title": "Monitored Equipment", "config": {"metric": "equipment"}},
                {"widget_id": "critical_alarms", "widget_type": "kpi_card", "title": "Critical Alarms", "config": {"metric": "critical_alarms"}},
                {"widget_id": "health_score", "widget_type": "kpi_card", "title": "Equipment Health", "config": {"metric": "health_breakdown"}}
            ]
        },
        {
            "section_id": "health_monitor",
            "section_type": "substation_health_monitor",
            "title": "Substation Health Monitor",
            "order": 2,
            "is_visible": True,
            "config": {}
        },
        {
            "section_id": "actions",
            "section_type": "quick_actions",
            "title": "Quick Actions",
            "order": 3,
            "is_visible": True,
            "config": {}
        }
    ]
}

@router.get("/dashboard-templates")
async def get_dashboard_templates(
    request: Request,
    template_type: Optional[str] = None,
    is_active: bool = True
):
    """Get all dashboard templates (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    # Only super admins or master users can view all templates
    if user_info.get("user_role") not in ["master", "super_admin", "admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    query = {}
    if template_type:
        query["template_type"] = template_type
    if is_active is not None:
        query["is_active"] = is_active
    
    templates = await db.dashboard_templates.find(query).sort("created_at", -1).to_list(length=100)
    
    # If no templates exist, create the default one
    if len(templates) == 0:
        default_template = {
            **DEFAULT_MONITORING_TEMPLATE,
            "template_id": f"TPL-{uuid.uuid4().hex[:8].upper()}",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
            "created_by": user_info.get("user_id", "system")
        }
        await db.dashboard_templates.insert_one(default_template)
        templates = [default_template]
    
    return {"templates": [serialize_doc(t) for t in templates]}

@router.get("/dashboard-templates/{template_id}")
async def get_dashboard_template(request: Request, template_id: str):
    """Get a specific dashboard template"""
    user_info = get_user_from_headers(request)
    
    template = await db.dashboard_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return serialize_doc(template)

@router.post("/dashboard-templates")
async def create_dashboard_template(request: Request, template_data: DashboardTemplateCreate):
    """Create a new dashboard template (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # If setting as default, unset other defaults
    if template_data.is_default:
        await db.dashboard_templates.update_many(
            {"template_type": template_data.template_type, "is_default": True},
            {"$set": {"is_default": False}}
        )
    
    template_id = f"TPL-{uuid.uuid4().hex[:8].upper()}"
    
    doc = {
        "template_id": template_id,
        "name": template_data.name,
        "description": template_data.description,
        "template_type": template_data.template_type,
        "thumbnail": template_data.thumbnail,
        "is_default": template_data.is_default,
        "is_active": template_data.is_active,
        "sections": template_data.sections,
        "layout_config": template_data.layout_config,
        "color_scheme": template_data.color_scheme,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id")
    }
    
    await db.dashboard_templates.insert_one(doc)
    
    return {"message": "Template created successfully", "template_id": template_id}

@router.put("/dashboard-templates/{template_id}")
async def update_dashboard_template(request: Request, template_id: str, template_data: DashboardTemplateUpdate):
    """Update a dashboard template (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    template = await db.dashboard_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # If setting as default, unset other defaults
    if template_data.is_default:
        await db.dashboard_templates.update_many(
            {"template_type": template.get("template_type"), "is_default": True, "template_id": {"$ne": template_id}},
            {"$set": {"is_default": False}}
        )
    
    update_doc = {"updated_at": datetime.now(timezone.utc)}
    
    if template_data.name is not None:
        update_doc["name"] = template_data.name
    if template_data.description is not None:
        update_doc["description"] = template_data.description
    if template_data.thumbnail is not None:
        update_doc["thumbnail"] = template_data.thumbnail
    if template_data.is_default is not None:
        update_doc["is_default"] = template_data.is_default
    if template_data.is_active is not None:
        update_doc["is_active"] = template_data.is_active
    if template_data.sections is not None:
        update_doc["sections"] = template_data.sections
    if template_data.layout_config is not None:
        update_doc["layout_config"] = template_data.layout_config
    if template_data.color_scheme is not None:
        update_doc["color_scheme"] = template_data.color_scheme
    
    await db.dashboard_templates.update_one({"template_id": template_id}, {"$set": update_doc})
    
    return {"message": "Template updated successfully"}

@router.delete("/dashboard-templates/{template_id}")
async def delete_dashboard_template(request: Request, template_id: str):
    """Delete a dashboard template (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    template = await db.dashboard_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Don't allow deleting default template
    if template.get("is_default"):
        raise HTTPException(status_code=400, detail="Cannot delete default template")
    
    # Check if template is in use
    companies_using = await db.companies.count_documents({
        "$or": [
            {"dashboard_config.monitoring_template": template_id},
            {"dashboard_config.production_template": template_id}
        ]
    })
    
    if companies_using > 0:
        raise HTTPException(status_code=400, detail=f"Template is in use by {companies_using} company(ies)")
    
    await db.dashboard_templates.delete_one({"template_id": template_id})
    
    return {"message": "Template deleted successfully"}

@router.post("/dashboard-templates/{template_id}/clone")
async def clone_dashboard_template(request: Request, template_id: str, new_name: str = ""):
    """Clone an existing dashboard template"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    template = await db.dashboard_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    new_template_id = f"TPL-{uuid.uuid4().hex[:8].upper()}"
    
    new_template = {
        **template,
        "template_id": new_template_id,
        "name": new_name or f"{template['name']} (Copy)",
        "is_default": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_id")
    }
    del new_template["_id"]
    
    await db.dashboard_templates.insert_one(new_template)
    
    return {"message": "Template cloned successfully", "template_id": new_template_id}

# ============= COMPANY DASHBOARD ASSIGNMENT =============

@router.get("/company-dashboard/{company_id}")
async def get_company_dashboard_config(request: Request, company_id: str):
    """Get dashboard configuration for a company"""
    user_info = get_user_from_headers(request)
    
    company = await db.companies.find_one({"company_id": company_id})
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    
    dashboard_config = company.get("dashboard_config", {})
    
    # Get assigned templates
    monitoring_template_id = dashboard_config.get("monitoring_template")
    production_template_id = dashboard_config.get("production_template")
    
    monitoring_template = None
    production_template = None
    
    if monitoring_template_id:
        monitoring_template = await db.dashboard_templates.find_one({"template_id": monitoring_template_id})
    else:
        # Get default template
        monitoring_template = await db.dashboard_templates.find_one({"template_type": "monitoring", "is_default": True})
    
    if production_template_id:
        production_template = await db.dashboard_templates.find_one({"template_id": production_template_id})
    
    return {
        "company_id": company_id,
        "dashboard_config": dashboard_config,
        "monitoring_template": serialize_doc(monitoring_template) if monitoring_template else None,
        "production_template": serialize_doc(production_template) if production_template else None
    }

@router.put("/company-dashboard/{company_id}")
async def assign_company_dashboard(request: Request, company_id: str, assignment: CompanyDashboardAssignment):
    """Assign a dashboard template to a company (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Verify company exists
    company = await db.companies.find_one({"company_id": company_id})
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    
    # Verify template exists
    template = await db.dashboard_templates.find_one({"template_id": assignment.template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Update company's dashboard config
    config_key = f"dashboard_config.{assignment.module}_template"
    
    await db.companies.update_one(
        {"company_id": company_id},
        {
            "$set": {
                config_key: assignment.template_id,
                "dashboard_config.updated_at": datetime.now(timezone.utc).isoformat(),
                "dashboard_config.updated_by": user_info.get("user_id")
            }
        }
    )
    
    return {"message": f"Dashboard template assigned to company successfully"}

@router.get("/my-dashboard")
async def get_my_dashboard(request: Request, module: str = "monitoring"):
    """Get the dashboard template for the current user's company"""
    user_info = get_user_from_headers(request)
    company_id = user_info.get("company_id")
    
    if not company_id:
        # Return default template for master users
        template = await db.dashboard_templates.find_one({"template_type": module, "is_default": True})
        if not template:
            # Create default if not exists
            template = {
                **DEFAULT_MONITORING_TEMPLATE,
                "template_id": f"TPL-{uuid.uuid4().hex[:8].upper()}",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
                "created_by": "system"
            }
            await db.dashboard_templates.insert_one(template)
        return serialize_doc(template)
    
    # Get company's assigned template
    company = await db.companies.find_one({"company_id": company_id})
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    
    dashboard_config = company.get("dashboard_config", {})
    template_id = dashboard_config.get(f"{module}_template")
    
    if template_id:
        template = await db.dashboard_templates.find_one({"template_id": template_id})
        if template:
            return serialize_doc(template)
    
    # Fall back to default template
    template = await db.dashboard_templates.find_one({"template_type": module, "is_default": True})
    if template:
        return serialize_doc(template)
    
    raise HTTPException(status_code=404, detail="No dashboard template found")

@router.get("/dashboard-templates/assignments/list")
async def get_all_dashboard_assignments(request: Request):
    """Get all company dashboard assignments (Super Admin only)"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") not in ["master", "super_admin", "admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Get all companies with their dashboard configs
    companies = await db.companies.find(
        {},
        {"company_id": 1, "company_name": 1, "company_code": 1, "dashboard_config": 1, "is_active": 1}
    ).to_list(length=500)
    
    # Get all templates for reference
    templates = await db.dashboard_templates.find({}, {"template_id": 1, "name": 1, "template_type": 1}).to_list(length=100)
    template_map = {t["template_id"]: t["name"] for t in templates}
    
    assignments = []
    for company in companies:
        config = company.get("dashboard_config", {})
        monitoring_template_id = config.get("monitoring_template")
        production_template_id = config.get("production_template")
        
        assignments.append({
            "company_id": company.get("company_id"),
            "company_name": company.get("company_name"),
            "company_code": company.get("company_code"),
            "is_active": company.get("is_active", True),
            "monitoring_template_id": monitoring_template_id,
            "monitoring_template_name": template_map.get(monitoring_template_id, "Default"),
            "production_template_id": production_template_id,
            "production_template_name": template_map.get(production_template_id, "Default")
        })
    
    return {"assignments": assignments, "templates": [serialize_doc(t) for t in templates]}


# ============= DATA IMPORT/EXPORT ENDPOINTS =============

class SubstationImportItem(BaseModel):
    name: str
    code: Optional[str] = None
    region: str
    region_name: Optional[str] = None
    voltage_level: Optional[str] = "33kV"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None

class EquipmentImportItem(BaseModel):
    substation_code: str  # Link to substation by code
    equipment_type: str
    name: str
    code: Optional[str] = None
    rating: Optional[str] = None
    manufacturer: Optional[str] = None
    installation_date: Optional[str] = None
    health_status: Optional[str] = "healthy"

class BulkImportRequest(BaseModel):
    substations: Optional[List[SubstationImportItem]] = None
    equipment: Optional[List[EquipmentImportItem]] = None
    cross_module_links: Optional[List[dict]] = None  # List of {equipment_code, linked_asset_id}
    mode: str = "append"  # "append" or "replace"

class CompanyImportData(BaseModel):
    company_name: str
    company_code: Optional[str] = None
    industry: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    modules: Optional[dict] = None
    # Basic branding
    subdomain: Optional[str] = None
    app_name: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    logo_url: Optional[str] = None
    # Header customization
    header_bg_color: Optional[str] = None
    header_text_color: Optional[str] = None
    header_title: Optional[str] = None
    header_subtitle: Optional[str] = None
    logo_white_url: Optional[str] = None
    # Login page customization
    login_bg_image: Optional[str] = None
    login_bg_overlay: Optional[str] = None
    login_hide_left_panel: Optional[bool] = None
    # Legacy branding object (for backward compatibility)
    branding: Optional[dict] = None

class UserImportData(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: str = "user"
    designation: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool = True
    regions: Optional[List[str]] = None
    site_access: Optional[List[str]] = None
    password_hash: Optional[str] = None  # Hashed password from export (legacy field name)
    hashed_password: Optional[str] = None  # Hashed password from export (current field name)
    password: Optional[str] = None  # Plain text password (if creating new users)

class SiteImportItem(BaseModel):
    site_id: Optional[str] = None
    site_name: str
    location: Optional[str] = None
    region: Optional[str] = None
    region_name: Optional[str] = None  # Display name for region
    status: Optional[str] = "operational"
    site_incharge: Optional[dict] = None
    total_assets: Optional[int] = 0
    asset_breakdown: Optional[dict] = None
    company_id: Optional[str] = None  # Allow importing site with company_id for cross-tenant import

class AssetImportItem(BaseModel):
    asset_id: Optional[str] = None
    site_id: Optional[str] = None
    asset_name: str
    asset_type: str
    serial_number: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    location: Optional[str] = None
    installation_date: Optional[str] = None
    health_score: Optional[int] = 100
    status: Optional[str] = "healthy"
    nameplate_data: Optional[dict] = None
    parameters: Optional[dict] = None
    is_locked: Optional[bool] = False
    company_id: Optional[str] = None  # Allow importing asset with company_id for cross-tenant import
    asset_photo_url: Optional[str] = None  # Asset image URL (fallback for external URLs)
    asset_photo_embedded: Optional[dict] = None  # Embedded base64 image data

class FullDeploymentImportRequest(BaseModel):
    company: Optional[CompanyImportData] = None
    users: Optional[List[UserImportData]] = None
    sites: Optional[List[SiteImportItem]] = None
    assets: Optional[List[AssetImportItem]] = None
    substations: Optional[List[SubstationImportItem]] = None
    equipment: Optional[List[EquipmentImportItem]] = None
    cross_module_links: Optional[List[dict]] = None  # List of {equipment_code, linked_asset_id}
    test_records: Optional[List[dict]] = None  # Test records for Analytics and Test Records features
    mode: str = "append"
    create_company_if_missing: bool = True

@router.get("/data/export")
async def export_monitoring_data(
    request: Request,
    include_substations: bool = True,
    include_equipment: bool = True,
    include_readings: bool = False,
    include_company: bool = False,
    include_users: bool = False,
    include_sites: bool = False,
    include_assets: bool = False,
    include_test_templates: bool = False,
    format: str = "json",
    portable: bool = True
):
    """
    Export all monitoring data for backup/migration.
    
    If portable=True (default): Creates a deployment-independent export that can be 
    imported to any system. Uses codes for linking, strips system IDs.
    
    If portable=False: Full export with all system fields (for backup only).
    
    If include_company=True: Includes company/organization info for full deployment migration.
    If include_users=True: Includes users with hashed passwords (they can login with same credentials).
    If include_sites=True: Includes sites from Asset Performance module.
    If include_assets=True: Includes assets from Asset Performance module.
    """
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    tenant_id = user_info.get("company_id")
    
    export_data = {
        "export_version": "3.0",
        "export_date": datetime.now(timezone.utc).isoformat(),
        "exported_by": user_info.get("user_name"),
        "portable": portable,
        "source_tenant": tenant_id if not portable else None,
        "data": {}
    }
    
    # Include company data if requested (for full deployment migration)
    if include_company and tenant_id:
        company = await db.companies.find_one({"company_id": tenant_id})
        if company:
            export_data["data"]["company"] = {
                "company_name": company.get("company_name"),
                "company_code": company.get("company_code"),
                "industry": company.get("industry"),
                "contact_email": company.get("contact_email"),
                "contact_phone": company.get("contact_phone"),
                "address": company.get("address"),
                "modules": company.get("subscription", {}).get("modules", {}),
                # Basic branding
                "subdomain": company.get("subdomain"),
                "app_name": company.get("app_name"),
                "primary_color": company.get("primary_color"),
                "secondary_color": company.get("secondary_color"),
                "logo_url": company.get("logo_url"),
                # Header customization
                "header_bg_color": company.get("header_bg_color"),
                "header_text_color": company.get("header_text_color"),
                "header_title": company.get("header_title"),
                "header_subtitle": company.get("header_subtitle"),
                "logo_white_url": company.get("logo_white_url"),
                # Login page customization
                "login_bg_image": company.get("login_bg_image"),
                "login_bg_overlay": company.get("login_bg_overlay"),
                "login_hide_left_panel": company.get("login_hide_left_panel"),
                # Legacy branding object (for backward compatibility)
                "branding": {
                    "primary_color": company.get("branding", {}).get("primary_color") or company.get("primary_color"),
                    "logo_url": company.get("branding", {}).get("logo_url") or company.get("logo_url")
                }
            }
    
    # Include users if requested
    if include_users and tenant_id:
        users = await db.users.find({"company_id": tenant_id}).to_list(length=100)
        export_data["data"]["users"] = []
        for user in users:
            export_data["data"]["users"].append({
                "user_id": user.get("user_id"),  # Include for reference
                "username": user.get("username"),
                "email": user.get("email"),
                "full_name": user.get("full_name"),
                "role": user.get("role"),
                "designation": user.get("designation"),
                "phone": user.get("phone"),
                "is_active": user.get("is_active", True),
                "regions": user.get("regions", []),
                "site_access": user.get("site_access", []),
                # Include hashed password so users can login with same credentials
                # Support both field names for compatibility
                "hashed_password": user.get("hashed_password") or user.get("password_hash"),
            })
        export_data["users_note"] = "Users exported with hashed passwords. They can login with the same credentials after import."
    
    # ============= SITES EXPORT (Asset Performance Module) =============
    site_id_to_code = {}  # Map for linking assets to sites
    
    if include_sites:
        site_filter = {"company_id": tenant_id} if tenant_id else {}
        sites_data = await db.sites.find(site_filter).to_list(length=500)
        
        if portable:
            portable_sites = []
            for site in sites_data:
                site_id_to_code[site.get("site_id")] = site.get("site_id")  # site_id is already readable
                portable_sites.append({
                    "site_id": site.get("site_id"),
                    "site_name": site.get("site_name"),
                    "location": site.get("location"),
                    "region": site.get("region"),
                    "region_name": site.get("region_name"),  # Include region_name for proper display
                    "status": site.get("status", "operational"),
                    "site_incharge": site.get("site_incharge"),
                    "total_assets": site.get("total_assets", 0),
                    "asset_breakdown": site.get("asset_breakdown", {}),
                    "company_id": site.get("company_id"),  # Include company_id for cross-tenant import
                })
            export_data["data"]["sites"] = portable_sites
        else:
            export_data["data"]["sites"] = serialize_doc(sites_data)
            for site in sites_data:
                site_id_to_code[site.get("site_id")] = site.get("site_id")
    
    # ============= ASSETS EXPORT (Asset Performance Module) =============
    if include_assets:
        asset_filter = {"company_id": tenant_id} if tenant_id else {}
        assets_data = await db.assets.find(asset_filter).to_list(length=5000)
        
        if portable:
            portable_assets = []
            images_embedded = 0
            for asset in assets_data:
                asset_export = {
                    "asset_id": asset.get("asset_id"),
                    "site_id": asset.get("site_id"),
                    "asset_name": asset.get("asset_name"),
                    "asset_type": asset.get("asset_type"),
                    "serial_number": asset.get("serial_number"),
                    "manufacturer": asset.get("manufacturer"),
                    "model": asset.get("model"),
                    "location": asset.get("location"),
                    "installation_date": asset.get("installation_date"),
                    "health_score": asset.get("health_score", 100),
                    "status": asset.get("status", "healthy"),
                    "nameplate_data": asset.get("nameplate_data", {}),
                    "parameters": asset.get("parameters", {}),
                    "is_locked": asset.get("is_locked", False),
                    "company_id": asset.get("company_id"),  # Include company_id for cross-tenant import
                    "asset_photo_url": asset.get("asset_photo_url"),  # Original URL (fallback)
                }
                
                # Embed image as base64 if exists
                photo_url = asset.get("asset_photo_url")
                if photo_url:
                    image_data = encode_image_to_base64(photo_url)
                    if image_data:
                        asset_export["asset_photo_embedded"] = image_data
                        images_embedded += 1
                
                portable_assets.append(asset_export)
            
            export_data["data"]["assets"] = portable_assets
            export_data["data"]["_images_embedded"] = images_embedded
        else:
            export_data["data"]["assets"] = serialize_doc(assets_data)
    
    # Build substation code map for equipment linking
    substation_id_to_code = {}
    
    if include_substations:
        substations = await db.mon_substations.find(tenant_filter).to_list(length=1000)
        
        if portable:
            # Portable format - include essential fields for recreation AND IDs for linking
            portable_substations = []
            for sub in substations:
                substation_id_to_code[sub.get("substation_id")] = sub.get("code") or sub.get("name")
                portable_substations.append({
                    "substation_id": sub.get("substation_id"),  # Include for cross-module linking
                    "name": sub.get("name"),
                    "code": sub.get("code"),
                    "region": sub.get("region"),
                    "region_name": sub.get("region_name"),
                    "voltage_level": sub.get("voltage_level"),
                    "latitude": sub.get("location", {}).get("latitude") or sub.get("latitude"),
                    "longitude": sub.get("location", {}).get("longitude") or sub.get("longitude"),
                    "address": sub.get("location", {}).get("address") or sub.get("address"),
                    "tenant_id": sub.get("tenant_id"),  # Include for multi-tenant support
                    "risk_score": sub.get("risk_score"),
                    "equipment_count": sub.get("equipment_count"),
                    "status": sub.get("status"),
                })
            export_data["data"]["substations"] = portable_substations
        else:
            export_data["data"]["substations"] = serialize_doc(substations)
            for sub in substations:
                substation_id_to_code[sub.get("substation_id")] = sub.get("code") or sub.get("name")
    
    if include_equipment:
        equipment = await db.mon_equipment.find(tenant_filter).to_list(length=5000)
        
        # Build a map of asset_id to asset_code for cross-module links
        asset_id_to_code = {}
        if portable:
            # Get all linked assets to map IDs to codes
            linked_asset_ids = [eq.get("linked_asset_id") for eq in equipment if eq.get("linked_asset_id")]
            if linked_asset_ids:
                assets = await db.assets.find({"asset_id": {"$in": linked_asset_ids}}).to_list(length=5000)
                for asset in assets:
                    # Use asset_id as the portable identifier (it's already human-readable like "AST-001")
                    asset_id_to_code[asset.get("asset_id")] = asset.get("asset_id")
        
        if portable:
            # Portable format - link to substation by code, include IDs for linking
            portable_equipment = []
            for eq in equipment:
                substation_code = substation_id_to_code.get(eq.get("substation_id"), "")
                eq_data = {
                    "equipment_id": eq.get("equipment_id"),  # Include for cross-module linking
                    "substation_id": eq.get("substation_id"),  # Include for linking
                    "substation_code": substation_code,
                    "equipment_type": eq.get("equipment_type"),
                    "name": eq.get("name"),
                    "code": eq.get("code"),
                    "rating": eq.get("rating"),
                    "manufacturer": eq.get("manufacturer"),
                    "installation_date": eq.get("installation_date"),
                    "health_status": eq.get("health_status", "healthy"),
                    "risk_score": eq.get("risk_score"),
                    "tenant_id": eq.get("tenant_id"),  # Include for multi-tenant support
                    # Include thresholds for customization
                    "thresholds": eq.get("thresholds"),
                }
                # Include cross-module link if exists
                if eq.get("linked_asset_id"):
                    eq_data["linked_asset_id"] = asset_id_to_code.get(eq.get("linked_asset_id"), eq.get("linked_asset_id"))
                
                portable_equipment.append(eq_data)
            export_data["data"]["equipment"] = portable_equipment
        else:
            export_data["data"]["equipment"] = serialize_doc(equipment)
    
    # Export cross-module links separately for clarity
    if portable and include_equipment:
        cross_module_links = []
        for eq in equipment:
            if eq.get("linked_asset_id"):
                cross_module_links.append({
                    "link_id": f"LINK-{eq.get('equipment_id', '')[-8:]}",  # Generate link ID from equipment ID
                    "equipment_id": eq.get("equipment_id"),
                    "equipment_code": eq.get("code"),
                    "linked_asset_id": eq.get("linked_asset_id"),
                    "company_id": eq.get("tenant_id"),
                })
        if cross_module_links:
            export_data["data"]["cross_module_links"] = cross_module_links
    
    # Export test records (for Test Records and Analytics features)
    if include_assets:
        # Get all asset IDs for this tenant
        asset_ids = [a.get("asset_id") for a in export_data["data"].get("assets", [])]
        if asset_ids:
            test_records = await db.test_records.find({"asset_id": {"$in": asset_ids}}).to_list(length=10000)
            if test_records:
                portable_test_records = []
                for record in test_records:
                    portable_test_records.append({
                        "record_id": record.get("record_id"),
                        "asset_id": record.get("asset_id"),
                        "test_code": record.get("test_code"),
                        "test_type": record.get("test_type"),
                        "test_name": record.get("test_name"),
                        "test_date": record.get("test_date"),
                        "status": record.get("status"),
                        "tested_by": record.get("tested_by"),
                        "parameters": record.get("parameters", {}),
                        "execution_id": record.get("execution_id"),
                        "test_definition_id": record.get("test_definition_id"),
                        "notes": record.get("notes"),
                    })
                export_data["data"]["test_records"] = portable_test_records
    
    # ============= TEST TEMPLATES EXPORT =============
    if include_test_templates:
        # Export global templates + company-specific templates
        template_query = {
            "is_active": True,
            "$or": [
                {"scope": "global"},
                {"company_id": tenant_id}
            ]
        }
        templates = await db.sop_templates.find(template_query).to_list(length=None)
        
        if templates:
            portable_templates = []
            for template in templates:
                portable_templates.append({
                    "template_code": template.get("template_code") or template.get("test_code"),
                    "template_name": template.get("template_name"),
                    "test_code": template.get("test_code"),
                    "name": template.get("name"),
                    "category": template.get("category"),
                    "description": template.get("description"),
                    "test_type": template.get("test_type"),
                    "test_mode": template.get("test_mode", "offline"),
                    "scope": template.get("scope", "global"),
                    "applicable_asset_types": template.get("applicable_asset_types", []),
                    "parameters": template.get("parameters", []),
                    "equipment_needed": template.get("equipment_needed", []),
                    "applicable_standards": template.get("applicable_standards", []),
                    "safety_precautions": template.get("safety_precautions", []),
                    "steps": template.get("steps", []),
                    "estimated_duration": template.get("estimated_duration"),
                    "version": template.get("version", "1.0"),
                })
            export_data["data"]["test_templates"] = portable_templates
    
    if include_readings and not portable:
        # Readings only make sense in non-portable mode (backup)
        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
        readings = await db.mon_readings.find({
            **tenant_filter,
            "timestamp": {"$gte": seven_days_ago}
        }).to_list(length=50000)
        export_data["data"]["readings"] = serialize_doc(readings)
    
    export_data["summary"] = {
        "substations_count": len(export_data["data"].get("substations", [])),
        "equipment_count": len(export_data["data"].get("equipment", [])),
        "readings_count": len(export_data["data"].get("readings", [])),
        "users_count": len(export_data["data"].get("users", [])),
        "sites_count": len(export_data["data"].get("sites", [])),
        "assets_count": len(export_data["data"].get("assets", [])),
        "cross_module_links_count": len(export_data["data"].get("cross_module_links", [])),
        "test_records_count": len(export_data["data"].get("test_records", [])),
        "test_templates_count": len(export_data["data"].get("test_templates", [])),
        "images_embedded_count": export_data["data"].get("_images_embedded", 0),
        "has_company": "company" in export_data["data"]
    }
    
    if portable:
        export_data["import_instructions"] = {
            "description": "This is a portable export. Import it to any DMS Insight deployment.",
            "linking": "Equipment is linked to substations via 'substation_code'. Assets are linked to sites via 'site_id'.",
            "ids": "System IDs will be auto-generated on import. Codes are used for matching.",
            "duplicates": "Items with matching codes will be skipped (not duplicated).",
            "users": "Users are exported with hashed passwords and site_access. They can login with their existing credentials after import.",
            "company": "If company data is included, it will be created automatically if it doesn't exist in target deployment.",
            "sites": "Sites from Asset Performance module are included with region assignments.",
            "assets": "Assets are linked to sites and include nameplate data and parameters.",
            "asset_images": "Asset images are embedded as base64 data and will be automatically saved to the uploads folder on import.",
            "cross_module_links": "Cross-module links between monitoring equipment and APM assets are preserved using asset IDs.",
            "test_records": "Test records (IR, PI, DGA, PD tests) are exported with all parameters. Used by Test Records tab and Analytics engine.",
            "test_templates": "Test templates (SOPs) are exported with all steps, parameters, and configurations. Matching templates by code on import."
        }
    
    return export_data

@router.get("/data/export/csv/substations")
async def export_substations_csv(request: Request):
    """Export substations as CSV format (portable - no system IDs)"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    substations = await db.mon_substations.find(tenant_filter).to_list(length=1000)
    
    # Portable CSV columns - no system IDs, only meaningful data
    columns = ["name", "code", "region", "region_name", "voltage_level", 
               "latitude", "longitude", "address"]
    
    rows = []
    for sub in substations:
        row = {
            "name": sub.get("name", ""),
            "code": sub.get("code", ""),
            "region": sub.get("region", ""),
            "region_name": sub.get("region_name", ""),
            "voltage_level": sub.get("voltage_level", ""),
            "latitude": sub.get("location", {}).get("latitude") or sub.get("latitude", ""),
            "longitude": sub.get("location", {}).get("longitude") or sub.get("longitude", ""),
            "address": sub.get("location", {}).get("address") or sub.get("address", ""),
        }
        rows.append(row)
    
    return {
        "columns": columns,
        "rows": rows,
        "total": len(rows),
        "portable": True,
        "note": "This CSV is portable. Import to any deployment - IDs will be auto-generated."
    }

@router.get("/data/export/csv/equipment")
async def export_equipment_csv(request: Request):
    """Export equipment as CSV format (portable - links via substation_code)"""
    user_info = get_user_from_headers(request)
    tenant_filter = get_tenant_filter(user_info)
    
    equipment = await db.mon_equipment.find(tenant_filter).to_list(length=5000)
    
    # Get substation mapping for codes
    substations = await db.mon_substations.find(tenant_filter).to_list(length=1000)
    substation_map = {s.get("substation_id"): s.get("code") or s.get("name") for s in substations}
    
    # Portable columns - use substation_code for linking, no system IDs
    columns = ["substation_code", "equipment_type", "name", "code", 
               "rating", "manufacturer", "installation_date", "health_status"]
    
    rows = []
    for eq in equipment:
        row = {
            "substation_code": substation_map.get(eq.get("substation_id"), ""),
            "equipment_type": eq.get("equipment_type", ""),
            "name": eq.get("name", ""),
            "code": eq.get("code", ""),
            "rating": eq.get("rating", ""),
            "manufacturer": eq.get("manufacturer", ""),
            "installation_date": eq.get("installation_date", ""),
            "health_status": eq.get("health_status", "healthy")
        }
        rows.append(row)
    
    return {
        "columns": columns,
        "rows": rows,
        "total": len(rows),
        "portable": True,
        "note": "Equipment links to substations via 'substation_code'. Import substations first."
    }

@router.get("/data/template/substations")
async def get_substations_template():
    """Get CSV template for substations import"""
    columns = ["name", "code", "region", "region_name", "voltage_level", 
               "latitude", "longitude", "address"]
    
    example_rows = [
        {
            "name": "Main Street Substation",
            "code": "MSS-001",
            "region": "western",
            "region_name": "Western Region",
            "voltage_level": "33kV",
            "latitude": "24.7136",
            "longitude": "46.6753",
            "address": "123 Main Street"
        },
        {
            "name": "Industrial Zone SS",
            "code": "IZS-002",
            "region": "eastern",
            "region_name": "Eastern Region",
            "voltage_level": "132kV",
            "latitude": "26.4207",
            "longitude": "50.0888",
            "address": "Industrial Area Block 5"
        }
    ]
    
    return {
        "columns": columns,
        "example_rows": example_rows,
        "instructions": {
            "name": "Required. Unique name for the substation",
            "code": "Optional. Short code for identification (auto-generated if blank)",
            "region": "Required. Region key: western, eastern, central, southern",
            "region_name": "Optional. Display name for region (auto-filled from region)",
            "voltage_level": "Optional. Default: 33kV. Examples: 11kV, 33kV, 132kV, 220kV",
            "latitude": "Optional. GPS latitude coordinate",
            "longitude": "Optional. GPS longitude coordinate",
            "address": "Optional. Physical address"
        }
    }

@router.get("/data/template/equipment")
async def get_equipment_template():
    """Get CSV template for equipment import"""
    columns = ["substation_code", "equipment_type", "name", "code", 
               "rating", "manufacturer", "installation_date"]
    
    example_rows = [
        {
            "substation_code": "MSS-001",
            "equipment_type": "power_transformer",
            "name": "Main Transformer T1",
            "code": "PT-001",
            "rating": "50 MVA",
            "manufacturer": "ABB",
            "installation_date": "2020-01-15"
        },
        {
            "substation_code": "MSS-001",
            "equipment_type": "circuit_breaker",
            "name": "CB Bay 1",
            "code": "CB-001",
            "rating": "1250A",
            "manufacturer": "Siemens",
            "installation_date": "2020-01-15"
        }
    ]
    
    return {
        "columns": columns,
        "example_rows": example_rows,
        "instructions": {
            "substation_code": "Required. Code of the substation this equipment belongs to",
            "equipment_type": "Required. Types: power_transformer, circuit_breaker, cable_termination, gis_switchgear, current_transformer, potential_transformer, surge_arrester, bus_bar",
            "name": "Required. Equipment name",
            "code": "Optional. Short code (auto-generated if blank)",
            "rating": "Optional. Equipment rating (e.g., 50 MVA, 1250A)",
            "manufacturer": "Optional. Manufacturer name",
            "installation_date": "Optional. Format: YYYY-MM-DD"
        }
    }

@router.post("/data/import")
async def import_monitoring_data(request: Request, import_data: BulkImportRequest):
    """
    Bulk import substations and equipment.
    Mode: 'append' adds to existing data, 'replace' clears existing data first.
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id", "")
    
    results = {
        "substations": {"imported": 0, "errors": [], "skipped": 0},
        "equipment": {"imported": 0, "errors": [], "skipped": 0},
        "cross_module_links": {"linked": 0, "errors": [], "skipped": 0}
    }
    
    # Region name mapping
    region_names = {
        "western": "Western Region",
        "eastern": "Eastern Region",
        "central": "Central Region",
        "southern": "Southern Region"
    }
    
    # If replace mode, clear existing data
    if import_data.mode == "replace":
        if import_data.substations:
            # Delete equipment first (foreign key dependency)
            await db.mon_equipment.delete_many({"tenant_id": tenant_id} if tenant_id else {})
            await db.mon_substations.delete_many({"tenant_id": tenant_id} if tenant_id else {})
            results["substations"]["replaced"] = True
        elif import_data.equipment:
            await db.mon_equipment.delete_many({"tenant_id": tenant_id} if tenant_id else {})
            results["equipment"]["replaced"] = True
    
    # Import substations
    substation_code_to_id = {}
    if import_data.substations:
        # First, get existing substations to avoid duplicates
        existing = await db.mon_substations.find(
            {"tenant_id": tenant_id} if tenant_id else {}
        ).to_list(length=1000)
        existing_codes = {s.get("code"): s.get("substation_id") for s in existing}
        existing_names = {s.get("name"): s.get("substation_id") for s in existing}
        
        for idx, sub in enumerate(import_data.substations):
            try:
                # Generate code if not provided
                code = sub.code or f"SS-{str(uuid.uuid4())[:8].upper()}"
                
                # Check for duplicates
                if code in existing_codes:
                    substation_code_to_id[code] = existing_codes[code]
                    results["substations"]["skipped"] += 1
                    continue
                if sub.name in existing_names:
                    substation_code_to_id[code] = existing_names[sub.name]
                    results["substations"]["skipped"] += 1
                    continue
                
                substation_id = f"sub_{uuid.uuid4().hex[:12]}"
                substation_code_to_id[code] = substation_id
                
                substation_doc = {
                    "substation_id": substation_id,
                    "name": sub.name,
                    "code": code,
                    "region": sub.region.lower(),
                    "region_name": sub.region_name or region_names.get(sub.region.lower(), sub.region),
                    "voltage_level": sub.voltage_level or "33kV",
                    "latitude": sub.latitude,
                    "longitude": sub.longitude,
                    "address": sub.address,
                    "status": "active",
                    "equipment_count": 0,
                    "alarm_count": 0,
                    "critical_count": 0,
                    "warning_count": 0,
                    "tenant_id": tenant_id,
                    "created_at": datetime.now(timezone.utc),
                    "created_by": user_info.get("user_name")
                }
                
                await db.mon_substations.insert_one(substation_doc)
                results["substations"]["imported"] += 1
                
            except Exception as e:
                results["substations"]["errors"].append({
                    "row": idx + 1,
                    "name": sub.name,
                    "error": str(e)
                })
    
    # Also load existing substations for equipment import
    all_substations = await db.mon_substations.find(
        {"tenant_id": tenant_id} if tenant_id else {}
    ).to_list(length=1000)
    for s in all_substations:
        if s.get("code"):
            substation_code_to_id[s["code"]] = s["substation_id"]
        # Also map by name as fallback
        substation_code_to_id[s["name"]] = s["substation_id"]
    
    # Import equipment
    if import_data.equipment:
        for idx, eq in enumerate(import_data.equipment):
            try:
                # Find substation by code
                substation_id = substation_code_to_id.get(eq.substation_code)
                if not substation_id:
                    results["equipment"]["errors"].append({
                        "row": idx + 1,
                        "name": eq.name,
                        "error": f"Substation not found: {eq.substation_code}"
                    })
                    continue
                
                # Get substation details for region
                substation = await db.mon_substations.find_one({"substation_id": substation_id})
                
                equipment_id = f"eq_{uuid.uuid4().hex[:12]}"
                code = eq.code or f"EQ-{str(uuid.uuid4())[:8].upper()}"
                
                equipment_doc = {
                    "equipment_id": equipment_id,
                    "substation_id": substation_id,
                    "substation_name": substation.get("name") if substation else "",
                    "region": substation.get("region") if substation else "",
                    "equipment_type": eq.equipment_type.lower().replace(" ", "_"),
                    "name": eq.name,
                    "code": code,
                    "rating": eq.rating,
                    "manufacturer": eq.manufacturer,
                    "installation_date": eq.installation_date,
                    "health_status": eq.health_status or "healthy",
                    "status": "online",
                    "tenant_id": tenant_id,
                    "created_at": datetime.now(timezone.utc),
                    "latest_reading": {
                        "pd_level_pc": 0,
                        "temperature_c": 25,
                        "humidity_percent": 50,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    },
                    "thresholds": {
                        "pd_warning_pc": 30,
                        "pd_critical_pc": 50,
                        "temp_warning_c": 65,
                        "temp_critical_c": 85
                    }
                }
                
                await db.mon_equipment.insert_one(equipment_doc)
                results["equipment"]["imported"] += 1
                
                # Update substation equipment count
                await db.mon_substations.update_one(
                    {"substation_id": substation_id},
                    {"$inc": {"equipment_count": 1}}
                )
                
            except Exception as e:
                results["equipment"]["errors"].append({
                    "row": idx + 1,
                    "name": eq.name,
                    "error": str(e)
                })
    
    # Process cross-module links
    if import_data.cross_module_links:
        link_results = await process_cross_module_links(import_data.cross_module_links, tenant_id, db)
        results["cross_module_links"] = link_results
    
    # Build message
    message_parts = []
    message_parts.append(f"Substations: {results['substations']['imported']} imported, {results['substations']['skipped']} skipped")
    message_parts.append(f"Equipment: {results['equipment']['imported']} imported")
    if results["cross_module_links"]["linked"] > 0 or results["cross_module_links"]["skipped"] > 0:
        message_parts.append(f"Cross-module links: {results['cross_module_links']['linked']} linked, {results['cross_module_links']['skipped']} skipped")
    
    return {
        "success": True,
        "results": results,
        "message": f"Import completed. {'. '.join(message_parts)}."
    }


async def process_cross_module_links(cross_module_links: List[dict], tenant_id: str, db) -> dict:
    """
    Process cross-module links between monitoring equipment and APM assets.
    Updates both equipment and asset records with bi-directional links.
    """
    results = {"linked": 0, "errors": [], "skipped": 0}
    
    if not cross_module_links:
        return results
    
    for link in cross_module_links:
        try:
            equipment_code = link.get("equipment_code")
            linked_asset_id = link.get("linked_asset_id")
            
            if not equipment_code or not linked_asset_id:
                results["errors"].append({
                    "equipment_code": equipment_code,
                    "error": "Missing equipment_code or linked_asset_id"
                })
                continue
            
            # Find equipment by code
            eq_query = {"code": equipment_code}
            if tenant_id:
                eq_query["tenant_id"] = tenant_id
            equipment = await db.mon_equipment.find_one(eq_query)
            
            if not equipment:
                results["errors"].append({
                    "equipment_code": equipment_code,
                    "error": f"Equipment not found: {equipment_code}"
                })
                continue
            
            # Check if asset exists
            asset = await db.assets.find_one({"asset_id": linked_asset_id})
            if not asset:
                # Asset doesn't exist - skip but note it
                results["skipped"] += 1
                results["errors"].append({
                    "equipment_code": equipment_code,
                    "error": f"Asset not found: {linked_asset_id}. Link will be created when asset exists."
                })
                # Still update equipment with the asset_id for future linking
                await db.mon_equipment.update_one(
                    {"equipment_id": equipment["equipment_id"]},
                    {"$set": {"linked_asset_id": linked_asset_id}}
                )
                continue
            
            # Update equipment with asset link
            await db.mon_equipment.update_one(
                {"equipment_id": equipment["equipment_id"]},
                {"$set": {"linked_asset_id": linked_asset_id}}
            )
            
            # Update asset with equipment link
            await db.assets.update_one(
                {"asset_id": linked_asset_id},
                {"$set": {
                    "linked_equipment_id": equipment["equipment_id"],
                    "linked_equipment_code": equipment_code
                }}
            )
            
            results["linked"] += 1
            
        except Exception as e:
            results["errors"].append({
                "equipment_code": link.get("equipment_code", "unknown"),
                "error": str(e)
            })
    
    return results


async def _update_company_branding(db, company_id: str, company_data):
    """
    Helper function to update company branding fields during import.
    Only updates fields that are provided (non-None) in the import data.
    """
    update_fields = {}
    
    # Basic branding
    if company_data.subdomain is not None:
        update_fields["subdomain"] = company_data.subdomain
    if company_data.app_name is not None:
        update_fields["app_name"] = company_data.app_name
    if company_data.primary_color is not None:
        update_fields["primary_color"] = company_data.primary_color
    if company_data.secondary_color is not None:
        update_fields["secondary_color"] = company_data.secondary_color
    if company_data.logo_url is not None:
        update_fields["logo_url"] = company_data.logo_url
        
    # Header customization
    if company_data.header_bg_color is not None:
        update_fields["header_bg_color"] = company_data.header_bg_color
    if company_data.header_text_color is not None:
        update_fields["header_text_color"] = company_data.header_text_color
    if company_data.header_title is not None:
        update_fields["header_title"] = company_data.header_title
    if company_data.header_subtitle is not None:
        update_fields["header_subtitle"] = company_data.header_subtitle
    if company_data.logo_white_url is not None:
        update_fields["logo_white_url"] = company_data.logo_white_url
        
    # Login page customization
    if company_data.login_bg_image is not None:
        update_fields["login_bg_image"] = company_data.login_bg_image
    if company_data.login_bg_overlay is not None:
        update_fields["login_bg_overlay"] = company_data.login_bg_overlay
    if company_data.login_hide_left_panel is not None:
        update_fields["login_hide_left_panel"] = company_data.login_hide_left_panel
        
    # Legacy branding object
    if company_data.branding is not None:
        update_fields["branding"] = company_data.branding
        
    # Only update if there are fields to update
    if update_fields:
        update_fields["updated_at"] = datetime.now(timezone.utc)
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": update_fields}
        )


@router.post("/data/import/full-deployment")
async def import_full_deployment(request: Request, import_data: FullDeploymentImportRequest):
    """
    Full deployment import - can create company/organization if it doesn't exist.
    Use this when migrating to a fresh deployment where the company hasn't been set up.
    
    Flow:
    1. If company data provided and create_company_if_missing=True, creates the company
    2. Imports substations
    3. Imports equipment
    
    Returns the created/used company_id for reference.
    """
    user_info = get_user_from_headers(request)
    user_role = user_info.get("user_role")
    user_company_id = user_info.get("company_id", "")
    
    results = {
        "company": {"created": False, "company_id": None, "message": ""},
        "users": {"imported": 0, "skipped": 0, "errors": []},
        "substations": {"imported": 0, "errors": [], "skipped": 0},
        "equipment": {"imported": 0, "errors": [], "skipped": 0},
        "cross_module_links": {"linked": 0, "errors": [], "skipped": 0}
    }
    
    tenant_id = user_company_id
    
    # Handle company creation/lookup
    if import_data.company and import_data.create_company_if_missing:
        company_data = import_data.company
        
        # Check if company already exists by name or code
        existing_company = await db.companies.find_one({
            "$or": [
                {"company_name": company_data.company_name},
                {"company_code": company_data.company_code} if company_data.company_code else {"company_code": None}
            ]
        })
        
        if existing_company:
            # Company exists - use it
            target_company_id = existing_company.get("company_id")
            
            # Non-master users can only import into their own company
            if user_role != "master" and user_company_id and target_company_id != user_company_id:
                # Company admin trying to import into a different company - use their own company instead
                tenant_id = user_company_id
                results["company"]["created"] = False
                results["company"]["company_id"] = user_company_id
                results["company"]["message"] = f"Data will be imported into your company (ignoring '{company_data.company_name}' from file)."
                # Update branding for user's own company if they have admin role
                if user_role == "admin":
                    await _update_company_branding(db, user_company_id, company_data)
                    results["company"]["message"] += " Branding settings applied."
            else:
                tenant_id = target_company_id
                results["company"]["created"] = False
                results["company"]["company_id"] = target_company_id
                # Update branding for existing company (master admin or own company)
                await _update_company_branding(db, target_company_id, company_data)
                results["company"]["message"] = f"Company '{company_data.company_name}' already exists. Using existing company. Branding settings applied."
        else:
            # Company doesn't exist - only master can create
            if user_role != "master":
                # Non-master user - import into their own company instead
                if user_company_id:
                    tenant_id = user_company_id
                    results["company"]["created"] = False
                    results["company"]["company_id"] = user_company_id
                    results["company"]["message"] = f"Company '{company_data.company_name}' not found. Data will be imported into your company."
                else:
                    raise HTTPException(
                        status_code=403, 
                        detail="Only master administrators can create new companies. Please login as master admin or import into an existing company."
                    )
            else:
                # Master user - create new company
                new_company_id = f"COMP-{uuid.uuid4().hex[:8].upper()}"
                new_company = {
                    "company_id": new_company_id,
                    "company_name": company_data.company_name,
                    "company_code": company_data.company_code or f"{company_data.company_name[:3].upper()}-{uuid.uuid4().hex[:4].upper()}",
                    "industry": company_data.industry or "Utilities",
                    "contact_email": company_data.contact_email,
                    "contact_phone": company_data.contact_phone,
                    "address": company_data.address,
                    "subscription": {
                        "plan": "enterprise",
                        "modules": company_data.modules or {
                            "asset_management": {"enabled": True},
                            "online_monitoring": {"enabled": True},
                            "production_testing": {"enabled": True}
                        },
                        "status": "active"
                    },
                    "status": "active",
                    "created_at": datetime.now(timezone.utc),
                    "created_by": user_info.get("user_name"),
                    "source": "imported"
                }
                
                # Add branding fields if provided
                if company_data.subdomain:
                    new_company["subdomain"] = company_data.subdomain
                if company_data.app_name:
                    new_company["app_name"] = company_data.app_name
                if company_data.primary_color:
                    new_company["primary_color"] = company_data.primary_color
                if company_data.secondary_color:
                    new_company["secondary_color"] = company_data.secondary_color
                if company_data.logo_url:
                    new_company["logo_url"] = company_data.logo_url
                    
                # Header customization
                if company_data.header_bg_color:
                    new_company["header_bg_color"] = company_data.header_bg_color
                if company_data.header_text_color:
                    new_company["header_text_color"] = company_data.header_text_color
                if company_data.header_title:
                    new_company["header_title"] = company_data.header_title
                if company_data.header_subtitle:
                    new_company["header_subtitle"] = company_data.header_subtitle
                if company_data.logo_white_url:
                    new_company["logo_white_url"] = company_data.logo_white_url
                    
                # Login page customization
                if company_data.login_bg_image:
                    new_company["login_bg_image"] = company_data.login_bg_image
                if company_data.login_bg_overlay:
                    new_company["login_bg_overlay"] = company_data.login_bg_overlay
                if company_data.login_hide_left_panel is not None:
                    new_company["login_hide_left_panel"] = company_data.login_hide_left_panel
                    
                # Legacy branding object (for backward compatibility)
                if company_data.branding:
                    new_company["branding"] = company_data.branding
                
                await db.companies.insert_one(new_company)
                tenant_id = new_company_id
                results["company"]["created"] = True
                results["company"]["company_id"] = new_company_id
                results["company"]["message"] = f"Company '{company_data.company_name}' created successfully."
    elif user_company_id:
        # No company in import data, use user's company
        tenant_id = user_company_id
        results["company"]["company_id"] = user_company_id
        results["company"]["message"] = "Using your company for import."
    
    # Import users if provided
    results["users"] = {"imported": 0, "errors": [], "skipped": 0}
    if import_data.users and tenant_id:
        for idx, user_data in enumerate(import_data.users):
            try:
                # Check if user already exists
                existing_user = await db.users.find_one({
                    "$or": [
                        {"username": user_data.username},
                        {"email": user_data.email} if user_data.email else {"email": None}
                    ]
                })
                
                if existing_user:
                    results["users"]["skipped"] += 1
                    continue
                
                # Create new user
                new_user_id = f"USR-{uuid.uuid4().hex[:8].upper()}"
                
                # Use hashed password from export (support both field names), or hash a new password
                import hashlib
                password_hash = user_data.hashed_password or user_data.password_hash
                if not password_hash and user_data.password:
                    # If plain password provided, hash it
                    password_hash = hashlib.sha256(user_data.password.encode()).hexdigest()
                elif not password_hash:
                    # Default password if none provided
                    password_hash = hashlib.sha256("ChangeMe@123".encode()).hexdigest()
                
                new_user = {
                    "user_id": new_user_id,
                    "username": user_data.username,
                    "email": user_data.email,
                    "full_name": user_data.full_name or user_data.username,
                    "role": user_data.role or "user",
                    "designation": user_data.designation,
                    "phone": user_data.phone,
                    "company_id": tenant_id,
                    "is_active": user_data.is_active if user_data.is_active is not None else True,
                    "regions": user_data.regions or [],
                    "site_access": user_data.site_access or [],
                    "password_hash": password_hash,
                    "hashed_password": password_hash,
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                await db.users.insert_one(new_user)
                results["users"]["imported"] += 1
                
            except Exception as e:
                results["users"]["errors"].append({
                    "row": idx + 1,
                    "username": user_data.username,
                    "error": str(e)
                })
    
    # ============= IMPORT SITES (Asset Performance Module) =============
    results["sites"] = {"imported": 0, "errors": [], "skipped": 0}
    site_id_map = {}  # Map imported site_id to actual site_id
    
    # Allow importing sites even without tenant_id (for master admin importing global data)
    if import_data.sites:
        for idx, site_data in enumerate(import_data.sites):
            try:
                # IMPORTANT: Always use tenant_id (the importing user's company) for sites
                # This ensures data is imported into the correct company, even when
                # the export file contains company_id from the source company
                site_target_company = tenant_id
                
                # Check if site already exists by site_id WITHIN the target company
                # This allows importing the same site to multiple companies
                existing_by_id = None
                if site_data.site_id and site_target_company:
                    existing_by_id = await db.sites.find_one({
                        "site_id": site_data.site_id,
                        "company_id": site_target_company
                    })
                
                if existing_by_id:
                    # Site exists by ID in target company - map it and skip
                    site_id_map[site_data.site_id] = existing_by_id.get("site_id")
                    results["sites"]["skipped"] += 1
                    continue
                
                # Check if site exists by name + company
                if site_target_company:
                    existing_by_name = await db.sites.find_one({
                        "company_id": site_target_company, 
                        "site_name": site_data.site_name
                    })
                    if existing_by_name:
                        site_id_map[site_data.site_id] = existing_by_name.get("site_id")
                        results["sites"]["skipped"] += 1
                        continue
                
                # Generate new site_id or use provided one
                new_site_id = site_data.site_id or f"SITE-{uuid.uuid4().hex[:8].upper()}"
                
                # Check if the proposed new site_id already exists
                id_exists = await db.sites.find_one({"site_id": new_site_id})
                if id_exists:
                    new_site_id = f"SITE-{uuid.uuid4().hex[:8].upper()}"
                
                site_id_map[site_data.site_id] = new_site_id
                
                # Region name mapping for auto-fill
                region_names = {
                    'central': 'Central Region',
                    'eastern': 'Eastern Region',
                    'western': 'Western Region',
                    'southern': 'Southern Region',
                    'northern': 'Northern Region',
                    'main': 'Main'
                }
                
                new_site = {
                    "site_id": new_site_id,
                    "site_name": site_data.site_name,
                    "location": site_data.location or "",
                    "region": site_data.region or "main",
                    "region_name": site_data.region_name or region_names.get((site_data.region or "main").lower(), site_data.region or "Main"),
                    "status": site_data.status or "operational",
                    "site_incharge": site_data.site_incharge,
                    "total_assets": site_data.total_assets or 0,
                    "asset_breakdown": site_data.asset_breakdown or {},
                    "company_id": site_target_company,
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                await db.sites.insert_one(new_site)
                results["sites"]["imported"] += 1
                
            except Exception as e:
                results["sites"]["errors"].append({
                    "row": idx + 1,
                    "site_name": site_data.site_name,
                    "error": str(e)
                })
    
    # ============= IMPORT ASSETS (Asset Performance Module) =============
    results["assets"] = {"imported": 0, "errors": [], "skipped": 0}
    asset_id_map = {}  # Map imported asset_id to actual asset_id (for test records)
    
    # Allow importing assets even without tenant_id (for master admin importing global data)
    if import_data.assets:
        for idx, asset_data in enumerate(import_data.assets):
            try:
                # IMPORTANT: Always use tenant_id (the importing user's company) for assets
                # This ensures data is imported into the correct company, even when
                # the export file contains company_id from the source company
                asset_company_id = tenant_id
                
                # First check if asset already exists by asset_id WITHIN the target company
                # This allows importing the same asset to multiple companies
                if asset_data.asset_id and asset_company_id:
                    existing_by_id = await db.assets.find_one({
                        "asset_id": asset_data.asset_id,
                        "company_id": asset_company_id
                    })
                    if existing_by_id:
                        asset_id_map[asset_data.asset_id] = existing_by_id.get("asset_id")
                        results["assets"]["skipped"] += 1
                        continue
                
                # Then check by serial number (if provided) or name + site + company
                existing_filter = {}
                if asset_data.serial_number:
                    existing_filter = {"serial_number": asset_data.serial_number}
                    if asset_company_id:
                        existing_filter["company_id"] = asset_company_id
                else:
                    existing_filter = {"asset_name": asset_data.asset_name}
                    if asset_company_id:
                        existing_filter["company_id"] = asset_company_id
                    if asset_data.site_id:
                        # Map to new site_id if available
                        mapped_site_id = site_id_map.get(asset_data.site_id, asset_data.site_id)
                        existing_filter["site_id"] = mapped_site_id
                
                existing_asset = await db.assets.find_one(existing_filter)
                
                if existing_asset:
                    asset_id_map[asset_data.asset_id] = existing_asset.get("asset_id")
                    results["assets"]["skipped"] += 1
                    continue
                
                # Generate new asset_id or use provided one
                new_asset_id = asset_data.asset_id or f"ASSET-{uuid.uuid4().hex[:8].upper()}"
                
                # Check if asset_id already exists (double check)
                id_exists = await db.assets.find_one({"asset_id": new_asset_id})
                if id_exists:
                    new_asset_id = f"ASSET-{uuid.uuid4().hex[:8].upper()}"
                
                # Map site_id to new ID
                mapped_site_id = site_id_map.get(asset_data.site_id, asset_data.site_id)
                
                new_asset = {
                    "asset_id": new_asset_id,
                    "site_id": mapped_site_id,
                    "asset_name": asset_data.asset_name,
                    "asset_type": asset_data.asset_type,
                    "serial_number": asset_data.serial_number,
                    "manufacturer": asset_data.manufacturer,
                    "model": asset_data.model,
                    "location": asset_data.location,
                    "installation_date": asset_data.installation_date,
                    "health_score": asset_data.health_score or 100,
                    "status": asset_data.status or "healthy",
                    "nameplate_data": asset_data.nameplate_data or {},
                    "parameters": asset_data.parameters or {},
                    "is_locked": asset_data.is_locked or False,
                    "company_id": asset_company_id,
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                # Handle embedded image (base64) - save to uploads and set URL
                embedded_image = getattr(asset_data, 'asset_photo_embedded', None)
                if embedded_image and isinstance(embedded_image, dict):
                    saved_url = decode_base64_to_image(embedded_image, new_asset_id)
                    if saved_url:
                        new_asset["asset_photo_url"] = saved_url
                        if "images_restored" not in results:
                            results["images_restored"] = 0
                        results["images_restored"] += 1
                elif getattr(asset_data, 'asset_photo_url', None):
                    # Fallback to original URL (for external images)
                    new_asset["asset_photo_url"] = asset_data.asset_photo_url
                
                await db.assets.insert_one(new_asset)
                # Track mapping from original asset_id to new asset_id
                asset_id_map[asset_data.asset_id] = new_asset_id
                results["assets"]["imported"] += 1
                
            except Exception as e:
                results["assets"]["errors"].append({
                    "row": idx + 1,
                    "asset_name": asset_data.asset_name,
                    "error": str(e)
                })
    
    # Now import substations and equipment using the determined tenant_id
    region_names = {
        "western": "Western Region",
        "eastern": "Eastern Region",
        "central": "Central Region",
        "southern": "Southern Region"
    }
    
    # Handle replace mode
    if import_data.mode == "replace" and tenant_id:
        if import_data.substations:
            await db.mon_equipment.delete_many({"tenant_id": tenant_id})
            await db.mon_substations.delete_many({"tenant_id": tenant_id})
            results["substations"]["replaced"] = True
        elif import_data.equipment:
            await db.mon_equipment.delete_many({"tenant_id": tenant_id})
            results["equipment"]["replaced"] = True
    
    # Import substations
    substation_code_to_id = {}
    if import_data.substations:
        existing = await db.mon_substations.find(
            {"tenant_id": tenant_id} if tenant_id else {}
        ).to_list(length=1000)
        existing_codes = {s.get("code"): s.get("substation_id") for s in existing}
        existing_names = {s.get("name"): s.get("substation_id") for s in existing}
        
        for idx, sub in enumerate(import_data.substations):
            try:
                code = sub.code or f"SS-{str(uuid.uuid4())[:8].upper()}"
                
                if code in existing_codes:
                    substation_code_to_id[code] = existing_codes[code]
                    results["substations"]["skipped"] += 1
                    continue
                if sub.name in existing_names:
                    substation_code_to_id[code] = existing_names[sub.name]
                    results["substations"]["skipped"] += 1
                    continue
                
                substation_id = f"sub_{uuid.uuid4().hex[:12]}"
                substation_code_to_id[code] = substation_id
                
                substation_doc = {
                    "substation_id": substation_id,
                    "name": sub.name,
                    "code": code,
                    "region": sub.region.lower(),
                    "region_name": sub.region_name or region_names.get(sub.region.lower(), sub.region),
                    "voltage_level": sub.voltage_level or "33kV",
                    "latitude": sub.latitude,
                    "longitude": sub.longitude,
                    "address": sub.address,
                    "status": "active",
                    "equipment_count": 0,
                    "alarm_count": 0,
                    "tenant_id": tenant_id,
                    "created_at": datetime.now(timezone.utc),
                    "created_by": user_info.get("user_name"),
                    "source": "imported"
                }
                
                await db.mon_substations.insert_one(substation_doc)
                results["substations"]["imported"] += 1
                
            except Exception as e:
                results["substations"]["errors"].append({
                    "row": idx + 1,
                    "name": sub.name,
                    "error": str(e)
                })
    
    # Load all substations for equipment import
    all_substations = await db.mon_substations.find(
        {"tenant_id": tenant_id} if tenant_id else {}
    ).to_list(length=1000)
    for s in all_substations:
        if s.get("code"):
            substation_code_to_id[s["code"]] = s["substation_id"]
        substation_code_to_id[s["name"]] = s["substation_id"]
    
    # Import equipment
    if import_data.equipment:
        # Get existing equipment codes for duplicate checking
        existing_equipment = await db.mon_equipment.find(
            {"tenant_id": tenant_id} if tenant_id else {}
        ).to_list(length=10000)
        existing_eq_codes = {e.get("code") for e in existing_equipment if e.get("code")}
        existing_eq_names_by_substation = {
            (e.get("substation_id"), e.get("name")): e.get("equipment_id") 
            for e in existing_equipment
        }
        
        for idx, eq in enumerate(import_data.equipment):
            try:
                substation_id = substation_code_to_id.get(eq.substation_code)
                if not substation_id:
                    results["equipment"]["errors"].append({
                        "row": idx + 1,
                        "name": eq.name,
                        "error": f"Substation not found: {eq.substation_code}"
                    })
                    continue
                
                # Check for duplicates by code or by name+substation
                code = eq.code or f"EQ-{str(uuid.uuid4())[:8].upper()}"
                if code in existing_eq_codes:
                    results["equipment"]["skipped"] += 1
                    continue
                
                if (substation_id, eq.name) in existing_eq_names_by_substation:
                    results["equipment"]["skipped"] += 1
                    continue
                
                substation = await db.mon_substations.find_one({"substation_id": substation_id})
                
                equipment_id = f"eq_{uuid.uuid4().hex[:12]}"
                
                equipment_doc = {
                    "equipment_id": equipment_id,
                    "substation_id": substation_id,
                    "substation_name": substation.get("name") if substation else "",
                    "region": substation.get("region") if substation else "",
                    "equipment_type": eq.equipment_type.lower().replace(" ", "_"),
                    "name": eq.name,
                    "code": code,
                    "rating": eq.rating,
                    "manufacturer": eq.manufacturer,
                    "installation_date": eq.installation_date,
                    "health_status": eq.health_status or "healthy",
                    "status": "online",
                    "tenant_id": tenant_id,
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                await db.mon_equipment.insert_one(equipment_doc)
                results["equipment"]["imported"] += 1
                
                # Track the new code to avoid duplicates within the same import
                existing_eq_codes.add(code)
                existing_eq_names_by_substation[(substation_id, eq.name)] = equipment_id
                
                await db.mon_substations.update_one(
                    {"substation_id": substation_id},
                    {"$inc": {"equipment_count": 1}}
                )
                
            except Exception as e:
                results["equipment"]["errors"].append({
                    "row": idx + 1,
                    "name": eq.name,
                    "error": str(e)
                })
    
    # Process cross-module links
    if import_data.cross_module_links:
        link_results = await process_cross_module_links(import_data.cross_module_links, tenant_id, db)
        results["cross_module_links"] = link_results
    
    # Import test records (for Test Records and Analytics features)
    results["test_records"] = {"imported": 0, "skipped": 0, "errors": []}
    if hasattr(import_data, 'test_records') and import_data.test_records:
        # Get assets belonging to the target company to scope duplicate check
        target_company_assets = await db.assets.find({"company_id": tenant_id}).to_list(length=10000)
        target_asset_ids = {a.get("asset_id") for a in target_company_assets}
        
        # Get existing test records ONLY for assets in the target company
        existing_records = await db.test_records.find({
            "asset_id": {"$in": list(target_asset_ids)}
        }).to_list(length=10000) if target_asset_ids else []
        existing_record_ids = {r.get("record_id") for r in existing_records if r.get("record_id")}
        existing_test_codes = {(r.get("asset_id"), r.get("test_code")) for r in existing_records}
        
        for idx, record in enumerate(import_data.test_records):
            try:
                record_data = record if isinstance(record, dict) else record.dict() if hasattr(record, 'dict') else vars(record)
                
                # Map asset_id to new ID if it was remapped during import
                original_asset_id = record_data.get("asset_id")
                mapped_asset_id = asset_id_map.get(original_asset_id, original_asset_id)
                
                # Skip if the mapped asset doesn't exist in target company
                if mapped_asset_id not in target_asset_ids:
                    results["test_records"]["skipped"] += 1
                    continue
                
                # Skip if same asset+test_code combination exists (using mapped asset_id)
                if (mapped_asset_id, record_data.get("test_code")) in existing_test_codes:
                    results["test_records"]["skipped"] += 1
                    continue
                
                # Generate new record_id to avoid conflicts across companies
                record_id = f"REC-{uuid.uuid4().hex[:8].upper()}"
                
                test_record_doc = {
                    "record_id": record_id,
                    "asset_id": mapped_asset_id,  # Use the mapped asset ID
                    "test_code": record_data.get("test_code"),
                    "test_type": record_data.get("test_type"),
                    "test_name": record_data.get("test_name"),
                    "test_date": record_data.get("test_date"),
                    "status": record_data.get("status", "Passed"),
                    "tested_by": record_data.get("tested_by", "Imported"),
                    "parameters": record_data.get("parameters", {}),
                    "execution_id": record_data.get("execution_id"),
                    "test_definition_id": record_data.get("test_definition_id"),
                    "notes": record_data.get("notes"),
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                await db.test_records.insert_one(test_record_doc)
                results["test_records"]["imported"] += 1
                
                # Track to avoid duplicates within same import
                existing_record_ids.add(record_id)
                existing_test_codes.add((mapped_asset_id, record_data.get("test_code")))
                
            except Exception as e:
                results["test_records"]["errors"].append({
                    "row": idx + 1,
                    "error": str(e)
                })
    
    # Import test templates (SOPs)
    results["test_templates"] = {"imported": 0, "updated": 0, "skipped": 0, "errors": []}
    if hasattr(import_data, 'test_templates') and import_data.test_templates:
        existing_templates = await db.sop_templates.find({}).to_list(length=1000)
        existing_codes = {t.get("template_code") or t.get("test_code") for t in existing_templates}
        
        for idx, template in enumerate(import_data.test_templates):
            try:
                template_data = template if isinstance(template, dict) else template.dict() if hasattr(template, 'dict') else vars(template)
                template_code = template_data.get("template_code") or template_data.get("test_code")
                
                if template_code in existing_codes:
                    # Skip if exists (append mode)
                    results["test_templates"]["skipped"] += 1
                    continue
                
                # Create new template
                template_id = f"TPL-{uuid.uuid4().hex[:8].upper()}"
                template_doc = {
                    "template_id": template_id,
                    "template_code": template_code,
                    "test_code": template_code,
                    "template_name": template_data.get("template_name") or template_data.get("name"),
                    "name": template_data.get("name") or template_data.get("template_name"),
                    "category": template_data.get("category"),
                    "description": template_data.get("description"),
                    "test_type": template_data.get("test_type"),
                    "test_mode": template_data.get("test_mode", "offline"),
                    "scope": template_data.get("scope", "global"),
                    "applicable_asset_types": template_data.get("applicable_asset_types", []),
                    "parameters": template_data.get("parameters", []),
                    "equipment_needed": template_data.get("equipment_needed", []),
                    "applicable_standards": template_data.get("applicable_standards", []),
                    "safety_precautions": template_data.get("safety_precautions", []),
                    "steps": template_data.get("steps", []),
                    "estimated_duration": template_data.get("estimated_duration"),
                    "version": template_data.get("version", "1.0"),
                    "is_active": True,
                    "created_at": datetime.now(timezone.utc),
                    "source": "imported"
                }
                
                await db.sop_templates.insert_one(template_doc)
                results["test_templates"]["imported"] += 1
                existing_codes.add(template_code)
                
            except Exception as e:
                results["test_templates"]["errors"].append({
                    "row": idx + 1,
                    "template_code": template_code if 'template_code' in dir() else "unknown",
                    "error": str(e)
                })
    
    # Build message
    message_parts = []
    message_parts.append(f"Company: {results['company']['message']}")
    message_parts.append(f"Users: {results['users']['imported']} imported")
    message_parts.append(f"Sites: {results['sites']['imported']} imported, {results['sites']['skipped']} skipped")
    message_parts.append(f"Assets: {results['assets']['imported']} imported, {results['assets']['skipped']} skipped")
    if results.get("images_restored", 0) > 0:
        message_parts.append(f"Images: {results['images_restored']} restored")
    message_parts.append(f"Substations: {results['substations']['imported']} imported")
    message_parts.append(f"Equipment: {results['equipment']['imported']} imported")
    if results["cross_module_links"]["linked"] > 0 or results["cross_module_links"]["skipped"] > 0:
        message_parts.append(f"Cross-module links: {results['cross_module_links']['linked']} linked, {results['cross_module_links']['skipped']} skipped")
    if results["test_records"]["imported"] > 0 or results["test_records"]["skipped"] > 0:
        message_parts.append(f"Test records: {results['test_records']['imported']} imported, {results['test_records']['skipped']} skipped")
    if results["test_templates"]["imported"] > 0 or results["test_templates"]["skipped"] > 0:
        message_parts.append(f"Test templates: {results['test_templates']['imported']} imported, {results['test_templates']['skipped']} skipped")
    
    return {
        "success": True,
        "results": results,
        "tenant_id": tenant_id,
        "message": f"Full deployment import completed. {' '.join(message_parts)}."
    }


@router.delete("/data/clear")
async def clear_monitoring_data(
    request: Request,
    clear_substations: bool = False,
    clear_equipment: bool = False,
    clear_readings: bool = False,
    clear_alarms: bool = False,
    confirm: str = ""
):
    """
    Clear monitoring data. Requires confirmation string "DELETE" to proceed.
    Use with caution!
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id", "")
    
    if confirm != "DELETE":
        raise HTTPException(
            status_code=400, 
            detail="Confirmation required. Pass confirm='DELETE' to proceed."
        )
    
    if user_info.get("user_role") not in ["master", "admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    tenant_filter = {"tenant_id": tenant_id} if tenant_id else {}
    deleted = {}
    
    if clear_readings:
        result = await db.mon_readings.delete_many(tenant_filter)
        deleted["readings"] = result.deleted_count
    
    if clear_alarms:
        result = await db.mon_alarms.delete_many(tenant_filter)
        deleted["alarms"] = result.deleted_count
    
    if clear_equipment:
        result = await db.mon_equipment.delete_many(tenant_filter)
        deleted["equipment"] = result.deleted_count
    
    if clear_substations:
        result = await db.mon_substations.delete_many(tenant_filter)
        deleted["substations"] = result.deleted_count
    
    return {
        "success": True,
        "deleted": deleted,
        "message": "Data cleared successfully"
    }
