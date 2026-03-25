"""
Meter Reading OCR Service
Uses Gemini Vision API to extract readings from meter/gauge images
"""

import os
import base64
import json
import re
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContent

# Get API key
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")

# System prompt for meter reading extraction
METER_OCR_SYSTEM_PROMPT = """You are an expert at reading and extracting values from electrical testing equipment, meters, and gauges.

Your task is to analyze images of meter displays and extract the readings accurately.

IMPORTANT GUIDELINES:
1. Identify ALL visible readings in the image
2. For each reading, extract:
   - The numeric value (including decimals)
   - The unit of measurement (kV, MΩ, mA, etc.)
   - The type of reading (voltage, resistance, current, etc.)
   - Confidence level (high, medium, low)

3. Handle different meter types:
   - Digital LCD displays: Read the exact number shown
   - Analog meters: Read the needle position on the scale
   - Computer/software displays: Extract values from the screen
   - Multi-reading displays: Extract all visible values

4. If the image is unclear or the reading is partially visible:
   - Still attempt to extract what's visible
   - Mark confidence as "low"
   - Include a note about the uncertainty

5. Common electrical testing parameters:
   - IR (Insulation Resistance): Usually in MΩ or GΩ
   - HV (High Voltage): Usually in kV
   - Tan Delta: Usually a decimal value (0.001-0.1)
   - PD (Partial Discharge): Usually in pC
   - Current: Usually in mA or A

ALWAYS respond in valid JSON format with this structure:
{
  "success": true/false,
  "readings": [
    {
      "value": <numeric_value>,
      "unit": "<unit_string>",
      "reading_type": "<type_description>",
      "confidence": "high|medium|low",
      "raw_text": "<exact text seen on display>"
    }
  ],
  "meter_type": "digital_lcd|analog|computer_display|unknown",
  "notes": "<any additional observations>",
  "error": null or "<error message if success is false>"
}"""


async def extract_meter_reading(
    image_base64: str,
    expected_parameters: Optional[List[Dict]] = None,
    context: Optional[str] = None
) -> Dict[str, Any]:
    """
    Extract meter readings from an image using Gemini Vision API.
    
    Args:
        image_base64: Base64 encoded image string
        expected_parameters: Optional list of expected parameters to help guide extraction
        context: Optional context about what test is being performed
    
    Returns:
        Dictionary with extracted readings and metadata
    """
    
    if not EMERGENT_LLM_KEY:
        return {
            "success": False,
            "readings": [],
            "error": "EMERGENT_LLM_KEY not configured"
        }
    
    try:
        # Build the prompt
        prompt_parts = ["Please analyze this meter/gauge image and extract all visible readings."]
        
        if context:
            prompt_parts.append(f"\nContext: This is for a {context} test.")
        
        if expected_parameters:
            param_info = ", ".join([f"{p.get('param_name', 'Unknown')} ({p.get('unit', '')})" for p in expected_parameters])
            prompt_parts.append(f"\nExpected parameters: {param_info}")
            prompt_parts.append("Try to match the extracted values to these expected parameters if possible.")
        
        prompt_parts.append("\nExtract the readings and respond with JSON only.")
        
        prompt = "\n".join(prompt_parts)
        
        # Initialize Gemini Vision chat
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"meter_ocr_{os.urandom(8).hex()}",
            system_message=METER_OCR_SYSTEM_PROMPT
        ).with_model("gemini", "gemini-2.5-flash")
        
        # Create file content for image (determine content type from base64 header if present)
        # Default to jpeg if not specified
        content_type = "image/jpeg"
        if image_base64.startswith('/9j/'):
            content_type = "image/jpeg"
        elif image_base64.startswith('iVBORw'):
            content_type = "image/png"
        elif image_base64.startswith('UklGR'):
            content_type = "image/webp"
        
        file_content = FileContent(
            content_type=content_type,
            file_content_base64=image_base64
        )
        
        # Create message with file (image)
        user_message = UserMessage(
            text=prompt,
            file_contents=[file_content]
        )
        
        # Send and get response
        response = await chat.send_message(user_message)
        
        # Parse JSON response
        # Try to extract JSON from the response
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            result = json.loads(json_match.group())
            
            # Ensure required fields exist
            if "success" not in result:
                result["success"] = True
            if "readings" not in result:
                result["readings"] = []
            if "error" not in result:
                result["error"] = None
                
            return result
        else:
            # If no JSON found, return error
            return {
                "success": False,
                "readings": [],
                "error": "Could not parse response from AI",
                "raw_response": response[:500]
            }
            
    except json.JSONDecodeError as e:
        return {
            "success": False,
            "readings": [],
            "error": f"JSON parsing error: {str(e)}"
        }
    except Exception as e:
        return {
            "success": False,
            "readings": [],
            "error": f"OCR processing error: {str(e)}"
        }


async def match_readings_to_parameters(
    readings: List[Dict],
    parameters: List[Dict]
) -> List[Dict]:
    """
    Match extracted readings to expected test parameters.
    
    Args:
        readings: List of extracted readings from OCR
        parameters: List of expected parameters from test spec
    
    Returns:
        List of parameters with matched values
    """
    matched_params = []
    
    for param in parameters:
        param_copy = param.copy()
        param_copy["matched_reading"] = None
        param_copy["ocr_confidence"] = None
        
        # Try to match by unit first
        param_unit = (param.get("unit") or "").lower()
        
        for reading in readings:
            reading_unit = (reading.get("unit") or "").lower()
            
            # Check for unit match
            if param_unit and reading_unit:
                # Normalize units for comparison
                param_unit_normalized = param_unit.replace("ω", "ohm").replace("Ω", "ohm")
                reading_unit_normalized = reading_unit.replace("ω", "ohm").replace("Ω", "ohm")
                
                if param_unit_normalized in reading_unit_normalized or reading_unit_normalized in param_unit_normalized:
                    param_copy["matched_reading"] = reading.get("value")
                    param_copy["ocr_confidence"] = reading.get("confidence", "medium")
                    param_copy["ocr_raw_text"] = reading.get("raw_text", "")
                    break
        
        matched_params.append(param_copy)
    
    return matched_params
