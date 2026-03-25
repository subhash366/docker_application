"""
Cross-Module Linking Routes
Manages links between Online Monitoring Equipment and Asset Performance Module (APM)

Scenarios handled:
1. Link existing APM asset to monitoring equipment
2. Create new APM asset from monitoring equipment
3. Link existing monitoring equipment to APM asset
4. Unlink equipment from asset
5. Sync names between modules
6. License-based enable/disable
7. Bulk operations
"""
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone
import uuid

router = APIRouter(prefix="/api/module-links", tags=["Cross-Module Linking"])

# Database reference (will be set by init function)
db = None

def serialize_doc(doc):
    """Convert MongoDB document for JSON serialization"""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(d) for d in doc]
    if isinstance(doc, dict):
        result = {}
        for key, value in doc.items():
            if key == '_id':
                continue
            result[key] = serialize_doc(value)
        return result
    return doc

def get_user_from_headers(request: Request):
    """Extract user info from request headers"""
    return {
        "user_id": request.headers.get("X-User-Id"),
        "user_name": request.headers.get("X-User-Name", "Unknown User"),
        "user_role": request.headers.get("X-User-Role", "user"),
        "company_id": request.headers.get("X-Company-Id")
    }

def init_module_links_routes(database):
    """Initialize routes with database connection"""
    global db
    db = database

# ============= DATA MODELS =============

class LinkEquipmentToAssetRequest(BaseModel):
    equipment_id: str
    asset_id: str
    sync_names: bool = False  # If True, sync equipment name to asset name

class CreateAssetFromEquipmentRequest(BaseModel):
    equipment_id: str
    site_id: str
    additional_fields: Optional[dict] = None

class UnlinkRequest(BaseModel):
    equipment_id: Optional[str] = None
    asset_id: Optional[str] = None
    preserve_data: bool = True  # Keep data in both modules, just remove link

class BulkLinkRequest(BaseModel):
    links: List[dict]  # [{"equipment_id": "...", "asset_id": "..."}]
    sync_names: bool = False

class LinkStatusUpdateRequest(BaseModel):
    link_id: str
    status: str  # "active", "disabled", "pending"
    reason: Optional[str] = None

# ============= HELPER FUNCTIONS =============

async def get_link_stats(tenant_id: str = None):
    """Get statistics about cross-module links"""
    query = {}
    if tenant_id:
        query["tenant_id"] = tenant_id
    
    # Count linked equipment
    linked_equipment = await db.mon_equipment.count_documents({
        **query,
        "linked_asset_id": {"$exists": True, "$ne": None}
    })
    
    # Count total equipment
    total_equipment = await db.mon_equipment.count_documents(query if query else {})
    
    # Count linked assets
    linked_assets = await db.assets.count_documents({
        "linked_equipment_id": {"$exists": True, "$ne": None}
    })
    
    # Count total assets
    total_assets = await db.assets.count_documents({})
    
    return {
        "equipment": {
            "total": total_equipment,
            "linked": linked_equipment,
            "unlinked": total_equipment - linked_equipment
        },
        "assets": {
            "total": total_assets,
            "linked": linked_assets,
            "unlinked": total_assets - linked_assets
        }
    }

async def check_license_limits(tenant_id: str, module: str = "asset_management"):
    """Check if tenant has available license slots for linking"""
    # Get company subscription
    company = await db.companies.find_one({"company_id": tenant_id})
    if not company:
        return {"allowed": True, "limit": None, "used": 0}  # No restrictions for unknown
    
    modules = company.get("subscription", {}).get("modules", {})
    module_config = modules.get(module, {})
    
    if not module_config.get("enabled", False):
        return {"allowed": False, "reason": "Module not enabled", "limit": 0, "used": 0}
    
    # Check if there's a count limit
    license_limit = module_config.get("asset_limit")
    if not license_limit:
        return {"allowed": True, "limit": None, "used": 0}  # Unlimited
    
    # Count current linked assets for this tenant
    current_linked = await db.assets.count_documents({
        "company_id": tenant_id,
        "linked_equipment_id": {"$exists": True, "$ne": None},
        "link_status": {"$ne": "disabled"}
    })
    
    return {
        "allowed": current_linked < license_limit,
        "limit": license_limit,
        "used": current_linked,
        "remaining": license_limit - current_linked
    }

# ============= ENDPOINTS =============

