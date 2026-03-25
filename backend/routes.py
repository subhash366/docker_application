"""
API Routes for DMS Insight Backend
All routes are prefixed with /api
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Request, Body
from typing import List, Optional
from models import (
    Site, SiteCreate, SiteUpdate, Asset, AssetCreate, Test, TestCreate,
    TestRecord, TestRecordCreate, Alert, AlertCreate,
    CompanyStats, MaintenanceSchedule, MaintenanceScheduleCreate,
    TestExecution, TestExecutionCreate, TestExecutionUpdate, TestStepCompletion,
    SOPTemplate, SOPTemplateCreate, SOPTemplateUpdate,
    User, UserCreate, UserUpdate, UserResponse, PasswordChange, PasswordReset, LoginRequest,
    ReportTemplate, ReportTemplateCreate, ReportTemplateElement,
    GeneratedReport, GeneratedReportCreate,
    SalesOrder, OfflineSession, AssetLock, AdminUnlock,
    Company, CompanyCreate, CompanyUpdate,
    CompanyTestCustomization, CompanyTestCustomizationCreate, CompanyTestCustomizationUpdate,
    TemplateChangeNotification, TemplateChangeNotificationCreate,
    ResolvedTestTemplate, CompanyBrandingUpdate, ParameterOverride, TestParameter,
    AssetType, AssetTypeCreate, AssetTypeUpdate, AssetTypeTemplate,
    AuditLog, AuditLogCreate, AuditFieldChange, AuditBackup
)
from motor.motor_asyncio import AsyncIOMotorClient
import os
import uuid
from datetime import datetime, timezone, timedelta
import aiofiles
from pathlib import Path
import bcrypt
import hashlib
import json
from nameplate_library import get_nameplate_parameters, get_all_parameters

# Database connection (will be injected from server.py)
db = None

def init_routes(database):
    """Initialize routes with database connection"""
    global db
    db = database
    return router

router = APIRouter(prefix="/api")

# ============= UTILITY FUNCTIONS =============
def serialize_doc(doc):
    """Remove MongoDB _id field"""
    if doc and '_id' in doc:
        doc.pop('_id')
    return doc


def safe_serialize_user(user: dict, company_name: str = None) -> dict:
    """
    Safely serialize a user document with defensive handling for all fields.
    Ensures no field is ever missing and handles all edge cases.
    """
    if not user:
        return None
    
    # Remove sensitive and MongoDB fields
    user.pop("_id", None)
    user.pop("hashed_password", None)
    user.pop("password_hash", None)
    user.pop("password", None)
    
    # Handle datetime fields safely
    def safe_datetime(value, fallback=None):
        if value is None:
            return fallback or datetime.now(timezone.utc)
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value.replace('Z', '+00:00'))
            except:
                return fallback or datetime.now(timezone.utc)
        return fallback or datetime.now(timezone.utc)
    
    created_at = safe_datetime(user.get("created_at"))
    updated_at = safe_datetime(user.get("updated_at"), created_at)
    
    # Build safe user dict with all fields having proper defaults
    return {
        "user_id": user.get("user_id", "UNKNOWN"),
        "username": user.get("username", "unknown"),
        "email": user.get("email"),
        "full_name": user.get("full_name"),
        "role": user.get("role", "user"),
        "company_id": user.get("company_id"),
        "company_name": company_name,
        "site_access": user.get("site_access") if isinstance(user.get("site_access"), list) else [],
        "phone": user.get("phone"),
        "designation": user.get("designation"),
        "regions": user.get("regions") if isinstance(user.get("regions"), list) else [],
        "must_change_password": bool(user.get("must_change_password", True)),
        "is_active": bool(user.get("is_active", True)) if user.get("is_active") is not None else True,
        "created_by": user.get("created_by"),
        "created_at": created_at,
        "updated_at": updated_at,
    }


def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


# ============= AUDIT TRAIL UTILITY FUNCTIONS (SOC2 COMPLIANT) =============
def compute_audit_checksum(audit_data: dict) -> str:
    """Compute SHA256 checksum for audit log integrity verification"""
    # Create deterministic string representation
    data_str = json.dumps(audit_data, sort_keys=True, default=str)
    return hashlib.sha256(data_str.encode()).hexdigest()


def detect_changes(old_data: dict, new_data: dict, ignore_fields: list = None) -> list:
    """Detect field-level changes between old and new data"""
    ignore_fields = ignore_fields or ['_id', 'updated_at', 'created_at']
    changes = []
    
    all_keys = set(old_data.keys()) | set(new_data.keys())
    
    for key in all_keys:
        if key in ignore_fields:
            continue
        old_val = old_data.get(key)
        new_val = new_data.get(key)
        
        # Convert to comparable format
        if isinstance(old_val, datetime):
            old_val = old_val.isoformat() if old_val else None
        if isinstance(new_val, datetime):
            new_val = new_val.isoformat() if new_val else None
            
        if old_val != new_val:
            changes.append({
                "field_name": key,
                "old_value": old_val,
                "new_value": new_val
            })
    
    return changes


async def create_audit_log(
    user_id: str,
    user_name: str,
    user_role: str,
    entity_type: str,
    action: str,
    summary: str,
    entity_id: str = None,
    entity_name: str = None,
    company_id: str = None,
    changes: list = None,
    ip_address: str = None,
    user_agent: str = None,
    session_id: str = None
):
    """Create an immutable audit log entry (SOC2 compliant)"""
    audit_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc)
    
    audit_entry = {
        "audit_id": audit_id,
        "user_id": user_id,
        "user_name": user_name,
        "user_role": user_role,
        "company_id": company_id,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entity_name": entity_name,
        "action": action,
        "changes": changes or [],
        "summary": summary,
        "timestamp": timestamp,
        "ip_address": ip_address,
        "user_agent": user_agent,
        "session_id": session_id,
    }
    
    # Compute checksum for tamper detection
    audit_entry["checksum"] = compute_audit_checksum(audit_entry)
    
    await db.audit_logs.insert_one(audit_entry)
    return audit_id


def get_user_from_headers(request: Request) -> dict:
    """Extract user info from request headers"""
    return {
        "user_id": request.headers.get("X-User-Id", "unknown"),
        "user_name": request.headers.get("X-User-Name", "Unknown User"),
        "user_role": request.headers.get("X-User-Role", "unknown"),
        "company_id": request.headers.get("X-Company-Id"),
    }


# ============= VERSION INFO API =============

@router.get("/version")
async def get_version_info():
    """
    Get application version information.
    Public endpoint - no authentication required.
    """
    try:
        # Read VERSION.json file
        version_file_path = Path(__file__).parent.parent / "VERSION.json"
        
        if version_file_path.exists():
            async with aiofiles.open(version_file_path, 'r') as f:
                content = await f.read()
                version_data = json.loads(content)
        else:
            # Fallback if file doesn't exist
            version_data = {
                "version": "unknown",
                "customer_code": "DMS",
                "customer_name": "DMS Insight"
            }
        
        # Add build date (file modification time or current time)
        build_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        
        return {
            "version": version_data.get("version", "unknown"),
            "customer_code": version_data.get("customer_code", "DMS"),
            "customer_name": version_data.get("customer_name", "DMS Insight"),
            "full_version": f"v{version_data.get('version', 'unknown')}-{version_data.get('customer_code', 'DMS')}",
            "release_date": version_data.get("release_date"),
            "release_type": version_data.get("release_type", "stable"),
            "build_date": build_date,
            "modules": version_data.get("modules", []),
            "features_in_release": version_data.get("features_in_release", [])
        }
    except Exception as e:
        return {
            "version": "unknown",
            "customer_code": "DMS",
            "full_version": "v-unknown-DMS",
            "error": str(e)
        }


@router.get("/version/changelog")
async def get_changelog():
    """
    Get the changelog/release notes.
    Public endpoint.
    """
    try:
        changelog_path = Path(__file__).parent.parent / "CHANGELOG.md"
        
        if changelog_path.exists():
            async with aiofiles.open(changelog_path, 'r') as f:
                content = await f.read()
            return {
                "changelog": content,
                "format": "markdown"
            }
        else:
            return {
                "changelog": "# Changelog\n\nNo changelog available.",
                "format": "markdown"
            }
    except Exception as e:
        return {
            "changelog": f"# Error\n\nFailed to load changelog: {str(e)}",
            "format": "markdown"
        }


# ============= AUTHENTICATION API =============
@router.post("/auth/login")
async def login(credentials: LoginRequest):
    """
    Authenticate user and return user details
    """
    try:
        # Find user by username
        user = await db.users.find_one({"username": credentials.username})
        
        if not user:
            # Log failed login attempt
            await create_audit_log(
                user_id="unknown",
                user_name=credentials.username,
                user_role="unknown",
                entity_type="auth",
                action="LOGIN_FAILED",
                summary=f"Failed login attempt for username: {credentials.username}"
            )
            raise HTTPException(status_code=401, detail="Invalid username or password")
        
        # Check if user is active
        if not user.get("is_active", True):
            await create_audit_log(
                user_id=user.get("user_id"),
                user_name=user.get("username"),
                user_role=user.get("role"),
                company_id=user.get("company_id"),
                entity_type="auth",
                action="LOGIN_FAILED",
                summary=f"Login blocked - account deactivated: {user.get('username')}"
            )
            raise HTTPException(status_code=403, detail="User account is deactivated")
        
        # Verify password
        if not verify_password(credentials.password, user.get("hashed_password", "")):
            await create_audit_log(
                user_id=user.get("user_id"),
                user_name=user.get("username"),
                user_role=user.get("role"),
                company_id=user.get("company_id"),
                entity_type="auth",
                action="LOGIN_FAILED",
                summary=f"Failed login - invalid password: {user.get('username')}"
            )
            raise HTTPException(status_code=401, detail="Invalid username or password")
        
        # Log successful login
        await create_audit_log(
            user_id=user.get("user_id"),
            user_name=user.get("username"),
            user_role=user.get("role"),
            company_id=user.get("company_id"),
            entity_type="auth",
            action="LOGIN",
            summary=f"User logged in: {user.get('username')} ({user.get('role')})"
        )
        
        # Remove sensitive data
        user = serialize_doc(user)
        user.pop("hashed_password", None)
        
        return {
            "success": True,
            "user": user,
            "message": "Login successful"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@router.post("/auth/change-password")
async def change_password(user_id: str, password_data: PasswordChange):
    """
    Allow users to change their own password
    """
    try:
        # Find user
        user = await db.users.find_one({"user_id": user_id})
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Verify old password
        if not verify_password(password_data.old_password, user.get("hashed_password", "")):
            raise HTTPException(status_code=401, detail="Current password is incorrect")
        
        # Hash new password
        new_hashed = hash_password(password_data.new_password)
        
        # Update password and clear must_change_password flag
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {
                "hashed_password": new_hashed,
                "must_change_password": False,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {
            "success": True,
            "message": "Password changed successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Password change failed: {str(e)}")


# ============= COMPANY MANAGEMENT API (Master Only) =============
@router.get("/companies", response_model=List[Company])
async def get_companies():
    """
    Get all companies (master only)
    """
    companies = await db.companies.find().to_list(length=None)
    
    # Remove _id fields
    for company in companies:
        serialize_doc(company)
    
    return companies


@router.get("/companies/{company_id}")
async def get_company(company_id: str):
    """
    Get company by ID (master only)
    """
    company = await db.companies.find_one({"company_id": company_id})
    
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    
    return serialize_doc(company)


@router.post("/companies", response_model=Company)
async def create_company(company_data: CompanyCreate):
    """
    Create new company (master only)
    """
    try:
        # Check if company code already exists
        existing = await db.companies.find_one({"company_code": company_data.company_code})
        if existing:
            raise HTTPException(status_code=400, detail="Company code already exists")
        
        # Create company document
        import uuid
        company_dict = {
            "company_id": str(uuid.uuid4()),
            "company_name": company_data.company_name,
            "company_code": company_data.company_code,
            "industry": company_data.industry,
            "contact_email": company_data.contact_email,
            "contact_phone": company_data.contact_phone,
            "address": company_data.address,
            "website": company_data.website,
            "subscription_plan": company_data.subscription_plan,
            "max_users": company_data.max_users,
            "max_assets": company_data.max_assets,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        await db.companies.insert_one(company_dict)
        
        return serialize_doc(company_dict)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create company: {str(e)}")


@router.put("/companies/{company_id}")
async def update_company(company_id: str, company_data: CompanyUpdate):
    """
    Update company details (master only)
    """
    try:
        # Check if company exists
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Build update dict (only include provided fields)
        update_dict = {
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        if company_data.company_name is not None:
            update_dict["company_name"] = company_data.company_name
        if company_data.industry is not None:
            update_dict["industry"] = company_data.industry
        if company_data.contact_email is not None:
            update_dict["contact_email"] = company_data.contact_email
        if company_data.contact_phone is not None:
            update_dict["contact_phone"] = company_data.contact_phone
        if company_data.address is not None:
            update_dict["address"] = company_data.address
        if company_data.website is not None:
            update_dict["website"] = company_data.website
        if company_data.is_active is not None:
            update_dict["is_active"] = company_data.is_active
        if company_data.subscription_plan is not None:
            update_dict["subscription_plan"] = company_data.subscription_plan
        if company_data.max_users is not None:
            update_dict["max_users"] = company_data.max_users
        if company_data.max_assets is not None:
            update_dict["max_assets"] = company_data.max_assets
        
        # Update company
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": update_dict}
        )
        
        # Get updated company
        updated_company = await db.companies.find_one({"company_id": company_id})
        return serialize_doc(updated_company)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update company: {str(e)}")


# ============= MODULE ACCESS CONFIGURATION API =============
# Available modules in the system
AVAILABLE_MODULES = {
    "asset_management": {
        "name": "Asset Management",
        "description": "Manage assets, sites, and maintenance schedules",
        "icon": "Building2"
    },
    "production_testing": {
        "name": "Production Testing",
        "description": "Factory acceptance testing and quality control",
        "icon": "ClipboardCheck"
    },
    "online_monitoring": {
        "name": "Online Monitoring",
        "description": "Real-time equipment monitoring and diagnostics",
        "icon": "Activity"
    },
    "process_industry": {
        "name": "Process Industry",
        "description": "Process industry specific monitoring and analytics",
        "icon": "Factory"
    },
    "iso_50001": {
        "name": "ISO 50001",
        "description": "Energy management system compliance",
        "icon": "Leaf"
    }
}

@router.get("/modules/available")
async def get_available_modules():
    """
    Get list of all available modules in the system (master only)
    """
    return AVAILABLE_MODULES


@router.get("/companies/{company_id}/modules")
async def get_company_modules(company_id: str):
    """
    Get module configuration for a specific company (master only)
    """
    try:
        company = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Get subscription modules or return default (all disabled)
        subscription = company.get("subscription", {})
        modules = subscription.get("modules", {})
        
        # Ensure all available modules are represented
        result = {}
        for module_key in AVAILABLE_MODULES:
            if module_key in modules:
                result[module_key] = modules[module_key]
            else:
                result[module_key] = {"enabled": False}
        
        return {
            "company_id": company_id,
            "company_name": company.get("company_name", ""),
            "subscription_plan": subscription.get("plan", company.get("subscription_plan", "basic")),
            "modules": result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get company modules: {str(e)}")


@router.put("/companies/{company_id}/modules")
async def update_company_modules(company_id: str, modules_data: dict):
    """
    Update module configuration for a specific company (master only)
    Expected payload: { "modules": { "module_key": { "enabled": true/false, "tier": "basic/pro/enterprise" }, ... } }
    """
    try:
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        modules_update = modules_data.get("modules", {})
        
        # Validate module keys
        for module_key in modules_update:
            if module_key not in AVAILABLE_MODULES:
                raise HTTPException(status_code=400, detail=f"Invalid module key: {module_key}")
        
        # Build update for each module
        update_dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        
        for module_key, module_config in modules_update.items():
            enabled = module_config.get("enabled", False)
            tier = module_config.get("tier", "basic")
            
            module_data = {"enabled": enabled}
            if enabled:
                module_data["tier"] = tier
                module_data["activated_at"] = datetime.now(timezone.utc).isoformat()
                
                # Handle module-specific configurations
                if module_key == "production_testing":
                    allowed_categories = module_config.get("allowed_categories", [])
                    if allowed_categories:
                        module_data["allowed_categories"] = allowed_categories
            
            update_dict[f"subscription.modules.{module_key}"] = module_data
        
        # Update the company
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": update_dict}
        )
        
        # Return updated modules
        updated_company = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
        subscription = updated_company.get("subscription", {})
        
        return {
            "company_id": company_id,
            "company_name": updated_company.get("company_name", ""),
            "modules": subscription.get("modules", {}),
            "message": "Module configuration updated successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update company modules: {str(e)}")


# ============= FEATURE FLAGS SYSTEM =============

# Available feature flags organized by module
AVAILABLE_FEATURES = {
    # Asset Performance Module Features
    "assets.predictive_analytics": {
        "name": "Predictive Analytics",
        "description": "AI-powered failure prediction and maintenance recommendations",
        "module": "asset_management",
        "category": "analytics",
        "default": False
    },
    "assets.custom_test_types": {
        "name": "Custom Test Types",
        "description": "Create and manage custom test type specifications",
        "module": "asset_management",
        "category": "configuration",
        "default": True
    },
    "assets.bulk_import": {
        "name": "Bulk Import/Export",
        "description": "Import and export assets in bulk via CSV/JSON",
        "module": "asset_management",
        "category": "data",
        "default": True
    },
    "assets.health_trending": {
        "name": "Health Score Trending",
        "description": "Historical health score charts and trend analysis",
        "module": "asset_management",
        "category": "analytics",
        "default": True
    },
    
    # Production Testing Module Features
    "production.audit_workflow": {
        "name": "Audit Workflow",
        "description": "Third-party audit testing and compliance workflow",
        "module": "production_testing",
        "category": "workflow",
        "default": False
    },
    "production.batch_testing": {
        "name": "Batch Testing",
        "description": "Execute tests on multiple units simultaneously",
        "module": "production_testing",
        "category": "workflow",
        "default": True
    },
    "production.certificate_generation": {
        "name": "Certificate Generation",
        "description": "Generate PDF test certificates for passed units",
        "module": "production_testing",
        "category": "output",
        "default": False
    },
    "production.external_lab_integration": {
        "name": "External Lab Integration",
        "description": "Send samples and receive results from external labs",
        "module": "production_testing",
        "category": "integration",
        "default": False
    },
    "production.supervisor_dashboard": {
        "name": "Supervisor Dashboard",
        "description": "Overview dashboard for production supervisors",
        "module": "production_testing",
        "category": "dashboard",
        "default": True
    },
    "production.custom_specifications": {
        "name": "Custom Test Specifications",
        "description": "Create company-specific test specifications",
        "module": "production_testing",
        "category": "configuration",
        "default": True
    },
    
    # Online Monitoring Module Features
    "monitoring.real_time_alerts": {
        "name": "Real-time Alerts",
        "description": "Instant notifications for threshold breaches",
        "module": "online_monitoring",
        "category": "alerts",
        "default": True
    },
    "monitoring.api_integration": {
        "name": "External API Integration",
        "description": "Sync data from external IoT monitoring systems",
        "module": "online_monitoring",
        "category": "integration",
        "default": False
    },
    "monitoring.custom_dashboards": {
        "name": "Custom Dashboards",
        "description": "Create and save custom dashboard layouts",
        "module": "online_monitoring",
        "category": "dashboard",
        "default": False
    },
    "monitoring.data_export": {
        "name": "Data Export",
        "description": "Export monitoring data to CSV/JSON",
        "module": "online_monitoring",
        "category": "data",
        "default": True
    },
    "monitoring.trend_analysis": {
        "name": "Trend Analysis",
        "description": "Long-term trend charts and pattern detection",
        "module": "online_monitoring",
        "category": "analytics",
        "default": True
    },
    
    # Administration Features
    "admin.demo_generator": {
        "name": "Demo Company Generator",
        "description": "AI-powered demo company creation",
        "module": "administration",
        "category": "tools",
        "default": True  # Master admin only anyway
    },
    "admin.factory_reset": {
        "name": "Factory Reset",
        "description": "Reset company data to clean state",
        "module": "administration",
        "category": "tools",
        "default": True  # Master admin only anyway
    },
    "admin.user_impersonation": {
        "name": "User Impersonation",
        "description": "Login as another user for support purposes",
        "module": "administration",
        "category": "tools",
        "default": False
    }
}

# Workflow variants that can be configured per company
WORKFLOW_VARIANTS = {
    "production_approval": {
        "name": "Production Approval Workflow",
        "description": "How test results are approved",
        "options": {
            "standard": "Standard - Test → Review → Approve",
            "simplified": "Simplified - Test → Approve",
            "extended": "Extended - Test → QC Review → Supervisor Approve → Final"
        },
        "default": "standard"
    },
    "test_execution": {
        "name": "Test Execution Flow",
        "description": "Steps in test execution process",
        "options": {
            "basic": "Basic - Execute and Record",
            "with_qc": "With QC - Execute → QC Check → Record",
            "with_audit": "With Audit - Execute → QC → Audit Sample → Record"
        },
        "default": "basic"
    },
    "asset_onboarding": {
        "name": "Asset Onboarding Process",
        "description": "How new assets are added to the system",
        "options": {
            "quick": "Quick - Basic info only",
            "detailed": "Detailed - Full specifications required",
            "with_testing": "With Testing - Requires initial baseline test"
        },
        "default": "quick"
    }
}


@router.get("/features/available")
async def get_available_features():
    """
    Get list of all available feature flags (Master Admin only)
    """
    # Group features by module
    grouped = {}
    for feature_key, feature_config in AVAILABLE_FEATURES.items():
        module = feature_config.get("module", "other")
        if module not in grouped:
            grouped[module] = []
        grouped[module].append({
            "key": feature_key,
            **feature_config
        })
    
    return {
        "features": grouped,
        "workflows": WORKFLOW_VARIANTS
    }


@router.get("/companies/{company_id}/features")
async def get_company_features(company_id: str, request: Request):
    """
    Get feature flags configuration for a specific company
    """
    try:
        company = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Get stored feature flags or use defaults
        stored_features = company.get("feature_flags", {})
        stored_workflows = company.get("workflow_variants", {})
        
        # Merge with defaults
        features_result = {}
        for feature_key, feature_config in AVAILABLE_FEATURES.items():
            if feature_key in stored_features:
                features_result[feature_key] = stored_features[feature_key]
            else:
                features_result[feature_key] = feature_config.get("default", False)
        
        workflows_result = {}
        for workflow_key, workflow_config in WORKFLOW_VARIANTS.items():
            if workflow_key in stored_workflows:
                workflows_result[workflow_key] = stored_workflows[workflow_key]
            else:
                workflows_result[workflow_key] = workflow_config.get("default", "standard")
        
        return {
            "company_id": company_id,
            "company_name": company.get("company_name", ""),
            "feature_flags": features_result,
            "workflow_variants": workflows_result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get company features: {str(e)}")


@router.put("/companies/{company_id}/features")
async def update_company_features(company_id: str, features_data: dict, request: Request):
    """
    Update feature flags for a specific company (Master Admin only)
    Expected payload: { 
        "feature_flags": { "feature_key": true/false, ... },
        "workflow_variants": { "workflow_key": "option_value", ... }
    }
    """
    # Check if user is master admin
    user_role = request.headers.get("x-user-role", "")
    if user_role != "master":
        raise HTTPException(status_code=403, detail="Only master administrators can update feature flags")
    
    try:
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        update_dict = {}
        
        # Update feature flags
        if "feature_flags" in features_data:
            feature_flags = features_data["feature_flags"]
            # Validate feature keys
            for key in feature_flags:
                if key not in AVAILABLE_FEATURES:
                    raise HTTPException(status_code=400, detail=f"Unknown feature flag: {key}")
            update_dict["feature_flags"] = feature_flags
        
        # Update workflow variants
        if "workflow_variants" in features_data:
            workflow_variants = features_data["workflow_variants"]
            # Validate workflow keys and values
            for key, value in workflow_variants.items():
                if key not in WORKFLOW_VARIANTS:
                    raise HTTPException(status_code=400, detail=f"Unknown workflow: {key}")
                valid_options = WORKFLOW_VARIANTS[key]["options"].keys()
                if value not in valid_options:
                    raise HTTPException(status_code=400, detail=f"Invalid option '{value}' for workflow '{key}'")
            update_dict["workflow_variants"] = workflow_variants
        
        if update_dict:
            update_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
            await db.companies.update_one(
                {"company_id": company_id},
                {"$set": update_dict}
            )
        
        # Return updated configuration
        updated_company = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
        return {
            "success": True,
            "company_id": company_id,
            "feature_flags": updated_company.get("feature_flags", {}),
            "workflow_variants": updated_company.get("workflow_variants", {}),
            "message": "Feature configuration updated successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update company features: {str(e)}")


@router.get("/features/check/{feature_key}")
async def check_feature_access(feature_key: str, request: Request):
    """
    Check if the current user's company has access to a specific feature.
    Used by frontend for conditional rendering.
    """
    company_id = request.headers.get("x-company-id", "")
    
    if not company_id:
        # No company context (master admin or not logged in)
        return {"feature": feature_key, "enabled": True}
    
    try:
        company = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
        if not company:
            return {"feature": feature_key, "enabled": False}
        
        # Check stored feature flags
        stored_features = company.get("feature_flags", {})
        
        if feature_key in stored_features:
            enabled = stored_features[feature_key]
        else:
            # Use default from feature definition
            feature_def = AVAILABLE_FEATURES.get(feature_key, {})
            enabled = feature_def.get("default", False)
        
        return {
            "feature": feature_key,
            "enabled": enabled,
            "company_id": company_id
        }
    
    except Exception as e:
        # On error, deny access
        return {"feature": feature_key, "enabled": False, "error": str(e)}


# ============= COMPANY FACTORY RESET API =============

@router.get("/companies/{company_id}/data-stats")
async def get_company_data_stats(company_id: str, request: Request):
    """
    Get data statistics for a company (Master Admin only).
    Returns counts of all data that would be deleted in a factory reset.
    """
    # Check if user is master admin
    user_role = request.headers.get("x-user-role", "")
    if user_role != "master":
        raise HTTPException(status_code=403, detail="Only master administrators can access company data statistics")
    
    try:
        # Verify company exists
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Get counts for all data types
        sites_count = await db.sites.count_documents({"company_id": company_id})
        assets_count = await db.assets.count_documents({"company_id": company_id})
        
        # Get asset IDs for test records count
        assets = await db.assets.find({"company_id": company_id}, {"asset_id": 1}).to_list(length=10000)
        asset_ids = [a["asset_id"] for a in assets]
        test_records_count = await db.test_records.count_documents({"asset_id": {"$in": asset_ids}}) if asset_ids else 0
        
        # Online Monitoring data
        substations_count = await db.mon_substations.count_documents({"tenant_id": company_id})
        equipment_count = await db.mon_equipment.count_documents({"tenant_id": company_id})
        
        # Cross-module links
        cross_links_count = await db.cross_module_links.count_documents({"company_id": company_id})
        
        # Readings (if any)
        readings_count = await db.mon_readings.count_documents({"tenant_id": company_id})
        
        # Users count (for info, won't be deleted)
        users_count = await db.users.count_documents({"company_id": company_id})
        
        return {
            "company_id": company_id,
            "company_name": company.get("company_name", ""),
            "data_counts": {
                "sites": sites_count,
                "assets": assets_count,
                "test_records": test_records_count,
                "substations": substations_count,
                "equipment": equipment_count,
                "cross_module_links": cross_links_count,
                "readings": readings_count
            },
            "users_count": users_count,
            "users_note": "Users will NOT be deleted during factory reset"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get company data stats: {str(e)}")


@router.delete("/companies/{company_id}/factory-reset")
async def factory_reset_company(company_id: str, request: Request):
    """
    Factory reset a company - deletes all operational data but keeps company and users.
    Master Admin only. Logs the action to audit trail.
    
    Deletes:
    - Sites, Assets, Test Records
    - Substations, Equipment, Cross-Module Links
    - Readings
    
    Keeps:
    - Company record
    - Users
    """
    # Check if user is master admin
    user_role = request.headers.get("x-user-role", "")
    user_id = request.headers.get("x-user-id", "unknown")
    user_name = request.headers.get("x-user-name", "Unknown User")
    
    if user_role != "master":
        raise HTTPException(status_code=403, detail="Only master administrators can perform factory reset")
    
    try:
        # Verify company exists
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        company_name = company.get("company_name", "Unknown")
        
        # Get asset IDs for test record deletion
        assets = await db.assets.find({"company_id": company_id}, {"asset_id": 1}).to_list(length=10000)
        asset_ids = [a["asset_id"] for a in assets]
        
        # Perform deletions
        deletion_results = {}
        
        # Delete test records first (dependent on assets)
        if asset_ids:
            result = await db.test_records.delete_many({"asset_id": {"$in": asset_ids}})
            deletion_results["test_records"] = result.deleted_count
        else:
            deletion_results["test_records"] = 0
        
        # Delete cross-module links
        result = await db.cross_module_links.delete_many({"company_id": company_id})
        deletion_results["cross_module_links"] = result.deleted_count
        
        # Delete equipment
        result = await db.mon_equipment.delete_many({"tenant_id": company_id})
        deletion_results["equipment"] = result.deleted_count
        
        # Delete substations
        result = await db.mon_substations.delete_many({"tenant_id": company_id})
        deletion_results["substations"] = result.deleted_count
        
        # Delete readings
        result = await db.mon_readings.delete_many({"tenant_id": company_id})
        deletion_results["readings"] = result.deleted_count
        
        # Delete assets
        result = await db.assets.delete_many({"company_id": company_id})
        deletion_results["assets"] = result.deleted_count
        
        # Delete sites
        result = await db.sites.delete_many({"company_id": company_id})
        deletion_results["sites"] = result.deleted_count
        
        # Create audit log entry
        audit_log = {
            "audit_id": f"AUDIT-{uuid.uuid4().hex[:8].upper()}",
            "action": "FACTORY_RESET",
            "entity_type": "company",
            "entity_id": company_id,
            "entity_name": company_name,
            "performed_by": {
                "user_id": user_id,
                "user_name": user_name,
                "role": user_role
            },
            "data_deleted": {
                "sites": deletion_results["sites"],
                "assets": deletion_results["assets"],
                "test_records": deletion_results["test_records"],
                "substations": deletion_results["substations"],
                "equipment": deletion_results["equipment"],
                "cross_module_links": deletion_results["cross_module_links"],
                "readings": deletion_results["readings"]
            },
            "timestamp": datetime.now(timezone.utc),
            "ip_address": request.client.host if request.client else None
        }
        
        await db.audit_logs.insert_one(audit_log)
        
        return {
            "success": True,
            "company_id": company_id,
            "company_name": company_name,
            "message": f"Factory reset completed for '{company_name}'",
            "deleted": deletion_results,
            "audit_id": audit_log["audit_id"]
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Factory reset failed: {str(e)}")


# ============= USER MANAGEMENT API =============
@router.get("/users", response_model=List[UserResponse])
async def get_users(
    role: Optional[str] = None, 
    is_active: Optional[bool] = None,
    company_id: Optional[str] = None,
    requesting_user_id: Optional[str] = None
):
    """
    Get users based on requesting user's permissions
    - Master: Can see all users across all companies
    - Admin: Can see only users in their company
    
    Uses defensive serialization to handle any missing fields gracefully.
    """
    query = {}
    if role:
        query["role"] = role
    if is_active is not None:
        query["is_active"] = is_active
    
    # If company_id is specified, filter by it (used for scoping)
    if company_id:
        query["company_id"] = company_id
    
    users = await db.users.find(query).to_list(length=None)
    
    # Cache company lookups to avoid repeated queries
    company_cache = {}
    
    # Enrich with company information using safe serialization
    enriched_users = []
    for user in users:
        try:
            # Get company name (with caching)
            company_name = None
            user_company_id = user.get("company_id")
            if user_company_id:
                if user_company_id not in company_cache:
                    try:
                        company = await db.companies.find_one({"company_id": user_company_id})
                        company_cache[user_company_id] = company["company_name"] if company else "Unknown Company"
                    except:
                        company_cache[user_company_id] = "Unknown Company"
                company_name = company_cache[user_company_id]
            
            # Use safe serialization
            safe_user = safe_serialize_user(user, company_name)
            if safe_user:
                enriched_users.append(safe_user)
                
        except Exception as e:
            # Log but don't fail - skip problematic users
            print(f"Warning: Error processing user {user.get('user_id', 'unknown')}: {str(e)}")
            # Try minimal fallback
            try:
                enriched_users.append({
                    "user_id": str(user.get("user_id", f"ERR-{len(enriched_users)}")),
                    "username": str(user.get("username", "error-user")),
                    "email": None,
                    "full_name": None,
                    "role": "user",
                    "company_id": None,
                    "company_name": None,
                    "site_access": [],
                    "phone": None,
                    "designation": None,
                    "regions": [],
                    "must_change_password": True,
                    "is_active": True,
                    "created_by": None,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                })
            except:
                pass  # Skip entirely if even fallback fails
    
    return enriched_users


@router.post("/users", response_model=UserResponse)
async def create_user(user_data: UserCreate, created_by_user_id: Optional[str] = None):
    """
    Create new user
    - Master: Can create users for any company or other master users
    - Admin: Cannot create users (only master can)
    """
    try:
        # Validate role and company_id combination
        if user_data.role == "master" and user_data.company_id is not None:
            raise HTTPException(status_code=400, detail="Master users cannot have company_id")
        
        if user_data.role in ["admin", "technician", "field_engineer", "viewer"]:
            if not user_data.company_id:
                raise HTTPException(status_code=400, detail=f"{user_data.role} users must have company_id")
            
            # Verify company exists
            company = await db.companies.find_one({"company_id": user_data.company_id})
            if not company:
                raise HTTPException(status_code=400, detail="Company not found")
            
            # Check if company has reached max_users limit
            current_user_count = await db.users.count_documents({
                "company_id": user_data.company_id,
                "is_active": True
            })
            
            max_users = company.get("max_users", 10)  # Default to 10 if not set
            if current_user_count >= max_users:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Company has reached maximum user limit ({max_users}). Contact master admin to increase limit."
                )
        
        # Check if username already exists
        existing = await db.users.find_one({"username": user_data.username})
        if existing:
            raise HTTPException(status_code=400, detail="Username already exists")
        
        # Check if email already exists
        existing_email = await db.users.find_one({"email": user_data.email})
        if existing_email:
            raise HTTPException(status_code=400, detail="Email already exists")
        
        # Hash password
        hashed_pwd = hash_password(user_data.password)
        
        # Create user document
        import uuid
        user_dict = {
            "user_id": str(uuid.uuid4()),
            "username": user_data.username,
            "email": user_data.email,
            "full_name": user_data.full_name,
            "role": user_data.role,
            "company_id": user_data.company_id,
            "phone": user_data.phone,
            "hashed_password": hashed_pwd,
            "must_change_password": True,  # Force password change on first login
            "is_active": True,
            "created_by": created_by_user_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        await db.users.insert_one(user_dict)
        
        # Get company name for response
        company_name = None
        if user_dict.get("company_id"):
            company = await db.companies.find_one({"company_id": user_dict["company_id"]})
            company_name = company["company_name"] if company else "Unknown Company"
        
        # Use safe serialization for consistent response
        return safe_serialize_user(user_dict, company_name)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")


@router.put("/users/{user_id}")
async def update_user(user_id: str, user_data: UserUpdate):
    """
    Update user details (admin only)
    """
    try:
        # Check if user exists
        user = await db.users.find_one({"user_id": user_id})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Build update dict (only include provided fields)
        update_dict = {
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        if user_data.email is not None:
            # Check if email is already used by another user
            existing = await db.users.find_one({
                "email": user_data.email,
                "user_id": {"$ne": user_id}
            })
            if existing:
                raise HTTPException(status_code=400, detail="Email already in use")
            update_dict["email"] = user_data.email
        
        if user_data.full_name is not None:
            update_dict["full_name"] = user_data.full_name
        
        if user_data.role is not None:
            update_dict["role"] = user_data.role
        
        if user_data.phone is not None:
            update_dict["phone"] = user_data.phone
        
        if user_data.is_active is not None:
            update_dict["is_active"] = user_data.is_active
        
        # Update user
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": update_dict}
        )
        
        # Get updated user
        updated_user = await db.users.find_one({"user_id": user_id})
        updated_user = serialize_doc(updated_user)
        updated_user.pop("hashed_password", None)
        
        return updated_user
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update user: {str(e)}")


@router.put("/users/{user_id}/reset-password")
async def admin_reset_password(user_id: str, password_data: PasswordReset):
    """
    Admin can reset user password (admin only)
    User will be required to change password on next login
    """
    try:
        # Check if user exists
        user = await db.users.find_one({"user_id": user_id})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Hash new password
        new_hashed = hash_password(password_data.new_password)
        
        # Update password and set must_change_password flag
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {
                "hashed_password": new_hashed,
                "must_change_password": True,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {
            "success": True,
            "message": "Password reset successfully. User will be required to change password on next login."
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Password reset failed: {str(e)}")


@router.delete("/users/{user_id}")
async def delete_user(user_id: str):
    """
    Delete user (admin only)
    Note: This actually deactivates the user rather than deleting
    """
    try:
        # Check if user exists
        user = await db.users.find_one({"user_id": user_id})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Deactivate instead of delete (soft delete)
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {
                "is_active": False,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {
            "success": True,
            "message": "User deactivated successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to deactivate user: {str(e)}")


@router.put("/users/{user_id}/toggle-status")
async def toggle_user_status(user_id: str):
    """
    Toggle user active status (admin only)
    """
    try:
        user = await db.users.find_one({"user_id": user_id})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        new_status = not user.get("is_active", True)
        
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {
                "is_active": new_status,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {
            "success": True,
            "is_active": new_status,
            "message": f"User {'activated' if new_status else 'deactivated'} successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to toggle user status: {str(e)}")


# ============= USER PREFERENCES API =============

@router.get("/users/{user_id}/preferences")
async def get_user_preferences(user_id: str):
    """Get user preferences (dashboard tab, etc.)"""
    prefs = await db.user_preferences.find_one({"user_id": user_id})
    if prefs:
        return serialize_doc(prefs)
    # Return defaults if no preferences exist
    return {
        "user_id": user_id,
        "dashboard_tab": "overview"
    }


@router.put("/users/{user_id}/preferences")
async def update_user_preferences(user_id: str, data: dict = Body(...)):
    """Update user preferences"""
    try:
        # Build update data
        update_data = {
            "user_id": user_id,
            "updated_at": datetime.now(timezone.utc)
        }
        
        # Only update fields that are provided
        if "dashboard_tab" in data:
            update_data["dashboard_tab"] = data["dashboard_tab"]
        if "company_id" in data:
            update_data["company_id"] = data["company_id"]
        
        # Upsert the preferences
        await db.user_preferences.update_one(
            {"user_id": user_id},
            {"$set": update_data},
            upsert=True
        )
        
        # Return updated preferences
        prefs = await db.user_preferences.find_one({"user_id": user_id})
        return serialize_doc(prefs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update preferences: {str(e)}")


# ============= SITES API =============

@router.get("/sites/regions/summary")
async def get_regions_summary(
    company_id: Optional[str] = None
):
    """
    Get summary of regions with site counts and health stats.
    Used for region-first navigation.
    """
    query = {}
    if company_id:
        query["company_id"] = company_id
    
    # Aggregate sites by region
    pipeline = [
        {"$match": query} if query else {"$match": {}},
        {
            "$group": {
                "_id": {
                    "region": {"$ifNull": ["$region", "main"]},
                    "region_name": {"$ifNull": ["$region_name", "Main"]}
                },
                "site_count": {"$sum": 1},
                "total_assets": {"$sum": {"$ifNull": ["$total_assets", 0]}},
                "healthy_count": {
                    "$sum": {"$cond": [{"$eq": ["$status", "healthy"]}, 1, 0]}
                },
                "warning_count": {
                    "$sum": {"$cond": [{"$eq": ["$status", "warning"]}, 1, 0]}
                },
                "critical_count": {
                    "$sum": {"$cond": [{"$eq": ["$status", "critical"]}, 1, 0]}
                },
                "operational_count": {
                    "$sum": {"$cond": [{"$eq": ["$status", "operational"]}, 1, 0]}
                },
                "avg_health_score": {"$avg": {"$ifNull": ["$health_score", 85]}}
            }
        },
        {"$sort": {"_id.region_name": 1}}
    ]
    
    results = []
    async for doc in db.sites.aggregate(pipeline):
        region_key = doc["_id"]["region"] or "main"
        region_name = doc["_id"]["region_name"] or "Main"
        
        # Determine overall status
        if doc["critical_count"] > 0:
            overall_status = "critical"
        elif doc["warning_count"] > 0:
            overall_status = "warning"
        else:
            overall_status = "healthy"
        
        results.append({
            "region": region_key,
            "region_name": region_name,
            "site_count": doc["site_count"],
            "total_assets": doc["total_assets"],
            "healthy_sites": doc["healthy_count"] + doc["operational_count"],
            "warning_sites": doc["warning_count"],
            "critical_sites": doc["critical_count"],
            "avg_health_score": round(doc["avg_health_score"] or 85),
            "overall_status": overall_status
        })
    
    return {
        "regions": results,
        "total_regions": len(results),
        "total_sites": sum(r["site_count"] for r in results),
        "total_assets": sum(r["total_assets"] for r in results)
    }


@router.get("/sites", response_model=List[Site])
async def get_sites(
    region: Optional[str] = None, 
    status: Optional[str] = None,
    company_id: Optional[str] = None
):
    """
    Get all sites with optional filters
    - Master users: Can see all sites if company_id not specified
    - Admin/Users: Should filter by their company_id
    """
    query = {}
    if region:
        # Handle "main" as null/empty region
        if region.lower() == "main":
            query["$or"] = [{"region": None}, {"region": ""}, {"region": "main"}]
        else:
            query["region"] = {"$regex": f"^{region}$", "$options": "i"}
    if status:
        query["status"] = status
    if company_id:
        query["company_id"] = company_id
    
    sites = await db.sites.find(query).to_list(length=None)
    return [serialize_doc(site) for site in sites]


@router.get("/sites/{site_id}", response_model=Site)
async def get_site_by_id(site_id: str):
    """Get a specific site by ID"""
    site = await db.sites.find_one({"site_id": site_id})
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    return serialize_doc(site)


@router.post("/sites", response_model=Site)
async def create_site(site_data: SiteCreate, request: Request):
    """Create a new site"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    site_dict = site_data.model_dump()
    site_obj = Site(**site_dict)
    
    doc = site_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['updated_at'] = doc['updated_at'].isoformat()
    
    await db.sites.insert_one(doc)
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="site",
        entity_id=doc.get("site_id"),
        entity_name=doc.get("site_name"),
        company_id=doc.get("company_id"),
        action="CREATE",
        summary=f"Created site: {doc.get('site_name')} ({doc.get('location')})"
    )
    
    return serialize_doc(doc)


