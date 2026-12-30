"""
Configuration Loader Module
Loads and validates config.yaml, provides defaults for missing values,
and exposes a ConfigLoader class with get() method for easy access.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_FILE = PROJECT_ROOT / 'config.yaml'

# Defaults used when config.yaml is missing or incomplete
DEFAULTS = {
    'niche': {
        'default': 'lifestyle',
        'available': ['lifestyle', 'gaming', 'tech', 'finance', 'education', 'entertainment']
    },
    'oauth': {
        'client_secrets': 'youtube_client_secret.json',
        'token_file': 'token_youtube.json'
    },
    'directories': {
        'exports': 'exports',
        'thumbnails': 'thumbnails',
        'raw_footage': 'raw_footage',
        'memory': 'memory',
        'logs': 'logs',
        'scripts': 'scripts',
        'seo_output': 'seo'
    },
    'platforms': {
        'default': ['tiktok', 'instagram', 'facebook', 'x', 'linkedin'],
        'upload': {
            'privacy': 'private',
            'category_id': '22'
        },
        'cross_post': {
            'enabled': True,
            'auto_schedule': False
        }
    },
    'hooks': {
        'POV': {
            'template': 'POV: {scenario}',
            'retention_pct': 60,
            'description': 'Relatable scenario point-of-view'
        },
        'WAIT': {
            'template': 'Wait for the end...',
            'retention_pct': 75,
            'description': 'Curiosity gap hook'
        },
        'STOP': {
            'template': 'Stop doing {mistake}! Do this instead...',
            'retention_pct': 55,
            'description': 'Challenge/correction hook'
        },
        'LIST': {
            'template': '{number} things I wish I knew about {topic}...',
            'retention_pct': 50,
            'description': 'Numbered list hook'
        },
        'TRANSFORMATION': {
            'template': 'This changed everything...',
            'retention_pct': 65,
            'description': 'Before/after transformation hook'
        }
    },
    'benchmarks': {
        'ctr': {'good': 5.0, 'viral': 10.0},
        'avg_watch_pct': {'good': 50.0, 'viral': 70.0},
        'engagement_rate': {'good': 3.0, 'viral': 8.0},
        'shorts_views': {'good': 1000, 'viral': 100000}
    },
    'video': {
        'main': {
            'min_duration_min': 8,
            'max_duration_min': 15,
            'resolution': '1920x1080',
            'fps': 30,
            'format': 'mp4',
            'codec': 'h264'
        },
        'short': {
            'max_duration_sec': 60,
            'resolution': '1080x1920',
            'fps': 30,
            'format': 'mp4',
            'codec': 'h264'
        },
        'thumbnail': {
            'resolution': '1280x720',
            'format': 'jpg'
        }
    },
    'pipeline': {
        'auto_edit': False,
        'auto_upload': False,
        'save_state': True,
        'state_file': 'memory/workflow_state.json',
        'max_retries': 3,
        'resume_on_failure': True
    },
    'ai': {
        'enabled': True,
        'provider': 'grok',
        'api_key': '',
        'base_url': 'https://api.x.ai/v1',
        'model': 'grok-3',
        'max_tokens': 4000,
        'temperature': 0.7
    }
}

# Required fields that must exist in config (or be filled from defaults)
REQUIRED_FIELDS = [
    'niche.default',
    'oauth.client_secrets',
    'oauth.token_file',
    'directories.exports',
    'directories.memory',
    'directories.logs',
    'pipeline.state_file',
]


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base dict. Override wins on conflicts."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _get_nested(d: dict, dotted_key: str, default: Any = None) -> Any:
    """Get a value from a nested dict using dotted key notation (e.g. 'niche.default')."""
    keys = dotted_key.split('.')
    current = d
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current


def _set_nested(d: dict, dotted_key: str, value: Any) -> None:
    """Set a value in a nested dict using dotted key notation."""
    keys = dotted_key.split('.')
    current = d
    for key in keys[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


class ConfigLoader:
    """
    Loads, validates, and provides access to bot configuration from config.yaml.

    Usage:
        config = ConfigLoader()
        config.load()
        niche = config.get('niche.default')
        exports_dir = config.get_path('directories.exports')
    """

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or CONFIG_FILE
        self._data: Dict[str, Any] = {}
        self._loaded = False

    def load(self) -> Dict[str, Any]:
        """
        Load configuration from config.yaml.
        Falls back to defaults if file is missing or incomplete.
        Returns the merged configuration dict.
        """
        if self.config_path.exists():
            try:
                import yaml
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    file_config = yaml.safe_load(f) or {}

                # Merge file config over defaults
                self._data = _deep_merge(DEFAULTS, file_config)
                logger.info(f"Config loaded from: {self.config_path}")

            except ImportError:
                logger.warning(
                    "PyYAML not installed. Install with: pip install pyyaml. "
                    "Using defaults only."
                )
                self._data = DEFAULTS.copy()
            except Exception as e:
                logger.error(f"Failed to parse config file: {e}. Using defaults.")
                self._data = DEFAULTS.copy()
        else:
            logger.warning(f"Config file not found at {self.config_path}. Using defaults.")
            self._data = DEFAULTS.copy()

        # Validate required fields
        missing = self._validate()
        if missing:
            logger.warning(f"Missing required config fields (using defaults): {missing}")

        self._loaded = True
        return self._data

    def _validate(self) -> List[str]:
        """Check that all required fields exist. Fill from defaults if missing."""
        missing = []
        for field in REQUIRED_FIELDS:
            value = _get_nested(self._data, field)
            if value is None:
                # Fill from defaults
                default_value = _get_nested(DEFAULTS, field)
                if default_value is not None:
                    _set_nested(self._data, field, default_value)
                    logger.debug(f"Filled missing config field '{field}' from defaults")
                else:
                    missing.append(field)
        return missing

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a config value by dotted key path.

        Examples:
            config.get('niche.default')       -> 'lifestyle'
            config.get('hooks.POV.template')  -> 'POV: {scenario}'
            config.get('nonexistent', 42)     -> 42
        """
        if not self._loaded:
            self.load()
        return _get_nested(self._data, key, default)

    def get_path(self, key: str) -> Path:
        """
        Get a config value as a Path resolved from PROJECT_ROOT.

        Examples:
            config.get_path('directories.exports') -> C:\\...\\youtube-viral-bot\\exports
        """
        value = self.get(key, '')
        return PROJECT_ROOT / str(value)

    def get_all(self) -> Dict[str, Any]:
        """Return the full configuration dictionary."""
        if not self._loaded:
            self.load()
        return self._data

    def get_hook_config(self, hook_type: str) -> Dict[str, Any]:
        """
        Get configuration for a specific hook type.

        Args:
            hook_type: One of POV, WAIT, STOP, LIST, TRANSFORMATION

        Returns:
            Dict with template, retention_pct, description, examples
        """
        hook_data = self.get(f'hooks.{hook_type}', {})
        if not hook_data:
            hook_data = self.get('hooks.POV', {})
        return hook_data

    def get_benchmarks(self) -> Dict[str, Any]:
        """Get all performance benchmarks."""
        return self.get('benchmarks', DEFAULTS['benchmarks'])

    def get_directories(self) -> Dict[str, Path]:
        """
        Get all configured directories as resolved Path objects.
        Creates directories if they don't exist.
        """
        dirs_config = self.get('directories', {})
        dirs = {}
        for name, rel_path in dirs_config.items():
            path = PROJECT_ROOT / str(rel_path)
            path.mkdir(parents=True, exist_ok=True)
            dirs[name] = path
        return dirs

    def get_oauth_paths(self) -> Dict[str, Path]:
        """Get OAuth file paths resolved from project root."""
        return {
            'client_secrets': PROJECT_ROOT / str(self.get('oauth.client_secrets', 'youtube_client_secret.json')),
            'token_file': PROJECT_ROOT / str(self.get('oauth.token_file', 'token_youtube.json'))
        }

    @property
    def niche(self) -> str:
        """Get the default niche."""
        return self.get('niche.default', 'lifestyle')

    @property
    def available_niches(self) -> List[str]:
        """Get list of available niches."""
        return self.get('niche.available', DEFAULTS['niche']['available'])

    @property
    def state_file(self) -> Path:
        """Get the pipeline state file path."""
        return PROJECT_ROOT / str(self.get('pipeline.state_file', 'memory/workflow_state.json'))


# Module-level singleton for convenience
_instance: Optional[ConfigLoader] = None


def get_config() -> ConfigLoader:
    """Get the global ConfigLoader singleton. Loads on first call."""
    global _instance
    if _instance is None:
        _instance = ConfigLoader()
        _instance.load()
    return _instance