@router.get("/stats")
async def get_linking_statistics(request: Request):
    """Get overall cross-module linking statistics"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id") if user_info.get("user_role") != "master" else None
    
    stats = await get_link_stats(tenant_id)
    license_status = await check_license_limits(tenant_id) if tenant_id else {"allowed": True, "limit": None}
    
    return {
        "stats": stats,
        "license": license_status
    }

@router.get("/equipment/unlinked")
async def get_unlinked_equipment(request: Request):
    """Get monitoring equipment that is not linked to any APM asset"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    query = {
        "$or": [
            {"linked_asset_id": {"$exists": False}},
            {"linked_asset_id": None}
        ]
    }
    if tenant_id and user_info.get("user_role") != "master":
        query["tenant_id"] = tenant_id
    
    equipment = await db.mon_equipment.find(query).to_list(length=500)
    
    return {
        "count": len(equipment),
        "equipment": [serialize_doc(eq) for eq in equipment]
    }

@router.get("/assets/unlinked")
async def get_unlinked_assets(request: Request):
    """Get APM assets that are not linked to any monitoring equipment"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    query = {
        "$or": [
            {"linked_equipment_id": {"$exists": False}},
            {"linked_equipment_id": None}
        ]
    }
    if tenant_id and user_info.get("user_role") != "master":
        query["company_id"] = tenant_id
    
    assets = await db.assets.find(query).to_list(length=500)
    
    return {
        "count": len(assets),
        "assets": [serialize_doc(a) for a in assets]
    }

@router.get("/linked")
async def get_all_links(request: Request, status: Optional[str] = None):
    """Get all cross-module links"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Query equipment with links
    eq_query = {"linked_asset_id": {"$exists": True, "$ne": None}}
    if status:
        eq_query["link_status"] = status
    if tenant_id and user_info.get("user_role") != "master":
        eq_query["tenant_id"] = tenant_id
    
    linked_equipment = await db.mon_equipment.find(eq_query).to_list(length=500)
    
    # Build link details
    links = []
    for eq in linked_equipment:
        asset = await db.assets.find_one({"asset_id": eq.get("linked_asset_id")})
        links.append({
            "link_id": f"{eq.get('equipment_id')}_{eq.get('linked_asset_id')}",
            "equipment": {
                "equipment_id": eq.get("equipment_id"),
                "name": eq.get("name"),
                "code": eq.get("code"),
                "type": eq.get("equipment_type"),
                "substation": eq.get("substation_name"),
                "health_status": eq.get("health_status")
            },
            "asset": {
                "asset_id": asset.get("asset_id") if asset else None,
                "name": asset.get("asset_name") if asset else "Asset not found",
                "type": asset.get("asset_type") if asset else None,
                "site": asset.get("site_id") if asset else None,
                "status": asset.get("status") if asset else None
            } if asset else None,
            "link_status": eq.get("link_status", "active"),
            "linked_at": eq.get("linked_at"),
            "names_synced": eq.get("name") == (asset.get("asset_name") if asset else "")
        })
    
    return {
        "count": len(links),
        "links": links
    }

@router.get("/by-asset/{asset_id}")
async def get_linked_equipment_by_asset(request: Request, asset_id: str):
    """Get monitoring equipment linked to a specific APM asset"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Find equipment linked to this asset
    eq_query = {"linked_asset_id": asset_id}
    if tenant_id and user_info.get("user_role") != "master":
        eq_query["tenant_id"] = tenant_id
    
    linked_equipment = await db.mon_equipment.find(eq_query).to_list(length=10)
    
    equipment_list = []
    for eq in linked_equipment:
        # Get substation details
        substation = await db.mon_substations.find_one({"substation_id": eq.get("substation_id")})
        
        equipment_list.append({
            "equipment_id": eq.get("equipment_id"),
            "name": eq.get("name"),
            "code": eq.get("code"),
            "equipment_type": eq.get("equipment_type"),
            "substation_id": eq.get("substation_id"),
            "substation_name": substation.get("name") if substation else eq.get("substation_name"),
            "health_status": eq.get("health_status"),
            "risk_score": eq.get("risk_score"),
            "status": eq.get("status"),
            "region": eq.get("region") or (substation.get("region") if substation else None),
            "linked_at": eq.get("linked_at")
        })
    
    return {
        "asset_id": asset_id,
        "count": len(equipment_list),
        "equipment": equipment_list
    }

@router.post("/link")
async def link_equipment_to_asset(request: Request, link_request: LinkEquipmentToAssetRequest):
    """Link a monitoring equipment to an APM asset"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Check license limits
    license_check = await check_license_limits(tenant_id)
    if not license_check.get("allowed"):
        raise HTTPException(
            status_code=403, 
            detail=f"License limit reached. {license_check.get('reason', 'Cannot add more linked assets.')}"
        )
    
    # Get equipment
    equipment = await db.mon_equipment.find_one({"equipment_id": link_request.equipment_id})
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Get asset
    asset = await db.assets.find_one({"asset_id": link_request.asset_id})
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Check if already linked
    if equipment.get("linked_asset_id"):
        raise HTTPException(
            status_code=400, 
            detail=f"Equipment already linked to asset {equipment.get('linked_asset_id')}"
        )
    
    # Update equipment with link
    equipment_update = {
        "linked_asset_id": link_request.asset_id,
        "link_status": "active",
        "linked_at": datetime.now(timezone.utc),
        "linked_by": user_info.get("user_name")
    }
    
    # Sync names if requested
    if link_request.sync_names:
        equipment_update["name"] = asset.get("asset_name")
    
    await db.mon_equipment.update_one(
        {"equipment_id": link_request.equipment_id},
        {"$set": equipment_update}
    )
    
    # Update asset with equipment link
    await db.assets.update_one(
        {"asset_id": link_request.asset_id},
        {"$set": {
            "linked_equipment_id": link_request.equipment_id,
            "linked_equipment_code": equipment.get("code"),
            "monitoring_enabled": True,
            "link_updated_at": datetime.now(timezone.utc)
        }}
    )
    
    return {
        "success": True,
        "message": f"Equipment {link_request.equipment_id} linked to asset {link_request.asset_id}",
        "link_id": f"{link_request.equipment_id}_{link_request.asset_id}",
        "names_synced": link_request.sync_names
    }