@router.put("/sites/{site_id}", response_model=Site)
async def update_site(site_id: str, site_data: SiteUpdate, request: Request):
    """Update a site"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    site = await db.sites.find_one({"site_id": site_id})
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    
    old_site = serialize_doc(dict(site))
    
    update_data = {k: v for k, v in site_data.model_dump().items() if v is not None}
    
    # Detect changes
    changes = detect_changes(old_site, update_data)
    
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.sites.update_one(
        {"site_id": site_id},
        {"$set": update_data}
    )
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="site",
        entity_id=site_id,
        entity_name=old_site.get("site_name"),
        company_id=old_site.get("company_id"),
        action="UPDATE",
        changes=changes,
        summary=f"Updated site: {old_site.get('site_name')}"
    )
    
    updated_site = await db.sites.find_one({"site_id": site_id})
    return serialize_doc(updated_site)


@router.delete("/sites/{site_id}")
async def delete_site(site_id: str, request: Request):
    """Delete a site (only if no assets are assigned)"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get site for audit
    site = await db.sites.find_one({"site_id": site_id})
    
    # Check if any assets are assigned to this site
    assets = await db.assets.find({"site_ids": site_id}).to_list(length=1)
    if assets:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete site with assigned assets. Please reassign or delete assets first."
        )
    
    result = await db.sites.delete_one({"site_id": site_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Site not found")
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="site",
        entity_id=site_id,
        entity_name=site.get("site_name") if site else None,
        company_id=site.get("company_id") if site else None,
        action="DELETE",
        summary=f"Deleted site: {site.get('site_name') if site else site_id}"
    )
    
    return {"message": "Site deleted successfully", "site_id": site_id}


# ==================== SINGLE LINE DIAGRAM (SLD) ENDPOINTS ====================

@router.get("/sites/{site_id}/sld")
async def get_site_sld(site_id: str):
    """Get Single Line Diagram data for a site"""
    sld = await db.site_sld.find_one({"site_id": site_id})
    if not sld:
        return {"site_id": site_id, "image_url": None, "markers": []}
    
    # Remove MongoDB _id
    sld.pop("_id", None)
    return sld


@router.post("/sites/{site_id}/sld/upload")
async def upload_sld_image(site_id: str, file: UploadFile = File(...)):
    """Upload SLD image for a site"""
    import os
    
    # Create upload directory
    upload_dir = "/app/backend/uploads/sld"
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate filename
    ext = file.filename.split(".")[-1] if "." in file.filename else "png"
    filename = f"{site_id}_sld.{ext}"
    filepath = os.path.join(upload_dir, filename)
    
    # Save file
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    
    image_url = f"/api/uploads/sld/{filename}"
    
    # Update or create SLD record
    await db.site_sld.update_one(
        {"site_id": site_id},
        {"$set": {"site_id": site_id, "image_url": image_url, "updated_at": datetime.now(timezone.utc)}},
        upsert=True
    )
    
    return {"image_url": image_url, "message": "SLD image uploaded successfully"}


@router.put("/sites/{site_id}/sld/markers")
async def update_sld_markers(site_id: str, data: dict):
    """Update asset markers on SLD"""
    markers = data.get("markers", [])
    
    await db.site_sld.update_one(
        {"site_id": site_id},
        {"$set": {"markers": markers, "updated_at": datetime.now(timezone.utc)}},
        upsert=True
    )
    
    return {"message": "Markers updated successfully", "count": len(markers)}


@router.get("/sites/stats/company", response_model=CompanyStats)
async def get_company_stats(company_id: Optional[str] = None):
    """
    Get company-wide statistics
    - Master users: Can see all company stats if company_id not specified
    - Admin/Users: Should filter by their company_id
    """
    query = {}
    if company_id:
        query["company_id"] = company_id
    
    sites = await db.sites.find(query).to_list(length=None)
    assets = await db.assets.find(query).to_list(length=None)
    alerts = await db.alerts.find({**query, "status": "active"}).to_list(length=None)
    
    total_assets_by_type = {
        "transformer": 0,
        "switchgear": 0,
        "motors": 0,
        "generators": 0,
        "cables": 0,
        "ups": 0
    }
    
    assets_by_region = {
        "North": 0,
        "South": 0,
        "East": 0,
        "West": 0,
        "Central": 0
    }
    
    for site in sites:
        breakdown = site.get("asset_breakdown", {})
        for asset_type, count in breakdown.items():
            if asset_type in total_assets_by_type:
                total_assets_by_type[asset_type] += count
        
        region = site.get("region", "")
        if region in assets_by_region:
            assets_by_region[region] += site.get("total_assets", 0)
    
    critical_alerts = len([a for a in alerts if a.get("severity") == "critical"])
    warning_alerts = len([a for a in alerts if a.get("severity") == "warning"])
    
    avg_health = sum(s.get("health_score", 0) for s in sites) // len(sites) if sites else 0
    
    # Count healthy and warning sites
    healthy_sites = len([s for s in sites if s.get("health_score", 0) >= 80])
    warning_sites = len([s for s in sites if 50 <= s.get("health_score", 0) < 80])
    operational_sites = len([s for s in sites if s.get("status") == "operational" or not s.get("status")])
    
    return {
        "total_sites": len(sites),
        "total_assets": len(assets),
        "average_health_score": avg_health,
        "active_alerts": len(alerts),
        "critical_alerts": critical_alerts,
        "warning_alerts": warning_alerts,
        "assets_by_type": total_assets_by_type,
        "assets_by_region": assets_by_region,
        # CamelCase aliases for frontend compatibility
        "totalSites": len(sites),
        "totalAssets": len(assets),
        "avgHealthScore": avg_health,
        "totalCriticalAlerts": critical_alerts,
        "totalWarningAlerts": warning_alerts,
        "healthySites": healthy_sites,
        "warningSites": warning_sites,
        "operationalSites": operational_sites
    }


# ============= MONITORING TO APM SYNC API =============
@router.post("/admin/sync-monitoring-to-apm")
async def sync_monitoring_to_apm(request: Request):
    """
    Sync substations from Online Monitoring to Sites in APM, and assign assets accordingly.
    
    Logic:
    1. For each substation in monitoring, create a corresponding Site in APM (if not exists)
    2. For each equipment linked to an asset, assign that asset to the substation's site
    3. Group sites by region for easy navigation
    
    Returns summary of created sites and assigned assets.
    """
    user_info = get_user_from_headers(request)
    
    # Only master/admin can run this sync
    if user_info.get("user_role") not in ["master", "admin"]:
        raise HTTPException(status_code=403, detail="Only administrators can run this sync")
    
    tenant_id = user_info.get("company_id", "")
    tenant_filter = {"tenant_id": tenant_id} if tenant_id else {}
    
    results = {
        "sites_created": 0,
        "sites_updated": 0,
        "sites_skipped": 0,
        "assets_assigned": 0,
        "assets_skipped": 0,
        "errors": [],
        "created_sites": [],
        "region_summary": {}
    }
    
    # Get all substations from monitoring
    substations = await db.mon_substations.find(tenant_filter).to_list(length=1000)
    
    if not substations:
        return {
            "success": True,
            "message": "No substations found in Online Monitoring to sync",
            "results": results
        }
    
    # Region display names
    region_names = {
        "western": "Western Region",
        "eastern": "Eastern Region", 
        "central": "Central Region",
        "southern": "Southern Region"
    }
    
    # Track substation_id to site_id mapping
    substation_to_site = {}
    
    # Step 1: Create/Update sites from substations
    for sub in substations:
        try:
            substation_id = sub.get("substation_id")
            substation_name = sub.get("name")
            substation_code = sub.get("code")
            region = sub.get("region", "").lower()
            region_display = sub.get("region_name") or region_names.get(region, region.title())
            
            # Check if site already exists (by matching substation_id or code in metadata)
            existing_site = await db.sites.find_one({
                "$or": [
                    {"linked_substation_id": substation_id},
                    {"site_id": f"SITE-{substation_code}"},
                    {"site_name": substation_name}
                ]
            })
            
            if existing_site:
                # Update existing site with region and substation link
                site_id = existing_site.get("site_id")
                await db.sites.update_one(
                    {"site_id": site_id},
                    {"$set": {
                        "region": region,
                        "region_name": region_display,
                        "linked_substation_id": substation_id,
                        "linked_substation_code": substation_code,
                        "location": sub.get("address") or existing_site.get("location"),
                        "latitude": sub.get("latitude"),
                        "longitude": sub.get("longitude"),
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }}
                )
                substation_to_site[substation_id] = site_id
                results["sites_updated"] += 1
            else:
                # Create new site from substation
                site_id = f"SITE-{substation_code}" if substation_code else f"SITE-{uuid.uuid4().hex[:8].upper()}"
                
                site_doc = {
                    "site_id": site_id,
                    "site_name": substation_name,
                    "location": sub.get("address") or f"{region_display}",
                    "region": region,
                    "region_name": region_display,
                    "status": "operational",
                    "total_assets": 0,
                    "health_score": 85,
                    "company_id": tenant_id or None,
                    "linked_substation_id": substation_id,
                    "linked_substation_code": substation_code,
                    "latitude": sub.get("latitude"),
                    "longitude": sub.get("longitude"),
                    "voltage_level": sub.get("voltage_level"),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "source": "monitoring_sync"
                }
                
                await db.sites.insert_one(site_doc)
                substation_to_site[substation_id] = site_id
                results["sites_created"] += 1
                results["created_sites"].append({
                    "site_id": site_id,
                    "site_name": substation_name,
                    "region": region_display
                })
            
            # Track region summary
            if region_display not in results["region_summary"]:
                results["region_summary"][region_display] = {"sites": 0, "assets": 0}
            results["region_summary"][region_display]["sites"] += 1
            
        except Exception as e:
            results["errors"].append({
                "substation": sub.get("name"),
                "error": str(e)
            })
    
    # Step 2: Get all equipment with linked assets
    equipment_with_links = await db.mon_equipment.find({
        **tenant_filter,
        "linked_asset_id": {"$exists": True, "$ne": None}
    }).to_list(length=5000)
    
    # Step 3: Assign assets to their corresponding sites
    for eq in equipment_with_links:
        try:
            asset_id = eq.get("linked_asset_id")
            substation_id = eq.get("substation_id")
            site_id = substation_to_site.get(substation_id)
            
            if not site_id:
                results["assets_skipped"] += 1
                continue
            
            # Find the asset
            asset = await db.assets.find_one({"asset_id": asset_id})
            if not asset:
                results["assets_skipped"] += 1
                continue
            
            # Update asset with site assignment
            current_site_ids = asset.get("site_ids", [])
            if site_id not in current_site_ids:
                current_site_ids.append(site_id)
            
            await db.assets.update_one(
                {"asset_id": asset_id},
                {"$set": {
                    "site_id": site_id,  # Primary site
                    "site_ids": current_site_ids,
                    "region": eq.get("region"),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }}
            )
            
            results["assets_assigned"] += 1
            
            # Update region summary
            region_display = None
            site = await db.sites.find_one({"site_id": site_id})
            if site:
                region_display = site.get("region_name", site.get("region", "Unknown"))
                if region_display in results["region_summary"]:
                    results["region_summary"][region_display]["assets"] += 1
            
        except Exception as e:
            results["errors"].append({
                "equipment": eq.get("name"),
                "error": str(e)
            })
    
    # Step 4: Update site asset counts
    for substation_id, site_id in substation_to_site.items():
        asset_count = await db.assets.count_documents({"site_id": site_id})
        await db.sites.update_one(
            {"site_id": site_id},
            {"$set": {"total_assets": asset_count, "asset_count": asset_count}}
        )
    
    return {
        "success": True,
        "message": f"Sync completed. Created {results['sites_created']} sites, updated {results['sites_updated']} sites, assigned {results['assets_assigned']} assets.",
        "results": results
    }


@router.get("/admin/sync-status")
async def get_sync_status(request: Request):
    """
    Get current sync status between Monitoring and APM modules.
    Shows which substations have corresponding sites and asset assignments.
    """
    user_info = get_user_from_headers(request)
    tenant_id = user_info.get("company_id", "")
    tenant_filter = {"tenant_id": tenant_id} if tenant_id else {}
    
    # Count substations
    total_substations = await db.mon_substations.count_documents(tenant_filter)
    
    # Count sites with linked substations
    linked_sites = await db.sites.count_documents({
        "linked_substation_id": {"$exists": True, "$ne": None}
    })
    
    # Count equipment with linked assets
    total_equipment = await db.mon_equipment.count_documents(tenant_filter)
    linked_equipment = await db.mon_equipment.count_documents({
        **tenant_filter,
        "linked_asset_id": {"$exists": True, "$ne": None}
    })
    
    # Count assets with site assignments
    total_assets = await db.assets.count_documents({})
    assigned_assets = await db.assets.count_documents({
        "site_id": {"$exists": True, "$ne": None}
    })
    
    # Get region breakdown
    pipeline = [
        {"$match": {"region": {"$exists": True, "$ne": ""}}},
        {"$group": {"_id": "$region", "count": {"$sum": 1}}}
    ]
    region_breakdown = {}
    async for doc in db.sites.aggregate(pipeline):
        region_breakdown[doc["_id"]] = doc["count"]
    
    return {
        "monitoring": {
            "substations": total_substations,
            "equipment": total_equipment,
            "linked_equipment": linked_equipment
        },
        "apm": {
            "sites": await db.sites.count_documents({}),
            "sites_linked_to_substations": linked_sites,
            "assets": total_assets,
            "assets_with_sites": assigned_assets
        },
        "sync_coverage": {
            "substations_to_sites": f"{linked_sites}/{total_substations}" if total_substations > 0 else "0/0",
            "equipment_to_assets": f"{linked_equipment}/{total_equipment}" if total_equipment > 0 else "0/0",
            "assets_assigned_to_sites": f"{assigned_assets}/{total_assets}" if total_assets > 0 else "0/0"
        },
        "regions": region_breakdown
    }


# ============= ASSETS API =============
@router.get("/assets", response_model=List[Asset])
async def get_assets(
    site_id: Optional[str] = None,
    asset_type: Optional[str] = None,
    status: Optional[str] = None,
    company_id: Optional[str] = None
):
    """
    Get all assets with optional filters
    - Master users: Can see all assets if company_id not specified
    - Admin/Users: Should filter by their company_id
    - Site filter checks both site_id and site_ids array
    """
    import re
    query = {}
    if site_id:
        # Check if asset belongs to this site (either primary site_id or in site_ids array)
        query["$or"] = [
            {"site_id": site_id},
            {"site_ids": site_id}
        ]
    if asset_type:
        # Case-insensitive match for asset type
        query["asset_type"] = {"$regex": f"^{re.escape(asset_type)}$", "$options": "i"}
    if status:
        query["status"] = status
    if company_id:
        query["company_id"] = company_id
    
    assets = await db.assets.find(query).to_list(length=None)
    return [serialize_doc(asset) for asset in assets]


@router.get("/assets/find-by-equipment")
async def find_asset_by_equipment(
    request: Request,
    equipment_code: Optional[str] = None,
    equipment_id: Optional[str] = None
):
    """
    Find an asset linked to a monitoring equipment.
    Searches by equipment code, serial number, linked equipment ID, or cross_module_links.
    Used for cross-module navigation from Online Monitoring to Asset Management.
    NOTE: This route MUST come before /assets/{asset_id} to avoid path conflicts.
    """
    user_info = get_user_from_headers(request)
    company_id = user_info.get("company_id")
    
    if not equipment_code and not equipment_id:
        raise HTTPException(status_code=400, detail="Either equipment_code or equipment_id is required")
    
    asset = None
    
    # First, check cross_module_links collection (most reliable source)
    link_query = {}
    if equipment_code:
        link_query["equipment_code"] = equipment_code
    if equipment_id:
        link_query["$or"] = [
            {"equipment_id": equipment_id},
            {"equipment_code": equipment_id}
        ]
    
    if link_query:
        link = await db.cross_module_links.find_one(link_query)
        if link and link.get("linked_asset_id"):
            asset_query = {"asset_id": link["linked_asset_id"]}
            if user_info.get("user_role") != "master" and company_id:
                asset_query["company_id"] = company_id
            asset = await db.assets.find_one(asset_query)
    
    # If not found in cross_module_links, check mon_equipment for linked_asset_id
    if not asset:
        eq_query = {}
        if equipment_code:
            eq_query["code"] = equipment_code
        if equipment_id:
            eq_query["equipment_id"] = equipment_id
        
        if eq_query:
            equipment = await db.mon_equipment.find_one(eq_query)
            if equipment and equipment.get("linked_asset_id"):
                asset_query = {"asset_id": equipment["linked_asset_id"]}
                if user_info.get("user_role") != "master" and company_id:
                    asset_query["company_id"] = company_id
                asset = await db.assets.find_one(asset_query)
    
    # Fallback: Search by various fields on the asset itself
    if not asset:
        query = {}
        if user_info.get("user_role") != "master" and company_id:
            query["company_id"] = company_id
        
        search_conditions = []
        if equipment_code:
            search_conditions.extend([
                {"serial_number": equipment_code},
                {"code": equipment_code},
                {"linked_equipment_code": equipment_code}
            ])
        if equipment_id:
            search_conditions.extend([
                {"linked_equipment_id": equipment_id},
                {"monitoring_equipment_id": equipment_id}
            ])
        
        if search_conditions:
            query["$or"] = search_conditions
            asset = await db.assets.find_one(query)
    
    if asset:
        return {
            "found": True,
            "asset": serialize_doc(asset)
        }
    else:
        return {
            "found": False,
            "asset": None,
            "message": "No asset found linked to this equipment"
        }


@router.get("/assets/{asset_id}", response_model=Asset)
async def get_asset_by_id(asset_id: str):
    """Get a specific asset by ID"""
    asset = await db.assets.find_one({"asset_id": asset_id})
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return serialize_doc(asset)


@router.post("/assets", response_model=Asset)
async def create_asset(asset_data: AssetCreate, request: Request):
    """Create a new asset"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    asset_dict = asset_data.model_dump()
    asset_obj = Asset(**asset_dict)
    
    doc = asset_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['updated_at'] = doc['updated_at'].isoformat()
    
    await db.assets.insert_one(doc)
    
    # Update site's total_assets count (use lowercase for breakdown key)
    asset_type_key = asset_data.asset_type.lower()
    await db.sites.update_one(
        {"site_id": asset_data.site_id},
        {"$inc": {f"asset_breakdown.{asset_type_key}": 1, "total_assets": 1}}
    )
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="asset",
        entity_id=doc.get("asset_id"),
        entity_name=doc.get("asset_name"),
        company_id=doc.get("company_id"),
        action="CREATE",
        summary=f"Created asset: {doc.get('asset_name')} ({doc.get('asset_type')})"
    )
    
    return serialize_doc(doc)


@router.put("/assets/{asset_id}", response_model=Asset)
async def update_asset(asset_id: str, asset_data: dict, request: Request):
    """Update an asset - blocked if asset is locked for offline testing"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Check if asset is locked
    existing_asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
    if not existing_asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    if existing_asset.get("is_locked"):
        raise HTTPException(
            status_code=423,  # Locked status code
            detail={
                "message": "Asset is locked for offline testing",
                "locked_by": existing_asset.get("locked_by"),
                "lock_session_id": existing_asset.get("lock_session_id"),
                "locked_at": existing_asset.get("locked_at"),
                "hint": "Contact an admin to unlock this asset if necessary"
            }
        )
    
    # Detect changes for audit
    changes = detect_changes(existing_asset, asset_data)
    
    asset_data['updated_at'] = datetime.now(timezone.utc).isoformat()
    
    result = await db.assets.update_one(
        {"asset_id": asset_id},
        {"$set": asset_data}
    )
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="asset",
        entity_id=asset_id,
        entity_name=existing_asset.get("asset_name"),
        company_id=existing_asset.get("company_id"),
        action="UPDATE",
        changes=changes,
        summary=f"Updated asset: {existing_asset.get('asset_name')}"
    )
    
    updated_asset = await db.assets.find_one({"asset_id": asset_id})
    return serialize_doc(updated_asset)


