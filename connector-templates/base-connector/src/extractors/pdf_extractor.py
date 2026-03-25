"""
PDF Extractor
Extracts data from PDF files using text extraction and AI/OCR.
"""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import re

from core.logger import get_logger


class PDFExtractor:
    """
    Extract data from PDF files.
    
    Supports:
    - Basic text extraction
    - Table extraction
    - AI-powered data extraction (using OpenAI/Emergent)
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize PDF extractor.
        
        Args:
            config: Connector configuration
        """
        self.config = config
        self.logger = get_logger(__name__)
        self.ai_config = config.get("ai", {})
        
    def extract(
        self,
        file_path: Path,
        handler_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Extract data from a PDF file.
        
        Args:
            file_path: Path to the PDF file
            handler_config: File handler configuration
            
        Returns:
            List of record dictionaries
        """
        self.logger.info(f"Extracting from PDF: {file_path}")
        
        options = handler_config.get("options", {})
        
        records = []
        
        try:
            # Extract text from PDF
            text = self._extract_text(file_path)
            
            # Extract tables if requested
            tables = []
            if options.get("extract_tables", False):
                tables = self._extract_tables(file_path)
                
            # Use AI extraction if enabled
            if self.ai_config.get("enabled", False) and options.get("extract_text", True):
                ai_data = self._extract_with_ai(text, file_path.name)
                if ai_data:
                    records.append(ai_data)
            else:
                # Return basic metadata
                records.append({
                    "source_file": file_path.name,
                    "text_content": text[:5000] if text else "",  # Limit text size
                    "page_count": self._get_page_count(file_path),
                    "tables_found": len(tables),
                })
                
            # Add equipment code
            equipment_mapping = handler_config.get("equipment_mapping", {})
            records = self._add_equipment_code(records, equipment_mapping, file_path)
            
            return records
            
        except Exception as e:
            self.logger.error(f"Failed to extract from PDF: {e}", exc_info=True)
            raise
            
    def _extract_text(self, file_path: Path) -> str:
        """
        Extract text content from PDF.
        
        Uses pdfplumber for better text extraction.
        """
        try:
            import pdfplumber
            
            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                        
            return "\n\n".join(text_parts)
            
        except ImportError:
            # Fallback to PyPDF2
            from PyPDF2 import PdfReader
            
            reader = PdfReader(file_path)
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
                    
            return "\n\n".join(text_parts)
            
    def _extract_tables(self, file_path: Path) -> List[List[List[str]]]:
        """
        Extract tables from PDF.
        
        Returns list of tables, each table is a list of rows.
        """
        try:
            import pdfplumber
            
            tables = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_tables = page.extract_tables()
                    if page_tables:
                        tables.extend(page_tables)
                        
            return tables
            
        except Exception as e:
            self.logger.warning(f"Failed to extract tables: {e}")
            return []
            
    def _get_page_count(self, file_path: Path) -> int:
        """Get the number of pages in the PDF."""
        try:
            from PyPDF2 import PdfReader
            reader = PdfReader(file_path)
            return len(reader.pages)
        except Exception:
            return 0
            
    def _extract_with_ai(self, text: str, filename: str) -> Optional[Dict[str, Any]]:
        """
        Use AI to extract structured data from PDF text.
        
        Args:
            text: Extracted text from PDF
            filename: Name of the PDF file
            
        Returns:
            Dictionary of extracted data
        """
        provider = self.ai_config.get("provider", "openai")
        extraction_fields = self.ai_config.get("extraction", {}).get("fields", [])
        
        if not extraction_fields:
            return None
            
        # Build extraction prompt
        field_prompts = []
        for field in extraction_fields:
            field_prompts.append(f"- {field['name']}: {field['prompt']}")
            
        prompt = f"""Extract the following information from this document text:

{chr(10).join(field_prompts)}

Document filename: {filename}

Document text:
---
{text[:8000]}
---

Respond with a JSON object containing the extracted fields. If a field cannot be found, use null.
"""
        
        try:
            if provider == "openai":
                return self._call_openai(prompt)
            elif provider == "emergent":
                return self._call_emergent(prompt)
            else:
                self.logger.warning(f"Unknown AI provider: {provider}")
                return None
                
        except Exception as e:
            self.logger.error(f"AI extraction failed: {e}")
            return None
            
    def _call_openai(self, prompt: str) -> Optional[Dict]:
        """Call OpenAI API for extraction."""
        import openai
        import json
        
        api_key = os.path.expandvars(self.ai_config.get("openai", {}).get("api_key", ""))
        model = self.ai_config.get("openai", {}).get("model", "gpt-4o")
        
        if not api_key:
            self.logger.warning("OpenAI API key not configured")
            return None
            
        client = openai.OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a data extraction assistant. Extract information from documents and return valid JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = response.choices[0].message.content
        return json.loads(result)
        
    def _call_emergent(self, prompt: str) -> Optional[Dict]:
        """Call Emergent LLM API for extraction."""
        import json
        
        # Using emergentintegrations library
        try:
            from emergentintegrations.llm.openai import chat
            
            api_key = os.path.expandvars(self.ai_config.get("emergent", {}).get("api_key", ""))
            
            if not api_key:
                self.logger.warning("Emergent API key not configured")
                return None
                
            response = chat(
                emergent_api_key=api_key,
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a data extraction assistant. Extract information from documents and return valid JSON."},
                    {"role": "user", "content": prompt}
                ]
            )
            
            return json.loads(response)
            
        except ImportError:
            self.logger.warning("emergentintegrations library not installed")
            return None
            
    def _add_equipment_code(
        self,
        records: List[Dict],
        mapping: Dict,
        file_path: Path
    ) -> List[Dict]:
        """Add equipment code to records based on mapping configuration."""
        method = mapping.get("method", "from_filename")
        
        if method == "from_filename":
            pattern = mapping.get("filename_pattern", r"(?P<equipment_id>EQ-\w+)")
            match = re.search(pattern, file_path.name)
            if match:
                equipment_code = match.group("equipment_id")
                for record in records:
                    record["equipment_code"] = equipment_code
            else:
                # Try to get from AI extraction
                for record in records:
                    if "equipment_id" in record:
                        record["equipment_code"] = record["equipment_id"]
                        
        elif method == "from_ai":
            # Equipment code should be in AI-extracted data
            pass
            
        elif method == "static":
            static_value = mapping.get("static_value", "UNKNOWN")
            for record in records:
                record["equipment_code"] = static_value
                
        return records
