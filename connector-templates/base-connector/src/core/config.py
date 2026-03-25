"""
Configuration Loader
Handles loading and parsing YAML configuration files.
"""
import os
import re
from pathlib import Path
from typing import Any, Dict

import yaml


def load_config(config_path: str) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Supports environment variable substitution using ${VAR_NAME} syntax.
    
    Args:
        config_path: Path to the YAML configuration file
        
    Returns:
        Dictionary containing configuration
    """
    config_file = Path(config_path)
    
    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
    with open(config_file, 'r') as f:
        content = f.read()
        
    # Substitute environment variables
    content = _substitute_env_vars(content)
    
    # Parse YAML
    config = yaml.safe_load(content)
    
    return config


def _substitute_env_vars(content: str) -> str:
    """
    Substitute environment variables in configuration content.
    
    Supports:
    - ${VAR_NAME} - Required variable
    - ${VAR_NAME:-default} - Variable with default value
    """
    pattern = r'\$\{([^}]+)\}'
    
    def replace(match):
        expr = match.group(1)
        
        # Check for default value syntax
        if ':-' in expr:
            var_name, default = expr.split(':-', 1)
            return os.environ.get(var_name, default)
        else:
            value = os.environ.get(expr)
            if value is None:
                # Return original for later expansion
                return match.group(0)
            return value
            
    return re.sub(pattern, replace, content)


def merge_configs(base: Dict, override: Dict) -> Dict:
    """
    Deep merge two configuration dictionaries.
    
    Args:
        base: Base configuration
        override: Override configuration
        
    Returns:
        Merged configuration
    """
    result = base.copy()
    
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_configs(result[key], value)
        else:
            result[key] = value
            
    return result