@router.get("/nameplate-parameters/{asset_type}")
async def get_nameplate_parameter_library(asset_type: str):
    """
    Get standard nameplate parameters for a specific asset type
    Returns recommended parameters (built-in + custom from database)
    Only returns active parameters for nameplate recommendations.
    """
    try:
        # Get built-in parameters from library
        built_in_params = get_nameplate_parameters(asset_type)
        
        # Get custom parameters from database (only active ones)
        custom_params = await db.nameplate_parameters.find(
            {"asset_type": asset_type, "is_active": {"$ne": False}},
            {"_id": 0}
        ).to_list(length=None)
        
        # Merge both (custom parameters override built-in if same key)
        built_in_keys = {p['key']: p for p in built_in_params}
        for custom in custom_params:
            built_in_keys[custom['key']] = {
                "key": custom['key'],
                "label": custom['label'],
                "example": custom['example'],
                "category": custom['category']
            }
        
        all_parameters = list(built_in_keys.values())
        
        return {
            "asset_type": asset_type,
            "parameters": all_parameters
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch parameters: {str(e)}")


@router.get("/nameplate-parameters")
async def get_all_nameplate_parameters(show_inactive: bool = False):
    """
    Get all standard nameplate parameters across all asset types
    Merges built-in parameters with custom parameters from database
    By default, only returns active parameters. Set show_inactive=true to include inactive ones.
    """
    try:
        # Get built-in parameters
        built_in_params = get_all_parameters()
        
        # Build query to filter by active status
        query = {} if show_inactive else {"is_active": {"$ne": False}}
        
        # Get all custom parameters from database
        custom_params = await db.nameplate_parameters.find(
            query,
            {"_id": 0}
        ).to_list(length=None)
        
        # Merge by asset type
        result = {**built_in_params}
        
        for custom in custom_params:
            asset_type = custom['asset_type']
            if asset_type not in result:
                result[asset_type] = []
            
            # Check if key already exists (update) or add new
            existing_idx = next((i for i, p in enumerate(result[asset_type]) if p['key'] == custom['key']), None)
            param_data = {
                "key": custom['key'],
                "label": custom['label'],
                "example": custom['example'],
                "category": custom['category'],
                "is_active": custom.get('is_active', True)  # Include active status
            }
            
            if existing_idx is not None:
                result[asset_type][existing_idx] = param_data
            else:
                result[asset_type].append(param_data)
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch parameters: {str(e)}")


@router.post("/nameplate-parameters")
async def add_nameplate_parameter(request: dict):
    """
    Add a new standard parameter to the library (Master admin only)
    Stores custom parameters in database, merges with defaults from library
    """
    try:
        asset_type = request.get('asset_type')
        parameter = request.get('parameter')
        
        if not asset_type or not parameter:
            raise HTTPException(status_code=400, detail="asset_type and parameter are required")
        
        # Check if parameter already exists
        existing = await db.nameplate_parameters.find_one({
            "asset_type": asset_type,
            "key": parameter.get('key')
        })
        
        if existing:
            raise HTTPException(status_code=400, detail="Parameter already exists")
        
        # Add to database
        doc = {
            "asset_type": asset_type,
            "key": parameter.get('key'),
            "label": parameter.get('label'),
            "example": parameter.get('example'),
            "category": parameter.get('category'),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "is_custom": True,
            "is_active": True  # New parameters are active by default
        }
        
        await db.nameplate_parameters.insert_one(doc)
        
        return {"message": "Parameter added successfully", "parameter": parameter}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add parameter: {str(e)}")


@router.put("/nameplate-parameters")
async def update_nameplate_parameter(request: dict):
    """
    Update an existing standard parameter (Master admin only)
    """
    try:
        asset_type = request.get('asset_type')
        old_key = request.get('old_key')
        parameter = request.get('parameter')
        
        if not asset_type or not old_key or not parameter:
            raise HTTPException(status_code=400, detail="asset_type, old_key and parameter are required")
        
        # Update in database
        result = await db.nameplate_parameters.update_one(
            {"asset_type": asset_type, "key": old_key},
            {"$set": {
                "key": parameter.get('key'),
                "label": parameter.get('label'),
                "example": parameter.get('example'),
                "category": parameter.get('category'),
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Parameter not found in database")
        
        return {"message": "Parameter updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update parameter: {str(e)}")


@router.delete("/nameplate-parameters")
async def delete_nameplate_parameter(request: dict):
    """
    Soft delete a parameter (Master admin only)
    Sets is_active to False instead of actually deleting
    This preserves parameter history and prevents issues with assets using these parameters
    """
    try:
        asset_type = request.get('asset_type')
        parameter_key = request.get('parameter_key')
        
        if not asset_type or not parameter_key:
            raise HTTPException(status_code=400, detail="asset_type and parameter_key are required")
        
        # Soft delete by setting is_active to False
        result = await db.nameplate_parameters.update_one(
            {"asset_type": asset_type, "key": parameter_key},
            {"$set": {
                "is_active": False,
                "deleted_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        if result.modified_count == 0:
            # Check if parameter exists
            exists = await db.nameplate_parameters.find_one({
                "asset_type": asset_type,
                "key": parameter_key
            })
            if not exists:
                raise HTTPException(status_code=404, detail="Parameter not found")
            else:
                return {"message": "Parameter already inactive"}
        
        return {"message": "Parameter deactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to deactivate parameter: {str(e)}")


@router.post("/nameplate-parameters/reactivate")
async def reactivate_nameplate_parameter(request: dict):
    """
    Reactivate a soft-deleted parameter (Master admin only)
    Sets is_active back to True
    """
    try:
        asset_type = request.get('asset_type')
        parameter_key = request.get('parameter_key')
        
        if not asset_type or not parameter_key:
            raise HTTPException(status_code=400, detail="asset_type and parameter_key are required")
        
        # Reactivate by setting is_active to True
        result = await db.nameplate_parameters.update_one(
            {"asset_type": asset_type, "key": parameter_key, "is_active": False},
            {"$set": {
                "is_active": True,
                "reactivated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Parameter not found or already active")
        
        return {"message": "Parameter reactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reactivate parameter: {str(e)}")


# ============= TESTS API =============
@router.get("/tests", response_model=List[Test])
async def get_tests(
    asset_type: Optional[str] = None, 
    company_id: Optional[str] = None,
    scope: Optional[str] = None,  # "global", "company", or None for all accessible
    for_sales_order: bool = False,  # If true, only return global tests (for SO selection)
    include_retired: bool = False,  # If true, include retired templates (for historical views)
    request: Request = None
):
    """
    Get all available tests, optionally filtered by asset type and scope.
    
    Scope logic:
    - Master Admin: Can see all tests (global + all company-specific)
    - Company Admin: Can see global tests + their company's tests
    - for_sales_order=True: Only returns global tests (for SO test selection)
    - include_retired=False: By default, retired templates are excluded
    """
    import re
    
    # Build conditions list
    conditions = []
    
    # By default, exclude retired templates unless explicitly requested
    if not include_retired:
        conditions.append({
            "$or": [
                {"is_retired": False},
                {"is_retired": {"$exists": False}}  # Backward compatibility
            ]
        })
    
    # Asset type filter
    if asset_type:
        conditions.append({
            "applicable_asset_types": {"$regex": f"^{re.escape(asset_type)}$", "$options": "i"}
        })
    
    # Scope filters
    if for_sales_order:
        # Only return active global tests for sales order selection
        conditions.append({
            "$or": [
                {"scope": "global"},
                {"scope": {"$exists": False}}  # Backward compatibility for tests without scope
            ]
        })
    elif scope:
        if scope == "global":
            conditions.append({
                "$or": [
                    {"scope": "global"},
                    {"scope": {"$exists": False}}
                ]
            })
        elif scope == "company" and company_id:
            conditions.append({"scope": "company"})
            conditions.append({"company_id": company_id})
    elif company_id:
        # Return global tests + company-specific tests for this company
        conditions.append({
            "$or": [
                {"scope": "global"},
                {"scope": {"$exists": False}},
                {"$and": [{"scope": "company"}, {"company_id": company_id}]}
            ]
        })
    
    # Build final query
    query = {"$and": conditions} if conditions else {}
    
    tests = await db.tests.find(query).to_list(length=None)
    tests = [serialize_doc(test) for test in tests]
    
    # If company_id provided, check for customizations
    if company_id and not for_sales_order:
        # Get all customizations for this company
        customizations = await db.company_test_customizations.find(
            {"company_id": company_id, "is_active": True}
        ).to_list(length=None)
        
        # Create a map of test_id to customization
        custom_map = {c["test_id"]: serialize_doc(c) for c in customizations}
        
        # Merge customizations into tests
        merged_tests = []
        for test in tests:
            test_id = test.get("test_id")
            if test_id in custom_map:
                customization = custom_map[test_id]
                # Mark as customized
                test["is_customized"] = True
                test["customization_id"] = customization.get("customization_id")
                # Override with custom values if present
                if customization.get("custom_name"):
                    test["test_name"] = customization["custom_name"]
                if customization.get("custom_description"):
                    test["description"] = customization["custom_description"]
                if customization.get("custom_parameters"):
                    test["test_parameters"] = customization["custom_parameters"]
            else:
                test["is_customized"] = False
            merged_tests.append(test)
        
        return merged_tests
    
    return tests


@router.get("/tests/default-suggestions")
async def get_default_test_suggestions():
    """
    Get default/common test suggestions without requiring an asset type.
    Returns common parameters, equipment, standards, and safety precautions
    that can be used across different test types.
    """
    try:
        from parameter_library import get_default_suggestions
        
        suggestions = get_default_suggestions()
        return suggestions
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch default suggestions: {str(e)}")


@router.get("/tests/{test_id}", response_model=Test)
async def get_test_by_id(test_id: str):
    """Get a specific test by ID"""
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    return serialize_doc(test)


@router.get("/tests/code/{test_code}", response_model=Test)
async def get_test_by_code(test_code: str):
    """Get a specific test by code"""
    test = await db.tests.find_one({"test_code": test_code})
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    return serialize_doc(test)



@router.post("/tests", response_model=Test)
async def create_test(test_data: TestCreate, request: Request):
    """
    Create a new test template.
    - Master Admin: Can create global tests
    - Company Admin: Can create company-specific tests (scope="company")
    """
    try:
        # Get user info from headers
        user_info = get_user_from_headers(request)
        
        # Check if test code already exists
        existing = await db.tests.find_one({"test_code": test_data.test_code})
        if existing:
            raise HTTPException(status_code=400, detail="Test code already exists")
        
        # Create test document
        import uuid
        test_dict = test_data.model_dump()
        test_dict["test_id"] = str(uuid.uuid4())
        test_dict["created_at"] = datetime.now(timezone.utc).isoformat()
        test_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        # Set scope and ownership based on user role
        user_role = user_info.get("user_role", "").lower()
        if user_role == "master":
            test_dict["scope"] = test_dict.get("scope", "global")
            test_dict["created_by_role"] = "master"
        else:
            # Company Admin can only create company-specific tests
            test_dict["scope"] = "company"
            test_dict["company_id"] = user_info.get("company_id")
            test_dict["created_by_role"] = "company_admin"
        
        await db.tests.insert_one(test_dict)
        
        # Audit log with actual user
        scope_label = "global" if test_dict["scope"] == "global" else f"company-specific ({test_dict.get('company_id', 'unknown')})"
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            company_id=user_info.get("company_id"),
            entity_type="test_template",
            entity_id=test_dict["test_id"],
            entity_name=test_dict.get("name", test_dict.get("test_code")),
            action="CREATE",
            summary=f"Created {scope_label} test template: {test_dict.get('name')} ({test_dict.get('test_code')})"
        )
        
        return serialize_doc(test_dict)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create test: {str(e)}")


@router.post("/tests/ai-generate")
async def ai_generate_test_template(request: Request):
    """
    AI-powered test template generator.
    Takes a natural language description and generates a complete test template
    including parameters, SOP steps, equipment, safety precautions, and display configuration.
    
    Master Admin only.
    """
    try:
        from dotenv import load_dotenv
        load_dotenv()
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        # Get user info and verify Master Admin
        user_info = get_user_from_headers(request)
        user_role = user_info.get("user_role", "").lower()
        
        if user_role != "master":
            raise HTTPException(
                status_code=403, 
                detail="Only Master Admin can use AI template generation"
            )
        
        # Get request body
        body = await request.json()
        description = body.get("description", "")
        asset_type = body.get("asset_type", "")
        
        if not description:
            raise HTTPException(status_code=400, detail="Description is required")
        
        # Get EMERGENT_LLM_KEY
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="LLM API key not configured")
        
        # System message for template generation
        system_message = """You are an expert electrical engineering test template generator for power equipment (transformers, switchgear, etc.). 
        
Generate comprehensive test templates in JSON format following industry standards (IEEE, IEC, NETA).

Your output MUST be valid JSON with this exact structure:
{
  "test_code": "string - unique code like IR-TRANS-001",
  "name": "string - descriptive name",
  "category": "string - Electrical/Thermal/Partial Discharge/Mechanical/Oil Analysis",
  "description": "string - detailed description",
  "test_type": "string - insulation_resistance/thermal/partial_discharge/etc",
  "test_mode": "offline or online",
  "applicable_asset_types": ["array of asset types"],
  "applicable_standards": ["array of IEEE/IEC/NETA standards"],
  "estimated_duration": "string - e.g., 30-45 minutes",
  "parameters": [
    {
      "name": "string - parameter name with configuration prefix if applicable (e.g., 'HV-(LV+Gnd): IR @ 15 sec')",
      "limit": "string - acceptable range (e.g., '>1000', '< 50', '20-30')",
      "unit": "string - measurement unit (e.g., 'MΩ', '°C', 'mV')"
    }
  ],
  "equipment": [
    {"name": "string - equipment name", "reference_image": null}
  ],
  "safety_precautions": [
    {"text": "string - safety instruction", "reference_image": null}
  ],
  "sop_steps": [
    {
      "step_number": 1,
      "title": "string - step title",
      "instruction": "string - detailed instruction",
      "step_type": "standard or checklist",
      "checklist_items": [
        {"item_text": "string", "is_required": true}
      ],
      "parameters": [],
      "reference_images": []
    }
  ],
  "display_config": {
    "parameter_groups": [
      {
        "name": "string - group name (e.g., 'HV Winding Tests')",
        "color": "string - hex color (e.g., '#ef4444')",
        "patterns": ["array of wildcard patterns (e.g., 'HV-*')"],
        "parameters": [],
        "chart_type": "line or bar",
        "show_in_chart": true,
        "show_in_table": true
      }
    ],
    "test_conditions": ["array of parameter names/patterns for environmental data"],
    "hidden_from_charts": ["array of parameter names to hide from charts"],
    "chart_settings": {
      "default_type": "line",
      "show_data_points": true,
      "show_trend_arrows": true
    },
    "display_order": ["array of group names in display order"]
  }
}

Important guidelines:
1. For multi-configuration tests (like IR test with HV-LV, HV-Gnd, LV-Gnd), use clear prefix naming:
   - "HV-(LV+Gnd): IR @ 15 sec", "HV-(LV+Gnd): IR @ 60 sec", "HV-(LV+Gnd): DAR", "HV-(LV+Gnd): PI"
   - "HV-Gnd: IR @ 15 sec", etc.
   - "LV-Gnd: IR @ 15 sec", etc.

2. Include test conditions like "Ambient Temperature", "Humidity (%RH)", "Equipment Serial Number"

3. Group parameters logically in display_config based on their configuration prefix

4. Include safety precautions relevant to the test type (de-energization, grounding, PPE)

5. Make SOP steps detailed and actionable with checklist items for critical steps

6. Output ONLY the JSON object, no markdown code blocks or explanations."""

        # Create chat instance
        chat = LlmChat(
            api_key=api_key,
            session_id=f"template-gen-{uuid.uuid4()}",
            system_message=system_message
        ).with_model("openai", "gpt-4o")
        
        # Build user prompt
        user_prompt = f"""Generate a complete test template for:

Description: {description}
{f'Asset Type: {asset_type}' if asset_type else ''}

Create a comprehensive, industry-standard test template with all parameters, SOP steps, equipment, safety precautions, and display configuration.

Return ONLY valid JSON."""

        # Send message and get response
        user_message = UserMessage(text=user_prompt)
        response = await chat.send_message(user_message)
        
        # Parse the JSON response
        try:
            # Clean up response - remove markdown code blocks if present
            clean_response = response.strip()
            if clean_response.startswith("```json"):
                clean_response = clean_response[7:]
            if clean_response.startswith("```"):
                clean_response = clean_response[3:]
            if clean_response.endswith("```"):
                clean_response = clean_response[:-3]
            clean_response = clean_response.strip()
            
            generated_template = json.loads(clean_response)
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=500, 
                detail=f"Failed to parse AI response as JSON: {str(e)}"
            )
        
        # Add metadata
        generated_template["_generated_by"] = "AI"
        generated_template["_generated_at"] = datetime.now(timezone.utc).isoformat()
        generated_template["_original_prompt"] = description
        
        # Audit log
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            company_id=user_info.get("company_id"),
            entity_type="ai_generation",
            entity_id=f"gen-{uuid.uuid4()}",
            entity_name=generated_template.get("name", "AI Generated Template"),
            action="AI_GENERATE",
            summary=f"AI generated test template: {generated_template.get('name')} from prompt: {description[:100]}..."
        )
        
        return {
            "success": True,
            "template": generated_template,
            "message": "Template generated successfully. Review and save to create the template."
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate template: {str(e)}")


@router.put("/tests/{test_id}", response_model=Test)
async def update_test(test_id: str, test_data: dict, request: Request):
    """
    Update a test template (Master only)
    Updates all fields of a test template including SOP steps
    """
    try:
        # Get user info from headers
        user_info = get_user_from_headers(request)
        
        # Check if test exists
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        # Detect changes for audit
        old_test = serialize_doc(dict(test))
        changes = detect_changes(old_test, test_data)
        
        # Build human-readable change descriptions
        change_descriptions = []
        for change in changes:
            field = change.get("field_name", "")
            if field == "sop_steps":
                old_count = len(change.get("old_value") or [])
                new_count = len(change.get("new_value") or [])
                change_descriptions.append(f"SOP steps: {old_count} → {new_count} steps")
            elif field == "parameters":
                old_count = len(change.get("old_value") or [])
                new_count = len(change.get("new_value") or [])
                change_descriptions.append(f"Parameters: {old_count} → {new_count}")
            elif field == "safety_precautions":
                change_descriptions.append("Safety precautions modified")
            elif field == "equipment":
                change_descriptions.append("Equipment list modified")
            elif field not in ["updated_at", "created_at"]:
                old_val = change.get("old_value")
                new_val = change.get("new_value")
                if isinstance(old_val, str) and isinstance(new_val, str):
                    change_descriptions.append(f"{field}: '{old_val}' → '{new_val}'")
                else:
                    change_descriptions.append(f"{field} modified")
        
        # Add updated timestamp
        test_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        # Update the test
        result = await db.tests.update_one(
            {"test_id": test_id},
            {"$set": test_data}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Test not found")
        
        # Build summary with changes
        summary = f"Updated test template: {old_test.get('name')}"
        if change_descriptions:
            summary += " | Changes: " + "; ".join(change_descriptions[:5])  # Limit to 5 changes in summary
        
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            company_id=user_info.get("company_id"),
            entity_type="test_template",
            entity_id=test_id,
            entity_name=old_test.get("name", old_test.get("test_code")),
            action="UPDATE",
            changes=changes,
            summary=summary
        )
        
        # Get updated test
        updated_test = await db.tests.find_one({"test_id": test_id})
        return serialize_doc(updated_test)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update test: {str(e)}")


@router.delete("/tests/{test_id}")
async def delete_test(test_id: str, request: Request, force: bool = False):
    """
    Delete or retire a test template.
    - If template has associated test records: Will RETIRE instead of delete (soft-delete)
    - If template has no test records: Will DELETE permanently
    - force=True: Force hard delete even if records exist (use with caution)
    
    Authorization:
    - Master Admin: Can delete/retire any test (global or company-specific)
    - Company Admin: Can only delete/retire their own company-specific tests, NOT global tests
    """
    try:
        from datetime import datetime, timezone
        
        # Get user info from headers
        user_info = get_user_from_headers(request)
        user_role = user_info.get("user_role", "").lower()
        user_company_id = user_info.get("company_id")
        user_id = user_info.get("user_id")
        
        # Check if test exists
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        test_scope = test.get("scope", "global")
        test_company_id = test.get("company_id")
        test_name = test.get("name", test.get("test_code"))
        
        # Check if already retired
        if test.get("is_retired"):
            raise HTTPException(status_code=400, detail="Test template is already retired")
        
        # Authorization check
        if user_role == "master":
            # Master can delete any test
            pass
        elif user_role == "admin":
            # Company Admin can only delete company-specific tests from their company
            if test_scope == "global":
                raise HTTPException(
                    status_code=403, 
                    detail="Company Admin cannot delete global test templates. Only Master Admin can delete global tests."
                )
            if test_company_id != user_company_id:
                raise HTTPException(
                    status_code=403, 
                    detail="You can only delete test templates belonging to your company."
                )
        else:
            raise HTTPException(
                status_code=403, 
                detail="You do not have permission to delete test templates."
            )
        
        # Check if test has associated records
        test_records_count = await db.test_records.count_documents({"test_id": test_id})
        
        scope_label = "global" if test_scope == "global" else f"company-specific ({test_company_id})"
        
        if test_records_count > 0 and not force:
            # RETIRE instead of delete (soft-delete) to preserve historical data
            await db.tests.update_one(
                {"test_id": test_id},
                {
                    "$set": {
                        "is_retired": True,
                        "retired_at": datetime.now(timezone.utc),
                        "retired_by": user_id
                    }
                }
            )
            
            # Audit log for retirement
            await create_audit_log(
                user_id=user_info["user_id"],
                user_name=user_info["user_name"],
                user_role=user_info["user_role"],
                company_id=user_info.get("company_id"),
                entity_type="test_template",
                entity_id=test_id,
                entity_name=test_name,
                action="RETIRE",
                summary=f"Retired {scope_label} test template: {test_name} (had {test_records_count} associated test records)"
            )
            
            return {
                "message": f"Test template '{test_name}' has been retired (not deleted) to preserve {test_records_count} historical test records.",
                "action": "retired",
                "test_records_count": test_records_count
            }
        else:
            # Hard delete - no test records exist
            result = await db.tests.delete_one({"test_id": test_id})
            
            if result.deleted_count == 0:
                raise HTTPException(status_code=500, detail="Failed to delete test")
            
            # Audit log for deletion
            await create_audit_log(
                user_id=user_info["user_id"],
                user_name=user_info["user_name"],
                user_role=user_info["user_role"],
                company_id=user_info.get("company_id"),
                entity_type="test_template",
                entity_id=test_id,
                entity_name=test_name,
                action="DELETE",
                summary=f"Deleted {scope_label} test template: {test_name}"
            )
            
            return {
                "message": f"Test template '{test_name}' deleted successfully",
                "action": "deleted"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete test: {str(e)}")


@router.put("/tests/{test_id}/retire")
async def retire_test(test_id: str, request: Request):
    """
    Explicitly retire a test template without deleting it.
    Retired templates:
    - Cannot be used for new tests
    - Preserve all historical test records
    - Can be viewed for historical purposes
    - Can be restored (unretired) if needed
    
    Authorization:
    - Master Admin: Can retire any test (global or company-specific)
    - Company Admin: Can only retire their own company-specific tests, NOT global tests
    """
    try:
        from datetime import datetime, timezone
        
        # Get user info from headers
        user_info = get_user_from_headers(request)
        user_role = user_info.get("user_role", "").lower()
        user_company_id = user_info.get("company_id")
        user_id = user_info.get("user_id")
        
        # Check if test exists
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        test_scope = test.get("scope", "global")
        test_company_id = test.get("company_id")
        test_name = test.get("name", test.get("test_code"))
        
        # Check if already retired
        if test.get("is_retired"):
            raise HTTPException(status_code=400, detail="Test template is already retired")
        
        # Authorization check
        if user_role == "master":
            # Master can retire any test
            pass
        elif user_role == "admin":
            # Company Admin can only retire company-specific tests from their company
            if test_scope == "global":
                raise HTTPException(
                    status_code=403, 
                    detail="Company Admin cannot retire global test templates. Only Master Admin can retire global tests."
                )
            if test_company_id != user_company_id:
                raise HTTPException(
                    status_code=403, 
                    detail="You can only retire test templates belonging to your company."
                )
        else:
            raise HTTPException(
                status_code=403, 
                detail="You do not have permission to retire test templates."
            )
        
        # Get count of associated test records
        test_records_count = await db.test_records.count_documents({"test_id": test_id})
        
        # Retire the template
        await db.tests.update_one(
            {"test_id": test_id},
            {
                "$set": {
                    "is_retired": True,
                    "retired_at": datetime.now(timezone.utc),
                    "retired_by": user_id
                }
            }
        )
        
        # Audit log
        scope_label = "global" if test_scope == "global" else f"company-specific ({test_company_id})"
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            company_id=user_info.get("company_id"),
            entity_type="test_template",
            entity_id=test_id,
            entity_name=test_name,
            action="RETIRE",
            summary=f"Retired {scope_label} test template: {test_name} ({test_records_count} associated test records preserved)"
        )
        
        # Get updated test
        updated_test = await db.tests.find_one({"test_id": test_id})
        
        return {
            "message": f"Test template '{test_name}' has been retired successfully. {test_records_count} historical test records preserved.",
            "test": serialize_doc(updated_test),
            "test_records_count": test_records_count
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retire test: {str(e)}")


@router.put("/tests/{test_id}/restore")
async def restore_test(test_id: str, request: Request):
    """
    Restore (unretire) a previously retired test template.
    
    Authorization:
    - Master Admin: Can restore any test (global or company-specific)
    - Company Admin: Can only restore their own company-specific tests, NOT global tests
    """
    try:
        # Get user info from headers
        user_info = get_user_from_headers(request)
        user_role = user_info.get("user_role", "").lower()
        user_company_id = user_info.get("company_id")
        
        # Check if test exists
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        test_scope = test.get("scope", "global")
        test_company_id = test.get("company_id")
        test_name = test.get("name", test.get("test_code"))
        
        # Check if actually retired
        if not test.get("is_retired"):
            raise HTTPException(status_code=400, detail="Test template is not retired")
        
        # Authorization check
        if user_role == "master":
            # Master can restore any test
            pass
        elif user_role == "admin":
            # Company Admin can only restore company-specific tests from their company
            if test_scope == "global":
                raise HTTPException(
                    status_code=403, 
                    detail="Company Admin cannot restore global test templates. Only Master Admin can restore global tests."
                )
            if test_company_id != user_company_id:
                raise HTTPException(
                    status_code=403, 
                    detail="You can only restore test templates belonging to your company."
                )
        else:
            raise HTTPException(
                status_code=403, 
                detail="You do not have permission to restore test templates."
            )
        
        # Restore the template
        await db.tests.update_one(
            {"test_id": test_id},
            {
                "$set": {
                    "is_retired": False
                },
                "$unset": {
                    "retired_at": "",
                    "retired_by": ""
                }
            }
        )
        
        # Audit log
        scope_label = "global" if test_scope == "global" else f"company-specific ({test_company_id})"
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            company_id=user_info.get("company_id"),
            entity_type="test_template",
            entity_id=test_id,
            entity_name=test_name,
            action="RESTORE",
            summary=f"Restored {scope_label} test template: {test_name}"
        )
        
        # Get updated test
        updated_test = await db.tests.find_one({"test_id": test_id})
        
        return {
            "message": f"Test template '{test_name}' has been restored successfully.",
            "test": serialize_doc(updated_test)
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to restore test: {str(e)}")


@router.get("/tests/{test_id}/record-count")
async def get_test_record_count(test_id: str):
    """Get the count of test records associated with a test template."""
    try:
        # Check if test exists
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        count = await db.test_records.count_documents({"test_id": test_id})
        
        return {
            "test_id": test_id,
            "test_name": test.get("name", test.get("test_code")),
            "test_records_count": count,
            "has_records": count > 0
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get record count: {str(e)}")


# ============= TEST RECORDS API =============
@router.get("/test-records")
async def get_test_records(
    asset_id: Optional[str] = None,
    test_id: Optional[str] = None,
    result: Optional[str] = None
):
    """Get test records with optional filters"""
    query = {}
    if asset_id:
        query["asset_id"] = asset_id
    if test_id:
        query["test_id"] = test_id
    if result:
        query["result"] = result
    
    records = await db.test_records.find(query).sort("test_date", -1).to_list(length=None)
    return [serialize_doc(record) for record in records]


@router.get("/test-records/{record_id}")
async def get_test_record_by_id(record_id: str):
    """Get a specific test record by ID"""
    record = await db.test_records.find_one({"record_id": record_id})
    if not record:
        raise HTTPException(status_code=404, detail="Test record not found")
    return serialize_doc(record)


@router.post("/test-records", response_model=TestRecord)
async def create_test_record(record_data: TestRecordCreate):
    """Create a new test record"""
    record_dict = record_data.model_dump()
    record_obj = TestRecord(**record_dict)
    
    doc = record_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    
    await db.test_records.insert_one(doc)
    
    # Update asset's last_test_date
    await db.assets.update_one(
        {"asset_id": record_data.asset_id},
        {"$set": {"last_test_date": record_data.test_date}}
    )
    
    return serialize_doc(doc)


# ============= FILE UPLOAD API =============
UPLOAD_DIR = Path("/app/backend/uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Test definition reference images directory
TEST_DEF_IMAGES_DIR = Path("/app/backend/uploads/test_definition_images")
TEST_DEF_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

MAX_IMAGE_SIZE_MB = 2  # 2MB max per image


@router.post("/upload/test-definition-image")
async def upload_test_definition_image(
    file: UploadFile = File(...),
    category: str = Form(...),  # 'equipment', 'safety', or 'sop_step'
    test_id: str = Form(default=""),  # Optional test ID for organization
):
    """Upload reference image for test definition (equipment, safety, or SOP step)"""
    try:
        # Validate file type
        allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid file type. Allowed: JPEG, PNG, GIF, WEBP"
            )
        
        # Read and validate file size
        content = await file.read()
        file_size_mb = len(content) / (1024 * 1024)
        
        if file_size_mb > MAX_IMAGE_SIZE_MB:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {MAX_IMAGE_SIZE_MB}MB"
            )
        
        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = Path(file.filename).suffix.lower()
        unique_id = str(uuid.uuid4())[:8]
        
        # Organize by category
        category_dir = TEST_DEF_IMAGES_DIR / category
        category_dir.mkdir(exist_ok=True)
        
        filename = f"{category}_{timestamp}_{unique_id}{file_extension}"
        file_path = category_dir / filename
        
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        # Return URL path that can be used to access the image
        image_url = f"/api/uploads/test_definition_images/{category}/{filename}"
        
        return {
            "success": True,
            "filename": filename,
            "url": image_url,
            "file_size": f"{file_size_mb:.2f} MB",
            "category": category,
            "message": "Image uploaded successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image upload failed: {str(e)}")


@router.delete("/upload/test-definition-image")
async def delete_test_definition_image(image_url: str):
    """Delete a test definition reference image"""
    try:
        # Extract path from URL
        if image_url.startswith("/api/uploads/test_definition_images/"):
            relative_path = image_url.replace("/api/uploads/test_definition_images/", "")
            file_path = TEST_DEF_IMAGES_DIR / relative_path
            
            if file_path.exists():
                file_path.unlink()
                return {"success": True, "message": "Image deleted successfully"}
            else:
                raise HTTPException(status_code=404, detail="Image not found")
        else:
            raise HTTPException(status_code=400, detail="Invalid image URL")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete image: {str(e)}")


@router.post("/upload/test-report")
async def upload_test_report(
    file: UploadFile = File(...),
    asset_id: str = Form(...),
    test_code: str = Form(...)
):
    """Upload test report file (PDF, image, etc.)"""
    try:
        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = Path(file.filename).suffix
        filename = f"{test_code}_{asset_id}_{timestamp}{file_extension}"
        file_path = UPLOAD_DIR / filename
        
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        file_size = len(content) / (1024 * 1024)  # Size in MB
        
        return {
            "success": True,
            "filename": filename,
            "file_path": str(file_path),
            "file_size": f"{file_size:.2f} MB",
            "file_type": file_extension.replace('.', ''),
            "message": "File uploaded successfully"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")


# ============= ALERTS API =============
@router.get("/alerts", response_model=List[Alert])
async def get_alerts(
    asset_id: Optional[str] = None,
    site_id: Optional[str] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None
):
    """Get alerts with optional filters"""
    query = {}
    if asset_id:
        query["asset_id"] = asset_id
    if site_id:
        query["site_id"] = site_id
    if severity:
        query["severity"] = severity
    if status:
        query["status"] = status
    
    alerts = await db.alerts.find(query).sort("triggered_at", -1).to_list(length=None)
    return [serialize_doc(alert) for alert in alerts]


@router.post("/alerts", response_model=Alert)
async def create_alert(alert_data: AlertCreate):
    """Create a new alert"""
    alert_dict = alert_data.model_dump()
    alert_obj = Alert(**alert_dict)
    
    doc = alert_obj.model_dump()
    doc['triggered_at'] = doc['triggered_at'].isoformat()
    
    await db.alerts.insert_one(doc)
    return serialize_doc(doc)


@router.put("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, acknowledged_by: str):
    """Acknowledge an alert"""
    result = await db.alerts.update_one(
        {"alert_id": alert_id},
        {
            "$set": {
                "status": "acknowledged",
                "acknowledged_at": datetime.now(timezone.utc).isoformat(),
                "acknowledged_by": acknowledged_by
            }
        }
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    return {"success": True, "message": "Alert acknowledged"}


# ============= MAINTENANCE API =============
@router.get("/maintenance", response_model=List[MaintenanceSchedule])
async def get_maintenance_schedules(
    asset_id: Optional[str] = None,
    status: Optional[str] = None
):
    """Get maintenance schedules"""
    query = {}
    if asset_id:
        query["asset_id"] = asset_id
    if status:
        query["status"] = status
    
    schedules = await db.maintenance.find(query).sort("scheduled_date", 1).to_list(length=None)
    return [serialize_doc(schedule) for schedule in schedules]


@router.post("/maintenance", response_model=MaintenanceSchedule)
async def create_maintenance_schedule(schedule_data: MaintenanceScheduleCreate):
    """Schedule maintenance"""
    schedule_dict = schedule_data.model_dump()
    schedule_obj = MaintenanceSchedule(**schedule_dict)
    
    doc = schedule_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    
    await db.maintenance.insert_one(doc)
    return serialize_doc(doc)


@router.put("/maintenance/{schedule_id}/complete")
async def complete_maintenance(schedule_id: str, notes: Optional[str] = None):
    """Mark maintenance as completed"""
    update_data = {
        "status": "completed",
        "completed_at": datetime.now(timezone.utc).isoformat()
    }
    if notes:
        update_data["notes"] = notes
    
    result = await db.maintenance.update_one(
        {"schedule_id": schedule_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Maintenance schedule not found")
    
    return {"success": True, "message": "Maintenance marked as completed"}


# ============= TEST EXECUTION API =============
@router.post("/test-execution/start", response_model=TestExecution)
async def start_test_execution(execution_data: TestExecutionCreate):
    """Start a new test execution"""
    execution_dict = execution_data.model_dump()
    
    # Auto-abort any existing in_progress or paused executions for the same asset and test
    # This prevents duplicate "pending" executions from appearing
    existing_in_progress = await db.test_executions.find({
        "asset_id": execution_dict.get("asset_id"),
        "test_id": execution_dict.get("test_id"),
        "status": {"$in": ["in_progress", "paused"]}
    }).to_list(length=None)
    
    if existing_in_progress:
        for old_exec in existing_in_progress:
            await db.test_executions.update_one(
                {"execution_id": old_exec["execution_id"]},
                {"$set": {
                    "status": "aborted",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "abort_reason": "Superseded by new test execution"
                }}
            )
            print(f"[TEST-EXEC] Auto-aborted old execution {old_exec['execution_id']} for asset {execution_dict.get('asset_id')}")
    
    execution_obj = TestExecution(
        **execution_dict,
        start_time=datetime.now(timezone.utc).isoformat(),
        status="in_progress",
        current_step=0
    )
    
    doc = execution_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['updated_at'] = doc['updated_at'].isoformat()
    
    await db.test_executions.insert_one(doc)
    return serialize_doc(doc)


@router.get("/test-execution/{execution_id}", response_model=TestExecution)
async def get_test_execution(execution_id: str):
    """Get test execution by ID"""
    execution = await db.test_executions.find_one({"execution_id": execution_id})
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    return serialize_doc(execution)


@router.get("/test-execution", response_model=List[TestExecution])
async def get_all_test_executions(
    status: Optional[str] = None,
    limit: int = 100,
    days: int = 30
):
    """Get all recent test executions (for photo sync matching)"""
    from datetime import timedelta
    
    # Get executions from last N days
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
    query = {"created_at": {"$gte": cutoff_date}}
    
    if status:
        query["status"] = status
    
    executions = await db.test_executions.find(query).sort("created_at", -1).limit(limit).to_list(length=None)
    return [serialize_doc(execution) for execution in executions]


@router.get("/test-execution/asset/{asset_id}", response_model=List[dict])
async def get_asset_test_executions(asset_id: str, status: Optional[str] = None):
    """Get all test executions for an asset"""
    query = {"asset_id": asset_id}
    if status:
        query["status"] = status
    
    executions = await db.test_executions.find(query).sort("created_at", -1).to_list(length=None)
    return [serialize_doc(execution) for execution in executions]


@router.put("/test-execution/{execution_id}/step")
async def update_test_step(execution_id: str, step_data: TestStepCompletion):
    """Update test execution with completed step"""
    execution = await db.test_executions.find_one({"execution_id": execution_id})
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    # Add step to completed steps
    steps_completed = execution.get("steps_completed", [])
    step_dict = step_data.model_dump()
    
    steps_completed.append(step_dict)
    
    # Update current step
    current_step = step_data.step_number
    
    update_data = {
        "steps_completed": steps_completed,
        "current_step": current_step,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    updated_execution = await db.test_executions.find_one({"execution_id": execution_id})
    return serialize_doc(updated_execution)


@router.put("/test-execution/{execution_id}/step/{step_number}")
async def update_existing_step(execution_id: str, step_number: int, step_data: dict):
    """
    Update an existing completed step (allows engineers to go back and edit)
    This enables editing notes, photos, and parameter values for previously completed steps
    """
    execution = await db.test_executions.find_one({"execution_id": execution_id})
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    steps_completed = execution.get("steps_completed", [])
    
    # Find the step by step_number (1-indexed)
    step_index = None
    for i, step in enumerate(steps_completed):
        if step.get("step_number") == step_number:
            step_index = i
            break
    
    if step_index is None:
        raise HTTPException(status_code=404, detail=f"Step {step_number} not found in completed steps")
    
    # Update the step data while preserving step_number and completed_at
    updated_step = {
        **steps_completed[step_index],  # Keep original data
        **step_data,  # Override with new data
        "step_number": step_number,  # Ensure step number is preserved
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    steps_completed[step_index] = updated_step
    
    update_data = {
        "steps_completed": steps_completed,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    updated_execution = await db.test_executions.find_one({"execution_id": execution_id})
    return serialize_doc(updated_execution)


@router.put("/test-execution/{execution_id}/complete")
async def complete_test_execution(execution_id: str, final_result: str, final_notes: Optional[str] = None):
    """Complete a test execution and create a test record"""
    # First get the execution to have all details
    execution = await db.test_executions.find_one({"execution_id": execution_id})
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    update_data = {
        "status": "completed",
        "completion_time": datetime.now(timezone.utc).isoformat(),
        "final_result": final_result,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    if final_notes:
        update_data["final_notes"] = final_notes
    
    await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    # Create a test_record from the completed execution
    # Extract parameter values from steps_completed
    # IMPORTANT: Include step title/number in key to avoid overwriting when same parameter name exists in multiple steps
    test_values = {}
    steps_completed = execution.get("steps_completed", [])
    
    # First pass: collect all parameter names to detect duplicates
    all_param_names = []
    for step in steps_completed:
        for reading in step.get("parameter_readings", []):
            param_name = reading.get("parameter_name") or reading.get("name", "Unknown")
            all_param_names.append(param_name)
    
    # Check for duplicate parameter names across steps
    param_name_counts = {}
    for name in all_param_names:
        param_name_counts[name] = param_name_counts.get(name, 0) + 1
    
    has_duplicates = any(count > 1 for count in param_name_counts.values())
    
    for step in steps_completed:
        step_num = step.get("step_number", "?")
        step_title = step.get("title", f"Step {step_num}")
        readings = step.get("parameter_readings", [])
        
        for reading in readings:
            param_name = reading.get("parameter_name") or reading.get("name", "Unknown")
            # Check both 'observed_value' (from model) and 'value' (legacy) 
            value = reading.get("observed_value") or reading.get("value")
            unit = reading.get("unit", "")
            
            # Store value with unit if available
            if value:
                # If this parameter name appears in multiple steps, prefix with step title to make it unique
                if has_duplicates and param_name_counts.get(param_name, 0) > 1:
                    # Use step title as prefix to differentiate
                    unique_key = f"{step_title} - {param_name}"
                else:
                    unique_key = param_name
                
                test_values[unique_key] = f"{value}{' ' + unit if unit else ''}"
    
    # Also check parameter_readings at execution level (for offline synced tests)
    # NOTE: Only use this if steps_completed doesn't have the value, to prevent overwriting
    exec_readings = execution.get("parameter_readings", {})
    if exec_readings:
        for param_name, reading_data in exec_readings.items():
            # Only set if not already set from steps_completed
            if param_name not in test_values:
                if isinstance(reading_data, dict):
                    test_values[param_name] = reading_data.get("value")
                else:
                    test_values[param_name] = reading_data
    
    # Generate record_id
    record_count = await db.test_records.count_documents({})
    record_id = f"REC-{str(record_count + 1).zfill(5)}"
    
    test_record = {
        "record_id": record_id,
        "execution_id": execution_id,
        "asset_id": execution.get("asset_id"),
        "test_id": execution.get("test_id"),
        "test_code": execution.get("test_code") or execution.get("test_id"),  # Required field
        "test_name": execution.get("test_name") or "Unknown Test",
        "test_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "conductor": execution.get("conducted_by", "Unknown"),  # Required field (named 'conductor' in model)
        "result": final_result,
        "test_values": test_values,
        "notes": final_notes or execution.get("final_notes", ""),
        "offline_execution": execution.get("offline_execution", False),
        "session_id": execution.get("session_id"),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.test_records.insert_one(test_record)
    print(f"[TEST-RECORD] Created test record {record_id} from execution {execution_id}")
    
    # ============= AUTO-GENERATE REPORT =============
    # Automatically create a report in "pending_review" status
    try:
        # Get asset info for company_id
        asset = await db.assets.find_one({"asset_id": execution.get("asset_id")}, {"_id": 0})
        company_id = asset.get("company_id") if asset else None
        
        # Get test info to check for default report template
        test = await db.tests.find_one({"test_id": execution.get("test_id")}, {"_id": 0})
        
        # Try to find the report template - priority order:
        # 1. Test's default report template
        # 2. Company-specific default template
        # 3. Any default template
        template = None
        
        # 1. Check if test has a default report template
        if test and test.get("default_report_template_id"):
            template = await db.report_templates.find_one({
                "template_id": test.get("default_report_template_id")
            }, {"_id": 0})
        
        # 2. Try company-specific default template
        if not template and company_id:
            template = await db.report_templates.find_one({
                "company_id": company_id,
                "is_default": True
            }, {"_id": 0})
        
        # 3. Fallback to any default template
        if not template:
            template = await db.report_templates.find_one({
                "is_default": True
            }, {"_id": 0})
        
        # Generate report_id
        report_count = await db.generated_reports.count_documents({})
        report_id = f"RPT-{str(report_count + 1).zfill(5)}"
        
        # Generate unique report title with date and sequence number
        test_name = execution.get('test_name', 'Unknown Test')
        asset_name = execution.get('asset_name', 'Unknown Asset')
        test_date = datetime.now(timezone.utc).strftime("%d %b %Y")
        
        # Count existing reports for this test+asset combination to get sequence number
        existing_count = await db.reports.count_documents({
            "test_id": execution.get("test_id"),
            "asset_id": execution.get("asset_id")
        })
        sequence_num = existing_count + 1
        
        # Format: "Test Name - Asset Name - 28 Dec 2024 (#3)"
        report_title = f"{test_name} - {asset_name} - {test_date} (#{sequence_num})"
        
        # Create the generated report with full data
        generated_report = {
            "report_id": report_id,
            "execution_id": execution_id,
            "template_id": template.get("template_id") if template else None,
            "test_id": execution.get("test_id"),
            "asset_id": execution.get("asset_id"),
            "company_id": company_id,
            "report_title": report_title,
            "generated_by": execution.get("conducted_by", "System"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "status": "pending_review",  # Start in pending review state
            "test_values": test_values,  # Include test results
            "test_result": final_result,
            "test_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "record_id": record_id,  # Link to test record
            "is_combined": False,
            "included_test_ids": [execution.get("test_id")],
            "shared_with": [],
            "share_history": [],
            # Include full data for display
            "asset_data": asset,
            "test_data": test,
            "execution_data": {
                "execution_id": execution_id,
                "conducted_by": execution.get("conducted_by"),
                "start_time": execution.get("start_time"),
                "completion_time": datetime.now(timezone.utc).isoformat(),
                "final_result": final_result,
                "final_notes": final_notes or execution.get("final_notes", ""),
                "test_values": test_values,
                "steps_completed": steps_completed,  # Use the already fetched steps with photos
                "photos": execution.get("photos", []),
                "offline_execution": execution.get("offline_execution", False)
            }
        }
        
        await db.generated_reports.insert_one(generated_report)
        print(f"[AUTO-REPORT] Created report {report_id} in pending_review status from execution {execution_id}")
        
    except Exception as e:
        # Log error but don't fail the test completion
        print(f"[AUTO-REPORT] Warning: Failed to auto-generate report: {str(e)}")
    
    updated_execution = await db.test_executions.find_one({"execution_id": execution_id})
    return serialize_doc(updated_execution)


@router.put("/test-execution/{execution_id}/pause")
async def pause_test_execution(execution_id: str, notes: Optional[str] = None):
    """Pause a test execution for later resumption"""
    update_data = {
        "status": "paused",
        "paused_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    if notes:
        update_data["final_notes"] = notes
    
    result = await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    return {"success": True, "message": "Test execution paused"}


@router.put("/test-execution/{execution_id}/resume")
async def resume_test_execution(execution_id: str):
    """Resume a paused test execution"""
    update_data = {
        "status": "in_progress",
        "paused_at": None,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    updated_execution = await db.test_executions.find_one({"execution_id": execution_id})
    return serialize_doc(updated_execution)


@router.put("/test-execution/{execution_id}/abort")
async def abort_test_execution(execution_id: str, reason: Optional[str] = None):
    """Abort a test execution"""
    update_data = {
        "status": "aborted",
        "completion_time": datetime.now(timezone.utc).isoformat(),
        "final_notes": f"Test aborted. Reason: {reason}" if reason else "Test aborted",
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.test_executions.update_one(
        {"execution_id": execution_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    return {"success": True, "message": "Test execution aborted"}


@router.post("/test-execution/sync-offline")
async def sync_offline_execution(offline_data: dict):
    """
    Sync offline test execution to server
    
    This endpoint receives test executions that were conducted offline
    and saves them to the database. It handles both new executions and
    updates to existing ones.
    """
    try:
        # Extract the offline execution data
        offline_execution_id = offline_data.get("offline_execution_id")
        session_id = offline_data.get("session_id")
        
        # Create a new execution record
        execution_dict = {
            "test_id": offline_data.get("test_id"),
            "test_code": offline_data.get("test_code"),
            "test_name": offline_data.get("test_name"),
            "asset_id": offline_data.get("asset_id"),
            "asset_name": offline_data.get("asset_name"),
            "conducted_by": offline_data.get("conducted_by"),
            "total_steps": offline_data.get("total_steps"),
            "start_time": offline_data.get("start_time"),
            "status": offline_data.get("status", "in_progress"),
            "steps_completed": offline_data.get("steps_completed", []),
            "current_step": len(offline_data.get("steps_completed", [])),
            "offline_execution_id": offline_execution_id,
            "session_id": session_id,
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }
        
        # Generate new server execution_id
        import uuid
        server_execution_id = str(uuid.uuid4())
        execution_dict["execution_id"] = server_execution_id
        
        # Set timestamps
        execution_dict["created_at"] = datetime.now(timezone.utc).isoformat()
        execution_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        # Insert into database
        await db.test_executions.insert_one(execution_dict)
        
        # Update the offline session status
        if session_id:
            await db.offline_sessions.update_one(
                {"session_id": session_id},
                {"$set": {
                    "sync_status": "synced",
                    "synced_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }}
            )
        
        return {
            "success": True,
            "execution_id": server_execution_id,
            "offline_execution_id": offline_execution_id,
            "message": "Test execution synced successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync offline execution: {str(e)}")


@router.post("/test-execution/sync-external-photos")
async def sync_external_photos(photos_data: dict):
    """
    Sync external photos to test execution records
    
    Expected format:
    {
        "photos": [
            {
                "execution_id": "exec-123",
                "step_number": 1,
                "photo_type": "step" | "parameter",
                "parameter_name": "Temperature" (if type is parameter),
                "photo_base64": "data:image/jpeg;base64,..."
            }
        ]
    }
    """
    photos = photos_data.get("photos", [])
    results = {
        "success": [],
        "failed": []
    }
    
    for photo in photos:
        try:
            execution_id = photo.get("execution_id")
            step_number = photo.get("step_number")
            photo_type = photo.get("photo_type")
            photo_base64 = photo.get("photo_base64")
            
            # Find the execution
            execution = await db.test_executions.find_one({"execution_id": execution_id})
            if not execution:
                results["failed"].append({
                    "photo": photo,
                    "reason": "Execution not found"
                })
                continue
            
            # Find the step
            steps = execution.get("steps_completed", [])
            step_index = next((i for i, s in enumerate(steps) if s["step_number"] == step_number), None)
            
            if step_index is None:
                results["failed"].append({
                    "photo": photo,
                    "reason": "Step not found"
                })
                continue
            
            # Update the appropriate photo
            if photo_type == "step":
                # Update step photo
                await db.test_executions.update_one(
                    {"execution_id": execution_id},
                    {"$set": {
                        f"steps_completed.{step_index}.step_photo_base64": photo_base64,
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }}
                )
                results["success"].append({
                    "execution_id": execution_id,
                    "step_number": step_number,
                    "photo_type": "step"
                })
                
            elif photo_type == "parameter":
                # Update parameter photo
                parameter_name = photo.get("parameter_name")
                step = steps[step_index]
                param_readings = step.get("parameter_readings", [])
                param_index = next((i for i, p in enumerate(param_readings) if p["parameter_name"] == parameter_name), None)
                
                if param_index is not None:
                    await db.test_executions.update_one(
                        {"execution_id": execution_id},
                        {"$set": {
                            f"steps_completed.{step_index}.parameter_readings.{param_index}.photo_base64": photo_base64,
                            "updated_at": datetime.now(timezone.utc).isoformat()
                        }}
                    )
                    results["success"].append({
                        "execution_id": execution_id,
                        "step_number": step_number,
                        "photo_type": "parameter",
                        "parameter_name": parameter_name
                    })
                else:
                    results["failed"].append({
                        "photo": photo,
                        "reason": "Parameter not found"
                    })
        
        except Exception as e:
            results["failed"].append({
                "photo": photo,
                "reason": str(e)
            })
    
    return {
        "total": len(photos),
        "success_count": len(results["success"]),
        "failed_count": len(results["failed"]),
        "results": results
    }


# ============= SOP TEMPLATE API =============
@router.get("/sop-templates", response_model=List[SOPTemplate])
async def get_sop_templates(asset_type: Optional[str] = None, is_active: bool = True):
    """Get all SOP templates, optionally filtered by asset type"""
    query = {"is_active": is_active}
    if asset_type:
        query["applicable_asset_types"] = asset_type
    
    templates = await db.sop_templates.find(query).sort("template_name", 1).to_list(length=None)
    return [serialize_doc(template) for template in templates]


@router.get("/sop-templates/{template_id}", response_model=SOPTemplate)
async def get_sop_template(template_id: str):
    """Get a specific SOP template by ID"""
    template = await db.sop_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="SOP template not found")
    return serialize_doc(template)


@router.post("/sop-templates", response_model=SOPTemplate)
async def create_sop_template(template_data: SOPTemplateCreate, request: Request):
    """Create a new SOP template"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    template_obj = SOPTemplate(**template_data.model_dump())
    
    doc = template_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['updated_at'] = doc['updated_at'].isoformat()
    
    await db.sop_templates.insert_one(doc)
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="sop_template",
        entity_id=doc.get("template_id"),
        entity_name=doc.get("template_name"),
        action="CREATE",
        summary=f"Created SOP template: {doc.get('template_name')}"
    )
    
    return serialize_doc(doc)


@router.put("/sop-templates/{template_id}", response_model=SOPTemplate)
async def update_sop_template(template_id: str, template_update: SOPTemplateUpdate, request: Request):
    """Update an existing SOP template"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get existing template for change detection
    existing = await db.sop_templates.find_one({"template_id": template_id})
    if not existing:
        raise HTTPException(status_code=404, detail="SOP template not found")
    
    update_data = {k: v for k, v in template_update.model_dump().items() if v is not None}
    
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    # Detect changes
    old_data = serialize_doc(dict(existing))
    changes = detect_changes(old_data, update_data)
    
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    result = await db.sop_templates.update_one(
        {"template_id": template_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="SOP template not found")
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="sop_template",
        entity_id=template_id,
        entity_name=old_data.get("template_name"),
        action="UPDATE",
        changes=changes,
        summary=f"Updated SOP template: {old_data.get('template_name')}"
    )
    
    updated_template = await db.sop_templates.find_one({"template_id": template_id})
    return serialize_doc(updated_template)


@router.delete("/sop-templates/{template_id}")
async def delete_sop_template(template_id: str, request: Request):
    """Soft delete an SOP template (set is_active to False)"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get template name for audit
    template = await db.sop_templates.find_one({"template_id": template_id})
    
    result = await db.sop_templates.update_one(
        {"template_id": template_id},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="SOP template not found")
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="sop_template",
        entity_id=template_id,
        entity_name=template.get("template_name") if template else None,
        action="DELETE",
        summary=f"Deleted SOP template: {template.get('template_name') if template else template_id}"
    )
    
    return {"success": True, "message": "SOP template deleted"}


@router.post("/tests/{test_id}/apply-sop-template/{template_id}")
async def apply_sop_template_to_test(test_id: str, template_id: str, request: Request):
    """Apply an SOP template to a test and sync parameters"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get the test first for audit
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    
    old_test = serialize_doc(dict(test))
    
    # Get the template
    template = await db.sop_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="SOP template not found")
    
    # Extract all parameters from SOP steps
    test_parameters = []
    for step in template.get("steps", []):
        for param in step.get("parameters", []):
            # Create a test parameter from SOP parameter
            test_param = {
                "name": param.get("parameter_name"),
                "limit": param.get("expected_value"),
                "unit": param.get("unit"),
                "severity": {
                    "normal": f"Within {param.get('expected_value')}",
                    "warning": "Deviation 2-5%",
                    "critical": "Deviation >5%"
                }
            }
            # Avoid duplicates
            if not any(p["name"] == test_param["name"] for p in test_parameters):
                test_parameters.append(test_param)
    
    # Calculate total estimated duration
    total_duration = 0
    for step in template["steps"]:
        duration_str = step.get("estimated_duration", "0 minutes")
        try:
            duration_num = int(duration_str.split()[0])
            total_duration += duration_num
        except:
            pass
    
    # Update the test with the template's steps AND synced parameters
    result = await db.tests.update_one(
        {"test_id": test_id},
        {
            "$set": {
                "sop_steps": template["steps"],
                "sop_template_id": template["template_id"],  # Store template reference
                "sop_template_name": template["template_name"],  # Store template name for display
                "parameters": test_parameters,  # Sync parameters from SOP
                "estimated_duration": f"{total_duration} minutes"
            }
        }
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Test not found")
    
    # Audit log for SOP template application
    old_steps = len(old_test.get("sop_steps") or [])
    new_steps = len(template["steps"])
    
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="test_template",
        entity_id=test_id,
        entity_name=old_test.get("name", old_test.get("test_code")),
        action="UPDATE",
        changes=[
            {"field_name": "sop_steps", "old_value": f"{old_steps} steps", "new_value": f"{new_steps} steps"},
            {"field_name": "sop_template", "old_value": old_test.get("sop_template_name"), "new_value": template["template_name"]},
            {"field_name": "parameters", "old_value": f"{len(old_test.get('parameters') or [])} params", "new_value": f"{len(test_parameters)} params"}
        ],
        summary=f"Applied SOP template '{template['template_name']}' to test '{old_test.get('name')}' | {new_steps} steps, {len(test_parameters)} parameters synced"
    )
    
    return {
        "success": True, 
        "message": "SOP template applied to test",
        "parameters_synced": len(test_parameters)
    }


@router.put("/tests/{test_id}/sop")
async def update_test_sop(test_id: str, sop_data: dict, request: Request):
    """Update test SOP directly and sync parameters"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get existing test for audit
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    
    old_test = serialize_doc(dict(test))
    old_steps_count = len(old_test.get("sop_steps") or [])
    old_params_count = len(old_test.get("parameters") or [])
    
    steps = sop_data.get("sop_steps", [])
    
    # Extract all parameters from SOP steps
    test_parameters = []
    for step in steps:
        for param in step.get("parameters", []):
            # Create a test parameter from SOP parameter
            test_param = {
                "name": param.get("parameter_name"),
                "limit": param.get("expected_value"),
                "unit": param.get("unit"),
                "severity": {
                    "normal": f"Within {param.get('expected_value')}",
                    "warning": "Deviation 2-5%",
                    "critical": "Deviation >5%"
                }
            }
            # Avoid duplicates
            if not any(p["name"] == test_param["name"] for p in test_parameters):
                test_parameters.append(test_param)
    
    # Calculate total estimated duration
    total_duration = 0
    for step in steps:
        duration_str = step.get("estimated_duration", "0 minutes")
        try:
            duration_num = int(duration_str.split()[0])
            total_duration += duration_num
        except:
            pass
    
    # Update the test
    result = await db.tests.update_one(
        {"test_id": test_id},
        {
            "$set": {
                "sop_steps": steps,
                "parameters": test_parameters,  # Sync parameters from SOP
                "estimated_duration": f"{total_duration} minutes",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
        }
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Test not found")
    
    # Audit log for SOP update
    new_steps_count = len(steps)
    new_params_count = len(test_parameters)
    
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="test_template",
        entity_id=test_id,
        entity_name=old_test.get("name", old_test.get("test_code")),
        action="UPDATE",
        changes=[
            {"field_name": "sop_steps", "old_value": f"{old_steps_count} steps", "new_value": f"{new_steps_count} steps"},
            {"field_name": "parameters", "old_value": f"{old_params_count} params", "new_value": f"{new_params_count} params"}
        ],
        summary=f"Updated SOP for test '{old_test.get('name')}' | {new_steps_count} steps, {new_params_count} parameters"
    )
    
    # Get updated test
    updated_test = await db.tests.find_one({"test_id": test_id})
    return serialize_doc(updated_test)
    


# ============= TEST TEMPLATES EXPORT/IMPORT =============

@router.get("/sop-templates/export/all")
async def export_all_test_templates(request: Request):
    """
    Export all test templates for backup or deployment to other instances.
    Creates a portable JSON file that can be imported to any system.
    """
    user_info = get_user_from_headers(request)
    
    # Get all active templates (both global and company-specific for master admin)
    if user_info.get("user_role") == "master_admin":
        query = {"is_active": True}
    else:
        # Company admins can only export their company's templates
        query = {
            "is_active": True,
            "$or": [
                {"scope": "global"},
                {"company_id": user_info.get("company_id")}
            ]
        }
    
    templates = await db.sop_templates.find(query).to_list(length=None)
    
    # Create portable export (remove system IDs, keep codes)
    portable_templates = []
    for template in templates:
        portable_template = {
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
            "default_report_template_id": template.get("default_report_template_id"),
            "version": template.get("version", "1.0"),
        }
        portable_templates.append(portable_template)
    
    export_data = {
        "export_version": "1.0",
        "export_type": "test_templates",
        "export_date": datetime.now(timezone.utc).isoformat(),
        "exported_by": user_info.get("user_name"),
        "templates_count": len(portable_templates),
        "templates": portable_templates
    }
    
    return export_data


@router.post("/sop-templates/import")
async def import_test_templates(import_data: dict, request: Request):
    """
    Import test templates from an export file.
    
    Options:
    - mode: 'append' (add new, skip existing) or 'replace' (update existing)
    """
    user_info = get_user_from_headers(request)
    
    # Only master admin can import templates
    if user_info.get("user_role") != "master_admin":
        raise HTTPException(status_code=403, detail="Only Master Admin can import test templates")
    
    templates = import_data.get("templates", [])
    mode = import_data.get("mode", "append")
    
    if not templates:
        raise HTTPException(status_code=400, detail="No templates found in import data")
    
    results = {
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "errors": [],
        "details": []
    }
    
    for template in templates:
        try:
            # Check if template exists by code
            template_code = template.get("template_code") or template.get("test_code")
            existing = await db.sop_templates.find_one({
                "$or": [
                    {"template_code": template_code},
                    {"test_code": template_code}
                ]
            })
            
            if existing:
                if mode == "replace":
                    # Update existing template
                    update_data = {
                        "template_name": template.get("template_name") or template.get("name"),
                        "name": template.get("name") or template.get("template_name"),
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
                        "updated_at": datetime.now(timezone.utc)
                    }
                    await db.sop_templates.update_one(
                        {"template_id": existing["template_id"]},
                        {"$set": update_data}
                    )
                    results["updated"] += 1
                    results["details"].append({"code": template_code, "status": "updated"})
                else:
                    results["skipped"] += 1
                    results["details"].append({"code": template_code, "status": "skipped (exists)"})
            else:
                # Create new template
                template_id = f"TPL-{uuid.uuid4().hex[:8].upper()}"
                new_template = {
                    "template_id": template_id,
                    "template_code": template_code,
                    "test_code": template_code,
                    "template_name": template.get("template_name") or template.get("name"),
                    "name": template.get("name") or template.get("template_name"),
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
                    "default_report_template_id": template.get("default_report_template_id"),
                    "version": template.get("version", "1.0"),
                    "is_active": True,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc)
                }
                await db.sop_templates.insert_one(new_template)
                results["created"] += 1
                results["details"].append({"code": template_code, "status": "created"})
        except Exception as e:
            results["errors"].append({"code": template.get("template_code", "unknown"), "error": str(e)})
    
    # Audit log
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        company_id=user_info.get("company_id"),
        entity_type="test_template",
        entity_id="bulk_import",
        entity_name="Test Templates Import",
        action="CREATE",
        changes=[],
        summary=f"Imported {results['created']} new, updated {results['updated']}, skipped {results['skipped']} test templates"
    )
    
    return {
        "success": True,
        "message": f"Import complete: {results['created']} created, {results['updated']} updated, {results['skipped']} skipped",
        "results": results
    }


@router.get("/sop-templates/export/preview")
async def preview_test_templates_export(request: Request):
    """Get a preview/summary of what will be exported without downloading"""
    user_info = get_user_from_headers(request)
    
    if user_info.get("user_role") == "master_admin":
        query = {"is_active": True}
    else:
        query = {
            "is_active": True,
            "$or": [
                {"scope": "global"},
                {"company_id": user_info.get("company_id")}
            ]
        }
    
    templates = await db.sop_templates.find(query).to_list(length=None)
    
    # Group by category
    by_category = {}
    for t in templates:
        cat = t.get("category", "Uncategorized")
        if cat not in by_category:
            by_category[cat] = []
        by_category[cat].append({
            "code": t.get("test_code") or t.get("template_code"),
            "name": t.get("template_name") or t.get("name"),
            "scope": t.get("scope", "global"),
            "test_mode": t.get("test_mode", "offline"),
            "steps_count": len(t.get("steps", []))
        })
    
    return {
        "total_count": len(templates),
        "by_category": by_category,
        "global_count": sum(1 for t in templates if t.get("scope") == "global"),
        "company_count": sum(1 for t in templates if t.get("scope") == "company")
    }


# ============= OFFLINE CAPABILITY API =============

# NOTE: Sales Order Management routes moved to line ~2940 with full CRUD operations
# Old simple routes removed to avoid duplicate route conflicts

# Offline Session Management
@router.post("/offline/create-session", response_model=dict)
async def create_offline_session(session_data: dict):
    """Create offline testing session and lock asset"""
    from models import OfflineSession, AssetLock
    
    asset_id = session_data.get("asset_id")
    
    # Check if asset is already locked
    existing_lock = await db.asset_locks.find_one({"asset_id": asset_id})
    if existing_lock:
        raise HTTPException(
            status_code=400,
            detail=f"Asset is already locked by session {existing_lock['locked_by_session_id']}"
        )
    
    # Get asset data
    asset = await db.assets.find_one({"asset_id": asset_id})
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Get selected tests data
    test_ids = session_data.get("selected_tests", [])
    tests = await db.tests.find({"test_id": {"$in": test_ids}}).to_list(length=None)
    
    # Create offline session
    session = OfflineSession(
        asset_id=asset_id,
        asset_name=asset.get("asset_name", "Unknown"),
        user_name=session_data.get("user_name"),
        user_id=session_data.get("user_id"),
        sales_orders=session_data.get("sales_orders", []),
        selected_tests=test_ids,
        device_info=session_data.get("device_info"),
        data_snapshot={
            "asset": serialize_doc(asset),
            "tests": [serialize_doc(test) for test in tests]
        }
    )
    
    await db.offline_sessions.insert_one(session.model_dump())
    
    # Create asset lock
    lock = AssetLock(
        asset_id=asset_id,
        locked_by_session_id=session.session_id,
        locked_by_user=session_data.get("user_name"),
        can_override=False
    )
    
    await db.asset_locks.insert_one(lock.model_dump())
    
    return serialize_doc(session.model_dump())


@router.get("/offline/sessions", response_model=List[dict])
async def get_offline_sessions(asset_id: Optional[str] = None, user_name: Optional[str] = None):
    """Get offline sessions with optional filters"""
    query = {}
    if asset_id:
        query["asset_id"] = asset_id
    if user_name:
        query["user_name"] = user_name
    
    sessions = await db.offline_sessions.find(query).to_list(length=None)
    return [serialize_doc(session) for session in sessions]


@router.get("/offline/sessions/{session_id}", response_model=dict)
async def get_offline_session(session_id: str):
    """Get specific offline session"""
    session = await db.offline_sessions.find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return serialize_doc(session)


@router.post("/offline/sync-session/{session_id}", response_model=dict)
async def sync_offline_session(session_id: str, sync_data: dict):
    """Sync offline test data back to server"""
    session = await db.offline_sessions.find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Process test executions
    test_executions = sync_data.get("test_executions", [])
    synced_count = 0
    
    for execution_data in test_executions:
        # Insert test execution to database
        await db.test_executions.insert_one(execution_data)
        synced_count += 1
    
    # Update session status
    await db.offline_sessions.update_one(
        {"session_id": session_id},
        {
            "$set": {
                "sync_status": "synced",
                "last_sync_timestamp": datetime.now(timezone.utc).isoformat()
            }
        }
    )
    
    # Remove asset lock
    await db.asset_locks.delete_one({"locked_by_session_id": session_id})
    
    return {
        "message": "Sync completed successfully",
        "synced_items": synced_count,
        "session_id": session_id
    }


@router.post("/offline-sessions/sync", response_model=dict)
async def sync_offline_test_results(sync_data: dict):
    """
    Sync offline test results from the Offline Testing Page.
    Accepts test_results in the format from OfflineTestingPage.jsx
    """
    session_id = sync_data.get("session_id")
    asset_id = sync_data.get("asset_id")
    version_hash = sync_data.get("version_hash")
    test_results = sync_data.get("test_results", {})
    
    # Log incoming sync request for debugging
    print(f"[SYNC] Received sync request: session={session_id}, asset={asset_id}, version_hash={version_hash}")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")
    
    # Check if session exists
    session = await db.offline_sessions.find_one({"session_id": session_id})
    if not session:
        # Session might have been created on a different device - create it
        session = {
            "session_id": session_id,
            "asset_id": asset_id,
            "sync_status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.offline_sessions.insert_one(session)
    
    # Check version hash for conflicts (but still process test results regardless)
    has_conflict = False
    conflict_id = None
    asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
    if asset and version_hash:
        current_hash = asset.get("version_hash")
        if current_hash and current_hash != version_hash:
            # Version mismatch - create conflict report but CONTINUE processing
            has_conflict = True
            conflict_id = str(uuid.uuid4())
            conflict_report = {
                "conflict_id": conflict_id,
                "session_id": session_id,
                "asset_id": asset_id,
                "conflict_type": "version_mismatch",
                "offline_version_hash": version_hash,
                "server_version_hash": current_hash,
                "test_results": test_results,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "status": "pending"
            }
            await db.sync_conflicts.insert_one(conflict_report)
            print(f"[SYNC] Version conflict detected for asset {asset_id}, but continuing to process test results")
    
    # Process test results - convert to test executions AND create test records
    synced_count = 0
    records_created = 0
    
    for test_id, result in test_results.items():
        execution_id = f"EXEC-{session_id}-{test_id}"
        execution = {
            "execution_id": execution_id,
            "test_id": test_id,
            "test_name": result.get("test_name"),
            "asset_id": asset_id,
            "session_id": session_id,
            "status": result.get("status", "completed"),
            "started_at": result.get("started_at"),
            "completed_at": result.get("completed_at"),
            "steps_completed": result.get("steps", []),
            "parameter_readings": result.get("parameters", {}),
            "offline_execution": True,
            "synced_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Upsert execution
        await db.test_executions.update_one(
            {"execution_id": execution_id},
            {"$set": execution},
            upsert=True
        )
        synced_count += 1
        
        # If test is completed, also create a test_record
        if result.get("status") == "completed":
            # Extract test values from parameters
            test_values = {}
            params = result.get("parameters", {})
            for param_name, param_data in params.items():
                if isinstance(param_data, dict):
                    test_values[param_name] = param_data.get("value")
                else:
                    test_values[param_name] = param_data
            
            # Also extract from steps if available
            # First, collect all param names to detect duplicates
            all_step_params = []
            steps_data = result.get("steps", [])
            for step in steps_data:
                if isinstance(step, dict):
                    for reading in step.get("parameter_readings", []):
                        param_name = reading.get("parameter_name") or reading.get("name", "Unknown")
                        all_step_params.append(param_name)
            
            # Check for duplicates
            param_counts = {}
            for name in all_step_params:
                param_counts[name] = param_counts.get(name, 0) + 1
            has_step_duplicates = any(c > 1 for c in param_counts.values())
            
            for step in steps_data:
                if isinstance(step, dict):
                    step_title = step.get("title", f"Step {step.get('step_number', '?')}")
                    for reading in step.get("parameter_readings", []):
                        param_name = reading.get("parameter_name") or reading.get("name", "Unknown")
                        value = reading.get("value") or reading.get("observed_value")
                        if value:
                            # Use unique key if there are duplicate param names
                            if has_step_duplicates and param_counts.get(param_name, 0) > 1:
                                unique_key = f"{step_title} - {param_name}"
                            else:
                                unique_key = param_name
                            test_values[unique_key] = value
            
            # Generate record_id
            record_count = await db.test_records.count_documents({})
            record_id = f"REC-{str(record_count + 1).zfill(5)}"
            
            test_record = {
                "record_id": record_id,
                "execution_id": execution_id,
                "asset_id": asset_id,
                "test_id": test_id,
                "test_code": result.get("test_code") or test_id,  # Required field
                "test_name": result.get("test_name") or "Unknown Test",
                "test_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "conductor": result.get("conducted_by") or "Offline User",  # Required field (named 'conductor' in model)
                "result": "Pass",  # Default, can be updated
                "test_values": test_values,
                "notes": f"Synced from offline session {session_id}",
                "offline_execution": True,
                "session_id": session_id,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
            
            # Check if record already exists for this execution
            existing_record = await db.test_records.find_one({"execution_id": execution_id})
            if not existing_record:
                await db.test_records.insert_one(test_record)
                records_created += 1
                print(f"[SYNC] Created test record {record_id} from execution {execution_id}")
    
    # Update session status
    session_status = "synced_with_conflict" if has_conflict else "synced"
    update_data = {
        "sync_status": session_status,
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "synced_tests": synced_count,
        "records_created": records_created
    }
    if has_conflict:
        update_data["conflict_id"] = conflict_id
    
    await db.offline_sessions.update_one(
        {"session_id": session_id},
        {"$set": update_data}
    )
    
    # IMPORTANT: Also mark ALL other active sessions for this asset as "superseded"
    # This handles the case where user downloaded multiple times but only syncs once
    await db.offline_sessions.update_many(
        {
            "asset_id": asset_id,
            "session_id": {"$ne": session_id},
            "sync_status": "active"
        },
        {
            "$set": {
                "sync_status": "superseded",
                "superseded_at": datetime.now(timezone.utc).isoformat(),
                "superseded_by": session_id
            }
        }
    )
    
    # Remove ALL locks for this asset from asset_locks collection
    # This removes locks regardless of which session created them
    delete_result_1 = await db.asset_locks.delete_many({"asset_id": asset_id})
    
    # Also clear the lock from the asset document
    await db.assets.update_one(
        {"asset_id": asset_id},
        {
            "$set": {
                "is_locked": False,
                "lock_session_id": None,
                "locked_by": None,
                "locked_at": None
            }
        }
    )
    
    # Log the unlock for debugging
    print(f"Sync unlock: Removed {delete_result_1.deleted_count} locks for asset {asset_id}, session {session_id}")
    
    response = {
        "message": "Sync completed successfully" if not has_conflict else "Sync completed with version conflict - test data saved",
        "synced_tests": synced_count,
        "records_created": records_created,
        "session_id": session_id,
        "conflict": has_conflict,
        "locks_removed": delete_result_1.deleted_count,
        "asset_unlocked": True
    }
    
    if has_conflict:
        response["conflict_id"] = conflict_id
        response["conflict_detail"] = "Asset was modified while offline. Test data was still saved. Review conflict report if needed."
    
    return response


@router.get("/offline-sessions/history/{asset_id}")
async def get_offline_sync_history(asset_id: str):
    """Get offline session history and synced test results for an asset"""
    
    # Get all offline sessions for this asset
    sessions = await db.offline_sessions.find({"asset_id": asset_id}).sort("created_at", -1).to_list(50)
    
    # Get all offline test executions for this asset
    executions = await db.test_executions.find({
        "asset_id": asset_id,
        "offline_execution": True
    }).sort("synced_at", -1).to_list(100)
    
    return {
        "asset_id": asset_id,
        "sessions": [serialize_doc(s) for s in sessions],
        "synced_executions": [serialize_doc(e) for e in executions],
        "total_sessions": len(sessions),
        "total_synced_tests": len(executions)
    }


@router.get("/offline/asset-lock/{asset_id}", response_model=dict)
async def get_asset_lock(asset_id: str):
    """Check if asset is locked"""
    lock = await db.asset_locks.find_one({"asset_id": asset_id})
    if not lock:
        return {"locked": False}
    
    # Get session info
    session = await db.offline_sessions.find_one({"session_id": lock["locked_by_session_id"]})
    
    return {
        "locked": True,
        "lock": serialize_doc(lock),
        "session": serialize_doc(session) if session else None
    }


@router.post("/offline/admin-unlock/{asset_id}", response_model=dict)
async def admin_unlock_asset(asset_id: str, unlock_data: dict):
    """Admin override to unlock asset"""
    # Check if locked
    lock = await db.asset_locks.find_one({"asset_id": asset_id})
    if not lock:
        raise HTTPException(status_code=404, detail="Asset is not locked")
    
    # Log admin action
    from models import AdminUnlock
    admin_unlock = AdminUnlock(
        asset_id=asset_id,
        session_id=lock["locked_by_session_id"],
        unlocked_by=unlock_data.get("admin_name"),
        reason=unlock_data.get("reason")
    )
    
    await db.admin_unlocks.insert_one(admin_unlock.model_dump())
    
    # Remove lock
    await db.asset_locks.delete_one({"asset_id": asset_id})
    
    # Update session status
    await db.offline_sessions.update_one(
        {"session_id": lock["locked_by_session_id"]},
        {"$set": {"sync_status": "unlocked_by_admin"}}
    )
    
    return {
        "message": "Asset unlocked successfully",
        "unlocked_by": unlock_data.get("admin_name"),
        "reason": unlock_data.get("reason")
    }

    updated_test = await db.tests.find_one({"test_id": test_id})
    return serialize_doc(updated_test)



# ============= USER MANAGEMENT API =============
@router.get("/users", response_model=List[dict])
async def get_users(role: Optional[str] = None):
    """Get all users with optional role filter"""
    query = {}
    if role:
        query["role"] = role
    
    users = await db.users.find(query).to_list(length=None)
    return [serialize_doc(user) for user in users]


@router.get("/users/{user_id}", response_model=dict)
async def get_user(user_id: str):
    """Get user by ID"""
    user = await db.users.find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return serialize_doc(user)


@router.post("/users", response_model=dict)
async def create_user(user_data: dict):
    """Create new user"""
    from models import User
    user = User(**user_data)
    await db.users.insert_one(user.model_dump())
    return serialize_doc(user.model_dump())


@router.put("/users/{user_id}", response_model=dict)
async def update_user(user_id: str, update_data: dict):
    """Update user information"""
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.users.update_one(
        {"user_id": user_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    updated_user = await db.users.find_one({"user_id": user_id})
    return serialize_doc(updated_user)


# ============= REPORT TEMPLATE API =============
@router.get("/report-templates", response_model=List[dict])
async def get_report_templates(test_type: Optional[str] = None, company_id: Optional[str] = None):
    """Get all report templates with optional test type and company filter"""
    query = {"is_active": {"$ne": False}}
    if test_type:
        query["test_type"] = test_type
    if company_id:
        # Get company-specific templates OR global templates
        query["$or"] = [{"company_id": company_id}, {"company_id": None}, {"company_id": ""}]
    
    templates = await db.report_templates.find(query).to_list(length=None)
    return [serialize_doc(template) for template in templates]


@router.get("/report-templates/{template_id}", response_model=dict)
async def get_report_template(template_id: str):
    """Get report template by ID"""
    template = await db.report_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Report template not found")
    return serialize_doc(template)


@router.post("/report-templates", response_model=dict)
async def create_report_template(template_data: dict, request: Request):
    """Create new report template (company-specific or global)"""
    from models import ReportTemplate
    
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Check if template with same name already exists for this company
    existing = await db.report_templates.find_one({
        "template_name": template_data.get("template_name"),
        "company_id": template_data.get("company_id")
    })
    if existing:
        raise HTTPException(status_code=400, detail="Template with this name already exists")
    
    template = ReportTemplate(**template_data)
    await db.report_templates.insert_one(template.model_dump())
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="report_template",
        entity_id=template.template_id,
        entity_name=template.template_name,
        company_id=template_data.get("company_id"),
        action="CREATE",
        summary=f"Created report template: {template.template_name}"
    )
    
    return serialize_doc(template.model_dump())


@router.put("/report-templates/{template_id}", response_model=dict)
async def update_report_template(template_id: str, update_data: dict, request: Request):
    """Update report template"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get existing for audit
    existing = await db.report_templates.find_one({"template_id": template_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Report template not found")
    
    old_data = serialize_doc(dict(existing))
    changes = detect_changes(old_data, update_data)
    
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.report_templates.update_one(
        {"template_id": template_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report template not found")
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="report_template",
        entity_id=template_id,
        entity_name=old_data.get("template_name"),
        company_id=old_data.get("company_id"),
        action="UPDATE",
        changes=changes,
        summary=f"Updated report template: {old_data.get('template_name')}"
    )
    
    updated_template = await db.report_templates.find_one({"template_id": template_id})
    return serialize_doc(updated_template)


@router.delete("/report-templates/{template_id}")
async def delete_report_template(template_id: str, request: Request):
    """Soft delete report template (set is_active to False)"""
    # Get user info from headers
    user_info = get_user_from_headers(request)
    
    # Get template for audit
    template = await db.report_templates.find_one({"template_id": template_id})
    
    result = await db.report_templates.update_one(
        {"template_id": template_id},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report template not found")
    
    # Audit log with actual user info
    await create_audit_log(
        user_id=user_info["user_id"],
        user_name=user_info["user_name"],
        user_role=user_info["user_role"],
        entity_type="report_template",
        entity_id=template_id,
        entity_name=template.get("template_name") if template else None,
        company_id=template.get("company_id") if template else None,
        action="DELETE",
        summary=f"Deleted report template: {template.get('template_name') if template else template_id}"
    )
    
    return {"message": "Report template deleted successfully"}


# ============= AI TEMPLATE GENERATION API =============
@router.post("/report-templates/generate-ai", response_model=dict)
async def generate_template_with_ai(request_data: dict):
    """Generate report template elements using AI from a user prompt"""
    from dotenv import load_dotenv
    load_dotenv()
    
    prompt = request_data.get("prompt", "")
    preset = request_data.get("preset")  # Optional preset template type
    
    if not prompt and not preset:
        raise HTTPException(status_code=400, detail="Either prompt or preset is required")
    
    # Preset templates for quick generation
    PRESET_TEMPLATES = {
        "standard": {
            "description": "Standard comprehensive report with all sections",
            "elements": [
                {"element_id": "logo-1", "element_type": "logo", "section": "header", "position": 1, "alignment": "center", "width": "full", "styles": {"maxHeight": "60px"}},
                {"element_id": "summary-1", "element_type": "test_summary", "section": "body", "position": 2, "alignment": "left", "width": "full"},
                {"element_id": "params-1", "element_type": "parameters_table", "section": "body", "position": 3, "alignment": "left", "width": "full"},
                {"element_id": "sig-1", "element_type": "signature_block", "section": "body", "position": 4, "alignment": "left", "width": "full"}
            ]
        },
        "minimal": {
            "description": "Minimal executive summary report",
            "elements": [
                {"element_id": "logo-1", "element_type": "logo", "section": "header", "position": 1, "alignment": "center", "width": "full", "styles": {"maxHeight": "40px"}},
                {"element_id": "summary-1", "element_type": "test_summary", "section": "body", "position": 2, "alignment": "left", "width": "full"},
                {"element_id": "sig-1", "element_type": "signature_block", "section": "body", "position": 3, "alignment": "left", "width": "full"}
            ]
        },
        "detailed": {
            "description": "Detailed report with all parameters and charts",
            "elements": [
                {"element_id": "logo-1", "element_type": "logo", "section": "header", "position": 1, "alignment": "center", "width": "full", "styles": {"maxHeight": "60px"}},
                {"element_id": "text-1", "element_type": "text", "section": "header", "position": 2, "alignment": "center", "width": "full", "content": "DETAILED TEST REPORT"},
                {"element_id": "summary-1", "element_type": "test_summary", "section": "body", "position": 3, "alignment": "left", "width": "full"},
                {"element_id": "text-2", "element_type": "text", "section": "body", "position": 4, "alignment": "left", "width": "full", "content": "Test Parameters and Measurements:"},
                {"element_id": "params-1", "element_type": "parameters_table", "section": "body", "position": 5, "alignment": "left", "width": "full"},
                {"element_id": "text-3", "element_type": "text", "section": "body", "position": 6, "alignment": "left", "width": "full", "content": "Observations and Remarks:"},
                {"element_id": "text-4", "element_type": "text", "section": "body", "position": 7, "alignment": "left", "width": "full", "content": "[Enter your observations here]"},
                {"element_id": "sig-1", "element_type": "signature_block", "section": "body", "position": 8, "alignment": "left", "width": "full"}
            ]
        },
        "compliance": {
            "description": "Compliance-focused report with dual signatures",
            "elements": [
                {"element_id": "logo-1", "element_type": "logo", "section": "header", "position": 1, "alignment": "center", "width": "full", "styles": {"maxHeight": "50px"}},
                {"element_id": "text-1", "element_type": "text", "section": "header", "position": 2, "alignment": "center", "width": "full", "content": "COMPLIANCE TEST CERTIFICATE"},
                {"element_id": "field-1", "element_type": "dynamic_field", "section": "body", "position": 3, "field_name": "test_date", "alignment": "right", "width": "half"},
                {"element_id": "summary-1", "element_type": "test_summary", "section": "body", "position": 4, "alignment": "left", "width": "full"},
                {"element_id": "params-1", "element_type": "parameters_table", "section": "body", "position": 5, "alignment": "left", "width": "full"},
                {"element_id": "text-2", "element_type": "text", "section": "body", "position": 6, "alignment": "left", "width": "full", "content": "This report certifies that the above test was conducted in accordance with applicable standards and regulations."},
                {"element_id": "sig-1", "element_type": "signature_block", "section": "body", "position": 7, "alignment": "left", "width": "full"}
            ]
        }
    }
    
    # If preset is provided, return preset template
    if preset and preset in PRESET_TEMPLATES:
        return {
            "success": True,
            "source": "preset",
            "template_name": f"{preset.title()} Report Template",
            "description": PRESET_TEMPLATES[preset]["description"],
            "elements": PRESET_TEMPLATES[preset]["elements"]
        }
    
    # Use AI to generate template from free-form prompt
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        # System prompt for template generation
        system_message = """You are a report template generator for DMS Insight, an industrial asset management system.
        
You generate JSON arrays of template elements based on user descriptions.

Available element types:
1. "logo" - Company logo image (section: header, alignment: center)
2. "text" - Static text content (has "content" field for the text)
3. "dynamic_field" - Dynamic data field (has "field_name": one of asset_name, asset_id, test_name, test_date, conductor, test_result, start_time, completion_time, manufacturer, voltage_rating)
4. "parameters_table" - Auto-populated test parameters table
5. "test_summary" - Auto-populated test summary block
6. "signature_block" - Technician and supervisor signature area

Element structure:
{
  "element_id": "unique-id",
  "element_type": "type_name",
  "section": "header|body|footer",
  "position": number,
  "alignment": "left|center|right",
  "width": "full|half|third|quarter",
  "content": "for text elements",
  "field_name": "for dynamic_field",
  "styles": {"maxHeight": "60px"} // for logo
}

Rules:
- Position numbers should be sequential starting from 1
- Logo should typically be in header section
- Signature block should be near the end
- Return ONLY a valid JSON array of elements, no other text
- Use descriptive element_id values like "logo-1", "summary-1", etc."""

        chat = LlmChat(
            api_key=api_key,
            session_id=f"template-gen-{uuid.uuid4()}",
            system_message=system_message
        ).with_model("gemini", "gemini-2.5-flash")
        
        user_message = UserMessage(
            text=f"Generate a report template with these requirements: {prompt}\n\nReturn ONLY the JSON array of elements."
        )
        
        response = await chat.send_message(user_message)
        
        # Parse the response to extract JSON
        response_text = response.strip()
        
        # Try to extract JSON from the response
        if response_text.startswith("```"):
            # Remove markdown code blocks
            lines = response_text.split("\n")
            json_lines = []
            in_json = False
            for line in lines:
                if line.startswith("```"):
                    in_json = not in_json
                    continue
                if in_json or (not line.startswith("```")):
                    json_lines.append(line)
            response_text = "\n".join(json_lines).strip()
        
        # Find the JSON array in the response
        start_idx = response_text.find("[")
        end_idx = response_text.rfind("]") + 1
        if start_idx != -1 and end_idx > start_idx:
            json_str = response_text[start_idx:end_idx]
            elements = json.loads(json_str)
            
            # Validate and normalize elements
            valid_types = ["logo", "text", "dynamic_field", "parameters_table", "test_summary", "signature_block", "table"]
            valid_sections = ["header", "body", "footer"]
            valid_alignments = ["left", "center", "right", "justify"]
            valid_widths = ["full", "half", "third", "quarter"]
            
            normalized_elements = []
            for i, elem in enumerate(elements):
                if not isinstance(elem, dict):
                    continue
                    
                elem_type = elem.get("element_type", "text")
                if elem_type not in valid_types:
                    elem_type = "text"
                
                normalized = {
                    "element_id": elem.get("element_id", f"elem-{i+1}"),
                    "element_type": elem_type,
                    "section": elem.get("section", "body") if elem.get("section") in valid_sections else "body",
                    "position": elem.get("position", i + 1),
                    "alignment": elem.get("alignment", "left") if elem.get("alignment") in valid_alignments else "left",
                    "width": elem.get("width", "full") if elem.get("width") in valid_widths else "full",
                }
                
                # Add type-specific fields
                if elem_type == "text":
                    normalized["content"] = elem.get("content", "")
                elif elem_type == "dynamic_field":
                    normalized["field_name"] = elem.get("field_name", "test_name")
                elif elem_type == "logo":
                    normalized["styles"] = elem.get("styles", {"maxHeight": "60px"})
                    normalized["alignment"] = "center"
                
                normalized_elements.append(normalized)
            
            return {
                "success": True,
                "source": "ai",
                "template_name": "AI Generated Template",
                "description": f"Generated from: {prompt[:100]}...",
                "elements": normalized_elements
            }
        else:
            raise ValueError("No valid JSON array found in response")
            
    except json.JSONDecodeError as e:
        return {
            "success": False,
            "error": f"Failed to parse AI response: {str(e)}",
            "elements": []
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"AI generation failed: {str(e)}",
            "elements": []
        }


# ============= REPORT GENERATION API =============
@router.post("/reports/generate", response_model=dict)
async def generate_report(report_data: dict):
    """Generate PDF report from test execution and template"""
    from models import GeneratedReport
    
    # Get test execution data
    execution = await db.test_executions.find_one({"execution_id": report_data["execution_id"]})
    if not execution:
        raise HTTPException(status_code=404, detail="Test execution not found")
    
    # Get report template
    template = await db.report_templates.find_one({"template_id": report_data["template_id"]})
    if not template:
        raise HTTPException(status_code=404, detail="Report template not found")
    
    # Get test details
    test = await db.tests.find_one({"test_id": report_data["test_id"]})
    asset = await db.assets.find_one({"asset_id": report_data["asset_id"]})
    
    # Create report record (PDF generation will happen in frontend)
    report = GeneratedReport(**report_data)
    await db.generated_reports.insert_one(report.model_dump())
    
    # Return report with execution, template, test, and asset data
    return {
        **serialize_doc(report.model_dump()),
        "execution_data": serialize_doc(execution),
        "template_data": serialize_doc(template),
        "test_data": serialize_doc(test),
        "asset_data": serialize_doc(asset)
    }


@router.get("/reports", response_model=List[dict])
async def get_reports(
    request: Request,
    execution_id: Optional[str] = None, 
    asset_id: Optional[str] = None
):
    """Get all generated reports with optional filters (company-scoped for non-master users)"""
    query = {}
    
    # Get company_id from header for multi-tenant filtering
    company_id = request.headers.get("X-Company-Id")
    if company_id:
        query["company_id"] = company_id
    
    if execution_id:
        query["execution_id"] = execution_id
    if asset_id:
        query["asset_id"] = asset_id
    
    reports = await db.generated_reports.find(query).to_list(length=None)
    return [serialize_doc(report) for report in reports]


# IMPORTANT: Static routes must come BEFORE dynamic routes with path parameters
@router.get("/reports/pending-review", response_model=List[dict])
async def get_pending_review_reports(request: Request, company_id: Optional[str] = None):
    """Get all reports pending review/approval (company-scoped)"""
    try:
        query = {"status": {"$in": ["pending_review", "under_review", "approved", "on_hold"]}}
        
        # Use header company_id if not explicitly provided
        effective_company_id = company_id or request.headers.get("X-Company-Id")
        if effective_company_id:
            query["company_id"] = effective_company_id
        
        reports = await db.generated_reports.find(query, {"_id": 0}).to_list(length=None)
        
        # Enrich with asset and test data
        for report in reports:
            asset = await db.assets.find_one({"asset_id": report.get("asset_id")}, {"_id": 0})
            report["asset_data"] = asset
            test = await db.tests.find_one({"test_id": report.get("test_id")}, {"_id": 0})
            report["test_data"] = test
        
        return reports
    except Exception as e:
        # Return empty list if collection doesn't exist or any error
        return []


@router.get("/reports/asset/{asset_id}", response_model=List[dict])
async def get_reports_by_asset(request: Request, asset_id: str):
    """Get all reports for a specific asset (enriched with full data, company-scoped)"""
    try:
        query = {"asset_id": asset_id}
        
        # Filter by company for multi-tenant isolation
        company_id = request.headers.get("X-Company-Id")
        if company_id:
            query["company_id"] = company_id
        
        reports = await db.generated_reports.find(
            query, 
            {"_id": 0}
        ).to_list(length=None)
        
        # Enrich with asset, test, and execution data
        for report in reports:
            asset = await db.assets.find_one({"asset_id": report.get("asset_id")}, {"_id": 0})
            report["asset_data"] = asset
            test = await db.tests.find_one({"test_id": report.get("test_id")}, {"_id": 0})
            report["test_data"] = test
        
        return reports
    except Exception as e:
        return []


@router.get("/reports/{report_id}", response_model=dict)
async def get_report(request: Request, report_id: str):
    """Get generated report by ID (with company access check)"""
    report = await db.generated_reports.find_one({"report_id": report_id})
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Check company access for multi-tenant isolation
    company_id = request.headers.get("X-Company-Id")
    if company_id and report.get("company_id") and report.get("company_id") != company_id:
        raise HTTPException(status_code=403, detail="Access denied to this report")
    
    return serialize_doc(report)


@router.put("/reports/{report_id}", response_model=dict)
async def update_report(report_id: str, update_data: dict):
    """Update report details (title, etc.)"""
    # Only allow updating certain fields
    allowed_fields = ["report_title", "notes", "conclusion"]
    update_fields = {k: v for k, v in update_data.items() if k in allowed_fields}
    
    if not update_fields:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    
    update_fields["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_fields}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    updated_report = await db.generated_reports.find_one({"report_id": report_id})
    return serialize_doc(updated_report)


@router.put("/reports/{report_id}/pdf", response_model=dict)
async def update_report_pdf(report_id: str, pdf_data: dict):
    """Update generated report with PDF data"""
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": {"pdf_base64": pdf_data.get("pdf_base64")}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    updated_report = await db.generated_reports.find_one({"report_id": report_id})
    return serialize_doc(updated_report)


@router.post("/reports/{report_id}/share", response_model=dict)
async def share_report(report_id: str, share_data: dict):
    """Record report sharing action"""
    share_entry = {
        "shared_at": datetime.now(timezone.utc).isoformat(),
        "shared_via": share_data.get("via", "email"),  # email, whatsapp, download
        "shared_to": share_data.get("to", ""),
        "shared_by": share_data.get("by", "")
    }
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {
            "$push": {"share_history": share_entry},
            "$addToSet": {"shared_with": share_data.get("to", "")}
        }
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Mock email sending
    if share_data.get("via") == "email":
        return {
            "message": f"Report shared via email to {share_data.get('to')}",
            "mock": True
        }


# ============= REPORT APPROVAL WORKFLOW API =============
@router.post("/reports/{report_id}/review", response_model=dict)
async def review_report(report_id: str, review_data: dict):
    """Submit expert review for a report"""
    action = review_data.get("action")  # approve, needs_revision, reject
    reviewer = review_data.get("reviewer")
    notes = review_data.get("notes", "")
    final_result = review_data.get("final_result")  # Pass/Fail determined by reviewer
    
    if action not in ["approve", "needs_revision", "reject"]:
        raise HTTPException(status_code=400, detail="Invalid action. Must be: approve, needs_revision, reject")
    
    update_data = {
        "reviewed_by": reviewer,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "review_notes": notes,
        "review_status": action
    }
    
    if action == "approve":
        update_data["status"] = "approved"  # Ready for admin approval/release
        # Store the final_result in the report's execution_data
        if final_result:
            update_data["execution_data.final_result"] = final_result
            update_data["test_result"] = final_result
    elif action == "needs_revision":
        update_data["status"] = "needs_revision"
    elif action == "reject":
        update_data["status"] = "rejected"
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # If approved with a final_result, also update the associated test_record
    if action == "approve" and final_result:
        # Get the report to find the associated record_id
        report = await db.generated_reports.find_one({"report_id": report_id}, {"_id": 0})
        if report:
            record_id = report.get("record_id")
            execution_id = report.get("execution_id")
            
            # Update test_record with final_result
            if record_id:
                await db.test_records.update_one(
                    {"record_id": record_id},
                    {"$set": {
                        "final_result": final_result,
                        "result": final_result,
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }}
                )
                print(f"[REVIEW] Updated test_record {record_id} with final_result: {final_result}")
            
            # Also update the test_execution with final_result
            if execution_id:
                await db.test_executions.update_one(
                    {"execution_id": execution_id},
                    {"$set": {
                        "final_result": final_result,
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }}
                )
                print(f"[REVIEW] Updated test_execution {execution_id} with final_result: {final_result}")
    
    return {"message": f"Report {action}d successfully", "status": update_data["status"]}


@router.post("/reports/{report_id}/set-result", response_model=dict)
async def set_test_result(report_id: str, result_data: dict):
    """
    Set the test result (Pass/Fail) for a report independently of approval status.
    This allows reviewers to declare the test result before approving/rejecting the report.
    """
    result = result_data.get("result")  # Pass or Fail
    set_by = result_data.get("set_by", "admin")
    
    if result not in ["Pass", "Fail"]:
        raise HTTPException(status_code=400, detail="Invalid result. Must be: Pass or Fail")
    
    # Update the report with the test result
    update_data = {
        "test_result": result,
        "execution_data.final_result": result,
        "result_set_by": set_by,
        "result_set_at": datetime.now(timezone.utc).isoformat()
    }
    
    db_result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_data}
    )
    
    if db_result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Also update the associated test_record and test_execution
    report = await db.generated_reports.find_one({"report_id": report_id}, {"_id": 0})
    if report:
        record_id = report.get("record_id")
        execution_id = report.get("execution_id")
        
        if record_id:
            await db.test_records.update_one(
                {"record_id": record_id},
                {"$set": {
                    "final_result": result,
                    "result": result,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }}
            )
            print(f"[SET-RESULT] Updated test_record {record_id} with result: {result}")
        
        if execution_id:
            await db.test_executions.update_one(
                {"execution_id": execution_id},
                {"$set": {
                    "final_result": result,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }}
            )
            print(f"[SET-RESULT] Updated test_execution {execution_id} with result: {result}")
    
    return {"message": f"Test result set to {result}", "result": result}


@router.post("/reports/{report_id}/approve", response_model=dict)
async def approve_report(report_id: str, approval_data: dict):
    """Admin approval for a report"""
    approver = approval_data.get("approver")
    notes = approval_data.get("notes", "")
    
    update_data = {
        "approved_by": approver,
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "approval_notes": notes,
        "status": "approved"
    }
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return {"message": "Report approved successfully"}


@router.post("/reports/{report_id}/release", response_model=dict)
async def release_report(report_id: str, release_data: dict):
    """Release/publish a report (makes it available for download)"""
    releaser = release_data.get("released_by")
    notes = release_data.get("notes", "")
    
    update_data = {
        "released_by": releaser,
        "released_at": datetime.now(timezone.utc).isoformat(),
        "release_notes": notes,
        "status": "released",
        "hold_reason": None  # Clear any hold
    }
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return {"message": "Report released successfully"}


@router.post("/reports/{report_id}/hold", response_model=dict)
async def hold_report(report_id: str, hold_data: dict):
    """Place a report on hold (e.g., pending payment)"""
    held_by = hold_data.get("held_by")
    reason = hold_data.get("reason", "Payment pending")
    
    update_data = {
        "held_by": held_by,
        "held_at": datetime.now(timezone.utc).isoformat(),
        "hold_reason": reason,
        "status": "on_hold"
    }
    
    result = await db.generated_reports.update_one(
        {"report_id": report_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return {"message": f"Report placed on hold: {reason}"}


@router.put("/report-templates/{template_id}/set-default", response_model=dict)
async def set_default_template(template_id: str):
    """Set a template as default for its test type"""
    template = await db.report_templates.find_one({"template_id": template_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    test_type = template.get("test_type")
    company_id = template.get("company_id")
    
    # Remove default from other templates of same test_type and company
    await db.report_templates.update_many(
        {"test_type": test_type, "company_id": company_id, "is_default": True},
        {"$set": {"is_default": False}}
    )
    
    # Set this template as default
    await db.report_templates.update_one(
        {"template_id": template_id},
        {"$set": {"is_default": True}}
    )
    
    return {"message": f"Template set as default for {test_type}"}


@router.get("/report-templates/default/{test_type}", response_model=dict)
async def get_default_template(test_type: str, company_id: Optional[str] = None):
    """Get the default template for a test type"""
    query = {"test_type": test_type, "is_default": True, "is_active": True}
    if company_id:
        query["$or"] = [{"company_id": company_id}, {"company_id": None}]
    
    template = await db.report_templates.find_one(query, {"_id": 0})
    if not template:
        # Return first available template if no default set
        del query["is_default"]
        template = await db.report_templates.find_one(query, {"_id": 0})
    
    return template or {}


@router.post("/reports/generate-from-records", response_model=dict)
async def generate_report_from_records(data: dict):
    """Generate a report from one or more test records with template selection"""
    record_ids = data.get("record_ids", [])
    execution_ids = data.get("execution_ids", [])
    template_id = data.get("template_id")
    generated_by = data.get("generated_by", "system")
    company_id = data.get("company_id")
    
    # Support both record_ids and execution_ids
    if not record_ids and not execution_ids:
        raise HTTPException(status_code=400, detail="At least one record_id or execution_id is required")
    
    # Fetch test records - by record_id or execution_id
    records = []
    if record_ids:
        records = await db.test_records.find({"record_id": {"$in": record_ids}}, {"_id": 0}).to_list(length=None)
    
    # If no records found by record_id, try execution_ids from test_executions
    if not records and execution_ids:
        # First try to find test_records by execution_id
        records = await db.test_records.find({"execution_id": {"$in": execution_ids}}, {"_id": 0}).to_list(length=None)
        
        # If still no records, get data from completed test_executions
        if not records:
            executions = await db.test_executions.find({
                "execution_id": {"$in": execution_ids},
                "status": "complete"
            }, {"_id": 0}).to_list(length=None)
            
            # Convert executions to record-like format
            records = [{
                "record_id": exec.get("execution_id"),
                "execution_id": exec.get("execution_id"),
                "test_id": exec.get("test_id"),
                "test_name": exec.get("test_name"),
                "asset_id": exec.get("asset_id"),
                "result": exec.get("final_result"),
                "conductor": exec.get("conducted_by"),
                "test_values": exec.get("test_values", {}),
                "completion_time": exec.get("completion_time"),
                "created_at": exec.get("created_at")
            } for exec in executions]
    if not records:
        raise HTTPException(status_code=404, detail="No test records found")
    
    # Get template (use provided or default)
    template = None
    if template_id:
        template = await db.report_templates.find_one({"template_id": template_id}, {"_id": 0})
    else:
        # Get default template for first record's test type
        test = await db.tests.find_one({"test_id": records[0].get("test_id")}, {"_id": 0})
        if test:
            template = await db.report_templates.find_one({
                "test_type": test.get("test_type", "general"),
                "is_default": True,
                "is_active": True
            }, {"_id": 0})
    
    # Fetch asset data
    asset = await db.assets.find_one({"asset_id": records[0].get("asset_id")}, {"_id": 0})
    
    # Fetch test data for all records
    test_ids = list(set(r.get("test_id") for r in records))
    tests = await db.tests.find({"test_id": {"$in": test_ids}}, {"_id": 0}).to_list(length=None)
    tests_map = {t["test_id"]: t for t in tests}
    
    # Create report
    is_combined = len(records) > 1
    test_date = datetime.now(timezone.utc).strftime("%d %b %Y")
    asset_name = asset.get('asset_name', 'Unknown') if asset else 'Unknown'
    
    # Count existing reports for sequence number
    existing_count = await db.reports.count_documents({
        "asset_id": records[0].get("asset_id")
    })
    sequence_num = existing_count + 1
    
    # Use provided title or generate default with date and sequence
    if data.get("report_title"):
        report_title = data.get("report_title")
    elif is_combined:
        report_title = f"Combined Report - {asset_name} - {test_date} (#{sequence_num})"
    else:
        test_name = records[0].get('test_name', 'Test')
        report_title = f"{test_name} - {asset_name} - {test_date} (#{sequence_num})"
    
    report = {
        "report_id": f"RPT-{str(uuid.uuid4())[:8].upper()}",
        "execution_id": records[0].get("execution_id", ""),
        "template_id": template.get("template_id") if template else None,
        "test_id": records[0].get("test_id"),
        "asset_id": records[0].get("asset_id"),
        "company_id": company_id,
        "report_title": report_title,
        "generated_by": generated_by,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "pending_review",  # Starts in pending review
        "is_combined": is_combined,
        "included_test_ids": [r.get("test_id") for r in records],
        "asset_data": asset,
        "test_data": tests_map.get(records[0].get("test_id")),
        "execution_data": {
            "records": records,
            "final_result": records[0].get("result"),
            "conducted_by": records[0].get("conductor"),
            "test_values": records[0].get("test_values", {})
        },
        "template_data": template
    }
    
    await db.generated_reports.insert_one(report)
    
    return {"message": "Report generated successfully", "report_id": report["report_id"], "status": "pending_review"}


# ============= COMPANY CUSTOMIZATION API =============
@router.get("/company-customizations", response_model=List[CompanyTestCustomization])
async def get_company_customizations(company_id: str, asset_id: Optional[str] = None):
    """
    Get all test customizations for a company or specific asset
    If asset_id is provided, returns asset-specific customizations only
    """
    try:
        query = {"company_id": company_id, "is_active": True}
        if asset_id:
            query["asset_id"] = asset_id
        
        customizations = await db.company_test_customizations.find(query).to_list(length=None)
        
        return [serialize_doc(c) for c in customizations]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch customizations: {str(e)}")


@router.get("/company-customizations/{test_id}", response_model=CompanyTestCustomization)
async def get_company_customization_by_test(company_id: str, test_id: str, asset_id: Optional[str] = None):
    """
    Get customization for a specific test
    Lookup hierarchy: asset-specific > company-wide > 404
    If asset_id is provided, looks for asset-specific first, then falls back to company-wide
    Returns 404 if no customization exists (uses global template)
    """
    try:
        # First, try to find asset-specific customization
        if asset_id:
            asset_customization = await db.company_test_customizations.find_one({
                "company_id": company_id,
                "test_id": test_id,
                "asset_id": asset_id,
                "is_active": True
            })
            if asset_customization:
                return serialize_doc(asset_customization)
        
        # Fall back to company-wide customization
        company_customization = await db.company_test_customizations.find_one({
            "company_id": company_id,
            "test_id": test_id,
            "asset_id": None,
            "is_active": True
        })
        
        if not company_customization:
            raise HTTPException(
                status_code=404,
                detail="No customization found. Using global template."
            )
        
        return serialize_doc(company_customization)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch customization: {str(e)}")


@router.post("/company-customizations", response_model=CompanyTestCustomization)
async def create_company_customization(customization_data: CompanyTestCustomizationCreate):
    """
    Create a new customization for a test template (company-wide or asset-specific)
    """
    try:
        # Build query for existing check
        existing_query = {
            "company_id": customization_data.company_id,
            "test_id": customization_data.test_id,
            "is_active": True
        }
        
        # If asset_id provided, check for asset-specific customization
        if customization_data.asset_id:
            existing_query["asset_id"] = customization_data.asset_id
        else:
            existing_query["asset_id"] = None
        
        # Check if customization already exists
        existing = await db.company_test_customizations.find_one(existing_query)
        
        if existing:
            scope = "asset" if customization_data.asset_id else "company"
            raise HTTPException(
                status_code=400,
                detail=f"Customization already exists for this test at {scope} level. Use update instead."
            )
        
        # Verify test exists
        test = await db.tests.find_one({"test_id": customization_data.test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        # Verify company exists
        company = await db.companies.find_one({"company_id": customization_data.company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Verify asset exists if asset_id provided
        if customization_data.asset_id:
            asset = await db.assets.find_one({"asset_id": customization_data.asset_id})
            if not asset:
                raise HTTPException(status_code=404, detail="Asset not found")
        
        # Create customization
        customization_dict = customization_data.model_dump()
        customization_obj = CompanyTestCustomization(**customization_dict)
        doc = customization_obj.model_dump()
        doc['customized_at'] = doc['customized_at'].isoformat()
        
        await db.company_test_customizations.insert_one(doc)
        
        return serialize_doc(doc)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create customization: {str(e)}")


@router.put("/company-customizations/{customization_id}")
async def update_company_customization(
    customization_id: str,
    customization_data: CompanyTestCustomizationUpdate
):
    """
    Update an existing company customization
    """
    try:
        # Check if customization exists
        customization = await db.company_test_customizations.find_one({
            "customization_id": customization_id
        })
        
        if not customization:
            raise HTTPException(status_code=404, detail="Customization not found")
        
        # Build update dict
        update_dict = {}
        if customization_data.custom_parameters is not None:
            update_dict["custom_parameters"] = [p.model_dump() for p in customization_data.custom_parameters]
        if customization_data.additional_parameters is not None:
            update_dict["additional_parameters"] = [p.model_dump() for p in customization_data.additional_parameters]
        if customization_data.custom_equipment is not None:
            update_dict["custom_equipment"] = customization_data.custom_equipment
        if customization_data.custom_standards is not None:
            update_dict["custom_standards"] = customization_data.custom_standards
        if customization_data.custom_safety_precautions is not None:
            update_dict["custom_safety_precautions"] = customization_data.custom_safety_precautions
        if customization_data.is_active is not None:
            update_dict["is_active"] = customization_data.is_active
        if customization_data.notes is not None:
            update_dict["notes"] = customization_data.notes
        
        # Update
        await db.company_test_customizations.update_one(
            {"customization_id": customization_id},
            {"$set": update_dict}
        )
        
        # Get updated customization
        updated = await db.company_test_customizations.find_one({"customization_id": customization_id})
        return serialize_doc(updated)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update customization: {str(e)}")


@router.delete("/company-customizations/{customization_id}")
async def delete_company_customization(customization_id: str):
    """
    Delete (deactivate) a company customization
    """
    try:
        result = await db.company_test_customizations.update_one(
            {"customization_id": customization_id},
            {"$set": {"is_active": False}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Customization not found")
        
        return {"message": "Customization deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete customization: {str(e)}")


@router.get("/tests/{test_id}/resolved", response_model=ResolvedTestTemplate)
async def get_resolved_test_template(test_id: str, company_id: Optional[str] = None):
    """
    Get test template with company customizations merged
    If company_id provided and has customizations, returns merged template
    Otherwise returns global template
    """
    try:
        # Get global test
        test = await db.tests.find_one({"test_id": test_id})
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        
        test = serialize_doc(test)
        
        # If no company_id, return global template
        if not company_id:
            return {
                **test,
                "is_customized": False,
                "customized_fields": []
            }
        
        # Check for company customization
        customization = await db.company_test_customizations.find_one({
            "company_id": company_id,
            "test_id": test_id,
            "is_active": True
        })
        
        if not customization:
            # No customization, return global
            return {
                **test,
                "is_customized": False,
                "customized_fields": []
            }
        
        customization = serialize_doc(customization)
        
        # Merge customizations
        customized_fields = []
        
        # Merge parameters
        if customization.get("custom_parameters"):
            # Create a map of overridden parameters
            overrides = {p["parameter_name"]: p for p in customization["custom_parameters"]}
            
            # Apply overrides to global parameters
            merged_params = []
            for param in test.get("parameters", []):
                if param["name"] in overrides:
                    override = overrides[param["name"]]
                    merged_param = {**param}
                    if override.get("custom_limit"):
                        merged_param["limit"] = override["custom_limit"]
                    if override.get("custom_unit"):
                        merged_param["unit"] = override["custom_unit"]
                    if override.get("custom_severity"):
                        merged_param["severity"] = override["custom_severity"]
                    merged_params.append(merged_param)
                else:
                    merged_params.append(param)
            
            test["parameters"] = merged_params
            customized_fields.append("parameters")
        
        # Add additional parameters
        if customization.get("additional_parameters"):
            test["parameters"].extend(customization["additional_parameters"])
            customized_fields.append("parameters")
        
        # Merge equipment
        if customization.get("custom_equipment"):
            test["equipment"].extend(customization["custom_equipment"])
            customized_fields.append("equipment")
        
        # Merge standards
        if customization.get("custom_standards"):
            test["applicable_standards"].extend(customization["custom_standards"])
            customized_fields.append("applicable_standards")
        
        # Merge safety precautions
        if customization.get("custom_safety_precautions"):
            test["safety_precautions"].extend(customization["custom_safety_precautions"])
            customized_fields.append("safety_precautions")
        
        return {
            **test,
            "is_customized": True,
            "customization_id": customization["customization_id"],
            "customized_fields": list(set(customized_fields))
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to resolve template: {str(e)}")


# ============= ASSET TYPE MANAGEMENT API =============
@router.get("/asset-types", response_model=List[AssetType])
async def get_asset_types(category: Optional[str] = None, is_active: Optional[bool] = True):
    """
    Get all asset types with optional filtering
    """
    try:
        query = {}
        if category:
            query["category"] = category
        if is_active is not None:
            query["is_active"] = is_active
        
        asset_types = await db.asset_types.find(query).to_list(length=None)
        return [serialize_doc(at) for at in asset_types]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch asset types: {str(e)}")


@router.get("/asset-types/{asset_type_id}", response_model=AssetType)
async def get_asset_type_by_id(asset_type_id: str):
    """
    Get asset type by ID
    """
    try:
        asset_type = await db.asset_types.find_one({"asset_type_id": asset_type_id})
        if not asset_type:
            raise HTTPException(status_code=404, detail="Asset type not found")
        
        return serialize_doc(asset_type)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch asset type: {str(e)}")


@router.post("/asset-types", response_model=AssetType)
async def create_asset_type(asset_type_data: AssetTypeCreate):
    """
    Create a new asset type (Master only)
    """
    try:
        # Check if asset type name already exists
        existing = await db.asset_types.find_one({"name": asset_type_data.name, "is_active": True})
        if existing:
            raise HTTPException(status_code=400, detail="Asset type with this name already exists")
        
        # Create asset type
        asset_type_dict = asset_type_data.model_dump()
        asset_type_obj = AssetType(**asset_type_dict)
        doc = asset_type_obj.model_dump()
        
        # Convert datetime fields to ISO strings
        doc['created_at'] = doc['created_at'].isoformat()
        doc['updated_at'] = doc['updated_at'].isoformat()
        
        await db.asset_types.insert_one(doc)
        
        return serialize_doc(doc)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create asset type: {str(e)}")


@router.put("/asset-types/{asset_type_id}")
async def update_asset_type(asset_type_id: str, asset_type_data: AssetTypeUpdate):
    """
    Update an asset type (Master only)
    """
    try:
        # Check if asset type exists
        existing = await db.asset_types.find_one({"asset_type_id": asset_type_id})
        if not existing:
            raise HTTPException(status_code=404, detail="Asset type not found")
        
        # Build update dict
        update_dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        
        for field, value in asset_type_data.model_dump(exclude_unset=True).items():
            if value is not None:
                if field in ['default_parameters']:
                    update_dict[field] = [p.model_dump() if hasattr(p, 'model_dump') else p for p in value] if value else None
                else:
                    update_dict[field] = value
        
        # Update asset type
        await db.asset_types.update_one(
            {"asset_type_id": asset_type_id},
            {"$set": update_dict}
        )
        
        # Get updated asset type
        updated = await db.asset_types.find_one({"asset_type_id": asset_type_id})
        return serialize_doc(updated)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update asset type: {str(e)}")


@router.delete("/asset-types/{asset_type_id}")
async def delete_asset_type(asset_type_id: str):
    """
    Delete (deactivate) an asset type
    """
    try:
        result = await db.asset_types.update_one(
            {"asset_type_id": asset_type_id},
            {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Asset type not found")
        
        return {"message": "Asset type deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete asset type: {str(e)}")


@router.get("/asset-types/{asset_type_id}/template", response_model=AssetTypeTemplate)
async def get_asset_type_template(asset_type_id: str):
    """
    Get asset type with its default templates for test creation
    """
    try:
        asset_type = await db.asset_types.find_one({"asset_type_id": asset_type_id, "is_active": True})
        if not asset_type:
            raise HTTPException(status_code=404, detail="Asset type not found")
        
        asset_type = serialize_doc(asset_type)
        
        return {
            "asset_type": asset_type,
            "suggested_parameters": asset_type.get("default_parameters", []),
            "suggested_equipment": asset_type.get("default_equipment", []),
            "suggested_standards": asset_type.get("default_standards", []),
            "suggested_safety_precautions": asset_type.get("default_safety_precautions", [])
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch asset type template: {str(e)}")


@router.get("/asset-types/parameter-suggestions/{asset_type_name}")
async def get_parameter_suggestions(asset_type_name: str):
    """
    Get nameplate field suggestions for an asset type
    Returns only nameplate fields for Asset Type creation
    """
    try:
        from parameter_library import get_suggestions_for_asset_type
        
        suggestions = get_suggestions_for_asset_type(asset_type_name)
        return suggestions
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch suggestions: {str(e)}")


@router.get("/tests/parameter-suggestions/{asset_type_name}")
async def get_test_parameter_suggestions(asset_type_name: str):
    """
    Get test-related suggestions for Test Template creation
    Returns test parameters, equipment, standards, and safety precautions
    """
    try:
        from parameter_library import get_suggestions_for_test_template
        
        suggestions = get_suggestions_for_test_template(asset_type_name)
        return suggestions
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch suggestions: {str(e)}")



# ============= TEST PARAMETER LIBRARY API =============
@router.get("/test-parameters")
async def get_all_test_parameters(asset_type: str = None):
    """
    Get all test parameters from the library.
    Merges built-in parameters with custom parameters from database.
    Optionally filter by asset type.
    """
    try:
        from parameter_library import PARAMETER_LIBRARY
        
        result = {}
        
        # Get built-in parameters
        for atype, data in PARAMETER_LIBRARY.items():
            if asset_type and atype != asset_type.lower():
                continue
            result[atype] = data.get("test_parameters", [])
        
        # Get custom parameters from database
        query = {} if not asset_type else {"asset_type": asset_type.lower()}
        custom_params = await db.test_parameters_library.find(query).to_list(length=None)
        
        for param in custom_params:
            atype = param.get("asset_type", "general")
            if atype not in result:
                result[atype] = []
            
            # Check if parameter already exists (by name)
            existing = next((p for p in result[atype] if p.get("name") == param.get("name")), None)
            if not existing:
                result[atype].append({
                    "name": param.get("name"),
                    "limit": param.get("limit", "As per specification"),
                    "unit": param.get("unit", "-"),
                    "category": param.get("category", "General"),
                    "is_custom": True
                })
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch test parameters: {str(e)}")


@router.get("/test-parameters/{asset_type}")
async def get_test_parameters_by_type(asset_type: str):
    """
    Get test parameters for a specific asset type.
    Returns both built-in and custom parameters.
    """
    try:
        from parameter_library import PARAMETER_LIBRARY
        
        parameters = []
        
        # Get built-in parameters
        asset_key = asset_type.lower()
        for key in PARAMETER_LIBRARY.keys():
            if key in asset_key or asset_key in key:
                built_in = PARAMETER_LIBRARY[key].get("test_parameters", [])
                for p in built_in:
                    parameters.append({
                        **p,
                        "is_custom": False,
                        "source": "built-in"
                    })
                break
        
        # Get custom parameters from database
        custom_params = await db.test_parameters_library.find({
            "asset_type": {"$regex": asset_key, "$options": "i"}
        }).to_list(length=None)
        
        for param in custom_params:
            # Check if parameter already exists
            if not any(p.get("name") == param.get("name") for p in parameters):
                parameters.append({
                    "name": param.get("name"),
                    "limit": param.get("limit", "As per specification"),
                    "unit": param.get("unit", "-"),
                    "category": param.get("category", "General"),
                    "is_custom": True,
                    "source": "custom"
                })
        
        return {"asset_type": asset_type, "parameters": parameters}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch test parameters: {str(e)}")


@router.post("/test-parameters")
async def add_test_parameter(request: dict):
    """
    Add a new test parameter to the library.
    Can be called when creating SOP steps with new parameters.
    """
    try:
        asset_type = request.get("asset_type", "general").lower()
        param = request.get("parameter")
        
        if not param or not param.get("name"):
            raise HTTPException(status_code=400, detail="Parameter name is required")
        
        # Check if parameter already exists
        existing = await db.test_parameters_library.find_one({
            "asset_type": asset_type,
            "name": param.get("name")
        })
        
        if existing:
            return {"message": "Parameter already exists", "parameter": serialize_doc(existing)}
        
        # Create new parameter
        doc = {
            "id": str(uuid.uuid4()),
            "asset_type": asset_type,
            "name": param.get("name"),
            "limit": param.get("limit", param.get("expected_value", "As per specification")),
            "unit": param.get("unit", "-"),
            "category": param.get("category", "General"),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "is_active": True
        }
        
        await db.test_parameters_library.insert_one(doc)
        
        return {"message": "Parameter added to library", "parameter": serialize_doc(doc)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add parameter: {str(e)}")


@router.post("/test-parameters/bulk")
async def add_test_parameters_bulk(request: dict):
    """
    Add multiple test parameters to the library at once.
    Called when saving SOP templates to ensure all parameters are in library.
    """
    try:
        asset_type = request.get("asset_type", "general").lower()
        parameters = request.get("parameters", [])
        
        added = []
        skipped = []
        
        for param in parameters:
            if not param.get("parameter_name") and not param.get("name"):
                continue
            
            param_name = param.get("parameter_name") or param.get("name")
            
            # Check if parameter already exists
            existing = await db.test_parameters_library.find_one({
                "asset_type": asset_type,
                "name": param_name
            })
            
            if existing:
                skipped.append(param_name)
                continue
            
            # Create new parameter
            doc = {
                "id": str(uuid.uuid4()),
                "asset_type": asset_type,
                "name": param_name,
                "limit": param.get("expected_value", param.get("limit", "As per specification")),
                "unit": param.get("unit", "-"),
                "category": param.get("category", "General"),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "is_active": True
            }
            
            await db.test_parameters_library.insert_one(doc)
            added.append(param_name)
        
        return {
            "message": f"Added {len(added)} parameters, {len(skipped)} already existed",
            "added": added,
            "skipped": skipped
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add parameters: {str(e)}")


@router.get("/asset-types/categories/list")
async def get_asset_type_categories():
    """
    Get list of unique asset type categories
    """
    try:
        pipeline = [
            {"$match": {"is_active": True}},
            {"$group": {"_id": "$category"}},
            {"$match": {"_id": {"$ne": None}}},
            {"$sort": {"_id": 1}}
        ]
        
        result = await db.asset_types.aggregate(pipeline).to_list(length=None)
        categories = [item["_id"] for item in result]
        
        return {"categories": categories}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch categories: {str(e)}")


# ============= TEMPLATE CHANGE NOTIFICATIONS API =============
@router.get("/template-notifications", response_model=List[TemplateChangeNotification])
async def get_template_notifications(company_id: str, unread_only: bool = False):
    """
    Get template change notifications for a company
    """
    try:
        query = {"company_id": company_id}
        if unread_only:
            query["is_read"] = False
        
        notifications = await db.template_change_notifications.find(query)\
            .sort("changed_at", -1)\
            .to_list(length=None)
        
        return [serialize_doc(n) for n in notifications]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch notifications: {str(e)}")


@router.post("/template-notifications", response_model=TemplateChangeNotification)
async def create_template_notification(notification_data: TemplateChangeNotificationCreate):
    """
    Create a template change notification (master user creates when updating global template)
    """
    try:
        notification_dict = notification_data.model_dump()
        notification_obj = TemplateChangeNotification(**notification_dict)
        doc = notification_obj.model_dump()
        doc['changed_at'] = doc['changed_at'].isoformat()
        
        await db.template_change_notifications.insert_one(doc)
        
        return serialize_doc(doc)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create notification: {str(e)}")


@router.put("/template-notifications/{notification_id}/mark-read")
async def mark_notification_read(notification_id: str, reviewed_by: str):
    """
    Mark a notification as read
    """
    try:
        result = await db.template_change_notifications.update_one(
            {"notification_id": notification_id},
            {"$set": {
                "is_read": True,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
                "reviewed_by": reviewed_by
            }}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        updated = await db.template_change_notifications.find_one({"notification_id": notification_id})
        return serialize_doc(updated)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to mark notification as read: {str(e)}")


@router.put("/template-notifications/mark-all-read")
async def mark_all_notifications_read(company_id: str, reviewed_by: str):
    """
    Mark all notifications as read for a company
    """
    try:
        result = await db.template_change_notifications.update_many(
            {"company_id": company_id, "is_read": False},
            {"$set": {
                "is_read": True,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
                "reviewed_by": reviewed_by
            }}
        )
        
        return {
            "message": f"{result.modified_count} notifications marked as read",
            "count": result.modified_count
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to mark notifications as read: {str(e)}")


# ============= COMPANY BRANDING API =============

@router.get("/branding/by-subdomain/{subdomain}")
async def get_branding_by_subdomain(subdomain: str):
    """
    PUBLIC ENDPOINT - Get company branding by subdomain (for white-labeling).
    Used on login page BEFORE authentication.
    Returns branding even for unknown subdomains (default branding).
    """
    try:
        # Try to find company by subdomain (case-insensitive)
        # Check for is_active being True or not set (None)
        company = await db.companies.find_one({
            "subdomain": {"$regex": f"^{subdomain}$", "$options": "i"},
            "$or": [{"is_active": True}, {"is_active": {"$exists": False}}, {"is_active": None}]
        })
        
        if company:
            # Construct full logo URL if relative path
            logo_url = company.get("logo_url")
            favicon_url = company.get("favicon_url")
            logo_white_url = company.get("logo_white_url")
            login_bg_image = company.get("login_bg_image")
            
            return {
                "found": True,
                "company_id": company.get("company_id"),
                "company_name": company.get("company_name"),
                "app_name": company.get("app_name") or company.get("company_name"),
                "logo_url": logo_url,
                "favicon_url": favicon_url,
                "primary_color": company.get("primary_color", "#1e40af"),
                "secondary_color": company.get("secondary_color", "#3b82f6"),
                "subdomain": company.get("subdomain"),
                # Partner header customization
                "header_bg_color": company.get("header_bg_color"),
                "header_text_color": company.get("header_text_color"),
                "header_title": company.get("header_title"),
                "header_subtitle": company.get("header_subtitle"),
                "logo_white_url": logo_white_url,
                # Partner login page customization
                "login_bg_image": login_bg_image,
                "login_bg_overlay": company.get("login_bg_overlay"),
                "login_hide_left_panel": company.get("login_hide_left_panel", False),
                # Base64 encoded logos for persistence (fallback when URL fails)
                "logo_base64": company.get("logo_base64"),
                "logo_white_base64": company.get("logo_white_base64")
            }
        
        # Return default branding if subdomain not found
        return {
            "found": False,
            "company_id": None,
            "company_name": "DMS Insight",
            "app_name": "DMS Insight",
            "logo_url": None,
            "favicon_url": None,
            "primary_color": "#1e40af",
            "secondary_color": "#3b82f6",
            "subdomain": None
        }
    
    except Exception as e:
        # Return default branding on error
        return {
            "found": False,
            "company_id": None,
            "company_name": "DMS Insight",
            "app_name": "DMS Insight",
            "logo_url": None,
            "favicon_url": None,
            "primary_color": "#1e40af",
            "secondary_color": "#3b82f6",
            "subdomain": None,
            "error": str(e)
        }


@router.get("/branding/all")
async def get_all_branding_configs():
    """
    Get all companies with branding configurations (Master Admin only).
    Used for managing white-label settings.
    """
    try:
        companies = await db.companies.find(
            {"is_active": True},
            {
                "_id": 0,
                "company_id": 1,
                "company_name": 1,
                "company_code": 1,
                "subdomain": 1,
                "app_name": 1,
                "logo_url": 1,
                "favicon_url": 1,
                "primary_color": 1,
                "secondary_color": 1
            }
        ).to_list(length=None)
        
        return companies
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch branding configs: {str(e)}")


@router.put("/companies/{company_id}/branding")
async def update_company_branding(company_id: str, branding_data: CompanyBrandingUpdate):
    """
    Update company branding (logo, colors, subdomain, app_name)
    """
    try:
        # Check if company exists
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Build update dict
        update_dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        
        if branding_data.logo_url is not None:
            update_dict["logo_url"] = branding_data.logo_url
        if branding_data.primary_color is not None:
            update_dict["primary_color"] = branding_data.primary_color
        if branding_data.secondary_color is not None:
            update_dict["secondary_color"] = branding_data.secondary_color
        if branding_data.subdomain is not None:
            # Check if subdomain is already taken by another company
            if branding_data.subdomain:
                existing = await db.companies.find_one({
                    "subdomain": {"$regex": f"^{branding_data.subdomain}$", "$options": "i"},
                    "company_id": {"$ne": company_id}
                })
                if existing:
                    raise HTTPException(status_code=400, detail=f"Subdomain '{branding_data.subdomain}' is already in use")
            update_dict["subdomain"] = branding_data.subdomain.lower() if branding_data.subdomain else None
        if branding_data.app_name is not None:
            update_dict["app_name"] = branding_data.app_name
        if branding_data.favicon_url is not None:
            update_dict["favicon_url"] = branding_data.favicon_url
        # Partner header customization
        if branding_data.header_bg_color is not None:
            update_dict["header_bg_color"] = branding_data.header_bg_color
        if branding_data.header_text_color is not None:
            update_dict["header_text_color"] = branding_data.header_text_color
        if branding_data.header_title is not None:
            update_dict["header_title"] = branding_data.header_title
        if branding_data.header_subtitle is not None:
            update_dict["header_subtitle"] = branding_data.header_subtitle
        if branding_data.logo_white_url is not None:
            update_dict["logo_white_url"] = branding_data.logo_white_url
        # Login page customization
        if branding_data.login_bg_image is not None:
            update_dict["login_bg_image"] = branding_data.login_bg_image
        if branding_data.login_bg_overlay is not None:
            update_dict["login_bg_overlay"] = branding_data.login_bg_overlay
        if branding_data.login_hide_left_panel is not None:
            update_dict["login_hide_left_panel"] = branding_data.login_hide_left_panel
        
        # Update company
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": update_dict}
        )
        
        # Get updated company
        updated_company = await db.companies.find_one({"company_id": company_id})
        return serialize_doc(updated_company)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update branding: {str(e)}")


# ============= PARTNER-CUSTOMER MANAGEMENT API =============

@router.get("/partners")
async def get_all_partners():
    """
    Get all partner companies (companies with company_type='partner').
    Used by Master Admin for partner management.
    """
    try:
        partners = await db.companies.find(
            {"company_type": "partner"},
            {"_id": 0}
        ).to_list(length=None)
        
        # For each partner, count their linked customers
        for partner in partners:
            customer_count = await db.companies.count_documents({
                "company_type": "customer",
                "partner_ids": partner.get("company_id")
            })
            partner["customer_count"] = customer_count
        
        return partners
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch partners: {str(e)}")


@router.get("/partners/{partner_id}/customers")
async def get_partner_customers(partner_id: str):
    """
    Get all customers linked to a specific partner.
    Used by Partner Admin to see their customers.
    """
    try:
        # Verify partner exists
        partner = await db.companies.find_one({"company_id": partner_id})
        if not partner:
            raise HTTPException(status_code=404, detail="Partner not found")
        
        # Get customers linked to this partner
        customers = await db.companies.find(
            {
                "company_type": "customer",
                "partner_ids": partner_id
            },
            {"_id": 0}
        ).to_list(length=None)
        
        return customers
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch partner customers: {str(e)}")


@router.put("/companies/{company_id}/type")
async def update_company_type(company_id: str, company_type: str = Body(..., embed=True)):
    """
    Update a company's type (master, partner, customer).
    Master Admin only.
    """
    try:
        if company_type not in ["master", "partner", "customer"]:
            raise HTTPException(status_code=400, detail="Invalid company type. Must be 'master', 'partner', or 'customer'")
        
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Update company type
        update_data = {
            "company_type": company_type,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        # If changing to partner, clear partner_ids (partners don't have partners)
        if company_type == "partner":
            update_data["partner_ids"] = None
        
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": update_data}
        )
        
        return {"message": f"Company type updated to '{company_type}'", "company_id": company_id}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update company type: {str(e)}")


@router.put("/companies/{customer_id}/partners")
async def update_customer_partners(customer_id: str, partner_ids: List[str] = Body(..., embed=True)):
    """
    Link/unlink a customer to partners.
    Master Admin or Partner Admin can manage this.
    """
    try:
        customer = await db.companies.find_one({"company_id": customer_id})
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        
        if customer.get("company_type") == "partner":
            raise HTTPException(status_code=400, detail="Cannot link partners to other partners")
        
        # Validate all partner_ids exist and are actually partners
        for pid in partner_ids:
            partner = await db.companies.find_one({"company_id": pid})
            if not partner:
                raise HTTPException(status_code=400, detail=f"Partner with ID '{pid}' not found")
            if partner.get("company_type") != "partner":
                raise HTTPException(status_code=400, detail=f"Company '{partner.get('company_name')}' is not a partner")
        
        # Update customer's partner links
        await db.companies.update_one(
            {"company_id": customer_id},
            {"$set": {
                "partner_ids": partner_ids if partner_ids else None,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {"message": "Partner links updated", "customer_id": customer_id, "partner_ids": partner_ids}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update partner links: {str(e)}")


@router.get("/companies/{company_id}/partners")
async def get_customer_partners(company_id: str):
    """
    Get all partners linked to a customer.
    """
    try:
        customer = await db.companies.find_one({"company_id": company_id})
        if not customer:
            raise HTTPException(status_code=404, detail="Company not found")
        
        partner_ids = customer.get("partner_ids") or []
        
        if not partner_ids:
            return []
        
        partners = await db.companies.find(
            {"company_id": {"$in": partner_ids}},
            {"_id": 0, "company_id": 1, "company_name": 1, "company_code": 1, "subdomain": 1, "app_name": 1, "logo_url": 1}
        ).to_list(length=None)
        
        return partners
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch customer partners: {str(e)}")


@router.get("/branding/validate-access")
async def validate_branding_access(subdomain: str, company_id: str):
    """
    Validate if a company (customer) has access to a partner's subdomain.
    Called after login to verify the user can access this branded portal.
    Returns the appropriate branding to use.
    """
    try:
        # Get the partner by subdomain
        partner = await db.companies.find_one({
            "subdomain": {"$regex": f"^{subdomain}$", "$options": "i"},
            "company_type": "partner"
        })
        
        if not partner:
            # No partner found for this subdomain - use default branding
            return {
                "valid": True,
                "use_partner_branding": False,
                "message": "No partner found for subdomain, using default branding"
            }
        
        # Get the customer company
        customer = await db.companies.find_one({"company_id": company_id})
        if not customer:
            return {
                "valid": False,
                "message": "Customer company not found"
            }
        
        # Check if customer is linked to this partner
        partner_ids = customer.get("partner_ids") or []
        
        if partner.get("company_id") in partner_ids:
            # Customer is linked to this partner - show partner branding
            return {
                "valid": True,
                "use_partner_branding": True,
                "partner_id": partner.get("company_id"),
                "partner_name": partner.get("company_name"),
                "branding": {
                    "app_name": partner.get("app_name") or partner.get("company_name"),
                    "logo_url": partner.get("logo_url"),
                    "primary_color": partner.get("primary_color", "#1e40af"),
                    "secondary_color": partner.get("secondary_color", "#3b82f6"),
                    "subdomain": partner.get("subdomain"),
                    # Partner header customization
                    "header_bg_color": partner.get("header_bg_color"),
                    "header_text_color": partner.get("header_text_color"),
                    "header_title": partner.get("header_title"),
                    "header_subtitle": partner.get("header_subtitle"),
                    "logo_white_url": partner.get("logo_white_url")
                }
            }
        else:
            # Customer is NOT linked to this partner
            # Option: Either deny access or allow with default branding
            # For flexibility, we allow access but with default branding
            return {
                "valid": True,
                "use_partner_branding": False,
                "message": f"Customer '{customer.get('company_name')}' is not linked to partner '{partner.get('company_name')}'. Using default branding.",
                "suggestion": "Link this customer to the partner in Company Management to enable partner branding."
            }
    
    except Exception as e:
        return {
            "valid": True,
            "use_partner_branding": False,
            "error": str(e)
        }


@router.post("/companies/{company_id}/upload-logo")
async def upload_company_logo(company_id: str, logo: UploadFile = File(...), type: str = "logo"):
    """
    Upload company logo or branding image.
    
    Types:
    - logo: Main company logo (used on light backgrounds)
    - logo_white: White/inverted logo (used in headers on dark backgrounds)
    - login_bg: Login page background image
    
    Note: Logos are stored both as files AND as base64 in the database for deployment persistence.
    """
    import base64
    
    try:
        # Verify company exists
        company = await db.companies.find_one({"company_id": company_id})
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")
        
        # Validate file type
        if not logo.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="File must be an image")
        
        # Validate upload type
        valid_types = ["logo", "logo_white", "login_bg"]
        if type not in valid_types:
            raise HTTPException(status_code=400, detail=f"Invalid type. Must be one of: {valid_types}")
        
        # Read file content
        content = await logo.read()
        
        # Create base64 encoded data URL for database storage
        content_type = logo.content_type
        base64_data = base64.b64encode(content).decode('utf-8')
        data_url = f"data:{content_type};base64,{base64_data}"
        
        # Create uploads directory based on type
        if type == "login_bg":
            upload_dir = Path("uploads/login_backgrounds")
        else:
            upload_dir = Path("uploads/company_logos")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename
        file_extension = logo.filename.split('.')[-1]
        filename = f"{company_id}_{type}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = upload_dir / filename
        
        # Save file to filesystem (for faster serving)
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        # Determine the URL and fields to update
        if type == "login_bg":
            file_url = f"/api/uploads/login_backgrounds/{filename}"
            update_field = "login_bg_image"
            base64_field = "login_bg_image_base64"
        elif type == "logo_white":
            file_url = f"/api/uploads/company_logos/{filename}"
            update_field = "logo_white_url"
            base64_field = "logo_white_base64"
        else:
            file_url = f"/api/uploads/company_logos/{filename}"
            update_field = "logo_url"
            base64_field = "logo_base64"
        
        # Update company with both URL and base64 data
        await db.companies.update_one(
            {"company_id": company_id},
            {"$set": {
                update_field: file_url,
                base64_field: data_url,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {
            "message": f"{type} uploaded successfully",
            "logo_url": file_url,
            "type": type
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload {type}: {str(e)}")

    
    return {"message": "Share action recorded successfully"}




# ============= SALES ORDER API =============
@router.post("/sales-orders")
async def create_sales_order(so_data: dict):
    """
    Create new Sales Order (Master Admin only)
    """
    try:
        import uuid
        # Create SO document
        so = {
            "so_id": str(uuid.uuid4()),
            "so_number": so_data["so_number"],
            "company_id": so_data["company_id"],
            "customer_name": so_data["customer_name"],
            "project_name": so_data.get("project_name"),
            "scope_of_work": so_data["scope_of_work"],
            "po_number": so_data.get("po_number"),
            "sales_person": so_data.get("sales_person"),
            "so_document_url": None,
            "assets": so_data.get("assets", []),
            "test_templates": so_data.get("test_templates", {}),
            "status": so_data.get("status", "draft"),
            "validity_start": so_data.get("validity_start"),
            "validity_end": so_data.get("validity_end"),
            "created_by": so_data["created_by"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Check if SO number already exists
        existing = await db.sales_orders.find_one({"so_number": so["so_number"]})
        if existing:
            raise HTTPException(status_code=400, detail="SO number already exists")
        
        # Insert into database
        await db.sales_orders.insert_one(so)
        
        return {"message": "Sales Order created successfully", "so_id": so["so_id"]}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create sales order: {str(e)}")


@router.get("/sales-orders")
async def get_sales_orders(
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    asset_id: Optional[str] = None
):
    """
    Get all sales orders with optional filters
    Master Admin: sees all
    Company Admin: sees only their company's SOs
    """
    try:
        query = {}
        
        if company_id:
            query["company_id"] = company_id
        
        if status:
            query["status"] = status
        
        if asset_id:
            query["assets"] = asset_id
        
        sales_orders = await db.sales_orders.find(query, {"_id": 0}).to_list(1000)
        
        return sales_orders
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sales orders: {str(e)}")


@router.get("/sales-orders/{so_id}")
async def get_sales_order(so_id: str):
    """Get single sales order by ID"""
    try:
        so = await db.sales_orders.find_one({"so_id": so_id}, {"_id": 0})
        if not so:
            raise HTTPException(status_code=404, detail="Sales Order not found")
        
        return so
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sales order: {str(e)}")


@router.put("/sales-orders/{so_id}")
async def update_sales_order(so_id: str, update_data: dict):
    """Update sales order"""
    try:
        # Check if SO exists
        so = await db.sales_orders.find_one({"so_id": so_id})
        if not so:
            raise HTTPException(status_code=404, detail="Sales Order not found")
        
        # Build update dict
        update_dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        
        allowed_fields = [
            "so_number", "company_id", "customer_name", "project_name", "scope_of_work",
            "po_number", "sales_person", "so_document_url", "assets",
            "test_templates", "status", "validity_start", "validity_end"
        ]
        
        for field in allowed_fields:
            if field in update_data and update_data[field] is not None:
                update_dict[field] = update_data[field]
        
        # Update SO
        await db.sales_orders.update_one(
            {"so_id": so_id},
            {"$set": update_dict}
        )
        
        return {"message": "Sales Order updated successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update sales order: {str(e)}")


@router.delete("/sales-orders/{so_id}")
async def delete_sales_order(so_id: str):
    """Delete sales order"""
    try:
        result = await db.sales_orders.delete_one({"so_id": so_id})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Sales Order not found")
        
        return {"message": "Sales Order deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete sales order: {str(e)}")


@router.post("/sales-orders/{so_id}/upload-document")
async def upload_so_document(so_id: str, document: UploadFile = File(...)):
    """Upload Sales Order document"""
    try:
        # Check if SO exists
        so = await db.sales_orders.find_one({"so_id": so_id})
        if not so:
            raise HTTPException(status_code=404, detail="Sales Order not found")
        
        # Create upload directory
        upload_dir = Path("/app/uploads/sales_orders")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename
        file_ext = Path(document.filename).suffix
        filename = f"{so_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{file_ext}"
        file_path = upload_dir / filename
        
        # Save file
        with open(file_path, "wb") as f:
            content = await document.read()
            f.write(content)
        
        # Update SO with document URL
        doc_url = f"/uploads/sales_orders/{filename}"
        await db.sales_orders.update_one(
            {"so_id": so_id},
            {"$set": {
                "so_document_url": doc_url,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {"message": "Document uploaded successfully", "url": doc_url}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload document: {str(e)}")


# ============= COMBINED REPORTS API =============

@router.get("/combined-report-templates")
async def get_combined_report_templates(company_id: Optional[str] = None):
    """Get all combined report templates"""
    query = {"is_active": True}
    if company_id:
        query["$or"] = [{"company_id": company_id}, {"company_id": None}]
    
    templates = await db.combined_report_templates.find(query, {"_id": 0}).to_list(100)
    return templates


@router.get("/combined-report-templates/{template_id}")
async def get_combined_report_template(template_id: str):
    """Get specific combined report template"""
    template = await db.combined_report_templates.find_one(
        {"template_id": template_id}, {"_id": 0}
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template


@router.post("/combined-report-templates")
async def create_combined_report_template(template_data: dict):
    """Create new combined report template"""
    from models import CombinedReportTemplate
    
    template = CombinedReportTemplate(**template_data)
    template_dict = template.model_dump()
    template_dict["created_at"] = datetime.now(timezone.utc).isoformat()
    template_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.combined_report_templates.insert_one(template_dict)
    return serialize_doc(template_dict)


@router.put("/combined-report-templates/{template_id}")
async def update_combined_report_template(template_id: str, update_data: dict):
    """Update combined report template"""
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    result = await db.combined_report_templates.update_one(
        {"template_id": template_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Template not found")
    
    updated = await db.combined_report_templates.find_one({"template_id": template_id}, {"_id": 0})
    return updated


@router.delete("/combined-report-templates/{template_id}")
async def delete_combined_report_template(template_id: str):
    """Soft delete combined report template"""
    result = await db.combined_report_templates.update_one(
        {"template_id": template_id},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Template not found")
    return {"message": "Template deleted"}


@router.get("/combined-reports")
async def get_combined_reports(
    request: Request,
    company_id: Optional[str] = None,
    report_type: Optional[str] = None,
    sales_order_id: Optional[str] = None
):
    """Get all generated combined reports (company-scoped)"""
    query = {}
    
    # Use header company_id if not explicitly provided
    effective_company_id = company_id or request.headers.get("X-Company-Id")
    if effective_company_id:
        query["company_id"] = effective_company_id
    if report_type:
        query["report_type"] = report_type
    if sales_order_id:
        query["sales_order_id"] = sales_order_id
    
    reports = await db.combined_reports.find(query, {"_id": 0}).sort("generated_at", -1).to_list(100)
    return reports


@router.get("/combined-reports/{report_id}")
async def get_combined_report(request: Request, report_id: str):
    """Get specific combined report (with company access check)"""
    report = await db.combined_reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        raise HTTPException(status_code=404, detail="Combined report not found")
    
    # Check company access
    company_id = request.headers.get("X-Company-Id")
    if company_id and report.get("company_id") and report.get("company_id") != company_id:
        raise HTTPException(status_code=403, detail="Access denied to this report")
    
    return report


@router.post("/combined-reports/generate")
async def generate_combined_report(request_data: dict):
    """
    Generate a combined report from multiple individual reports.
    
    request_data:
    - report_title: str
    - report_type: 'asset_comprehensive' | 'site_report' | 'custom'
    - source_type: 'sales_order' | 'manual'
    - sales_order_id: str (if source_type is 'sales_order')
    - site_id: str (optional)
    - asset_ids: List[str] (if manual selection)
    - report_ids: List[str] (specific reports to include)
    - test_types: List[str] (filter by test types)
    - template_id: str (combined report template to use)
    - company_id: str
    - generated_by: str
    """
    from models import CombinedReport
    
    report_title = request_data.get("report_title", "Combined Report")
    report_type = request_data.get("report_type", "custom")
    source_type = request_data.get("source_type", "manual")
    sales_order_id = request_data.get("sales_order_id")
    site_id = request_data.get("site_id")
    asset_ids = request_data.get("asset_ids", [])
    report_ids = request_data.get("report_ids", [])
    test_types = request_data.get("test_types", [])
    template_id = request_data.get("template_id")
    company_id = request_data.get("company_id")
    generated_by = request_data.get("generated_by", "admin")
    
    # If source is sales_order, get assets and tests from SO
    so_number = None
    if source_type == "sales_order" and sales_order_id:
        so = await db.sales_orders.find_one({"so_id": sales_order_id}, {"_id": 0})
        if so:
            asset_ids = so.get("assets", [])
            so_number = so.get("so_number")
            # Get test template IDs from SO
            test_template_ids = []
            for asset_id, templates in so.get("test_templates", {}).items():
                test_template_ids.extend(templates)
    
    # Fetch individual reports based on criteria
    report_query = {"status": "approved"}
    
    if report_ids:
        # Specific reports selected - don't filter by company_id
        report_query["report_id"] = {"$in": report_ids}
    elif asset_ids:
        # Get reports for selected assets
        report_query["asset_id"] = {"$in": asset_ids}
        if company_id and company_id != 'default':
            report_query["company_id"] = company_id
    else:
        # Fallback - require company_id
        if company_id and company_id != 'default':
            report_query["company_id"] = company_id
    
    if test_types:
        report_query["$or"] = [
            {"test_data.category": {"$in": test_types}},
            {"test_data.name": {"$in": test_types}}
        ]
    
    # Fetch the reports from generated_reports collection
    individual_reports = await db.generated_reports.find(report_query, {"_id": 0}).to_list(100)
    
    if not individual_reports:
        raise HTTPException(status_code=400, detail="No reports found matching the criteria")
    
    # Gather asset info
    asset_names = []
    unique_asset_ids = list(set([r.get("asset_id") for r in individual_reports if r.get("asset_id")]))
    for asset_id in unique_asset_ids:
        asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0, "asset_name": 1})
        if asset:
            asset_names.append(asset.get("asset_name", asset_id))
    
    # Get site info if available
    site_name = None
    if site_id:
        site = await db.sites.find_one({"site_id": site_id}, {"_id": 0, "site_name": 1})
        site_name = site.get("site_name") if site else None
    elif individual_reports:
        # Try to get site from first asset
        first_asset = await db.assets.find_one({"asset_id": unique_asset_ids[0]}, {"_id": 0})
        if first_asset:
            site_id = first_asset.get("site_id")
            site = await db.sites.find_one({"site_id": site_id}, {"_id": 0, "site_name": 1})
            site_name = site.get("site_name") if site else None
    
    # Get template info
    template_name = None
    if template_id:
        template = await db.combined_report_templates.find_one({"template_id": template_id}, {"_id": 0})
        template_name = template.get("template_name") if template else None
    
    # Calculate summary
    total_tests = len(individual_reports)
    passed_tests = len([r for r in individual_reports if r.get("test_result", "").lower() == "pass" or r.get("execution_data", {}).get("final_result", "").lower() == "pass"])
    failed_tests = len([r for r in individual_reports if r.get("test_result", "").lower() == "fail" or r.get("execution_data", {}).get("final_result", "").lower() == "fail"])
    
    # Get unique test types
    unique_test_types = list(set([
        r.get("test_data", {}).get("category") or r.get("test_data", {}).get("name", "Unknown")
        for r in individual_reports
    ]))
    
    # Create combined report record
    combined_report = CombinedReport(
        report_title=report_title,
        report_type=report_type,
        source_type=source_type,
        sales_order_id=sales_order_id,
        sales_order_number=so_number,
        site_id=site_id,
        site_name=site_name,
        asset_ids=unique_asset_ids,
        asset_names=asset_names,
        report_ids=[r.get("report_id") for r in individual_reports],
        test_types=unique_test_types,
        template_id=template_id,
        template_name=template_name,
        report_data={
            "individual_reports": individual_reports,
            "generation_params": request_data
        },
        total_tests=total_tests,
        passed_tests=passed_tests,
        failed_tests=failed_tests,
        company_id=company_id,
        generated_by=generated_by
    )
    
    report_dict = combined_report.model_dump()
    report_dict["generated_at"] = datetime.now(timezone.utc).isoformat()
    report_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    # Store in database
    await db.combined_reports.insert_one(report_dict)
    
    # Return without the full report_data to reduce response size
    response = {k: v for k, v in report_dict.items() if k != "report_data"}
    response["_id"] = None  # Remove MongoDB _id
    return serialize_doc(response)


@router.get("/combined-reports/{report_id}/full")
async def get_combined_report_full(report_id: str):
    """Get combined report with full data for PDF generation"""
    report = await db.combined_reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        raise HTTPException(status_code=404, detail="Combined report not found")
    return report


@router.delete("/combined-reports/{report_id}")
async def delete_combined_report(report_id: str):
    """Delete a combined report"""
    result = await db.combined_reports.delete_one({"report_id": report_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Combined report not found")
    return {"message": "Combined report deleted"}


@router.get("/sales-orders/{so_id}/available-reports")
async def get_so_available_reports(so_id: str):
    """Get all approved reports available for a Sales Order"""
    # Get the sales order
    so = await db.sales_orders.find_one({"so_id": so_id}, {"_id": 0})
    if not so:
        raise HTTPException(status_code=404, detail="Sales Order not found")
    
    asset_ids = so.get("assets", [])
    
    # Get all approved reports for these assets from generated_reports collection
    reports = await db.generated_reports.find(
        {"asset_id": {"$in": asset_ids}, "status": "approved"},
        {"_id": 0}
    ).to_list(200)
    
    # Group by asset
    reports_by_asset = {}
    for report in reports:
        asset_id = report.get("asset_id")
        if asset_id not in reports_by_asset:
            # Get asset name
            asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0, "asset_name": 1, "asset_type": 1})
            reports_by_asset[asset_id] = {
                "asset_id": asset_id,
                "asset_name": asset.get("asset_name") if asset else asset_id,
                "asset_type": asset.get("asset_type") if asset else "Unknown",
                "reports": []
            }
        reports_by_asset[asset_id]["reports"].append(report)
    
    return {
        "sales_order": so,
        "assets_with_reports": list(reports_by_asset.values()),
        "total_reports": len(reports)
    }


# ============= WORK ORDER API =============
@router.post("/work-orders")
async def create_work_order(wo_data: dict):
    """
    Create new Work Order (Company Admin and above)
    """
    try:
        import uuid
        # Create WO document
        wo = {
            "wo_id": str(uuid.uuid4()),
            "wo_number": wo_data["wo_number"],
            "company_id": wo_data["company_id"],
            "description": wo_data["description"],
            "assets": wo_data.get("assets", []),
            "test_templates": wo_data.get("test_templates", {}),
            "status": wo_data.get("status", "draft"),
            "validity_start": wo_data.get("validity_start"),
            "validity_end": wo_data.get("validity_end"),
            "created_by": wo_data["created_by"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Check if WO number already exists for this company
        existing = await db.work_orders.find_one({
            "wo_number": wo["wo_number"],
            "company_id": wo["company_id"]
        })
        if existing:
            raise HTTPException(status_code=400, detail="WO number already exists for this company")
        
        # Insert into database
        await db.work_orders.insert_one(wo)
        
        return {"message": "Work Order created successfully", "wo_id": wo["wo_id"]}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create work order: {str(e)}")


@router.get("/work-orders")
async def get_work_orders(
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    asset_id: Optional[str] = None
):
    """
    Get all work orders with optional filters
    Company Admin: sees only their company's WOs
    """
    try:
        query = {}
        
        if company_id:
            query["company_id"] = company_id
        
        if status:
            query["status"] = status
        
        if asset_id:
            query["assets"] = asset_id
        
        work_orders = await db.work_orders.find(query, {"_id": 0}).to_list(1000)
        
        return work_orders
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch work orders: {str(e)}")


@router.get("/work-orders/{wo_id}")
async def get_work_order(wo_id: str):
    """Get single work order by ID"""
    try:
        wo = await db.work_orders.find_one({"wo_id": wo_id}, {"_id": 0})
        if not wo:
            raise HTTPException(status_code=404, detail="Work Order not found")
        
        return wo
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch work order: {str(e)}")


@router.put("/work-orders/{wo_id}")
async def update_work_order(wo_id: str, update_data: dict):
    """Update work order"""
    try:
        # Check if WO exists
        wo = await db.work_orders.find_one({"wo_id": wo_id})
        if not wo:
            raise HTTPException(status_code=404, detail="Work Order not found")
        
        # Build update dict
        update_dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        
        allowed_fields = [
            "wo_number", "description", "assets", "test_templates",
            "status", "validity_start", "validity_end"
        ]
        
        for field in allowed_fields:
            if field in update_data and update_data[field] is not None:
                update_dict[field] = update_data[field]
        
        # Update WO
        await db.work_orders.update_one(
            {"wo_id": wo_id},
            {"$set": update_dict}
        )
        
        return {"message": "Work Order updated successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update work order: {str(e)}")


@router.delete("/work-orders/{wo_id}")
async def delete_work_order(wo_id: str):
    """Delete work order"""
    try:
        result = await db.work_orders.delete_one({"wo_id": wo_id})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Work Order not found")
        
        return {"message": "Work Order deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete work order: {str(e)}")


# Get SO/WO for specific asset (for offline download)
@router.get("/assets/{asset_id}/orders")
async def get_orders_for_asset(asset_id: str, company_id: Optional[str] = None):
    """
    Get all Sales Orders and Work Orders for a specific asset
    Used in offline download dialog
    """
    try:
        # Get Sales Orders containing this asset
        so_query = {"assets": asset_id}
        if company_id:
            so_query["company_id"] = company_id
        
        sales_orders = await db.sales_orders.find(
            so_query,
            {"_id": 0, "so_id": 1, "so_number": 1, "customer_name": 1, "status": 1}
        ).to_list(100)
        
        # Get Work Orders containing this asset
        wo_query = {"assets": asset_id}
        if company_id:
            wo_query["company_id"] = company_id
        
        work_orders = await db.work_orders.find(
            wo_query,
            {"_id": 0, "wo_id": 1, "wo_number": 1, "description": 1, "status": 1}
        ).to_list(100)
        
        return {
            "sales_orders": sales_orders,
            "work_orders": work_orders
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch orders: {str(e)}")


# ============= ASSET UPTIME/DOWNTIME & MAINTENANCE API =============

@router.get("/assets/{asset_id}/downtime")
async def get_asset_downtime_records(
    asset_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100
):
    """Get downtime records for an asset"""
    try:
        query = {"asset_id": asset_id}
        
        # Add date filters if provided
        if start_date or end_date:
            query["start_time"] = {}
            if start_date:
                query["start_time"]["$gte"] = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            if end_date:
                query["start_time"]["$lte"] = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        records = await db.asset_downtime.find(query).sort("start_time", -1).limit(limit).to_list(length=limit)
        return [serialize_doc(r) for r in records]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch downtime records: {str(e)}")


@router.post("/assets/{asset_id}/downtime")
async def create_downtime_record(asset_id: str, data: dict = Body(...)):
    """Create a new downtime record for an asset"""
    try:
        # Get asset to verify it exists and get company_id
        asset = await db.assets.find_one({"asset_id": asset_id})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        # Calculate duration if end_time is provided
        duration_hours = None
        if data.get("end_time") and data.get("start_time"):
            start = datetime.fromisoformat(str(data["start_time"]).replace('Z', '+00:00'))
            end = datetime.fromisoformat(str(data["end_time"]).replace('Z', '+00:00'))
            duration_hours = (end - start).total_seconds() / 3600
        
        record = {
            "record_id": str(uuid.uuid4()),
            "asset_id": asset_id,
            "company_id": asset.get("company_id"),
            "start_time": datetime.fromisoformat(str(data["start_time"]).replace('Z', '+00:00')),
            "end_time": datetime.fromisoformat(str(data["end_time"]).replace('Z', '+00:00')) if data.get("end_time") else None,
            "duration_hours": duration_hours,
            "reason": data.get("reason", "other"),
            "reason_details": data.get("reason_details"),
            "source": data.get("source", "manual"),
            "reported_by": data.get("reported_by"),
            "notes": data.get("notes"),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db.asset_downtime.insert_one(record)
        return serialize_doc(record)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create downtime record: {str(e)}")


@router.put("/assets/{asset_id}/downtime/{record_id}")
async def update_downtime_record(asset_id: str, record_id: str, data: dict = Body(...)):
    """Update a downtime record"""
    try:
        record = await db.asset_downtime.find_one({"record_id": record_id, "asset_id": asset_id})
        if not record:
            raise HTTPException(status_code=404, detail="Downtime record not found")
        
        update_data = {"updated_at": datetime.now(timezone.utc)}
        
        if "end_time" in data:
            update_data["end_time"] = datetime.fromisoformat(str(data["end_time"]).replace('Z', '+00:00')) if data["end_time"] else None
            # Recalculate duration
            if update_data["end_time"] and record.get("start_time"):
                update_data["duration_hours"] = (update_data["end_time"] - record["start_time"]).total_seconds() / 3600
        
        for field in ["reason", "reason_details", "notes"]:
            if field in data:
                update_data[field] = data[field]
        
        await db.asset_downtime.update_one({"record_id": record_id}, {"$set": update_data})
        updated = await db.asset_downtime.find_one({"record_id": record_id})
        return serialize_doc(updated)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update downtime record: {str(e)}")


@router.delete("/assets/{asset_id}/downtime/{record_id}")
async def delete_downtime_record(asset_id: str, record_id: str):
    """Delete a downtime record"""
    try:
        result = await db.asset_downtime.delete_one({"record_id": record_id, "asset_id": asset_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Downtime record not found")
        return {"message": "Downtime record deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete downtime record: {str(e)}")


# Maintenance/Repair Records API

@router.get("/assets/{asset_id}/maintenance")
async def get_asset_maintenance_records(
    asset_id: str,
    maintenance_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100
):
    """Get maintenance/repair records for an asset"""
    try:
        query = {"asset_id": asset_id}
        
        if maintenance_type:
            query["maintenance_type"] = maintenance_type
        
        if start_date or end_date:
            query["date"] = {}
            if start_date:
                query["date"]["$gte"] = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            if end_date:
                query["date"]["$lte"] = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        records = await db.asset_maintenance.find(query).sort("date", -1).limit(limit).to_list(length=limit)
        return [serialize_doc(r) for r in records]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch maintenance records: {str(e)}")


@router.post("/assets/{asset_id}/maintenance")
async def create_maintenance_record(asset_id: str, data: dict = Body(...)):
    """Create a new maintenance/repair record for an asset"""
    try:
        # Get asset to verify it exists and get company_id
        asset = await db.assets.find_one({"asset_id": asset_id})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        record = {
            "record_id": str(uuid.uuid4()),
            "asset_id": asset_id,
            "company_id": asset.get("company_id"),
            "date": datetime.fromisoformat(str(data["date"]).replace('Z', '+00:00')),
            "maintenance_type": data.get("maintenance_type", "repair"),
            "description": data.get("description", ""),
            "cost": data.get("cost"),
            "parts_used": data.get("parts_used"),
            "technician_name": data.get("technician_name"),
            "technician_id": data.get("technician_id"),
            "warranty_claim": data.get("warranty_claim", False),
            "warranty_reference": data.get("warranty_reference"),
            "before_photos": data.get("before_photos"),
            "after_photos": data.get("after_photos"),
            "documents": data.get("documents"),
            "linked_downtime_id": data.get("linked_downtime_id"),
            "downtime_hours": data.get("downtime_hours"),
            "status": data.get("status", "completed"),
            "created_by": data.get("created_by"),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db.asset_maintenance.insert_one(record)
        return serialize_doc(record)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create maintenance record: {str(e)}")


@router.put("/assets/{asset_id}/maintenance/{record_id}")
async def update_maintenance_record(asset_id: str, record_id: str, data: dict = Body(...)):
    """Update a maintenance record"""
    try:
        record = await db.asset_maintenance.find_one({"record_id": record_id, "asset_id": asset_id})
        if not record:
            raise HTTPException(status_code=404, detail="Maintenance record not found")
        
        update_data = {"updated_at": datetime.now(timezone.utc)}
        
        if "date" in data:
            update_data["date"] = datetime.fromisoformat(str(data["date"]).replace('Z', '+00:00'))
        
        for field in ["maintenance_type", "description", "cost", "parts_used", "technician_name",
                      "warranty_claim", "warranty_reference", "before_photos", "after_photos",
                      "documents", "downtime_hours", "status"]:
            if field in data:
                update_data[field] = data[field]
        
        await db.asset_maintenance.update_one({"record_id": record_id}, {"$set": update_data})
        updated = await db.asset_maintenance.find_one({"record_id": record_id})
        return serialize_doc(updated)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update maintenance record: {str(e)}")


@router.delete("/assets/{asset_id}/maintenance/{record_id}")
async def delete_maintenance_record(asset_id: str, record_id: str):
    """Delete a maintenance record"""
    try:
        result = await db.asset_maintenance.delete_one({"record_id": record_id, "asset_id": asset_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Maintenance record not found")
        return {"message": "Maintenance record deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete maintenance record: {str(e)}")


# Uptime Analytics API

@router.get("/assets/{asset_id}/uptime-analytics")
async def get_asset_uptime_analytics(
    asset_id: str,
    period: str = "30d"  # 7d, 30d, 90d, 365d, all
):
    """Get uptime analytics for an asset"""
    try:
        # Calculate date range
        now = datetime.now(timezone.utc)
        if period == "7d":
            start_date = now - timedelta(days=7)
        elif period == "30d":
            start_date = now - timedelta(days=30)
        elif period == "90d":
            start_date = now - timedelta(days=90)
        elif period == "365d":
            start_date = now - timedelta(days=365)
        else:  # all
            start_date = datetime(2020, 1, 1, tzinfo=timezone.utc)
        
        total_hours = (now - start_date).total_seconds() / 3600
        
        # Get downtime records in period
        downtime_records = await db.asset_downtime.find({
            "asset_id": asset_id,
            "start_time": {"$gte": start_date}
        }).to_list(length=1000)
        
        # Calculate downtime metrics
        total_downtime_hours = 0
        downtime_by_reason = {}
        failure_count = 0
        repair_times = []
        time_between_failures = []
        last_failure_end = start_date
        
        for record in downtime_records:
            duration = record.get("duration_hours", 0) or 0
            if not duration and record.get("end_time"):
                duration = (record["end_time"] - record["start_time"]).total_seconds() / 3600
            elif not duration and not record.get("end_time"):
                # Ongoing downtime
                duration = (now - record["start_time"]).total_seconds() / 3600
            
            total_downtime_hours += duration
            
            reason = record.get("reason", "other")
            downtime_by_reason[reason] = downtime_by_reason.get(reason, 0) + duration
            
            # Count failures (unplanned)
            if reason in ["unplanned_failure", "external_factors"]:
                failure_count += 1
                repair_times.append(duration)
                
                # Calculate time between failures
                if record.get("start_time") > last_failure_end:
                    tbf = (record["start_time"] - last_failure_end).total_seconds() / 3600
                    time_between_failures.append(tbf)
                
                if record.get("end_time"):
                    last_failure_end = record["end_time"]
        
        # Calculate reliability metrics
        uptime_hours = max(0, total_hours - total_downtime_hours)
        uptime_percentage = (uptime_hours / total_hours * 100) if total_hours > 0 else 100
        
        mtbf = sum(time_between_failures) / len(time_between_failures) if time_between_failures else None
        mttr = sum(repair_times) / len(repair_times) if repair_times else None
        
        # Get maintenance records for cost analysis
        maintenance_records = await db.asset_maintenance.find({
            "asset_id": asset_id,
            "date": {"$gte": start_date}
        }).to_list(length=1000)
        
        total_maintenance_cost = 0
        total_repair_cost = 0
        total_replacement_cost = 0
        
        for record in maintenance_records:
            cost = record.get("cost", 0) or 0
            total_maintenance_cost += cost
            
            if record.get("maintenance_type") == "repair":
                total_repair_cost += cost
            elif record.get("maintenance_type") == "replacement":
                total_replacement_cost += cost
        
        return {
            "asset_id": asset_id,
            "period": period,
            "period_start": start_date.isoformat(),
            "period_end": now.isoformat(),
            "total_hours": round(total_hours, 2),
            "uptime_hours": round(uptime_hours, 2),
            "downtime_hours": round(total_downtime_hours, 2),
            "uptime_percentage": round(uptime_percentage, 2),
            "mtbf_hours": round(mtbf, 2) if mtbf else None,
            "mttr_hours": round(mttr, 2) if mttr else None,
            "failure_count": failure_count,
            "total_maintenance_cost": total_maintenance_cost,
            "total_repair_cost": total_repair_cost,
            "total_replacement_cost": total_replacement_cost,
            "downtime_by_reason": {k: round(v, 2) for k, v in downtime_by_reason.items()},
            "downtime_records_count": len(downtime_records),
            "maintenance_records_count": len(maintenance_records)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate uptime analytics: {str(e)}")



# ============= DAILY LOG API =============

# Default template parameters for different asset types
DEFAULT_LOG_TEMPLATES = {
    "transformer": {
        "template_name": "Transformer Daily Log",
        "description": "Standard daily inspection log for transformers",
        "status_options": ["Energized", "De-energized", "Under Maintenance", "Standby"],
        "parameters": [
            {
                "param_name": "Operational Status",
                "param_type": "status",
                "required": True,
                "order": 1,
                "category": "Status"
            },
            {
                "param_name": "OTI Temperature",
                "param_type": "numeric",
                "unit": "°C",
                "required": True,
                "order": 2,
                "min_value": 0,
                "max_value": 150,
                "warning_max": 85,
                "critical_max": 105,
                "ocr_enabled": True,
                "ocr_hint": "Oil Temperature Indicator gauge",
                "category": "Temperature"
            },
            {
                "param_name": "WTI Temperature",
                "param_type": "numeric",
                "unit": "°C",
                "required": True,
                "order": 3,
                "min_value": 0,
                "max_value": 150,
                "warning_max": 90,
                "critical_max": 110,
                "ocr_enabled": True,
                "ocr_hint": "Winding Temperature Indicator gauge",
                "category": "Temperature"
            },
            {
                "param_name": "OLTC Tap Position",
                "param_type": "select",
                "required": True,
                "order": 4,
                "derive_from_nameplate": "tap_changer",
                "sync_with_nameplate": True,
                "nameplate_key": "current_tap_position",
                "category": "OLTC"
            },
            {
                "param_name": "Oil Level",
                "param_type": "select",
                "options": ["Normal", "Low", "High", "Critical Low"],
                "required": True,
                "order": 5,
                "category": "Oil"
            },
            {
                "param_name": "Silica Gel Condition",
                "param_type": "select",
                "options": ["Blue (Good)", "Pink (Replace Soon)", "White (Replace Immediately)"],
                "required": False,
                "order": 6,
                "category": "Oil"
            },
            {
                "param_name": "Load Current (R Phase)",
                "param_type": "numeric",
                "unit": "A",
                "required": False,
                "order": 7,
                "min_value": 0,
                "ocr_enabled": True,
                "category": "Electrical"
            },
            {
                "param_name": "Load Current (Y Phase)",
                "param_type": "numeric",
                "unit": "A",
                "required": False,
                "order": 8,
                "min_value": 0,
                "ocr_enabled": True,
                "category": "Electrical"
            },
            {
                "param_name": "Load Current (B Phase)",
                "param_type": "numeric",
                "unit": "A",
                "required": False,
                "order": 9,
                "min_value": 0,
                "ocr_enabled": True,
                "category": "Electrical"
            },
            {
                "param_name": "Ambient Temperature",
                "param_type": "numeric",
                "unit": "°C",
                "required": False,
                "order": 10,
                "category": "Environment"
            },
            {
                "param_name": "Visual Inspection",
                "param_type": "checkbox",
                "required": True,
                "order": 11,
                "category": "Inspection"
            },
            {
                "param_name": "Abnormal Sound/Vibration",
                "param_type": "checkbox",
                "required": False,
                "order": 12,
                "category": "Inspection"
            },
            {
                "param_name": "Oil Leakage Observed",
                "param_type": "checkbox",
                "required": False,
                "order": 13,
                "category": "Inspection"
            },
            {
                "param_name": "Photo Evidence",
                "param_type": "photo",
                "required": False,
                "order": 14,
                "ocr_enabled": True,
                "ocr_hint": "meter or gauge reading",
                "category": "Documentation"
            },
            {
                "param_name": "Observations",
                "param_type": "text",
                "required": False,
                "order": 15,
                "category": "Documentation"
            }
        ]
    },
    "switchgear": {
        "template_name": "Switchgear Daily Log",
        "description": "Standard daily inspection log for switchgear",
        "status_options": ["Energized", "De-energized", "Under Maintenance", "Standby"],
        "parameters": [
            {
                "param_name": "Operational Status",
                "param_type": "status",
                "required": True,
                "order": 1,
                "category": "Status"
            },
            {
                "param_name": "Breaker Position",
                "param_type": "select",
                "options": ["Closed", "Open", "Tripped"],
                "required": True,
                "order": 2,
                "category": "Status"
            },
            {
                "param_name": "SF6 Gas Pressure",
                "param_type": "numeric",
                "unit": "bar",
                "required": False,
                "order": 3,
                "warning_min": 5.5,
                "critical_min": 5.0,
                "ocr_enabled": True,
                "category": "Gas"
            },
            {
                "param_name": "Operation Counter",
                "param_type": "numeric",
                "unit": "ops",
                "required": False,
                "order": 4,
                "sync_with_nameplate": True,
                "nameplate_key": "operation_count",
                "category": "Mechanical"
            },
            {
                "param_name": "Visual Inspection OK",
                "param_type": "checkbox",
                "required": True,
                "order": 5,
                "category": "Inspection"
            },
            {
                "param_name": "Photo Evidence",
                "param_type": "photo",
                "required": False,
                "order": 6,
                "ocr_enabled": True,
                "category": "Documentation"
            },
            {
                "param_name": "Observations",
                "param_type": "text",
                "required": False,
                "order": 7,
                "category": "Documentation"
            }
        ]
    },
    "default": {
        "template_name": "Standard Daily Log",
        "description": "Generic daily inspection log",
        "status_options": ["Energized", "De-energized", "Under Maintenance", "Standby"],
        "parameters": [
            {
                "param_name": "Operational Status",
                "param_type": "status",
                "required": True,
                "order": 1,
                "category": "Status"
            },
            {
                "param_name": "Visual Inspection OK",
                "param_type": "checkbox",
                "required": True,
                "order": 2,
                "category": "Inspection"
            },
            {
                "param_name": "Photo Evidence",
                "param_type": "photo",
                "required": False,
                "order": 3,
                "ocr_enabled": True,
                "category": "Documentation"
            },
            {
                "param_name": "Observations",
                "param_type": "text",
                "required": False,
                "order": 4,
                "category": "Documentation"
            }
        ]
    }
}


def get_oltc_tap_options(nameplate_data: dict) -> List[str]:
    """Extract OLTC tap position options from nameplate data"""
    tap_changer = nameplate_data.get("tap_changer", "")
    tap_positions = nameplate_data.get("tap_positions", "")
    
    # Try to extract tap count from tap_changer field (e.g., "OLTC ±10%" means 21 positions)
    if "±" in tap_changer:
        try:
            import re
            match = re.search(r'±(\d+)', tap_changer)
            if match:
                range_val = int(match.group(1))
                # Generate positions from -range to +range
                return [str(i) for i in range(-range_val, range_val + 1)]
        except (ValueError, AttributeError):
            pass
    
    # Try direct tap_positions field
    if tap_positions:
        try:
            if isinstance(tap_positions, int):
                return [str(i) for i in range(1, tap_positions + 1)]
            elif isinstance(tap_positions, str):
                # Could be "1-33" format
                if "-" in tap_positions:
                    parts = tap_positions.split("-")
                    start, end = int(parts[0]), int(parts[1])
                    return [str(i) for i in range(start, end + 1)]
        except (ValueError, IndexError):
            pass
    
    # Default fallback
    return [str(i) for i in range(1, 34)]  # Default 1-33


@router.get("/daily-log/templates/{asset_type}")
async def get_daily_log_template(asset_type: str, company_id: Optional[str] = None):
    """
    Get daily log template for an asset type.
    Returns company-specific template if exists, otherwise returns default.
    """
    try:
        # Try to find company-specific template first
        if company_id:
            template = await db.daily_log_templates.find_one({
                "company_id": company_id,
                "asset_type": asset_type.lower(),
                "is_active": True
            }, {"_id": 0})
            
            if template:
                return template
        
        # Return default template
        asset_type_lower = asset_type.lower()
        default = DEFAULT_LOG_TEMPLATES.get(asset_type_lower, DEFAULT_LOG_TEMPLATES["default"])
        
        # Add param_id to each parameter if missing
        for i, param in enumerate(default["parameters"]):
            if "param_id" not in param:
                param["param_id"] = f"default_{asset_type_lower}_{i}"
        
        return {
            "template_id": f"default_{asset_type_lower}",
            "company_id": company_id or "system",
            "asset_type": asset_type_lower,
            "is_default": True,
            **default
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get template: {str(e)}")


@router.post("/daily-log/templates")
async def create_daily_log_template(template_data: dict):
    """Create or update a daily log template for a company"""
    try:
        company_id = template_data.get("company_id")
        asset_type = template_data.get("asset_type", "").lower()
        
        if not company_id or not asset_type:
            raise HTTPException(status_code=400, detail="company_id and asset_type are required")
        
        # Check if template exists
        existing = await db.daily_log_templates.find_one({
            "company_id": company_id,
            "asset_type": asset_type
        })
        
        template_id = existing.get("template_id") if existing else str(uuid.uuid4())
        
        # Prepare template document
        template_doc = {
            "template_id": template_id,
            "company_id": company_id,
            "asset_type": asset_type,
            "template_name": template_data.get("template_name", f"{asset_type.title()} Daily Log"),
            "description": template_data.get("description"),
            "parameters": template_data.get("parameters", []),
            "status_options": template_data.get("status_options", ["Energized", "De-energized", "Under Maintenance", "Standby"]),
            "is_default": False,
            "is_active": True,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Add param_id to parameters if missing
        for i, param in enumerate(template_doc["parameters"]):
            if "param_id" not in param:
                param["param_id"] = str(uuid.uuid4())
        
        if existing:
            await db.daily_log_templates.update_one(
                {"template_id": template_id},
                {"$set": template_doc}
            )
        else:
            template_doc["created_at"] = datetime.now(timezone.utc).isoformat()
            template_doc["created_by"] = template_data.get("created_by")
            await db.daily_log_templates.insert_one(template_doc)
        
        # Remove _id before returning
        template_doc.pop("_id", None)
        return template_doc
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save template: {str(e)}")


@router.get("/daily-log/templates")
async def list_daily_log_templates(company_id: str):
    """List all daily log templates for a company"""
    try:
        templates = await db.daily_log_templates.find(
            {"company_id": company_id, "is_active": True},
            {"_id": 0}
        ).to_list(100)
        
        return templates
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list templates: {str(e)}")


@router.post("/assets/{asset_id}/daily-logs")
async def create_daily_log_entry(asset_id: str, entry_data: dict):
    """Create a new daily log entry for an asset"""
    try:
        # Get asset details
        asset = await db.assets.find_one({"asset_id": asset_id})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        company_id = asset.get("company_id")
        
        # Get current date/time if not provided
        now = datetime.now(timezone.utc)
        log_date = entry_data.get("log_date") or now.strftime("%Y-%m-%d")
        log_time = entry_data.get("log_time") or now.strftime("%H:%M")
        
        # Prepare log entry
        log_entry = {
            "log_id": str(uuid.uuid4()),
            "asset_id": asset_id,
            "company_id": company_id,
            "template_id": entry_data.get("template_id"),
            "log_date": log_date,
            "log_time": log_time,
            "logged_at": now.isoformat(),
            "logged_by_user_id": entry_data.get("logged_by_user_id"),
            "logged_by_name": entry_data.get("logged_by_name"),
            "shift": entry_data.get("shift"),
            "readings": entry_data.get("readings", []),
            "operational_status": entry_data.get("operational_status", "Energized"),
            "status_change_reason": entry_data.get("status_change_reason"),
            "photos": entry_data.get("photos", []),
            "notes": entry_data.get("notes"),
            "latitude": entry_data.get("latitude"),
            "longitude": entry_data.get("longitude"),
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        }
        
        # Check for status change and create downtime record if needed
        previous_status = asset.get("operational_status", "Energized")
        new_status = log_entry["operational_status"]
        log_entry["previous_status"] = previous_status
        
        if previous_status != new_status:
            # Update asset operational status
            await db.assets.update_one(
                {"asset_id": asset_id},
                {"$set": {
                    "operational_status": new_status,
                    "status_updated_at": now.isoformat(),
                    "updated_at": now.isoformat()
                }}
            )
            
            # If changed to De-energized, create downtime record
            if new_status == "De-energized" and previous_status == "Energized":
                downtime_record = {
                    "record_id": str(uuid.uuid4()),
                    "asset_id": asset_id,
                    "company_id": company_id,
                    "start_time": now.isoformat(),
                    "end_time": None,  # Open-ended until re-energized
                    "reason": log_entry.get("status_change_reason") or "De-energized (logged via daily log)",
                    "downtime_type": "planned" if "planned" in (log_entry.get("status_change_reason") or "").lower() else "unplanned",
                    "notes": f"Status changed from {previous_status} to {new_status} via daily log",
                    "recorded_by": entry_data.get("logged_by_name"),
                    "created_at": now.isoformat()
                }
                await db.downtime_records.insert_one(downtime_record)
            
            # If changed from De-energized to Energized, close open downtime records
            elif new_status == "Energized" and previous_status == "De-energized":
                await db.downtime_records.update_many(
                    {
                        "asset_id": asset_id,
                        "end_time": None
                    },
                    {"$set": {
                        "end_time": now.isoformat(),
                        "updated_at": now.isoformat()
                    }}
                )
        
        # Sync readings to nameplate if configured
        await sync_readings_to_nameplate(asset_id, log_entry["readings"], entry_data.get("template_id"))
        
        # Calculate threshold status for each reading
        for reading in log_entry["readings"]:
            reading["status"] = calculate_reading_status(reading)
        
        # Insert log entry
        await db.daily_log_entries.insert_one(log_entry)
        
        # Remove _id before returning
        log_entry.pop("_id", None)
        
        return {
            "message": "Daily log entry created successfully",
            "log_entry": log_entry,
            "status_changed": previous_status != new_status,
            "downtime_created": new_status == "De-energized" and previous_status == "Energized"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create log entry: {str(e)}")


async def sync_readings_to_nameplate(asset_id: str, readings: List[dict], template_id: str):
    """Sync certain readings to asset nameplate data"""
    try:
        # Get template to check which parameters should sync
        template = await db.daily_log_templates.find_one({"template_id": template_id})
        if not template:
            return
        
        # Build map of param_id to param config
        param_config = {p.get("param_id"): p for p in template.get("parameters", [])}
        
        # Find readings that need to sync to nameplate
        nameplate_updates = {}
        for reading in readings:
            param_id = reading.get("param_id")
            config = param_config.get(param_id, {})
            
            if config.get("sync_with_nameplate") and config.get("nameplate_key"):
                nameplate_key = config["nameplate_key"]
                nameplate_updates[f"nameplate_data.{nameplate_key}"] = reading.get("value")
        
        if nameplate_updates:
            nameplate_updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            await db.assets.update_one(
                {"asset_id": asset_id},
                {"$set": nameplate_updates}
            )
    except Exception as e:
        print(f"Error syncing to nameplate: {e}")


def calculate_reading_status(reading: dict) -> str:
    """Calculate status based on thresholds"""
    value = reading.get("value")
    if not isinstance(value, (int, float)):
        return "normal"
    
    # Check critical thresholds first
    critical_min = reading.get("critical_min")
    critical_max = reading.get("critical_max")
    if critical_min is not None and value < critical_min:
        return "critical"
    if critical_max is not None and value > critical_max:
        return "critical"
    
    # Check warning thresholds
    warning_min = reading.get("warning_min")
    warning_max = reading.get("warning_max")
    if warning_min is not None and value < warning_min:
        return "warning"
    if warning_max is not None and value > warning_max:
        return "warning"
    
    return "normal"


@router.get("/assets/{asset_id}/daily-logs")
async def get_daily_logs(
    asset_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100,
    skip: int = 0
):
    """Get daily log entries for an asset"""
    try:
        query = {"asset_id": asset_id}
        
        if start_date:
            query["log_date"] = {"$gte": start_date}
        if end_date:
            if "log_date" in query:
                query["log_date"]["$lte"] = end_date
            else:
                query["log_date"] = {"$lte": end_date}
        
        logs = await db.daily_log_entries.find(
            query,
            {"_id": 0}
        ).sort("logged_at", -1).skip(skip).limit(limit).to_list(limit)
        
        total = await db.daily_log_entries.count_documents(query)
        
        return {
            "logs": logs,
            "total": total,
            "limit": limit,
            "skip": skip
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch logs: {str(e)}")


@router.get("/assets/{asset_id}/daily-logs/{log_id}")
async def get_daily_log_entry(asset_id: str, log_id: str):
    """Get a specific daily log entry"""
    try:
        log = await db.daily_log_entries.find_one(
            {"asset_id": asset_id, "log_id": log_id},
            {"_id": 0}
        )
        
        if not log:
            raise HTTPException(status_code=404, detail="Log entry not found")
        
        return log
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch log: {str(e)}")


@router.delete("/assets/{asset_id}/daily-logs/{log_id}")
async def delete_daily_log_entry(asset_id: str, log_id: str):
    """Delete a daily log entry (admin only)"""
    try:
        result = await db.daily_log_entries.delete_one({
            "asset_id": asset_id,
            "log_id": log_id
        })
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Log entry not found")
        
        return {"message": "Log entry deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete log: {str(e)}")


@router.get("/daily-log/missing")
async def get_missing_logs(
    company_id: str,
    days_threshold: int = 1,
    site_id: Optional[str] = None
):
    """
    Get assets that are missing daily logs.
    Returns assets that haven't had a log entry in the specified number of days.
    """
    try:
        # Build asset query
        asset_query = {"company_id": company_id}
        if site_id:
            asset_query["site_id"] = site_id
        
        # Get all assets for the company
        assets = await db.assets.find(
            asset_query,
            {"_id": 0, "asset_id": 1, "asset_name": 1, "site_id": 1, "asset_type": 1}
        ).to_list(1000)
        
        if not assets:
            return {"missing_logs": [], "total": 0}
        
        # Get site names
        site_ids = list(set(a.get("site_id") for a in assets if a.get("site_id")))
        sites = await db.sites.find(
            {"site_id": {"$in": site_ids}},
            {"_id": 0, "site_id": 1, "site_name": 1}
        ).to_list(100)
        site_map = {s["site_id"]: s["site_name"] for s in sites}
        
        # Calculate threshold date
        threshold_date = (datetime.now(timezone.utc) - timedelta(days=days_threshold)).strftime("%Y-%m-%d")
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        
        missing_logs = []
        
        for asset in assets:
            asset_id = asset["asset_id"]
            
            # Get the most recent log for this asset
            latest_log = await db.daily_log_entries.find_one(
                {"asset_id": asset_id},
                {"_id": 0, "log_date": 1},
                sort=[("log_date", -1)]
            )
            
            last_log_date = latest_log.get("log_date") if latest_log else None
            
            # Check if log is missing or outdated
            is_missing = False
            days_since = 0
            
            if not last_log_date:
                is_missing = True
                days_since = 999  # Never logged
            elif last_log_date < threshold_date:
                is_missing = True
                # Calculate days since last log
                last_date = datetime.strptime(last_log_date, "%Y-%m-%d")
                today_date = datetime.strptime(today, "%Y-%m-%d")
                days_since = (today_date - last_date).days
            
            if is_missing:
                priority = "high" if days_since >= 3 else ("medium" if days_since >= 1 else "low")
                
                missing_logs.append({
                    "asset_id": asset_id,
                    "asset_name": asset.get("asset_name"),
                    "asset_type": asset.get("asset_type"),
                    "site_id": asset.get("site_id"),
                    "site_name": site_map.get(asset.get("site_id"), "Unknown"),
                    "last_log_date": last_log_date,
                    "days_since_last_log": days_since if last_log_date else None,
                    "priority": priority
                })
        
        # Sort by priority (high first) then by days_since
        priority_order = {"high": 0, "medium": 1, "low": 2}
        missing_logs.sort(key=lambda x: (priority_order.get(x["priority"], 3), -(x.get("days_since_last_log") or 0)))
        
        return {
            "missing_logs": missing_logs,
            "total": len(missing_logs),
            "threshold_days": days_threshold
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get missing logs: {str(e)}")


@router.post("/daily-log/ocr")
async def process_daily_log_ocr(request: dict):
    """
    Process an image for OCR to extract meter/gauge readings.
    Reuses the meter_ocr service from production testing.
    """
    try:
        from services.meter_ocr import extract_meter_reading, match_readings_to_parameters
        
        image_base64 = request.get("image_base64")
        if not image_base64:
            raise HTTPException(status_code=400, detail="image_base64 is required")
        
        # Remove data URL prefix if present
        if "base64," in image_base64:
            image_base64 = image_base64.split("base64,")[1]
        
        expected_parameters = request.get("expected_parameters", [])
        context = request.get("context", "daily inspection reading")
        
        # Extract readings using OCR
        result = await extract_meter_reading(
            image_base64=image_base64,
            expected_parameters=expected_parameters,
            context=context
        )
        
        # Match readings to parameters if provided
        if result.get("success") and expected_parameters:
            matched = await match_readings_to_parameters(
                result.get("readings", []),
                expected_parameters
            )
            result["matched_parameters"] = matched
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")


@router.get("/daily-log/stats/{asset_id}")
async def get_daily_log_stats(asset_id: str, days: int = 30):
    """Get daily log statistics for an asset"""
    try:
        start_date = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
        
        logs = await db.daily_log_entries.find(
            {"asset_id": asset_id, "log_date": {"$gte": start_date}},
            {"_id": 0, "log_date": 1, "readings": 1, "operational_status": 1}
        ).to_list(1000)
        
        # Calculate stats
        total_logs = len(logs)
        logs_per_day = {}
        status_counts = {}
        
        for log in logs:
            date = log.get("log_date")
            status = log.get("operational_status", "Unknown")
            
            logs_per_day[date] = logs_per_day.get(date, 0) + 1
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # Calculate coverage (days with at least one log)
        unique_days = len(logs_per_day)
        coverage_percentage = (unique_days / days) * 100 if days > 0 else 0
        
        return {
            "total_logs": total_logs,
            "unique_days_logged": unique_days,
            "coverage_percentage": round(coverage_percentage, 1),
            "period_days": days,
            "status_distribution": status_counts,
            "logs_per_day": logs_per_day
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


@router.get("/daily-log/history/{asset_id}")
async def get_daily_log_history_by_date(asset_id: str, date: str):
    """Get all daily log entries for an asset on a specific date"""
    try:
        logs = await db.daily_log_entries.find(
            {"asset_id": asset_id, "log_date": date},
            {"_id": 0}
        ).sort("log_time", 1).to_list(100)
        
        return {
            "date": date,
            "entries": logs,
            "count": len(logs)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get history: {str(e)}")



# ============= ASSET LOCKING API =============

def generate_version_hash(asset: dict) -> str:
    """Generate a version hash for an asset based on its key data"""
    import hashlib
    import json
    
    # Include key fields that would indicate data changes
    hash_data = {
        "asset_id": asset.get("asset_id"),
        "asset_name": asset.get("asset_name"),
        "status": asset.get("status"),
        "health_score": asset.get("health_score"),
        "updated_at": str(asset.get("updated_at", "")),
        "nameplate_details": asset.get("nameplate_details"),
    }
    hash_string = json.dumps(hash_data, sort_keys=True)
    return hashlib.sha256(hash_string.encode()).hexdigest()[:16]


@router.post("/assets/{asset_id}/lock")
async def lock_asset(asset_id: str, lock_data: dict):
    """
    Lock an asset when downloaded for offline testing.
    This prevents any updates to the asset until unlocked.
    """
    try:
        # Check if asset exists
        asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        # Check if already locked
        if asset.get("is_locked"):
            raise HTTPException(
                status_code=409, 
                detail=f"Asset is already locked by session {asset.get('lock_session_id')}"
            )
        
        # Generate version hash for sync reference
        version_hash = generate_version_hash(asset)
        
        # Update asset with lock
        await db.assets.update_one(
            {"asset_id": asset_id},
            {"$set": {
                "is_locked": True,
                "lock_session_id": lock_data.get("session_id"),
                "locked_by": lock_data.get("locked_by"),
                "locked_at": datetime.now(timezone.utc).isoformat(),
                "version_hash": version_hash,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        import uuid
        # Log the lock action
        lock_record = {
            "lock_id": str(uuid.uuid4()),
            "asset_id": asset_id,
            "session_id": lock_data.get("session_id"),
            "locked_by": lock_data.get("locked_by"),
            "locked_at": datetime.now(timezone.utc).isoformat(),
            "lock_type": "offline_testing"
        }
        await db.asset_locks.insert_one(lock_record)
        
        return {
            "message": "Asset locked successfully",
            "version_hash": version_hash,
            "lock_session_id": lock_data.get("session_id")
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to lock asset: {str(e)}")


@router.get("/assets/{asset_id}/lock-status")
async def get_asset_lock_status(asset_id: str):
    """Get the lock status of an asset"""
    try:
        # First check if asset exists
        asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        # Check asset-level lock (new system)
        asset_is_locked = asset.get("is_locked", False)
        
        # Also check asset_locks collection (old system) for backwards compatibility
        existing_lock = await db.asset_locks.find_one({"asset_id": asset_id})
        
        # Asset is locked if either system reports a lock
        is_locked = asset_is_locked or (existing_lock is not None)
        
        return {
            "is_locked": is_locked,
            "lock_session_id": asset.get("lock_session_id") or (existing_lock.get("locked_by_session_id") if existing_lock else None),
            "locked_by": asset.get("locked_by") or (existing_lock.get("locked_by_user") if existing_lock else None),
            "locked_at": asset.get("locked_at") or (existing_lock.get("locked_at") if existing_lock else None),
            "version_hash": asset.get("version_hash")
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get lock status: {str(e)}")


@router.post("/assets/{asset_id}/unlock")
async def unlock_asset(asset_id: str, unlock_data: dict):
    """
    Admin unlock an asset. This is a permanent unlock that overrides the lock.
    Warning: Offline data may not sync properly after unlock.
    """
    try:
        # Check if asset exists
        asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        # Check both lock systems: asset document AND asset_locks collection
        asset_is_locked = asset.get("is_locked", False)
        existing_lock = await db.asset_locks.find_one({"asset_id": asset_id})
        is_locked = asset_is_locked or (existing_lock is not None)
        
        if not is_locked:
            raise HTTPException(status_code=400, detail="Asset is not locked")
        
        import uuid
        # Record the unlock action
        unlock_record = {
            "unlock_id": str(uuid.uuid4()),
            "asset_id": asset_id,
            "session_id": asset.get("lock_session_id") or (existing_lock.get("locked_by_session_id") if existing_lock else None),
            "unlocked_by": unlock_data.get("unlocked_by"),
            "reason": unlock_data.get("reason"),
            "warning_acknowledged": unlock_data.get("warning_acknowledged", False),
            "unlocked_at": datetime.now(timezone.utc).isoformat()
        }
        await db.admin_unlocks.insert_one(unlock_record)
        
        # Update asset to remove lock but keep version_hash for reference
        old_version_hash = asset.get("version_hash")
        old_session_id = asset.get("lock_session_id") or (existing_lock.get("locked_by_session_id") if existing_lock else None)
        
        await db.assets.update_one(
            {"asset_id": asset_id},
            {"$set": {
                "is_locked": False,
                "lock_session_id": None,
                "locked_by": None,
                "locked_at": None,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        # Also remove from asset_locks collection (legacy system)
        if existing_lock:
            await db.asset_locks.delete_one({"asset_id": asset_id})
        
        return {
            "message": "Asset unlocked successfully",
            "warning": "Offline test data for this asset may not sync properly. A conflict report will be generated if sync is attempted.",
            "old_session_id": old_session_id,
            "old_version_hash": old_version_hash
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to unlock asset: {str(e)}")


# ============= SYNC CONFLICT REPORTS API =============

@router.post("/sync-conflicts")
async def create_sync_conflict(conflict_data: dict):
    """Create a sync conflict report when offline data cannot be synced"""
    try:
        import uuid
        conflict = {
            "conflict_id": str(uuid.uuid4()),
            "session_id": conflict_data.get("session_id"),
            "asset_id": conflict_data.get("asset_id"),
            "conflict_type": conflict_data.get("conflict_type"),
            "offline_version_hash": conflict_data.get("offline_version_hash"),
            "current_version_hash": conflict_data.get("current_version_hash"),
            "offline_data": conflict_data.get("offline_data", {}),
            "conflict_details": conflict_data.get("conflict_details"),
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        await db.sync_conflicts.insert_one(conflict)
        
        return {
            "message": "Conflict report created",
            "conflict_id": conflict["conflict_id"]
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create conflict report: {str(e)}")


@router.get("/sync-conflicts")
async def get_sync_conflicts(status: Optional[str] = None, asset_id: Optional[str] = None):
    """Get all sync conflict reports with optional filters"""
    try:
        query = {}
        if status:
            query["status"] = status
        if asset_id:
            query["asset_id"] = asset_id
        
        conflicts = await db.sync_conflicts.find(query, {"_id": 0}).to_list(100)
        return conflicts
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch conflicts: {str(e)}")


@router.get("/sync-conflicts/{conflict_id}")
async def get_sync_conflict(conflict_id: str):
    """Get a specific sync conflict report"""
    try:
        conflict = await db.sync_conflicts.find_one({"conflict_id": conflict_id}, {"_id": 0})
        if not conflict:
            raise HTTPException(status_code=404, detail="Conflict not found")
        return conflict
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch conflict: {str(e)}")


@router.put("/sync-conflicts/{conflict_id}/resolve")
async def resolve_sync_conflict(conflict_id: str, resolution_data: dict):
    """Resolve a sync conflict report"""
    try:
        conflict = await db.sync_conflicts.find_one({"conflict_id": conflict_id})
        if not conflict:
            raise HTTPException(status_code=404, detail="Conflict not found")
        
        await db.sync_conflicts.update_one(
            {"conflict_id": conflict_id},
            {"$set": {
                "status": "resolved",
                "resolved_at": datetime.now(timezone.utc).isoformat(),
                "resolved_by": resolution_data.get("resolved_by"),
                "resolution_notes": resolution_data.get("resolution_notes")
            }}
        )
        
        return {"message": "Conflict resolved successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to resolve conflict: {str(e)}")


@router.post("/offline/validate-sync")
async def validate_sync(sync_data: dict):
    """
    Validate if offline data can be synced.
    Checks session ID and version hash match.
    Returns conflict report if validation fails.
    """
    try:
        session_id = sync_data.get("session_id")
        asset_id = sync_data.get("asset_id")
        offline_version_hash = sync_data.get("version_hash")
        
        # Get current asset state
        asset = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        # Check if asset is still locked by the same session
        if not asset.get("is_locked"):
            # Asset was unlocked - create conflict report
            return {
                "can_sync": False,
                "conflict_type": "asset_unlocked",
                "conflict_details": "Asset was unlocked by an admin. Offline data may be outdated.",
                "offline_version_hash": offline_version_hash,
                "current_version_hash": generate_version_hash(asset)
            }
        
        if asset.get("lock_session_id") != session_id:
            # Different session has the lock
            return {
                "can_sync": False,
                "conflict_type": "session_mismatch",
                "conflict_details": f"Asset is locked by a different session: {asset.get('lock_session_id')}",
                "offline_version_hash": offline_version_hash,
                "current_version_hash": asset.get("version_hash")
            }
        
        # Check version hash
        current_version_hash = asset.get("version_hash")
        if offline_version_hash and current_version_hash and offline_version_hash != current_version_hash:
            return {
                "can_sync": False,
                "conflict_type": "version_mismatch",
                "conflict_details": "Asset data has changed since offline download. References do not match.",
                "offline_version_hash": offline_version_hash,
                "current_version_hash": current_version_hash
            }
        
        # All checks passed
        return {
            "can_sync": True,
            "message": "Sync validation successful. References match."
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate sync: {str(e)}")




# ============= AUDIT TRAIL API (SOC2 COMPLIANT) =============

@router.get("/audit-logs")
async def get_audit_logs(
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    company_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 50
):
    """
    Get audit logs with filters (Admin/Master only)
    SOC2: Provides audit trail access for compliance reporting
    """
    try:
        query = {}
        
        # Apply filters
        if entity_type:
            query["entity_type"] = entity_type
        if entity_id:
            query["entity_id"] = entity_id
        if user_id:
            query["user_id"] = user_id
        if action:
            query["action"] = action
        if company_id:
            query["company_id"] = company_id
            
        # Date range filter
        if start_date or end_date:
            query["timestamp"] = {}
            if start_date:
                query["timestamp"]["$gte"] = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            if end_date:
                query["timestamp"]["$lte"] = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                
        # Search filter (search in summary and entity_name)
        if search:
            query["$or"] = [
                {"summary": {"$regex": search, "$options": "i"}},
                {"entity_name": {"$regex": search, "$options": "i"}},
                {"user_name": {"$regex": search, "$options": "i"}}
            ]
        
        # Get total count
        total = await db.audit_logs.count_documents(query)
        
        # Get paginated results
        skip = (page - 1) * limit
        logs = await db.audit_logs.find(query, {"_id": 0}).sort("timestamp", -1).skip(skip).limit(limit).to_list(limit)
        
        return {
            "logs": logs,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": (total + limit - 1) // limit
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch audit logs: {str(e)}")


@router.get("/audit-logs/entity/{entity_type}/{entity_id}")
async def get_entity_audit_history(entity_type: str, entity_id: str, limit: int = 50):
    """
    Get audit history for a specific entity
    Useful for "View History" feature on detail pages
    """
    try:
        logs = await db.audit_logs.find(
            {"entity_type": entity_type, "entity_id": entity_id},
            {"_id": 0}
        ).sort("timestamp", -1).limit(limit).to_list(limit)
        
        return logs
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch entity history: {str(e)}")


@router.get("/audit-logs/stats")
async def get_audit_stats(company_id: Optional[str] = None):
    """
    Get audit log statistics for dashboard
    """
    try:
        query = {}
        if company_id:
            query["company_id"] = company_id
            
        # Get counts by action type
        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$action",
                "count": {"$sum": 1}
            }}
        ]
        action_stats = await db.audit_logs.aggregate(pipeline).to_list(100)
        
        # Get counts by entity type
        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$entity_type",
                "count": {"$sum": 1}
            }}
        ]
        entity_stats = await db.audit_logs.aggregate(pipeline).to_list(100)
        
        # Get recent activity (last 7 days)
        week_ago = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = week_ago.replace(day=week_ago.day - 7)
        
        pipeline = [
            {"$match": {**query, "timestamp": {"$gte": week_ago}}},
            {"$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
                "count": {"$sum": 1}
            }},
            {"$sort": {"_id": 1}}
        ]
        daily_activity = await db.audit_logs.aggregate(pipeline).to_list(7)
        
        # Total count
        total = await db.audit_logs.count_documents(query)
        
        return {
            "total_logs": total,
            "by_action": {item["_id"]: item["count"] for item in action_stats},
            "by_entity": {item["_id"]: item["count"] for item in entity_stats},
            "daily_activity": daily_activity
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch audit stats: {str(e)}")


@router.get("/audit-logs/export")
async def export_audit_logs(
    entity_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    company_id: Optional[str] = None,
    format: str = "json"  # json or csv
):
    """
    Export audit logs for compliance reporting (SOC2)
    """
    try:
        query = {}
        
        if entity_type:
            query["entity_type"] = entity_type
        if company_id:
            query["company_id"] = company_id
        if start_date or end_date:
            query["timestamp"] = {}
            if start_date:
                query["timestamp"]["$gte"] = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            if end_date:
                query["timestamp"]["$lte"] = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        logs = await db.audit_logs.find(query, {"_id": 0}).sort("timestamp", -1).to_list(10000)
        
        if format == "csv":
            # Convert to CSV format
            if not logs:
                return {"csv": "No data to export"}
            
            headers = ["timestamp", "user_name", "user_role", "action", "entity_type", "entity_name", "summary"]
            csv_lines = [",".join(headers)]
            
            for log in logs:
                row = [
                    str(log.get("timestamp", "")),
                    log.get("user_name", ""),
                    log.get("user_role", ""),
                    log.get("action", ""),
                    log.get("entity_type", ""),
                    log.get("entity_name", ""),
                    f'"{log.get("summary", "")}"'
                ]
                csv_lines.append(",".join(row))
            
            return {"csv": "\n".join(csv_lines), "count": len(logs)}
        
        return {"logs": logs, "count": len(logs)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export audit logs: {str(e)}")


@router.post("/audit-logs/backup")
async def create_audit_backup(
    start_date: str,
    end_date: str,
    created_by: str,
    backup_name: Optional[str] = None,
    request: Request = None
):
    """
    Create a backup of audit logs for archival (SOC2 compliance)
    """
    try:
        # Get user info from headers if available
        user_info = get_user_from_headers(request) if request else {"user_id": created_by, "user_name": created_by, "user_role": "master"}
        
        # Parse dates
        start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
        end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        # Fetch logs in date range
        logs = await db.audit_logs.find({
            "timestamp": {"$gte": start_dt, "$lte": end_dt}
        }, {"_id": 0}).to_list(100000)
        
        if not logs:
            raise HTTPException(status_code=400, detail="No audit logs found in the specified date range")
        
        # Create backup file
        backup_id = str(uuid.uuid4())
        backup_name = backup_name or f"audit_backup_{start_date[:10]}_{end_date[:10]}"
        backup_dir = Path("/app/backups/audit")
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        backup_file = backup_dir / f"{backup_id}.json"
        
        backup_data = {
            "backup_id": backup_id,
            "backup_name": backup_name,
            "created_by": created_by,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "date_range": {"start": start_date, "end": end_date},
            "records_count": len(logs),
            "logs": logs
        }
        
        # Write backup file
        async with aiofiles.open(backup_file, 'w') as f:
            await f.write(json.dumps(backup_data, default=str, indent=2))
        
        # Compute checksum
        file_content = json.dumps(backup_data, default=str)
        checksum = hashlib.sha256(file_content.encode()).hexdigest()
        file_size = len(file_content.encode())
        
        # Store backup metadata
        backup_metadata = {
            "backup_id": backup_id,
            "backup_name": backup_name,
            "created_by": created_by,
            "created_at": datetime.now(timezone.utc),
            "records_count": len(logs),
            "date_range_start": start_dt,
            "date_range_end": end_dt,
            "file_path": str(backup_file),
            "file_size_bytes": file_size,
            "checksum": checksum,
            "status": "completed"
        }
        
        await db.audit_backups.insert_one(backup_metadata)
        
        # Create audit log for the backup action itself
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            entity_type="audit_backup",
            entity_id=backup_id,
            entity_name=backup_name,
            action="CREATE",
            summary=f"Created audit backup '{backup_name}' with {len(logs)} records"
        )
        
        return {
            "backup_id": backup_id,
            "backup_name": backup_name,
            "records_count": len(logs),
            "checksum": checksum,
            "file_size_bytes": file_size
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create backup: {str(e)}")


@router.get("/audit-logs/backups")
async def get_audit_backups():
    """Get list of all audit backups"""
    try:
        backups = await db.audit_backups.find({}, {"_id": 0}).sort("created_at", -1).to_list(100)
        return backups
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch backups: {str(e)}")


@router.delete("/audit-logs/purge")
async def purge_audit_logs(
    end_date: str,
    backup_id: str,
    purged_by: str,
    request: Request = None
):
    """
    Purge audit logs older than specified date (requires backup first)
    SOC2: Ensures data is backed up before deletion
    """
    try:
        # Get user info from headers if available
        user_info = get_user_from_headers(request) if request else {"user_id": purged_by, "user_name": purged_by, "user_role": "master"}
        
        # Verify backup exists
        backup = await db.audit_backups.find_one({"backup_id": backup_id}, {"_id": 0})
        if not backup:
            raise HTTPException(status_code=400, detail="Backup not found. Please create a backup before purging.")
        
        if backup.get("status") != "completed":
            raise HTTPException(status_code=400, detail="Backup is not in completed status")
        
        # Parse end date
        end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        # Verify the backup covers the date range being purged
        if backup.get("date_range_end") < end_dt:
            raise HTTPException(
                status_code=400, 
                detail="Backup does not cover the full date range to be purged. Create a new backup first."
            )
        
        # Count logs to be deleted
        count = await db.audit_logs.count_documents({"timestamp": {"$lte": end_dt}})
        
        if count == 0:
            return {"message": "No logs to purge in the specified date range", "deleted_count": 0}
        
        # Delete logs
        result = await db.audit_logs.delete_many({"timestamp": {"$lte": end_dt}})
        
        # Create audit log for the purge action
        await create_audit_log(
            user_id=user_info["user_id"],
            user_name=user_info["user_name"],
            user_role=user_info["user_role"],
            entity_type="audit_purge",
            action="DELETE",
            summary=f"Purged {result.deleted_count} audit logs older than {end_date}. Backup ID: {backup_id}"
        )
        
        return {
            "message": f"Successfully purged {result.deleted_count} audit logs",
            "deleted_count": result.deleted_count,
            "backup_id": backup_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to purge logs: {str(e)}")


@router.get("/audit-logs/verify/{audit_id}")
async def verify_audit_integrity(audit_id: str):
    """
    Verify integrity of an audit log entry (SOC2 tamper detection)
    """
    try:
        log = await db.audit_logs.find_one({"audit_id": audit_id}, {"_id": 0})
        if not log:
            raise HTTPException(status_code=404, detail="Audit log not found")
        
        # Store original checksum
        stored_checksum = log.pop("checksum", None)
        
        # Recompute checksum
        computed_checksum = compute_audit_checksum(log)
        
        # Restore checksum
        log["checksum"] = stored_checksum
        
        is_valid = stored_checksum == computed_checksum
        
        return {
            "audit_id": audit_id,
            "integrity_valid": is_valid,
            "stored_checksum": stored_checksum,
            "computed_checksum": computed_checksum,
            "message": "Audit log integrity verified" if is_valid else "WARNING: Audit log may have been tampered with"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to verify integrity: {str(e)}")



# ============= CANVAS TEMPLATE ENDPOINTS =============

@router.get("/canvas-templates")
async def get_canvas_templates(request: Request):
    """Get all canvas templates for the user's company"""
    user_info = get_user_from_headers(request)
    company_id = user_info.get("company_id")
    
    # Get templates for company and global templates
    query = {"is_active": True}
    if company_id:
        query["$or"] = [{"company_id": company_id}, {"company_id": None}]
    
    templates = await db.canvas_templates.find(query, {"_id": 0}).to_list(100)
    return templates


@router.get("/canvas-templates/{template_id}")
async def get_canvas_template(template_id: str):
    """Get a specific canvas template"""
    template = await db.canvas_templates.find_one({"template_id": template_id}, {"_id": 0})
    if not template:
        raise HTTPException(status_code=404, detail="Canvas template not found")
    return template


@router.post("/canvas-templates")
async def create_canvas_template(template_data: dict, request: Request):
    """Create a new canvas template"""
    from models import CanvasTemplate
    
    user_info = get_user_from_headers(request)
    
    # Add user info
    template_data["created_by"] = user_info.get("user_name", "admin")
    if user_info.get("company_id"):
        template_data["company_id"] = user_info.get("company_id")
    
    # Validate and create template
    try:
        template = CanvasTemplate(**template_data)
        await db.canvas_templates.insert_one(template.model_dump())
        
        return {"message": "Canvas template created", "template_id": template.template_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create template: {str(e)}")


@router.put("/canvas-templates/{template_id}")
async def update_canvas_template(template_id: str, template_data: dict, request: Request):
    """Update an existing canvas template"""
    from datetime import datetime, timezone
    
    existing = await db.canvas_templates.find_one({"template_id": template_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Canvas template not found")
    
    # Update fields
    template_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    # Remove fields that shouldn't be updated
    template_data.pop("template_id", None)
    template_data.pop("created_at", None)
    template_data.pop("created_by", None)
    
    await db.canvas_templates.update_one(
        {"template_id": template_id},
        {"$set": template_data}
    )
    
    return {"message": "Canvas template updated"}


@router.delete("/canvas-templates/{template_id}")
async def delete_canvas_template(template_id: str):
    """Delete a canvas template"""
    result = await db.canvas_templates.delete_one({"template_id": template_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Canvas template not found")
    return {"message": "Canvas template deleted"}


@router.post("/canvas-templates/{template_id}/generate-pdf")
async def generate_canvas_pdf(template_id: str, data: dict, request: Request):
    """
    Generate a PDF from a canvas template with report data.
    
    data should contain:
    - execution_id: The test execution to generate report for
    - asset_id: The asset ID (optional, can be derived from execution)
    """
    import base64
    from io import BytesIO
    
    # Get the template
    template = await db.canvas_templates.find_one({"template_id": template_id}, {"_id": 0})
    if not template:
        raise HTTPException(status_code=404, detail="Canvas template not found")
    
    execution_id = data.get("execution_id")
    asset_id = data.get("asset_id")
    
    # Fetch execution data if provided
    execution_data = None
    asset_data = None
    test_data = None
    
    if execution_id:
        execution_data = await db.test_executions.find_one({"execution_id": execution_id}, {"_id": 0})
        if execution_data:
            asset_id = execution_data.get("asset_id")
            test_id = execution_data.get("test_id")
            if test_id:
                test_data = await db.tests.find_one({"test_id": test_id}, {"_id": 0})
    
    if asset_id:
        asset_data = await db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
    
    # Get company logo if available
    company_logo = None
    user_info = get_user_from_headers(request)
    if user_info.get("company_id"):
        company = await db.companies.find_one({"company_id": user_info.get("company_id")}, {"_id": 0})
        if company:
            company_logo = company.get("logo_base64")
    
    # Build the PDF data structure
    pdf_data = {
        "template": template,
        "execution": execution_data,
        "asset": asset_data,
        "test": test_data,
        "company_logo": company_logo,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generated_by": user_info.get("user_name", "System")
    }
    
    return {
        "message": "PDF data prepared",
        "pdf_data": pdf_data,
        "template_name": template.get("template_name"),
        "orientation": template.get("orientation", "portrait")
    }


@router.post("/canvas-templates/preview")
async def preview_canvas_template(template_data: dict, request: Request):
    """
    Generate a preview of the canvas template layout (without actual data).
    Used for previewing the template before saving.
    """
    user_info = get_user_from_headers(request)
    
    # Get company logo if available
    company_logo = None
    if user_info.get("company_id"):
        company = await db.companies.find_one({"company_id": user_info.get("company_id")}, {"_id": 0})
        if company:
            company_logo = company.get("logo_base64")
    
    return {
        "message": "Preview data prepared",
        "template": template_data,
        "company_logo": company_logo,
        "preview_mode": True
    }


# ============= DATABASE FIX ENDPOINTS =============

@router.get("/admin/fix/asset-breakdown/analyze")
async def analyze_asset_breakdown():
    """
    Analyze all sites and check if asset_breakdown counts match actual assets.
    Returns a report of sites that need fixing.
    
    This is a read-only operation - no data is modified.
    """
    from collections import defaultdict
    
    sites = await db.sites.find({}).to_list(length=None)
    
    analysis = {
        "total_sites": len(sites),
        "sites_needing_fix": 0,
        "sites_ok": 0,
        "details": []
    }
    
    for site in sites:
        site_id = site.get('site_id')
        site_name = site.get('site_name', 'Unknown')
        current_breakdown = site.get('asset_breakdown', {})
        current_total = site.get('total_assets', 0)
        
        # Count actual assets for this site
        assets = await db.assets.find({
            "$or": [
                {"site_id": site_id},
                {"site_ids": site_id}
            ]
        }).to_list(length=None)
        
        # Calculate actual breakdown
        actual_breakdown = defaultdict(int)
        asset_list = []
        for asset in assets:
            asset_type = asset.get('asset_type', 'unknown').lower()
            actual_breakdown[asset_type] += 1
            asset_list.append({
                "asset_id": asset.get('asset_id'),
                "asset_name": asset.get('asset_name'),
                "asset_type": asset.get('asset_type')
            })
        
        actual_total = len(assets)
        actual_breakdown_dict = dict(actual_breakdown)
        
        # Ensure all expected keys exist
        expected_keys = ['transformer', 'switchgear', 'motors', 'generators', 'cables', 'ups']
        for key in expected_keys:
            if key not in actual_breakdown_dict:
                actual_breakdown_dict[key] = 0
        
        # Check if fix is needed
        needs_fix = current_breakdown != actual_breakdown_dict or current_total != actual_total
        
        site_detail = {
            "site_id": site_id,
            "site_name": site_name,
            "current_breakdown": current_breakdown,
            "actual_breakdown": actual_breakdown_dict,
            "current_total": current_total,
            "actual_total": actual_total,
            "needs_fix": needs_fix,
            "assets": asset_list
        }
        
        if needs_fix:
            analysis["sites_needing_fix"] += 1
        else:
            analysis["sites_ok"] += 1
        
        analysis["details"].append(site_detail)
    
    return analysis


@router.post("/admin/fix/asset-breakdown/apply")
async def fix_asset_breakdown(request: Request):
    """
    Fix asset_breakdown counts for all sites based on actual assets.
    
    This will recalculate and update:
    - asset_breakdown (count by type)
    - total_assets
    
    Only sites with incorrect counts will be updated.
    
    CAUTION: This modifies data. Use analyze endpoint first to review changes.
    """
    from collections import defaultdict
    
    user_info = get_user_from_headers(request)
    
    # Only allow master users or specific admin roles
    if user_info.get("user_role") not in ["master", "admin"]:
        raise HTTPException(status_code=403, detail="Only master/admin users can run database fixes")
    
    sites = await db.sites.find({}).to_list(length=None)
    
    results = {
        "total_sites": len(sites),
        "fixed": [],
        "already_correct": [],
        "errors": []
    }
    
    for site in sites:
        site_id = site.get('site_id')
        site_name = site.get('site_name', 'Unknown')
        current_breakdown = site.get('asset_breakdown', {})
        current_total = site.get('total_assets', 0)
        
        try:
            # Count actual assets
            assets = await db.assets.find({
                "$or": [
                    {"site_id": site_id},
                    {"site_ids": site_id}
                ]
            }).to_list(length=None)
            
            # Calculate actual breakdown
            actual_breakdown = defaultdict(int)
            for asset in assets:
                asset_type = asset.get('asset_type', 'unknown').lower()
                actual_breakdown[asset_type] += 1
            
            actual_total = len(assets)
            actual_breakdown_dict = dict(actual_breakdown)
            
            # Ensure all expected keys exist
            expected_keys = ['transformer', 'switchgear', 'motors', 'generators', 'cables', 'ups']
            for key in expected_keys:
                if key not in actual_breakdown_dict:
                    actual_breakdown_dict[key] = 0
            
            # Check if fix is needed
            needs_fix = current_breakdown != actual_breakdown_dict or current_total != actual_total
            
            if needs_fix:
                # Apply fix
                await db.sites.update_one(
                    {"site_id": site_id},
                    {
                        "$set": {
                            "asset_breakdown": actual_breakdown_dict,
                            "total_assets": actual_total
                        }
                    }
                )
                
                results["fixed"].append({
                    "site_id": site_id,
                    "site_name": site_name,
                    "old_breakdown": current_breakdown,
                    "new_breakdown": actual_breakdown_dict,
                    "old_total": current_total,
                    "new_total": actual_total
                })
                
                # Audit log
                await create_audit_log(
                    user_id=user_info.get("user_id", "system"),
                    user_name=user_info.get("user_name", "System"),
                    user_role=user_info.get("user_role", "system"),
                    entity_type="site",
                    entity_id=site_id,
                    entity_name=site_name,
                    company_id=site.get("company_id"),
                    action="FIX_ASSET_BREAKDOWN",
                    summary=f"Fixed asset breakdown: {current_total} → {actual_total} total assets"
                )
            else:
                results["already_correct"].append({
                    "site_id": site_id,
                    "site_name": site_name
                })
                
        except Exception as e:
            results["errors"].append({
                "site_id": site_id,
                "site_name": site_name,
                "error": str(e)
            })
    
    return {
        "message": f"Fixed {len(results['fixed'])} sites",
        "results": results
    }



@router.get("/admin/fix/asset-linkage/analyze")
async def analyze_asset_linkage():
    """
    Analyze all assets and check their site linkage.
    Identifies:
    - Assets with missing site_id
    - Assets with empty site_ids array
    - Assets whose site_id doesn't match any existing site
    - Assets that appear orphaned (not linked to any valid site)
    
    This is a read-only operation - no data is modified.
    """
    # Get all sites for validation
    sites = await db.sites.find({}, {"_id": 0, "site_id": 1, "site_name": 1, "company_id": 1}).to_list(length=None)
    site_map = {s["site_id"]: s for s in sites}
    valid_site_ids = set(site_map.keys())
    
    # Get all assets
    assets = await db.assets.find({}).to_list(length=None)
    
    analysis = {
        "total_assets": len(assets),
        "total_sites": len(sites),
        "valid_site_ids": list(valid_site_ids),
        "issues": {
            "missing_site_id": [],
            "empty_site_ids": [],
            "invalid_site_id": [],
            "orphaned": []
        },
        "assets_ok": 0,
        "all_assets": []  # Full list for debugging
    }
    
    for asset in assets:
        asset_id = asset.get('asset_id')
        asset_name = asset.get('asset_name')
        asset_type = asset.get('asset_type')
        site_id = asset.get('site_id')
        site_ids = asset.get('site_ids', [])
        company_id = asset.get('company_id')
        
        asset_info = {
            "asset_id": asset_id,
            "asset_name": asset_name,
            "asset_type": asset_type,
            "site_id": site_id,
            "site_ids": site_ids,
            "company_id": company_id,
            "issues": []
        }
        
        has_issue = False
        
        # Check for missing site_id
        if not site_id:
            asset_info["issues"].append("missing_site_id")
            analysis["issues"]["missing_site_id"].append(asset_info.copy())
            has_issue = True
        # Check if site_id is valid
        elif site_id not in valid_site_ids:
            asset_info["issues"].append(f"invalid_site_id: {site_id} not found in sites")
            analysis["issues"]["invalid_site_id"].append(asset_info.copy())
            has_issue = True
        
        # Check for empty site_ids array
        if not site_ids or len(site_ids) == 0:
            asset_info["issues"].append("empty_site_ids array")
            analysis["issues"]["empty_site_ids"].append(asset_info.copy())
            has_issue = True
        
        # Check if completely orphaned (no valid site linkage at all)
        has_valid_link = False
        if site_id and site_id in valid_site_ids:
            has_valid_link = True
        if site_ids:
            for sid in site_ids:
                if sid in valid_site_ids:
                    has_valid_link = True
                    break
        
        if not has_valid_link:
            asset_info["issues"].append("completely orphaned - no valid site linkage")
            analysis["issues"]["orphaned"].append(asset_info.copy())
            has_issue = True
        
        if not has_issue:
            analysis["assets_ok"] += 1
        
        analysis["all_assets"].append(asset_info)
    
    # Summary
    analysis["summary"] = {
        "total_assets": len(assets),
        "assets_ok": analysis["assets_ok"],
        "assets_with_issues": len(assets) - analysis["assets_ok"],
        "missing_site_id_count": len(analysis["issues"]["missing_site_id"]),
        "empty_site_ids_count": len(analysis["issues"]["empty_site_ids"]),
        "invalid_site_id_count": len(analysis["issues"]["invalid_site_id"]),
        "orphaned_count": len(analysis["issues"]["orphaned"])
    }
    
    return analysis


@router.post("/admin/fix/asset-linkage/apply")
async def fix_asset_linkage(request: Request):
    """
    Fix asset linkage issues.
    
    For each asset:
    - If site_id exists but site_ids is empty: populate site_ids with [site_id]
    - If site_ids exists but site_id is empty: set site_id to first item in site_ids
    
    For orphaned assets (invalid site_id), this endpoint will NOT auto-fix
    as we can't determine the correct site. These need manual intervention.
    
    CAUTION: This modifies data. Use analyze endpoint first to review changes.
    """
    user_info = get_user_from_headers(request)
    
    # Only allow master users or specific admin roles
    if user_info.get("user_role") not in ["master", "admin"]:
        raise HTTPException(status_code=403, detail="Only master/admin users can run database fixes")
    
    # Get all sites for validation
    sites = await db.sites.find({}, {"_id": 0, "site_id": 1}).to_list(length=None)
    valid_site_ids = set(s["site_id"] for s in sites)
    
    # Get all assets
    assets = await db.assets.find({}).to_list(length=None)
    
    results = {
        "fixed": [],
        "skipped_orphaned": [],
        "already_correct": [],
        "errors": []
    }
    
    for asset in assets:
        asset_id = asset.get('asset_id')
        asset_name = asset.get('asset_name')
        site_id = asset.get('site_id')
        site_ids = asset.get('site_ids', [])
        
        try:
            updates = {}
            
            # Case 1: Has valid site_id but empty site_ids
            if site_id and site_id in valid_site_ids and (not site_ids or len(site_ids) == 0):
                updates["site_ids"] = [site_id]
            
            # Case 2: Has site_ids but no site_id
            elif (not site_id or site_id not in valid_site_ids) and site_ids and len(site_ids) > 0:
                # Find first valid site_id in site_ids
                valid_from_array = None
                for sid in site_ids:
                    if sid in valid_site_ids:
                        valid_from_array = sid
                        break
                
                if valid_from_array:
                    updates["site_id"] = valid_from_array
            
            # Case 3: Both missing or invalid - orphaned, skip
            elif (not site_id or site_id not in valid_site_ids) and (not site_ids or len(site_ids) == 0):
                results["skipped_orphaned"].append({
                    "asset_id": asset_id,
                    "asset_name": asset_name,
                    "reason": "No valid site linkage found - requires manual intervention"
                })
                continue
            
            if updates:
                await db.assets.update_one(
                    {"asset_id": asset_id},
                    {"$set": updates}
                )
                results["fixed"].append({
                    "asset_id": asset_id,
                    "asset_name": asset_name,
                    "updates": updates
                })
                
                # Audit log
                await create_audit_log(
                    user_id=user_info.get("user_id", "system"),
                    user_name=user_info.get("user_name", "System"),
                    user_role=user_info.get("user_role", "system"),
                    entity_type="asset",
                    entity_id=asset_id,
                    entity_name=asset_name,
                    company_id=asset.get("company_id"),
                    action="FIX_ASSET_LINKAGE",
                    summary=f"Fixed asset site linkage: {updates}"
                )
            else:
                results["already_correct"].append({
                    "asset_id": asset_id,
                    "asset_name": asset_name
                })
                
        except Exception as e:
            results["errors"].append({
                "asset_id": asset_id,
                "asset_name": asset_name,
                "error": str(e)
            })
    
    return {
        "message": f"Fixed {len(results['fixed'])} assets, {len(results['skipped_orphaned'])} orphaned assets skipped",
        "results": results
    }


@router.post("/admin/fix/asset-linkage/assign")
async def assign_orphaned_assets_to_site(request: Request):
    """
    Manually assign orphaned assets to a specific site.
    
    Request body:
    {
        "asset_ids": ["asset-id-1", "asset-id-2"],  // List of asset IDs to assign
        "target_site_id": "site-id-to-assign-to"    // The site to assign them to
    }
    
    This will update:
    - site_id: Set to target_site_id
    - site_ids: Set to [target_site_id]
    - Also update the target site's asset_breakdown counts
    """
    user_info = get_user_from_headers(request)
    
    # Only allow master users or specific admin roles
    if user_info.get("user_role") not in ["master", "admin"]:
        raise HTTPException(status_code=403, detail="Only master/admin users can assign assets")
    
    body = await request.json()
    asset_ids = body.get("asset_ids", [])
    target_site_id = body.get("target_site_id")
    
    if not asset_ids:
        raise HTTPException(status_code=400, detail="No asset_ids provided")
    if not target_site_id:
        raise HTTPException(status_code=400, detail="No target_site_id provided")
    
    # Validate target site exists
    target_site = await db.sites.find_one({"site_id": target_site_id})
    if not target_site:
        raise HTTPException(status_code=404, detail=f"Target site {target_site_id} not found")
    
    results = {
        "assigned": [],
        "errors": [],
        "site_updated": False
    }
    
    from collections import defaultdict
    asset_type_counts = defaultdict(int)
    
    for asset_id in asset_ids:
        try:
            # Get the asset
            asset = await db.assets.find_one({"asset_id": asset_id})
            if not asset:
                results["errors"].append({
                    "asset_id": asset_id,
                    "error": "Asset not found"
                })
                continue
            
            asset_name = asset.get("asset_name", "Unknown")
            asset_type = asset.get("asset_type", "unknown")
            old_site_id = asset.get("site_id")
            
            # Update the asset
            await db.assets.update_one(
                {"asset_id": asset_id},
                {
                    "$set": {
                        "site_id": target_site_id,
                        "site_ids": [target_site_id]
                    }
                }
            )
            
            # Track asset type for site breakdown update
            asset_type_counts[asset_type.lower()] += 1
            
            results["assigned"].append({
                "asset_id": asset_id,
                "asset_name": asset_name,
                "asset_type": asset_type,
                "old_site_id": old_site_id,
                "new_site_id": target_site_id
            })
            
            # Audit log
            await create_audit_log(
                user_id=user_info.get("user_id", "system"),
                user_name=user_info.get("user_name", "System"),
                user_role=user_info.get("user_role", "system"),
                entity_type="asset",
                entity_id=asset_id,
                entity_name=asset_name,
                company_id=asset.get("company_id"),
                action="ASSIGN_ASSET_TO_SITE",
                summary=f"Assigned asset to site {target_site.get('site_name', target_site_id)}: {old_site_id} → {target_site_id}"
            )
            
        except Exception as e:
            results["errors"].append({
                "asset_id": asset_id,
                "error": str(e)
            })
    
    # Update target site's asset_breakdown if any assets were assigned
    if results["assigned"]:
        try:
            # Build the increment operations
            inc_ops = {"total_assets": len(results["assigned"])}
            for asset_type, count in asset_type_counts.items():
                inc_ops[f"asset_breakdown.{asset_type}"] = count
            
            await db.sites.update_one(
                {"site_id": target_site_id},
                {"$inc": inc_ops}
            )
            results["site_updated"] = True
            
            # Audit log for site update
            await create_audit_log(
                user_id=user_info.get("user_id", "system"),
                user_name=user_info.get("user_name", "System"),
                user_role=user_info.get("user_role", "system"),
                entity_type="site",
                entity_id=target_site_id,
                entity_name=target_site.get("site_name"),
                company_id=target_site.get("company_id"),
                action="UPDATE_ASSET_BREAKDOWN",
                summary=f"Added {len(results['assigned'])} orphaned assets to site"
            )
        except Exception as e:
            results["site_update_error"] = str(e)
    
    return {
        "message": f"Assigned {len(results['assigned'])} assets to {target_site.get('site_name', target_site_id)}",
        "results": results
    }


@router.get("/admin/sites/list")
async def get_sites_for_admin():
    """
    Get a simple list of all sites for admin dropdown.
    Returns only site_id and site_name for quick lookup.
    """
    sites = await db.sites.find(
        {},
        {"_id": 0, "site_id": 1, "site_name": 1, "company_id": 1}
    ).to_list(length=None)
    return sites



@router.post("/admin/user/grant-full-site-access")
async def grant_full_site_access(username: str):
    """
    Grant a user full site access by clearing their site_access array.
    An empty site_access array means "full access to all company sites".
    """
    try:
        # Find the user
        user = await db.users.find_one({"username": username})
        if not user:
            raise HTTPException(status_code=404, detail=f"User not found: {username}")
        
        # Update site_access to empty array (full access)
        result = await db.users.update_one(
            {"username": username},
            {"$set": {"site_access": []}}
        )
        
        return {
            "success": True,
            "username": username,
            "message": "User now has full site access (access to all sites in their company)"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update user: {str(e)}")




# ============= DATA REASSIGNMENT TOOL (Admin/Demo Setup) =============

@router.get("/admin/data-reassignment/monitoring-summary")
async def get_monitoring_data_summary():
    """
    Get summary of Online Monitoring data grouped by company/tenant.
    This helps identify which data belongs to which organization.
    """
    try:
        # Get all companies for reference
        companies = await db.companies.find({}, {"_id": 0}).to_list(length=None)
        company_map = {c.get("company_id", ""): c.get("company_name", "Unknown") for c in companies}
        company_map[""] = "No Company (Master)"
        company_map[None] = "No Company (Master)"
        
        # Aggregate substations by tenant_id
        substation_pipeline = [
            {"$group": {
                "_id": "$tenant_id",
                "count": {"$sum": 1},
                "substations": {"$push": {"substation_id": "$substation_id", "name": "$name", "region": "$region"}}
            }}
        ]
        substation_stats = await db.mon_substations.aggregate(substation_pipeline).to_list(length=None)
        
        # Aggregate equipment by tenant_id
        equipment_pipeline = [
            {"$group": {
                "_id": "$tenant_id",
                "count": {"$sum": 1},
                "types": {"$addToSet": "$equipment_type"}
            }}
        ]
        equipment_stats = await db.mon_equipment.aggregate(equipment_pipeline).to_list(length=None)
        
        # Aggregate alarms by tenant_id
        alarm_pipeline = [
            {"$group": {
                "_id": "$tenant_id",
                "count": {"$sum": 1}
            }}
        ]
        alarm_stats = await db.mon_alarms.aggregate(alarm_pipeline).to_list(length=None)
        
        # Build summary
        summary = {}
        for stat in substation_stats:
            tenant_id = stat["_id"] or ""
            if tenant_id not in summary:
                summary[tenant_id] = {
                    "tenant_id": tenant_id,
                    "company_name": company_map.get(tenant_id, "Unknown"),
                    "substations": 0,
                    "equipment": 0,
                    "alarms": 0,
                    "substation_list": []
                }
            summary[tenant_id]["substations"] = stat["count"]
            summary[tenant_id]["substation_list"] = stat.get("substations", [])[:20]  # Limit for UI
        
        for stat in equipment_stats:
            tenant_id = stat["_id"] or ""
            if tenant_id not in summary:
                summary[tenant_id] = {
                    "tenant_id": tenant_id,
                    "company_name": company_map.get(tenant_id, "Unknown"),
                    "substations": 0,
                    "equipment": 0,
                    "alarms": 0,
                    "substation_list": []
                }
            summary[tenant_id]["equipment"] = stat["count"]
            summary[tenant_id]["equipment_types"] = stat.get("types", [])
        
        for stat in alarm_stats:
            tenant_id = stat["_id"] or ""
            if tenant_id in summary:
                summary[tenant_id]["alarms"] = stat["count"]
        
        return {
            "companies": [{"company_id": c.get("company_id"), "company_name": c.get("company_name")} for c in companies],
            "data_by_tenant": list(summary.values())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get monitoring summary: {str(e)}")


@router.post("/admin/data-reassignment/move-monitoring-data")
async def move_monitoring_data(
    source_tenant_id: str = "",
    target_company_id: str = "",
    move_substations: bool = True,
    move_equipment: bool = True,
    move_alarms: bool = True
):
    """
    Move Online Monitoring data from one tenant to another.
    This is a development/demo tool for data setup.
    
    - source_tenant_id: Current tenant_id of the data (empty string for Master/unassigned)
    - target_company_id: The company_id to move data to
    """
    try:
        # Verify target company exists
        target_company = await db.companies.find_one({"company_id": target_company_id})
        if not target_company:
            raise HTTPException(status_code=404, detail=f"Target company not found: {target_company_id}")
        
        results = {
            "source_tenant_id": source_tenant_id or "(empty/Master)",
            "target_company_id": target_company_id,
            "target_company_name": target_company.get("company_name"),
            "moved": {}
        }
        
        # Build source filter
        source_filter = {"tenant_id": source_tenant_id} if source_tenant_id else {"$or": [{"tenant_id": ""}, {"tenant_id": None}, {"tenant_id": {"$exists": False}}]}
        
        # Move substations
        if move_substations:
            substation_result = await db.mon_substations.update_many(
                source_filter,
                {"$set": {"tenant_id": target_company_id}}
            )
            results["moved"]["substations"] = substation_result.modified_count
        
        # Move equipment
        if move_equipment:
            equipment_result = await db.mon_equipment.update_many(
                source_filter,
                {"$set": {"tenant_id": target_company_id}}
            )
            results["moved"]["equipment"] = equipment_result.modified_count
        
        # Move alarms
        if move_alarms:
            alarm_result = await db.mon_alarms.update_many(
                source_filter,
                {"$set": {"tenant_id": target_company_id}}
            )
            results["moved"]["alarms"] = alarm_result.modified_count
        
        # Also move any cross-module links
        links_result = await db.module_links.update_many(
            {"$or": [{"company_id": source_tenant_id}, {"company_id": ""}, {"company_id": None}]},
            {"$set": {"company_id": target_company_id}}
        )
        results["moved"]["module_links"] = links_result.modified_count
        
        return results
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to move data: {str(e)}")


@router.post("/admin/data-reassignment/reassign-sites")
async def reassign_sites_to_company(
    source_company_id: str = "",
    target_company_id: str = "",
    site_ids: List[str] = None
):
    """
    Reassign sites (and their assets) from one company to another.
    If site_ids is provided, only those sites are moved.
    Otherwise, all sites from source are moved.
    """
    try:
        # Verify target company exists
        target_company = await db.companies.find_one({"company_id": target_company_id})
        if not target_company:
            raise HTTPException(status_code=404, detail=f"Target company not found: {target_company_id}")
        
        results = {
            "source_company_id": source_company_id or "(empty/Master)",
            "target_company_id": target_company_id,
            "target_company_name": target_company.get("company_name"),
            "moved": {}
        }
        
        # Build source filter for sites
        if site_ids:
            site_filter = {"site_id": {"$in": site_ids}}
        elif source_company_id:
            site_filter = {"company_id": source_company_id}
        else:
            site_filter = {"$or": [{"company_id": ""}, {"company_id": None}, {"company_id": {"$exists": False}}]}
        
        # Get sites to be moved
        sites_to_move = await db.sites.find(site_filter, {"site_id": 1}).to_list(length=None)
        site_ids_to_move = [s["site_id"] for s in sites_to_move]
        
        # Move sites
        site_result = await db.sites.update_many(
            site_filter,
            {"$set": {"company_id": target_company_id}}
        )
        results["moved"]["sites"] = site_result.modified_count
        
        # Move assets belonging to these sites
        if site_ids_to_move:
            asset_result = await db.assets.update_many(
                {"site_id": {"$in": site_ids_to_move}},
                {"$set": {"company_id": target_company_id}}
            )
            results["moved"]["assets"] = asset_result.modified_count
        
        return results
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reassign sites: {str(e)}")




