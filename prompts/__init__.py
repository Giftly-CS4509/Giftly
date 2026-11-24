"""Prompt versions. Select one with the GIFTLY_PROMPT_VERSION environment variable
('improved' is the default, 'initial' is the deliberately simple baseline)."""
import importlib

DEFAULT_PROMPT_VERSION = "improved"
AVAILABLE_VERSIONS = ("initial", "improved")


def get_prompts(version: str = DEFAULT_PROMPT_VERSION):
    """Return the prompt module for a version name (falls back to the default)."""
    if version not in AVAILABLE_VERSIONS:
        version = DEFAULT_PROMPT_VERSION
    return importlib.import_module(f"prompts.{version}_prompt")
