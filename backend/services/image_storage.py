"""
Image Storage Service for Production Testing Module
Handles saving and retrieving test images with file-based storage
"""
import os
import uuid
import base64
from datetime import datetime, timezone
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Base directory for image storage
UPLOAD_DIR = Path("/app/uploads/test_images")

def ensure_upload_dir(tenant_id: str) -> Path:
    """Create directory structure for tenant images organized by year/month"""
    now = datetime.now(timezone.utc)
    year_month = now.strftime("%Y/%m")
    
    dir_path = UPLOAD_DIR / tenant_id / year_month
    dir_path.mkdir(parents=True, exist_ok=True)
    
    return dir_path

def save_test_image(
    image_base64: str,
    tenant_id: str,
    unit_id: str,
    test_code: str,
    image_type: str = "meter_reading"  # or "serial_scan"
) -> dict:
    """
    Save a base64 encoded image to file storage.
    
    Returns:
        dict with file_path, file_name, and metadata
    """
    try:
        # Ensure directory exists
        dir_path = ensure_upload_dir(tenant_id)
        
        # Generate unique filename
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        
        # Clean unit_id for filename (remove special chars)
        safe_unit_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in unit_id)
        
        file_name = f"{safe_unit_id}_{test_code}_{image_type}_{timestamp}_{unique_id}.jpg"
        file_path = dir_path / file_name
        
        # Decode and save image
        # Handle both with and without data URL prefix
        if "," in image_base64:
            image_data = base64.b64decode(image_base64.split(",")[1])
        else:
            image_data = base64.b64decode(image_base64)
        
        with open(file_path, "wb") as f:
            f.write(image_data)
        
        # Calculate relative path for storage in DB
        relative_path = str(file_path.relative_to(UPLOAD_DIR))
        
        logger.info(f"Saved test image: {relative_path} ({len(image_data)} bytes)")
        
        return {
            "success": True,
            "file_name": file_name,
            "relative_path": relative_path,
            "full_path": str(file_path),
            "size_bytes": len(image_data),
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "image_type": image_type
        }
        
    except Exception as e:
        logger.error(f"Error saving test image: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

def get_image_path(relative_path: str) -> Path:
    """Get full path for a stored image"""
    return UPLOAD_DIR / relative_path

def delete_test_image(relative_path: str) -> bool:
    """Delete a stored image"""
    try:
        file_path = UPLOAD_DIR / relative_path
        if file_path.exists():
            file_path.unlink()
            logger.info(f"Deleted test image: {relative_path}")
            return True
        return False
    except Exception as e:
        logger.error(f"Error deleting test image: {str(e)}")
        return False

def get_image_url(relative_path: str) -> str:
    """Generate API URL for accessing an image"""
    return f"/api/production/images/{relative_path}"