@router.post("/create-asset-from-equipment")
async def create_asset_from_equipment(request: Request, create_request: CreateAssetFromEquipmentRequest):
    """Create a new APM asset from monitoring equipment and link them"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Check license limits
    license_check = await check_license_limits(tenant_id)
    if not license_check.get("allowed"):
        raise HTTPException(
            status_code=403, 
            detail=f"License limit reached. {license_check.get('reason', 'Cannot create more assets.')}"
        )
    
    # Get equipment
    equipment = await db.mon_equipment.find_one({"equipment_id": create_request.equipment_id})
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Check if equipment already linked
    if equipment.get("linked_asset_id"):
        raise HTTPException(
            status_code=400, 
            detail=f"Equipment already linked to asset {equipment.get('linked_asset_id')}"
        )
    
    # Map equipment type to asset type
    type_mapping = {
        'power_transformer': 'Transformer',
        'gis_switchgear': 'GIS Switchgear',
        'cable_termination': 'Cable Termination',
        'circuit_breaker': 'Circuit Breaker',
        'current_transformer': 'Current Transformer',
        'potential_transformer': 'Potential Transformer',
        'surge_arrester': 'Surge Arrester',
        'bus_bar': 'Bus Bar',
        'cable_joint': 'Cable Joint',
        'bushing': 'Bushing'
    }
    
    # Create new asset
    asset_id = f"AST-{uuid.uuid4().hex[:8].upper()}"
    asset_type = type_mapping.get(equipment.get("equipment_type", ""), 
                                   equipment.get("equipment_type", "Equipment").replace("_", " ").title())
    
    new_asset = {
        "asset_id": asset_id,
        "company_id": tenant_id or equipment.get("tenant_id"),
        "site_id": create_request.site_id,
        "site_ids": [create_request.site_id],
        "asset_name": equipment.get("name"),
        "asset_type": asset_type,
        "manufacturer": equipment.get("manufacturer"),
        "model": equipment.get("rating"),
        "serial_number": equipment.get("code"),
        "code": equipment.get("code"),
        "status": "operational",
        "health_score": 85,
        "linked_equipment_id": create_request.equipment_id,
        "linked_equipment_code": equipment.get("code"),
        "monitoring_enabled": True,
        "source": "created_from_monitoring",
        "created_at": datetime.now(timezone.utc),
        "created_by": user_info.get("user_name"),
        **(create_request.additional_fields or {})
    }
    
    await db.assets.insert_one(new_asset)
    
    # Update equipment with link
    await db.mon_equipment.update_one(
        {"equipment_id": create_request.equipment_id},
        {"$set": {
            "linked_asset_id": asset_id,
            "link_status": "active",
            "linked_at": datetime.now(timezone.utc),
            "linked_by": user_info.get("user_name")
        }}
    )
    
    return {
        "success": True,
        "message": f"Asset {asset_id} created from equipment {create_request.equipment_id}",
        "asset": serialize_doc(new_asset),
        "link_id": f"{create_request.equipment_id}_{asset_id}"
    }

@router.post("/unlink")
async def unlink_equipment_from_asset(request: Request, unlink_request: UnlinkRequest):
    """Unlink equipment from asset"""
    user_info = get_user_from_headers(request)
    
    if not unlink_request.equipment_id and not unlink_request.asset_id:
        raise HTTPException(status_code=400, detail="Either equipment_id or asset_id is required")
    
    # Find the link
    if unlink_request.equipment_id:
        equipment = await db.mon_equipment.find_one({"equipment_id": unlink_request.equipment_id})
        if not equipment or not equipment.get("linked_asset_id"):
            raise HTTPException(status_code=404, detail="No link found for this equipment")
        asset_id = equipment.get("linked_asset_id")
        equipment_id = unlink_request.equipment_id
    else:
        asset = await db.assets.find_one({"asset_id": unlink_request.asset_id})
        if not asset or not asset.get("linked_equipment_id"):
            raise HTTPException(status_code=404, detail="No link found for this asset")
        equipment_id = asset.get("linked_equipment_id")
        asset_id = unlink_request.asset_id
    
    # Remove link from equipment
    await db.mon_equipment.update_one(
        {"equipment_id": equipment_id},
        {"$set": {
            "linked_asset_id": None,
            "link_status": None,
            "unlinked_at": datetime.now(timezone.utc),
            "unlinked_by": user_info.get("user_name")
        }}
    )
    
    # Remove link from asset
    await db.assets.update_one(
        {"asset_id": asset_id},
        {"$set": {
            "linked_equipment_id": None,
            "linked_equipment_code": None,
            "monitoring_enabled": False,
            "link_updated_at": datetime.now(timezone.utc)
        }}
    )
    
    return {
        "success": True,
        "message": f"Unlinked equipment {equipment_id} from asset {asset_id}",
        "equipment_id": equipment_id,
        "asset_id": asset_id
    }

@router.put("/link-status")
async def update_link_status(request: Request, status_update: LinkStatusUpdateRequest):
    """Update link status (enable/disable for license management)"""
    user_info = get_user_from_headers(request)
    
    # Parse link_id
    parts = status_update.link_id.split("_")
    if len(parts) < 2:
        raise HTTPException(status_code=400, detail="Invalid link_id format")
    
    equipment_id = parts[0]
    
    # If enabling, check license
    if status_update.status == "active":
        tenant_id = user_info.get("company_id")
        license_check = await check_license_limits(tenant_id)
        if not license_check.get("allowed"):
            raise HTTPException(
                status_code=403, 
                detail=f"License limit reached. Cannot enable link."
            )
    
    # Update status
    await db.mon_equipment.update_one(
        {"equipment_id": equipment_id},
        {"$set": {
            "link_status": status_update.status,
            "link_status_reason": status_update.reason,
            "link_status_updated_at": datetime.now(timezone.utc),
            "link_status_updated_by": user_info.get("user_name")
        }}
    )
    
    return {
        "success": True,
        "message": f"Link status updated to {status_update.status}",
        "link_id": status_update.link_id,
        "status": status_update.status
    }

@router.post("/sync-names")
async def sync_names(request: Request, equipment_id: str, direction: str = "equipment_to_asset"):
    """Sync names between linked equipment and asset"""
    user_info = get_user_from_headers(request)
    
    equipment = await db.mon_equipment.find_one({"equipment_id": equipment_id})
    if not equipment or not equipment.get("linked_asset_id"):
        raise HTTPException(status_code=404, detail="No link found for this equipment")
    
    asset = await db.assets.find_one({"asset_id": equipment.get("linked_asset_id")})
    if not asset:
        raise HTTPException(status_code=404, detail="Linked asset not found")
    
    if direction == "equipment_to_asset":
        # Update asset name to match equipment
        await db.assets.update_one(
            {"asset_id": asset.get("asset_id")},
            {"$set": {"asset_name": equipment.get("name"), "name_synced_at": datetime.now(timezone.utc)}}
        )
        new_name = equipment.get("name")
    else:
        # Update equipment name to match asset
        await db.mon_equipment.update_one(
            {"equipment_id": equipment_id},
            {"$set": {"name": asset.get("asset_name"), "name_synced_at": datetime.now(timezone.utc)}}
        )
        new_name = asset.get("asset_name")
    
    return {
        "success": True,
        "message": f"Names synced: {new_name}",
        "direction": direction,
        "synced_name": new_name
    }

@router.post("/bulk-link")
async def bulk_link_equipment_to_assets(request: Request, bulk_request: BulkLinkRequest):
    """Bulk link multiple equipment to assets"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    results = {
        "success": [],
        "failed": [],
        "skipped": []
    }
    
    for link in bulk_request.links:
        try:
            equipment_id = link.get("equipment_id")
            asset_id = link.get("asset_id")
            
            if not equipment_id or not asset_id:
                results["skipped"].append({"link": link, "reason": "Missing equipment_id or asset_id"})
                continue
            
            # Check if already linked
            equipment = await db.mon_equipment.find_one({"equipment_id": equipment_id})
            if equipment and equipment.get("linked_asset_id"):
                results["skipped"].append({
                    "equipment_id": equipment_id, 
                    "reason": f"Already linked to {equipment.get('linked_asset_id')}"
                })
                continue
            
            # Perform link
            link_req = LinkEquipmentToAssetRequest(
                equipment_id=equipment_id,
                asset_id=asset_id,
                sync_names=bulk_request.sync_names
            )
            
            # Call the link function directly
            await db.mon_equipment.update_one(
                {"equipment_id": equipment_id},
                {"$set": {
                    "linked_asset_id": asset_id,
                    "link_status": "active",
                    "linked_at": datetime.now(timezone.utc),
                    "linked_by": user_info.get("user_name")
                }}
            )
            
            await db.assets.update_one(
                {"asset_id": asset_id},
                {"$set": {
                    "linked_equipment_id": equipment_id,
                    "monitoring_enabled": True,
                    "link_updated_at": datetime.now(timezone.utc)
                }}
            )
            
            results["success"].append({"equipment_id": equipment_id, "asset_id": asset_id})
            
        except Exception as e:
            results["failed"].append({"link": link, "error": str(e)})
    
    return {
        "total_requested": len(bulk_request.links),
        "success_count": len(results["success"]),
        "failed_count": len(results["failed"]),
        "skipped_count": len(results["skipped"]),
        "results": results
    }

