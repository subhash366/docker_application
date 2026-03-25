"""
Database Models for DMS Insight - Electrical Asset Monitoring System
All models use UUID for IDs (no MongoDB ObjectId)
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timezone
import uuid


def generate_uuid():
    return str(uuid.uuid4())


def generate_asset_id():
    """Generate a shorter, readable asset ID like AST-A1B2C3D4"""
    short_id = uuid.uuid4().hex[:8].upper()
    return f"AST-{short_id}"


def generate_site_id():
    """Generate a shorter, readable site ID like SITE-A1B2C3D4"""
    short_id = uuid.uuid4().hex[:8].upper()
    return f"SITE-{short_id}"


# ============= SITE MODELS =============
class SiteIncharge(BaseModel):
    name: str
    designation: str
    phone: str
    email: str


class AssetBreakdown(BaseModel):
    transformer: int = 0
    switchgear: int = 0
    motors: int = 0
    generators: int = 0
    cables: int = 0
    ups: int = 0


class Site(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    site_id: str = Field(default_factory=generate_uuid)
    company_id: Optional[str] = None  # Company ownership (optional for master sites)
    site_name: str
    location: str
    status: str = "healthy"  # healthy, warning, critical
    total_assets: int = 0
    health_score: int = 85
    critical_alerts: int = 0
    warning_alerts: int = 0
    asset_breakdown: Optional[AssetBreakdown] = None
    site_incharge: Optional[SiteIncharge] = None
    region: Optional[str] = None
    region_name: Optional[str] = None
    linked_substation_id: Optional[str] = None
    linked_substation_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    voltage_level: Optional[str] = None
    asset_count: Optional[int] = 0
    source: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SiteCreate(BaseModel):
    site_name: str
    company_id: str  # Required when creating site
    location: str
    asset_breakdown: AssetBreakdown
    site_incharge: SiteIncharge


class SiteUpdate(BaseModel):
    site_name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    asset_breakdown: Optional[AssetBreakdown] = None
    site_incharge: Optional[SiteIncharge] = None


# ============= ASSET MODELS =============
class Asset(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    asset_id: str = Field(default_factory=generate_asset_id)
    company_id: Optional[str] = None  # Company ownership (optional for Master Admin)
    site_id: str  # Primary site (kept for backwards compatibility)
    site_ids: List[str] = []  # Multiple sites this asset belongs to
    asset_name: str
    asset_type: str  # transformer, switchgear, motors, generators, cables, ups
    manufacturer: str = "Unknown"
    model: str = "Unknown"
    serial_number: str = "Unknown"
    installation_date: Optional[str] = None
    rated_capacity: Optional[str] = None
    voltage_rating: Optional[str] = None
    status: str = "operational"  # operational, maintenance, critical, decommissioned
    health_score: int = 85
    last_test_date: Optional[str] = None
    next_maintenance: Optional[str] = None
    location_detail: Optional[str] = None
    nameplate_details: Optional[Dict[str, Any]] = None  # Flexible nameplate data
    asset_photo_url: Optional[str] = None  # URL to asset photo
    applicable_tests: List[str] = []  # List of test IDs applicable to this asset
    # Offline lock fields
    is_locked: bool = False
    lock_session_id: Optional[str] = None
    locked_by: Optional[str] = None
    locked_at: Optional[datetime] = None
    version_hash: Optional[str] = None  # Hash for sync reference matching
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AssetCreate(BaseModel):
    site_id: str  # Primary site
    site_ids: List[str] = []  # Multiple sites
    company_id: Optional[str] = None  # Optional - Master Admin may not have company_id
    asset_name: str
    asset_type: str
    manufacturer: str = "Unknown"
    model: str = "Unknown"
    serial_number: str = "Unknown"
    installation_date: Optional[str] = None
    rated_capacity: Optional[str] = None
    voltage_rating: Optional[str] = None
    location_detail: Optional[str] = None
    applicable_tests: List[str] = []  # List of test IDs applicable to this asset


# ============= TEST MODELS =============
class ParameterLevelLimit(BaseModel):
    """Defines a single level limit (LOW/MEDIUM/HIGH) for a parameter"""
    level: str  # "low", "medium", "high"
    operator: Optional[str] = None  # "<=", ">=", "<", ">", "range", "na"
    value: Optional[float] = None  # For single value conditions (<=19, >=30)
    min_value: Optional[float] = None  # For range conditions (100-499)
    max_value: Optional[float] = None  # For range conditions
    display_text: Optional[str] = None  # Display text like "<=19dB", "100-499pC"


class TestParameter(BaseModel):
    name: str
    limit: str  # Simple limit (for backward compatibility)
    unit: str
    severity: Optional[Dict[str, Any]] = None
    # Multi-level limit support (for PD tests etc.)
    use_multi_level: bool = False
    multi_level_limits: Optional[List[ParameterLevelLimit]] = None


# ============= DISPLAY CONFIG MODELS =============
class ParameterGroupConfig(BaseModel):
    """Configuration for a parameter group in test records display"""
    name: str  # Group display name, e.g., "HV Winding Tests"
    color: Optional[str] = None  # Hex color for charts, e.g., "#ef4444"
    patterns: List[str] = []  # Wildcard patterns to match parameters, e.g., ["HV-*", "*HV*"]
    parameters: List[str] = []  # Explicit parameter names (takes precedence over patterns)
    chart_type: str = "line"  # "line" or "bar"
    show_in_chart: bool = True
    show_in_table: bool = True


class DisplayConfig(BaseModel):
    """Configuration for how test records are displayed - stored in Test Template"""
    model_config = ConfigDict(extra="ignore")
    
    # Parameter grouping
    parameter_groups: List[ParameterGroupConfig] = []
    
    # Test conditions - parameters that are environmental/contextual (e.g., Ambient Temp, Humidity)
    # Can be patterns like ["Ambient*", "*Temp*", "Humidity*"] or explicit names
    test_conditions: List[str] = []
    
    # Parameters to hide from specific views
    hidden_from_charts: List[str] = []  # Only show in table
    hidden_from_table: List[str] = []   # Only show in charts
    
    # Chart settings
    chart_settings: Dict[str, Any] = Field(default_factory=lambda: {
        "default_type": "line",
        "show_data_points": True,
        "show_trend_arrows": True
    })
    
    # Display order - list of group names in order, ungrouped params shown last
    display_order: List[str] = []
    
    # Custom labels - rename parameters for display
    custom_labels: Dict[str, str] = {}  # {"original_name": "Display Label"}


class SOPParameter(BaseModel):
    """Parameter to be measured/recorded in a test step"""
    parameter_name: str  # e.g., "Ambient Temperature", "Phase R Current"
    expected_value: str  # e.g., "20-35", "< 90", "As per nameplate"
    unit: str  # e.g., "°C", "Ω", "mΩ", "A", "kV"
    is_required: bool = True  # If false, parameter is optional
    photo_allowed: bool = True  # If true, engineer can attach photo for this parameter


# New models for equipment and safety with image support
class EquipmentItem(BaseModel):
    """Equipment item with optional reference image"""
    name: str
    reference_image: Optional[str] = None  # URL path to uploaded image

class SafetyPrecautionItem(BaseModel):
    """Safety precaution with optional reference image"""
    text: str
    reference_image: Optional[str] = None  # URL path to uploaded image


class ChecklistItem(BaseModel):
    """A single checklist item within a checklist step"""
    id: str  # Unique identifier for the item
    title: str  # Description of the checklist item
    is_required: bool = True  # If true, must be checked to complete step
    requires_value: bool = False  # If true, must enter a value
    value_label: Optional[str] = None  # Label for the value input (e.g., "Temperature")
    value_unit: Optional[str] = None  # Unit for the value (e.g., "°C")
    requires_photo: bool = False  # If true, must attach a photo
    allows_comment: bool = True  # If true, can add a comment


class TestSOPStep(BaseModel):
    step_number: int
    title: str
    instruction: Optional[str] = None  # Optional for checklist steps
    safety_note: Optional[str] = None
    parameters: List[SOPParameter] = []  # List of parameters to record in this step
    photo_required: bool = False  # Separate general photo documentation for the step
    estimated_duration: Optional[str] = None  # e.g., "5 minutes"
    reference_images: List[str] = []  # NEW: Reference images for this step (max 5)
    step_type: str = "standard"  # NEW: "standard" or "checklist"
    checklist_items: Optional[List[ChecklistItem]] = None  # NEW: Items for checklist steps


class Test(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    test_id: str = Field(default_factory=generate_uuid)
    test_code: str  # e.g., "IR-THERMO-001", "PD-ACOUSTIC-001"
    name: str
    category: str  # Thermal, Partial Discharge, Electrical, etc.
    description: str
    applicable_asset_types: List[str]  # ["switchgear", "transformer"]
    applicable_standards: List[str]
    parameters: List[TestParameter]
    test_type: str  # thermal, pd, resistance, etc.
    test_mode: str = "offline"  # "online" or "offline" - Online = live equipment, Offline = de-energized
    # Scope and ownership
    scope: str = "global"  # "global" (Master Admin, available for SO) or "company" (Company-specific, not for SO)
    company_id: Optional[str] = None  # Set for company-specific tests, null for global
    created_by_role: Optional[str] = None  # "master" or "company_admin"
    # Retirement status - retired templates are preserved for historical data but can't be used for new tests
    is_retired: bool = False
    retired_at: Optional[datetime] = None
    retired_by: Optional[str] = None  # user_id of who retired the template
    # Equipment: supports both string (legacy) and EquipmentItem (new) format
    equipment: List[Union[str, EquipmentItem]] = []
    # Safety: supports both string (legacy) and SafetyPrecautionItem (new) format
    safety_precautions: List[Union[str, SafetyPrecautionItem]] = []
    sop_steps: List[TestSOPStep] = []  # Standard Operating Procedure steps
    sop_template_id: Optional[str] = None  # Reference to the SOP template used
    sop_template_name: Optional[str] = None  # Name of the SOP template for display
    estimated_duration: Optional[str] = None  # Total test duration
    has_prpd: bool = False
    has_heatmap: bool = False
    has_trend_chart: bool = False
    pd_type: Optional[str] = None  # acoustic, uhf, tev, hfct
    default_report_template_id: Optional[str] = None  # Default report template for this test
    default_report_template_name: Optional[str] = None  # Name of the default report template
    # Display configuration - controls how test records are displayed in UI
    display_config: Optional[DisplayConfig] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TestCreate(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    test_code: str
    name: str
    category: str
    description: str = ""
    applicable_asset_types: List[str] = []
    applicable_standards: List[str] = []
    parameters: List[TestParameter] = []
    test_type: str = ""
    test_mode: str = "offline"  # "online" or "offline"
    scope: str = "global"  # "global" or "company"
    company_id: Optional[str] = None  # Required if scope is "company"
    created_by_role: Optional[str] = None
    equipment: List[Union[str, EquipmentItem]] = []
    safety_precautions: List[Union[str, SafetyPrecautionItem]] = []
    sop_steps: List[TestSOPStep] = []  # SOP steps for the test
    default_report_template_id: Optional[str] = None
    default_report_template_name: Optional[str] = None
    display_config: Optional[DisplayConfig] = None  # Display configuration for test records


# ============= TEST RECORD MODELS =============
class TestRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    record_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    test_id: str
    test_code: str
    test_name: str
    test_date: str  # YYYY-MM-DD
    conductor: str  # Person who conducted the test
    result: str  # Pass, Warning, Fail
    test_values: Dict[str, Any]  # Actual test measurements
    file_name: Optional[str] = None
    file_path: Optional[str] = None
    file_type: Optional[str] = None  # pdf, jpg, png
    file_size: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TestRecordCreate(BaseModel):
    asset_id: str
    test_id: str
    test_code: str
    test_name: str
    test_date: str
    conductor: str
    result: str
    test_values: Dict[str, Any]
    notes: Optional[str] = None


# ============= SOP TEMPLATE MODELS =============
class SOPTemplate(BaseModel):
    """Reusable SOP template that can be applied to multiple tests"""
    model_config = ConfigDict(extra="ignore")
    
    template_id: str = Field(default_factory=generate_uuid)
    template_name: str  # e.g., "Standard Transformer Resistance Test SOP"
    description: str
    applicable_asset_types: List[str]  # Can be used for these asset types
    steps: List[TestSOPStep]  # The actual SOP steps
    created_by: str = "Admin"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


class SOPTemplateCreate(BaseModel):
    template_name: str
    description: str
    applicable_asset_types: List[str]
    steps: List[TestSOPStep]
    created_by: str = "Admin"


class SOPTemplateUpdate(BaseModel):
    template_name: Optional[str] = None
    description: Optional[str] = None
    applicable_asset_types: Optional[List[str]] = None
    steps: Optional[List[TestSOPStep]] = None
    is_active: Optional[bool] = None


# ============= TEST EXECUTION MODELS =============
class ParameterReading(BaseModel):
    """Observed reading for a specific parameter"""
    parameter_name: str
    observed_value: str
    unit: str
    photo_base64: Optional[str] = None  # Photo specific to this parameter
    photo_is_external: bool = False  # True if photo was taken on external device
    photo_expected_filename: Optional[str] = None  # Expected filename for external photo matching


class TestStepCompletion(BaseModel):
    step_number: int
    title: Optional[str] = None  # Step title for identification
    completed_at: str  # ISO datetime
    parameter_readings: List[ParameterReading] = []  # All parameter readings for this step
    step_photo_base64: Optional[str] = None  # General photo for the step (if photo_required)
    step_photo_is_external: bool = False  # True if step photo was taken on external device
    step_photo_expected_filename: Optional[str] = None  # Expected filename for external step photo
    notes: Optional[str] = None
    status: str = "completed"  # completed, skipped
    # Checklist step support
    checklist_results: Optional[List[dict]] = None  # Results for checklist items


class TestExecution(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    execution_id: str = Field(default_factory=generate_uuid)
    test_id: str
    test_code: str
    test_name: str
    asset_id: str
    asset_name: str
    conducted_by: str
    start_time: str  # ISO datetime
    status: str = "in_progress"  # in_progress, paused, completed, aborted
    current_step: int = 0
    total_steps: int = 0
    steps_completed: List[TestStepCompletion] = []
    paused_at: Optional[str] = None  # ISO datetime when paused
    completion_time: Optional[str] = None
    final_result: Optional[str] = None  # Pass, Warning, Fail
    final_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TestExecutionCreate(BaseModel):
    test_id: str
    test_code: str
    test_name: str
    asset_id: str
    asset_name: str
    conducted_by: str
    total_steps: int


class TestExecutionUpdate(BaseModel):
    current_step: Optional[int] = None
    status: Optional[str] = None
    steps_completed: Optional[List[TestStepCompletion]] = None
    completion_time: Optional[str] = None
    final_result: Optional[str] = None
    final_notes: Optional[str] = None


# ============= USER & ROLE MODELS =============
class Company(BaseModel):
    """Company model for multi-tenant architecture"""
    model_config = ConfigDict(extra="ignore")
    
    company_id: str = Field(default_factory=generate_uuid)
    company_name: str
    company_code: str  # Short code like "DMS", "ABC", etc.
    industry: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Global settings
    subscription_plan: str = "basic"  # basic, premium, enterprise
    max_users: int = 10
    max_assets: int = 100
    # Branding settings
    logo_url: Optional[str] = None
    primary_color: Optional[str] = "#1e40af"  # Default blue
    secondary_color: Optional[str] = "#3b82f6"  # Default light blue
    # Multi-tenant branding (White-labeling)
    subdomain: Optional[str] = None  # e.g., "acumen", "ipec" - used for white-labeling
    app_name: Optional[str] = None  # Custom app name for white-labeling (e.g., "Acumen DMS")
    favicon_url: Optional[str] = None  # Custom favicon for white-labeling
    # Partner-specific header customization
    header_bg_color: Optional[str] = None  # Header background color (e.g., "#1a365d" for dark blue)
    header_text_color: Optional[str] = None  # Header text color (e.g., "#ffffff" for white)
    header_title: Optional[str] = None  # Custom header title (e.g., "Project Tracking")
    header_subtitle: Optional[str] = None  # Custom header subtitle (e.g., "Real-time monitoring")
    logo_white_url: Optional[str] = None  # White/inverted logo for dark headers
    # Partner-specific login page customization
    login_bg_image: Optional[str] = None  # Custom background image for login page
    login_bg_overlay: Optional[str] = None  # Overlay color for login background (e.g., "rgba(0,0,0,0.5)")
    login_hide_left_panel: Optional[bool] = None  # Hide the left panel on login page
    # Partner-Customer Model
    company_type: str = "customer"  # "master", "partner", "customer"
    partner_ids: Optional[List[str]] = None  # For customers: list of partner company_ids they're linked to
    # Module subscription (nested object with module access)
    subscription: Optional[dict] = None


class CompanyCreate(BaseModel):
    company_name: str
    company_code: str
    industry: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    subscription_plan: str = "basic"
    max_users: int = 10
    max_assets: int = 100


class CompanyUpdate(BaseModel):
    company_name: Optional[str] = None
    industry: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    is_active: Optional[bool] = None
    subscription_plan: Optional[str] = None
    max_users: Optional[int] = None
    max_assets: Optional[int] = None
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None


class User(BaseModel):
    """User model with role-based access control and company scoping"""
    model_config = ConfigDict(extra="ignore")
    
    user_id: str = Field(default_factory=generate_uuid)
    username: str
    email: str
    full_name: str
    role: str  # master, admin, technician, field_engineer, viewer, auditor, qc_engineer, operator, supervisor
    company_id: Optional[str] = None  # None for master users (global access)
    site_access: List[str] = []  # List of site IDs user has access to (empty = all sites for master/admin)
    phone: Optional[str] = None
    hashed_password: str  # Stored as bcrypt hash
    must_change_password: bool = True  # Force password change on first login
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True
    created_by: Optional[str] = None  # Admin who created this user


class UserResponse(BaseModel):
    """User response model (without password hash) - Highly defensive with all optional fields"""
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    
    user_id: str
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: str = "user"
    company_id: Optional[str] = None
    company_name: Optional[str] = None  # Populated from company lookup
    site_access: Optional[List[str]] = []  # List of site IDs user has access to
    phone: Optional[str] = None
    designation: Optional[str] = None
    regions: Optional[List[str]] = []
    must_change_password: Optional[bool] = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_active: Optional[bool] = True
    created_by: Optional[str] = None


class UserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    role: str
    company_id: Optional[str] = None  # Required for admin/technician/field_engineer/viewer, None for master
    password: str  # Plain password (will be hashed)
    phone: Optional[str] = None


class UserUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    site_access: Optional[List[str]] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


class PasswordReset(BaseModel):
    new_password: str


class LoginRequest(BaseModel):
    username: str
    password: str


# ============= TEST REPORT MODELS =============
class ReportTemplateElement(BaseModel):
    """Individual element in report template"""
    element_id: str = Field(default_factory=generate_uuid)
    element_type: str  # logo, text, table, dynamic_field, image
    section: str = "body"  # header, footer, body
    position: int  # Order in template within section
    row: Optional[int] = None  # Row number for grouping elements horizontally
    alignment: str = "left"  # left, center, right, full
    width: str = "full"  # full, half, third, quarter
    content: Optional[str] = None  # For text elements
    field_name: Optional[str] = None  # For dynamic fields (e.g., "asset_name", "test_date")
    table_config: Optional[Dict[str, Any]] = None  # For table elements
    image_base64: Optional[str] = None  # For logo/image elements
    styles: Optional[Dict[str, Any]] = None  # CSS-like styling (height, maxHeight for logos)


class ReportTemplate(BaseModel):
    """Template for generating test reports (company-specific or global)"""
    model_config = ConfigDict(extra="ignore")
    
    template_id: str = Field(default_factory=generate_uuid)
    template_name: str
    test_type: str  # Links to Test.test_type or "general" for all
    description: str
    company_id: Optional[str] = None  # If None, template is global/available to all
    elements: List[ReportTemplateElement] = []  # Ordered list of template elements
    is_default: bool = False  # If true, this is the default template for this test_type
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


class ReportTemplateCreate(BaseModel):
    template_name: str
    test_type: str
    description: str
    elements: List[ReportTemplateElement] = []
    created_by: str


class GeneratedReport(BaseModel):
    """Generated PDF report from test execution with approval workflow"""
    model_config = ConfigDict(extra="ignore")
    
    report_id: str = Field(default_factory=generate_uuid)
    execution_id: str  # Links to TestExecution
    template_id: Optional[str] = None  # Links to ReportTemplate
    test_id: str
    asset_id: str
    company_id: Optional[str] = None
    report_title: str
    pdf_base64: Optional[str] = None  # Base64 encoded PDF
    file_path: Optional[str] = None  # Alternative: file system path
    generated_by: str  # User ID/name of technician who generated
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Approval Workflow Fields
    status: str = "pending_review"  # pending_review, under_review, approved, released, rejected, on_hold
    
    # Review Stage (Expert Review)
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_notes: Optional[str] = None
    review_status: Optional[str] = None  # approved, needs_revision
    
    # Approval Stage (Admin Approval)
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    approval_notes: Optional[str] = None
    
    # Release Stage
    released_by: Optional[str] = None
    released_at: Optional[datetime] = None
    release_notes: Optional[str] = None
    
    # Hold reason (e.g., payment pending)
    hold_reason: Optional[str] = None
    held_by: Optional[str] = None
    held_at: Optional[datetime] = None
    
    # Combined report info
    is_combined: bool = False
    included_test_ids: List[str] = []  # For combined reports
    
    shared_with: List[str] = []  # List of emails/contacts shared with
    share_history: List[Dict[str, Any]] = []  # Log of sharing actions


class GeneratedReportCreate(BaseModel):
    execution_id: str
    template_id: str
    test_id: str
    asset_id: str
    report_title: str
    generated_by: str


# ============= OFFLINE CAPABILITY MODELS =============
class SalesOrder(BaseModel):
    """Sales Order master data"""
    model_config = ConfigDict(extra="ignore")
    
    so_id: str = Field(default_factory=generate_uuid)
    so_number: str  # e.g., "SO-2024-001"
    customer_name: str
    description: Optional[str] = None
    project_name: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


class OfflineSession(BaseModel):
    """Offline testing session"""
    model_config = ConfigDict(extra="ignore")
    
    session_id: str = Field(default_factory=lambda: f"OFF-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}")
    asset_id: str
    asset_name: str  # Cached for display
    user_name: str
    user_id: Optional[str] = None
    sales_orders: List[str] = []  # List of SO IDs
    selected_tests: List[str] = []  # List of test IDs
    download_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sync_status: str = "active"  # active, synced, partial, failed
    last_sync_timestamp: Optional[datetime] = None
    device_info: Optional[Dict[str, Any]] = None
    data_snapshot: Optional[Dict[str, Any]] = None  # Asset + tests data


class AssetLock(BaseModel):
    """Asset lock for offline testing"""
    model_config = ConfigDict(extra="ignore")
    
    lock_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    locked_by_session_id: str
    lock_type: str = "offline_testing"  # offline_testing, editing, maintenance
    locked_by_user: str
    locked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    can_override: bool = False  # Only admin can override


class AdminUnlock(BaseModel):
    """Log of admin unlock actions"""
    model_config = ConfigDict(extra="ignore")
    
    unlock_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    session_id: str
    unlocked_by: str  # Admin user name
    reason: str
    unlocked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Warning shown to admin
    warning_acknowledged: bool = False


class SyncConflictReport(BaseModel):
    """Report generated when offline sync fails due to reference mismatch"""
    model_config = ConfigDict(extra="ignore")
    
    conflict_id: str = Field(default_factory=generate_uuid)
    session_id: str
    asset_id: str
    conflict_type: str  # "version_mismatch", "asset_unlocked", "session_expired"
    offline_version_hash: str  # Version hash when downloaded
    current_version_hash: str  # Current asset version hash
    offline_data: Dict[str, Any] = {}  # The offline test data that couldn't sync
    conflict_details: str  # Human readable description
    status: str = "pending"  # pending, resolved, discarded
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None


class SyncConflictCreate(BaseModel):
    session_id: str
    asset_id: str
    conflict_type: str
    offline_version_hash: str
    current_version_hash: str
    offline_data: Dict[str, Any] = {}
    conflict_details: str


# ============= ALERT MODELS =============
class Alert(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    alert_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    site_id: str
    severity: str  # critical, warning, info
    title: str
    message: str
    category: str  # Temperature, PD, Vibration, etc.
    status: str = "active"  # active, acknowledged, resolved
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolved_at: Optional[datetime] = None


class AlertCreate(BaseModel):
    asset_id: str
    site_id: str
    severity: str
    title: str
    message: str
    category: str


# ============= ANALYTICS MODELS =============
class AnalyticsDataPoint(BaseModel):
    timestamp: str
    value: float
    parameter: str


class AssetAnalytics(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    analytics_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    metric_type: str  # health_index, temperature, pd_magnitude, etc.
    data_points: List[AnalyticsDataPoint]
    prediction: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ============= MAINTENANCE MODELS =============
class MaintenanceSchedule(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    schedule_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    maintenance_type: str  # Preventive, Corrective, Predictive
    scheduled_date: str
    priority: str  # Low, Medium, High, Critical
    description: str
    assigned_to: Optional[str] = None
    status: str = "scheduled"  # scheduled, in-progress, completed, cancelled
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MaintenanceScheduleCreate(BaseModel):
    asset_id: str
    maintenance_type: str
    scheduled_date: str
    priority: str
    description: str
    assigned_to: Optional[str] = None


# ============= COMPANY STATS MODEL =============
class CompanyStats(BaseModel):
    total_sites: int
    total_assets: int = 0
    average_health_score: int = 0
    active_alerts: int = 0
    critical_alerts: int = 0
    warning_alerts: int = 0
    assets_by_type: Dict[str, int] = {}
    assets_by_region: Dict[str, int] = {}
    # Aliases for frontend compatibility (camelCase)
    totalSites: Optional[int] = None
    totalAssets: Optional[int] = None
    avgHealthScore: Optional[int] = None
    totalCriticalAlerts: Optional[int] = None
    totalWarningAlerts: Optional[int] = None
    healthySites: Optional[int] = None
    warningSites: Optional[int] = None
    operationalSites: Optional[int] = None



# ============= COMPANY CUSTOMIZATION MODELS =============
class ParameterOverride(BaseModel):
    """Override for a specific test parameter at company level"""
    parameter_name: str
    custom_limit: Optional[str] = None  # Override the limit
    custom_unit: Optional[str] = None  # Override the unit
    custom_severity: Optional[Dict[str, Any]] = None  # Override severity thresholds
    is_custom: bool = True  # True if customized, False if inherited


class CompanyTestCustomization(BaseModel):
    """Company-specific or asset-specific customization of a global test template"""
    model_config = ConfigDict(extra="ignore")
    
    customization_id: str = Field(default_factory=generate_uuid)
    company_id: str
    test_id: str  # Reference to the global test
    test_code: str  # For easy reference
    asset_id: Optional[str] = None  # If set, customization applies only to this asset
    
    # Customizable fields
    custom_parameters: Optional[List[ParameterOverride]] = None  # Override/add parameters
    additional_parameters: Optional[List[TestParameter]] = None  # Completely new parameters
    custom_equipment: Optional[List[str]] = None  # Additional equipment
    custom_standards: Optional[List[str]] = None  # Additional standards
    custom_safety_precautions: Optional[List[str]] = None  # Additional safety notes
    
    # Metadata
    customized_by: str  # User ID who made the customization
    customized_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_reviewed: Optional[datetime] = None  # When admin last reviewed global changes
    is_active: bool = True
    notes: Optional[str] = None  # Admin notes about customization


class CompanyTestCustomizationCreate(BaseModel):
    company_id: str
    test_id: str
    test_code: str
    asset_id: Optional[str] = None  # If set, customization applies only to this asset
    custom_parameters: Optional[List[ParameterOverride]] = None
    additional_parameters: Optional[List[TestParameter]] = None
    custom_equipment: Optional[List[str]] = None
    custom_standards: Optional[List[str]] = None
    custom_safety_precautions: Optional[List[str]] = None
    customized_by: str
    notes: Optional[str] = None


class CompanyTestCustomizationUpdate(BaseModel):
    custom_parameters: Optional[List[ParameterOverride]] = None
    additional_parameters: Optional[List[TestParameter]] = None
    custom_equipment: Optional[List[str]] = None
    custom_standards: Optional[List[str]] = None
    custom_safety_precautions: Optional[List[str]] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class TemplateChangeNotification(BaseModel):
    """Notification for admins when global templates change"""
    model_config = ConfigDict(extra="ignore")
    
    notification_id: str = Field(default_factory=generate_uuid)
    company_id: str
    test_id: str
    test_code: str
    test_name: str
    change_type: str  # "parameter_modified", "equipment_added", "standard_added", "sop_modified"
    change_description: str  # Human-readable description of what changed
    changed_by: str  # Master user who made the change
    changed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_read: bool = False
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None  # Admin who reviewed


class TemplateChangeNotificationCreate(BaseModel):
    company_id: str
    test_id: str
    test_code: str
    test_name: str
    change_type: str
    change_description: str
    changed_by: str


class ResolvedTestTemplate(BaseModel):
    """Test template with company customizations merged"""
    # All fields from Test model
    test_id: str
    test_code: str
    name: str
    category: str
    description: str
    applicable_asset_types: List[str]
    applicable_standards: List[str]
    parameters: List[TestParameter]
    test_type: str
    equipment: List[str]
    safety_precautions: List[str]
    sop_steps: List[TestSOPStep]


# ============= ASSET TYPE MANAGEMENT MODELS =============
class AssetType(BaseModel):
    """Asset Type definition - Defines physical asset characteristics"""
    model_config = ConfigDict(extra="ignore")
    
    asset_type_id: str = Field(default_factory=generate_uuid)
    name: str  # e.g., "Power Transformer", "Switchgear", "Motor"
    category: Optional[str] = None  # e.g., "Electrical", "Mechanical", "Civil"
    description: Optional[str] = None
    icon: Optional[str] = None  # Icon identifier for UI
    
    # Nameplate Template - Physical/identity characteristics of the asset
    nameplate_template: Optional[List[Dict[str, str]]] = None  # Nameplate fields template
    
    # Metadata
    created_by: str  # Master user who created this
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True
    usage_count: int = 0  # How many assets use this type


class AssetTypeCreate(BaseModel):
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    nameplate_template: Optional[List[Dict[str, str]]] = None
    created_by: str


class AssetTypeUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    nameplate_template: Optional[List[Dict[str, str]]] = None
    is_active: Optional[bool] = None


class AssetTypeTemplate(BaseModel):
    """Template data for populating test creation based on asset type"""
    asset_type: AssetType
    suggested_parameters: List[TestParameter]
    suggested_equipment: List[str]
    suggested_standards: List[str]
    suggested_safety_precautions: List[str]
    
    # Metadata about customization
    is_customized: bool = False  # True if company has customizations
    customization_id: Optional[str] = None
    customized_fields: List[str] = []  # List of field names that are customized


class CompanyBrandingUpdate(BaseModel):
    """Update company branding settings"""
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    subdomain: Optional[str] = None
    app_name: Optional[str] = None
    favicon_url: Optional[str] = None
    # Partner-specific header customization
    header_bg_color: Optional[str] = None
    header_text_color: Optional[str] = None
    header_title: Optional[str] = None
    header_subtitle: Optional[str] = None
    logo_white_url: Optional[str] = None
    # Partner-specific login page customization
    login_bg_image: Optional[str] = None
    login_bg_overlay: Optional[str] = None
    login_hide_left_panel: Optional[bool] = None



# ============= SALES ORDER MODELS =============
class SalesOrder(BaseModel):
    """Sales Order for external service work"""
    model_config = ConfigDict(extra="ignore")
    
    so_id: str = Field(default_factory=generate_uuid)
    so_number: str  # Manual entry, unique
    company_id: str  # Company this SO belongs to
    customer_name: str  # From company name
    project_name: Optional[str] = None
    scope_of_work: str
    quotation_number: Optional[str] = None  # Quotation reference number
    po_number: Optional[str] = None  # Purchase Order number
    sales_person: Optional[str] = None
    so_document_url: Optional[str] = None  # Uploaded SO document
    
    # Assets and tests
    assets: List[str] = []  # List of asset_ids
    test_templates: Dict[str, List[str]] = {}  # {asset_id: [test_template_ids]}
    
    # Status and validity
    status: str = "draft"  # draft, active, completed, cancelled
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None
    
    # Metadata
    created_by: str  # User who created
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SalesOrderCreate(BaseModel):
    """Create new Sales Order"""
    so_number: str
    company_id: str
    customer_name: str
    project_name: Optional[str] = None
    scope_of_work: str
    quotation_number: str  # Required field
    po_number: Optional[str] = None
    sales_person: Optional[str] = None
    assets: List[str] = []
    test_templates: Dict[str, List[str]] = {}
    status: str = "draft"
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None
    created_by: str


class SalesOrderUpdate(BaseModel):
    """Update Sales Order"""
    so_number: Optional[str] = None
    customer_name: Optional[str] = None
    project_name: Optional[str] = None
    scope_of_work: Optional[str] = None
    quotation_number: Optional[str] = None
    po_number: Optional[str] = None
    sales_person: Optional[str] = None
    so_document_url: Optional[str] = None
    assets: Optional[List[str]] = None
    test_templates: Optional[Dict[str, List[str]]] = None
    status: Optional[str] = None
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None


# ============= WORK ORDER MODELS =============
class WorkOrder(BaseModel):
    """Work Order for internal operations"""
    model_config = ConfigDict(extra="ignore")
    
    wo_id: str = Field(default_factory=generate_uuid)
    wo_number: str  # Manual or auto-generated
    company_id: str  # Company this WO belongs to
    description: str
    
    # Assets and tests
    assets: List[str] = []  # List of asset_ids
    test_templates: Dict[str, List[str]] = {}  # {asset_id: [test_template_ids]}
    
    # Status and validity
    status: str = "draft"  # draft, active, completed, cancelled
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None
    
    # Metadata
    created_by: str  # User who created
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkOrderCreate(BaseModel):
    """Create new Work Order"""
    wo_number: str
    company_id: str
    description: str
    assets: List[str] = []
    test_templates: Dict[str, List[str]] = {}
    status: str = "draft"
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None
    created_by: str


class WorkOrderUpdate(BaseModel):
    """Update Work Order"""
    wo_number: Optional[str] = None
    description: Optional[str] = None
    assets: Optional[List[str]] = None
    test_templates: Optional[Dict[str, List[str]]] = None
    status: Optional[str] = None
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None


# ============= AUDIT TRAIL MODELS (SOC2 COMPLIANT) =============
class AuditFieldChange(BaseModel):
    """Individual field change record"""
    field_name: str
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None


class AuditLog(BaseModel):
    """
    SOC2 Compliant Audit Trail Entry
    Immutable record of all system changes
    """
    model_config = ConfigDict(extra="ignore")
    
    audit_id: str = Field(default_factory=generate_uuid)
    
    # WHO
    user_id: str
    user_name: str
    user_role: str
    company_id: Optional[str] = None
    
    # WHAT
    entity_type: str  # test_template, report_template, asset, site, user, company, auth
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None
    action: str  # CREATE, UPDATE, DELETE, LOGIN, LOGOUT, LOGIN_FAILED, PASSWORD_CHANGE
    
    # CHANGES
    changes: List[AuditFieldChange] = []
    summary: str  # Human-readable summary
    
    # WHEN
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # CONTEXT (SOC2)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None
    
    # INTEGRITY (SOC2)
    checksum: Optional[str] = None  # SHA256 hash for tamper detection


class AuditLogCreate(BaseModel):
    """Create audit log entry"""
    user_id: str
    user_name: str
    user_role: str
    company_id: Optional[str] = None
    entity_type: str
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None
    action: str
    changes: List[AuditFieldChange] = []
    summary: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None


class AuditBackup(BaseModel):
    """Audit backup metadata"""
    model_config = ConfigDict(extra="ignore")
    
    backup_id: str = Field(default_factory=generate_uuid)
    backup_name: str
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    records_count: int
    date_range_start: datetime
    date_range_end: datetime
    file_path: str
    file_size_bytes: int
    checksum: str  # SHA256 of backup file
    status: str = "completed"  # completed, failed


# ============= COMBINED REPORT MODELS =============
class CombinedReportTemplate(BaseModel):
    """Template for combined/merged reports"""
    model_config = ConfigDict(extra="ignore")
    
    template_id: str = Field(default_factory=generate_uuid)
    template_name: str
    description: Optional[str] = None
    
    # Report type: 'asset_comprehensive' or 'site_report' or 'custom'
    report_type: str = "asset_comprehensive"
    
    # For asset comprehensive: which asset type this applies to
    asset_type: Optional[str] = None  # e.g., "transformer", "switchgear"
    
    # Which test types to include (by test category or specific test_template_ids)
    included_test_types: List[str] = []  # e.g., ["Winding Resistance", "Oil Analysis"]
    included_test_template_ids: List[str] = []  # Specific template IDs
    
    # Report structure configuration
    sections: List[Dict[str, Any]] = []  # [{section_type, title, order}]
    include_cover_page: bool = True
    include_executive_summary: bool = True
    include_comparison_table: bool = False  # For site reports
    include_trend_charts: bool = False
    
    # Company specific
    company_id: Optional[str] = None  # None = global template
    
    # Metadata
    is_active: bool = True
    created_by: str = "admin"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CombinedReportTemplateCreate(BaseModel):
    """Create combined report template"""
    template_name: str
    description: Optional[str] = None
    report_type: str = "asset_comprehensive"
    asset_type: Optional[str] = None
    included_test_types: List[str] = []
    included_test_template_ids: List[str] = []
    sections: List[Dict[str, Any]] = []
    include_cover_page: bool = True
    include_executive_summary: bool = True
    include_comparison_table: bool = False
    include_trend_charts: bool = False
    company_id: Optional[str] = None
    created_by: str = "admin"


class CombinedReport(BaseModel):
    """Generated combined report"""
    model_config = ConfigDict(extra="ignore")
    
    report_id: str = Field(default_factory=generate_uuid)
    report_title: str
    report_type: str  # 'asset_comprehensive', 'site_report', 'custom'
    
    # Source of report
    source_type: str  # 'sales_order', 'manual'
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = None
    
    # What's included
    site_id: Optional[str] = None
    site_name: Optional[str] = None
    asset_ids: List[str] = []
    asset_names: List[str] = []
    report_ids: List[str] = []  # Individual report IDs included
    test_types: List[str] = []
    
    # Template used
    template_id: Optional[str] = None
    template_name: Optional[str] = None
    
    # Report data snapshot (for regeneration)
    report_data: Dict[str, Any] = {}  # Full data used to generate
    
    # Generated output
    pdf_base64: Optional[str] = None
    pdf_url: Optional[str] = None
    
    # Summary info
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    
    # Company
    company_id: str
    
    # Metadata
    status: str = "generated"  # draft, generated, approved
    generated_by: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CombinedReportCreate(BaseModel):
    """Create/generate combined report"""
    report_title: str
    report_type: str
    source_type: str
    sales_order_id: Optional[str] = None
    site_id: Optional[str] = None
    asset_ids: List[str] = []
    report_ids: List[str] = []
    test_types: List[str] = []
    template_id: Optional[str] = None
    company_id: str
    generated_by: str



# ============= CANVAS TEMPLATE MODELS =============
class CanvasElement(BaseModel):
    """Individual element in canvas-style template"""
    id: str
    type: str  # logo, text, heading, test_summary, asset_details, parameters_table, sop_steps, signature_block, image_placeholder, chart, qr_code, divider, box, page_number
    x: float
    y: float
    width: float
    height: float
    xPercent: Optional[float] = None
    yPercent: Optional[float] = None
    widthPercent: Optional[float] = None
    heightPercent: Optional[float] = None
    content: Optional[str] = None
    fontSize: Optional[int] = 12
    textAlign: Optional[str] = "left"
    textColor: Optional[str] = "#000000"
    bold: Optional[bool] = False
    italic: Optional[bool] = False
    bgColor: Optional[str] = "transparent"
    borderColor: Optional[str] = "#cccccc"
    borderWidth: Optional[int] = 1
    lineColor: Optional[str] = "#cccccc"
    lineWidth: Optional[int] = 2


class CanvasTemplate(BaseModel):
    """Canvas-style drag-and-drop template for reports"""
    model_config = ConfigDict(extra="ignore")
    
    template_id: str = Field(default_factory=generate_uuid)
    template_name: str
    description: Optional[str] = ""
    orientation: str = "portrait"  # portrait, landscape
    canvas_width: int = 595
    canvas_height: int = 842
    elements: List[CanvasElement] = []
    company_id: Optional[str] = None
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


class CanvasTemplateCreate(BaseModel):
    """Create canvas template"""
    template_name: str
    description: Optional[str] = ""
    orientation: str = "portrait"
    canvas_width: int = 595
    canvas_height: int = 842
    elements: List[Dict[str, Any]] = []
    company_id: Optional[str] = None
    created_by: str




# ============= USER PREFERENCES MODELS =============
class UserPreferences(BaseModel):
    """User preferences for dashboard and UI settings"""
    model_config = ConfigDict(extra="ignore")
    
    user_id: str
    company_id: Optional[str] = None
    dashboard_tab: str = "overview"  # "overview" or "sld"
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class UserPreferencesUpdate(BaseModel):
    """Update user preferences"""
    dashboard_tab: Optional[str] = None



# ============= ASSET UPTIME/DOWNTIME MODELS =============

class AssetDowntimeRecord(BaseModel):
    """Record of asset downtime events"""
    model_config = ConfigDict(extra="ignore")
    
    record_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    company_id: Optional[str] = None
    
    # Downtime details
    start_time: datetime
    end_time: Optional[datetime] = None  # None means still ongoing
    duration_hours: Optional[float] = None  # Calculated field
    
    # Reason and categorization
    reason: str  # planned_maintenance, unplanned_failure, external_factors, testing, other
    reason_details: Optional[str] = None
    
    # Source of record
    source: str = "manual"  # manual, auto_detected
    
    # Additional info
    reported_by: Optional[str] = None
    notes: Optional[str] = None
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AssetDowntimeCreate(BaseModel):
    """Create a new downtime record"""
    start_time: datetime
    end_time: Optional[datetime] = None
    reason: str
    reason_details: Optional[str] = None
    source: str = "manual"
    reported_by: Optional[str] = None
    notes: Optional[str] = None


class AssetDowntimeUpdate(BaseModel):
    """Update an existing downtime record"""
    end_time: Optional[datetime] = None
    reason: Optional[str] = None
    reason_details: Optional[str] = None
    notes: Optional[str] = None


# ============= ASSET MAINTENANCE/REPAIR RECORDS MODELS =============

class PartUsed(BaseModel):
    """Part used in maintenance"""
    part_name: str
    part_number: Optional[str] = None
    quantity: int = 1
    unit_cost: Optional[float] = None


class AssetMaintenanceRecord(BaseModel):
    """Record of asset repair/replacement events"""
    model_config = ConfigDict(extra="ignore")
    
    record_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    company_id: Optional[str] = None
    
    # Basic info (required)
    date: datetime
    maintenance_type: str  # repair, replacement, preventive, corrective, overhaul
    description: str
    cost: Optional[float] = None
    
    # Detailed info (optional)
    parts_used: Optional[List[PartUsed]] = None
    technician_name: Optional[str] = None
    technician_id: Optional[str] = None
    
    # Warranty info (optional)
    warranty_claim: bool = False
    warranty_reference: Optional[str] = None
    
    # Documentation (optional)
    before_photos: Optional[List[str]] = None  # URLs
    after_photos: Optional[List[str]] = None   # URLs
    documents: Optional[List[str]] = None      # URLs to attached documents
    
    # Downtime linkage
    linked_downtime_id: Optional[str] = None
    downtime_hours: Optional[float] = None
    
    # Status
    status: str = "completed"  # scheduled, in_progress, completed, cancelled
    
    # Audit
    created_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AssetMaintenanceCreate(BaseModel):
    """Create a new maintenance record"""
    date: datetime
    maintenance_type: str
    description: str
    cost: Optional[float] = None
    parts_used: Optional[List[PartUsed]] = None
    technician_name: Optional[str] = None
    technician_id: Optional[str] = None
    warranty_claim: bool = False
    warranty_reference: Optional[str] = None
    before_photos: Optional[List[str]] = None
    after_photos: Optional[List[str]] = None
    documents: Optional[List[str]] = None
    linked_downtime_id: Optional[str] = None
    downtime_hours: Optional[float] = None
    status: str = "completed"


class AssetMaintenanceUpdate(BaseModel):
    """Update an existing maintenance record"""
    date: Optional[datetime] = None
    maintenance_type: Optional[str] = None
    description: Optional[str] = None
    cost: Optional[float] = None
    parts_used: Optional[List[PartUsed]] = None
    technician_name: Optional[str] = None
    warranty_claim: Optional[bool] = None
    warranty_reference: Optional[str] = None
    before_photos: Optional[List[str]] = None
    after_photos: Optional[List[str]] = None
    documents: Optional[List[str]] = None
    downtime_hours: Optional[float] = None
    status: Optional[str] = None


class AssetUptimeAnalytics(BaseModel):
    """Analytics for asset uptime/downtime"""
    asset_id: str
    period_start: datetime
    period_end: datetime
    
    # Uptime metrics
    total_hours: float
    uptime_hours: float
    downtime_hours: float
    uptime_percentage: float
    
    # Reliability metrics
    mtbf_hours: Optional[float] = None  # Mean Time Between Failures
    mttr_hours: Optional[float] = None  # Mean Time To Repair
    failure_count: int = 0
    
    # Cost metrics
    total_maintenance_cost: float = 0
    total_repair_cost: float = 0
    total_replacement_cost: float = 0
    
    # Breakdown by reason
    downtime_by_reason: Dict[str, float] = {}
    
    # Records count
    downtime_records_count: int = 0
    maintenance_records_count: int = 0



# ============= DAILY LOG MODELS =============

class DailyLogParameterType(str):
    """Parameter types for daily log forms"""
    NUMERIC = "numeric"
    SELECT = "select"
    TEXT = "text"
    CHECKBOX = "checkbox"
    PHOTO = "photo"
    STATUS = "status"  # For Energized/De-energized


class DailyLogParameter(BaseModel):
    """Individual parameter definition for daily log template"""
    param_id: str = Field(default_factory=generate_uuid)
    param_name: str
    param_type: str  # numeric, select, text, checkbox, photo, status
    unit: Optional[str] = None  # For numeric parameters (°C, kV, etc.)
    required: bool = True
    order: int = 0
    
    # For select type
    options: Optional[List[str]] = None  # e.g., ["1", "2", "3", ...] for OLTC tap
    
    # For numeric type
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    warning_min: Optional[float] = None  # Warning threshold
    warning_max: Optional[float] = None
    critical_min: Optional[float] = None  # Critical threshold
    critical_max: Optional[float] = None
    
    # Nameplate sync
    sync_with_nameplate: bool = False  # If true, sync value to nameplate
    nameplate_key: Optional[str] = None  # Key in nameplate to sync to
    derive_from_nameplate: Optional[str] = None  # Derive options from nameplate (e.g., "tap_positions")
    
    # OCR configuration
    ocr_enabled: bool = False
    ocr_hint: Optional[str] = None  # Hint for OCR (e.g., "temperature gauge", "digital display")
    
    # Category for grouping
    category: str = "General"


class DailyLogTemplate(BaseModel):
    """Template for daily log form - configured per asset type"""
    model_config = ConfigDict(extra="ignore")
    
    template_id: str = Field(default_factory=generate_uuid)
    company_id: str
    asset_type: str  # transformer, switchgear, motor, etc.
    template_name: str
    description: Optional[str] = None
    
    parameters: List[DailyLogParameter] = []
    
    # Default status options
    status_options: List[str] = ["Energized", "De-energized", "Under Maintenance", "Standby"]
    
    is_default: bool = False  # Is this the system default template
    is_active: bool = True
    
    created_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DailyLogTemplateCreate(BaseModel):
    """Create daily log template"""
    company_id: str
    asset_type: str
    template_name: str
    description: Optional[str] = None
    parameters: List[Dict[str, Any]] = []
    status_options: List[str] = ["Energized", "De-energized", "Under Maintenance", "Standby"]


class DailyLogTemplateUpdate(BaseModel):
    """Update daily log template"""
    template_name: Optional[str] = None
    description: Optional[str] = None
    parameters: Optional[List[Dict[str, Any]]] = None
    status_options: Optional[List[str]] = None
    is_active: Optional[bool] = None


class DailyLogReading(BaseModel):
    """Individual reading value in a daily log entry"""
    param_id: str
    param_name: str
    value: Any  # Can be number, string, boolean, or photo URL
    unit: Optional[str] = None
    
    # OCR data if captured via OCR
    captured_via_ocr: bool = False
    ocr_confidence: Optional[str] = None  # high, medium, low
    ocr_raw_text: Optional[str] = None
    
    # Photo data if parameter is photo type
    photo_url: Optional[str] = None
    photo_base64: Optional[str] = None
    
    # Threshold status
    status: str = "normal"  # normal, warning, critical


class DailyLogEntry(BaseModel):
    """Individual daily log entry"""
    model_config = ConfigDict(extra="ignore")
    
    log_id: str = Field(default_factory=generate_uuid)
    asset_id: str
    company_id: str
    template_id: str
    
    # Timestamp
    log_date: str  # YYYY-MM-DD format
    log_time: str  # HH:MM format (24-hour)
    logged_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # User info
    logged_by_user_id: str
    logged_by_name: str
    shift: Optional[str] = None  # Morning, Afternoon, Night, etc.
    
    # Readings
    readings: List[DailyLogReading] = []
    
    # Asset operational status
    operational_status: str = "Energized"  # Energized, De-energized, Under Maintenance, Standby
    previous_status: Optional[str] = None  # To track status changes
    status_change_reason: Optional[str] = None  # Reason if status changed
    
    # Photos captured during this log
    photos: List[Dict[str, Any]] = []  # [{url, base64, description, captured_at}]
    
    # Notes
    notes: Optional[str] = None
    
    # Geolocation (optional)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DailyLogEntryCreate(BaseModel):
    """Create daily log entry"""
    asset_id: str
    template_id: str
    log_date: Optional[str] = None  # If not provided, use current date
    log_time: Optional[str] = None  # If not provided, use current time
    shift: Optional[str] = None
    readings: List[Dict[str, Any]] = []
    operational_status: str = "Energized"
    status_change_reason: Optional[str] = None
    photos: List[Dict[str, Any]] = []
    notes: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class MissingLogAlert(BaseModel):
    """Alert for missing daily log"""
    asset_id: str
    asset_name: str
    site_id: str
    site_name: str
    last_log_date: Optional[str] = None
    days_since_last_log: int
    priority: str = "medium"  # low, medium, high based on days since last log