@router.get("/suggestions")
async def get_link_suggestions(request: Request):
    """Get AI-powered suggestions for linking based on name/code matching"""
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id")
    
    # Get unlinked equipment
    eq_query = {
        "$or": [
            {"linked_asset_id": {"$exists": False}},
            {"linked_asset_id": None}
        ]
    }
    if tenant_id and user_info.get("user_role") != "master":
        eq_query["tenant_id"] = tenant_id
    
    unlinked_equipment = await db.mon_equipment.find(eq_query).to_list(length=200)
    
    # Get unlinked assets
    asset_query = {
        "$or": [
            {"linked_equipment_id": {"$exists": False}},
            {"linked_equipment_id": None}
        ]
    }
    if tenant_id and user_info.get("user_role") != "master":
        asset_query["company_id"] = tenant_id
    
    unlinked_assets = await db.assets.find(asset_query).to_list(length=500)
    
    # Find potential matches based on code/name similarity
    suggestions = []
    for eq in unlinked_equipment:
        eq_code = eq.get("code", "").lower()
        eq_name = eq.get("name", "").lower()
        
        for asset in unlinked_assets:
            asset_code = asset.get("serial_number", "") or asset.get("code", "")
            asset_name = asset.get("asset_name", "").lower()
            
            # Calculate match score
            score = 0
            match_reasons = []
            
            # Exact code match
            if eq_code and asset_code and eq_code.lower() == asset_code.lower():
                score += 100
                match_reasons.append("Exact code match")
            
            # Name contains equipment name
            if eq_name and eq_name in asset_name:
                score += 50
                match_reasons.append("Name match")
            
            # Same type
            type_mapping = {
                'power_transformer': 'transformer',
                'gis_switchgear': 'gis switchgear',
                'cable_termination': 'cable termination'
            }
            eq_type = type_mapping.get(eq.get("equipment_type", ""), eq.get("equipment_type", ""))
            if eq_type and eq_type.lower() in asset.get("asset_type", "").lower():
                score += 30
                match_reasons.append("Type match")
            
            if score >= 50:  # Only suggest if reasonable match
                suggestions.append({
                    "equipment": {
                        "equipment_id": eq.get("equipment_id"),
                        "name": eq.get("name"),
                        "code": eq.get("code"),
                        "type": eq.get("equipment_type")
                    },
                    "asset": {
                        "asset_id": asset.get("asset_id"),
                        "name": asset.get("asset_name"),
                        "code": asset_code,
                        "type": asset.get("asset_type")
                    },
                    "match_score": score,
                    "match_reasons": match_reasons
                })
    
    # Sort by score
    suggestions.sort(key=lambda x: x["match_score"], reverse=True)
    
    return {
        "suggestions_count": len(suggestions),
        "suggestions": suggestions[:20]  # Return top 20
    }
