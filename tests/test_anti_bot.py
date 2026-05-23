"""Test suite for anti-bot detection features.

Validates:
- Config defaults for delay settings
- Prompt includes stealth and delay instructions
- Launcher has inter-job delay logic
- Stealth script exists and has expected content
"""

import ast
import random
import re
from pathlib import Path

import pytest

# Add src to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Test that anti-bot delay defaults exist in config.DEFAULTS."""
    from applypilot import config

    defaults = config.DEFAULTS

    assert "action_delay_min" in defaults
    assert "action_delay_max" in defaults
    assert isinstance(defaults["action_delay_min"], (int, float))
    assert defaults["action_delay_min"] > 0
    assert defaults["action_delay_max"] >= defaults["action_delay_min"]
    assert "inter_job_delay_min" in defaults
    assert "inter_job_delay_max" in defaults
    assert isinstance(defaults["inter_job_delay_min"], (int, float))
    assert defaults["inter_job_delay_min"] > 0
    assert defaults["inter_job_delay_max"] >= defaults["inter_job_delay_min"]
    assert defaults["inter_job_delay_min"] < defaults["inter_job_delay_max"]


# ---------------------------------------------------------------------------
# Stealth script tests
# ---------------------------------------------------------------------------

def test_stealth_js_exists():
    """Test that stealth.js file exists."""
    stealth_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "stealth.js"
    assert stealth_path.exists(), f"stealth.js not found at {stealth_path}"


def test_stealth_js_content():
    """Test that stealth.js contains expected anti-detection code."""
    stealth_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "stealth.js"
    content = stealth_path.read_text(encoding="utf-8")

    assert "navigator.webdriver" in content
    assert "Object.defineProperty" in content
    assert "navigator.plugins" in content
    assert "internal-pdf-viewer" in content
    assert "navigator.languages" in content
    assert '["en-US", "en"]' in content
    assert "__playwright" in content
    assert "delete" in content
    assert "__puppeteer_version__" in content
    assert "permissions" in content
    assert "denied" in content

    # Check for IIFE pattern
    stripped = content.strip()
    iife_close = "})();"
    has_iife_close = iife_close in content
    starts_func = "function()" in stripped[:500] or "(function" in stripped[:500]
    assert starts_func and has_iife_close, "IIFE pattern not found"

    assert "try" in content
    assert "catch" in content


def test_stealth_js_executable():
    """Test that stealth.js is syntactically valid JavaScript (basic checks)."""
    stealth_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "stealth.js"
    content = stealth_path.read_text(encoding="utf-8")

    open_paren = content.count("(")
    close_paren = content.count(")")
    assert open_paren == close_paren, \
        f"Unbalanced parentheses: Open={open_paren}, Close={close_paren}"
    open_brace = content.count("{")
    close_brace = content.count("}")
    assert open_brace == close_brace, \
        f"Unbalanced braces: Open={open_brace}, Close={close_brace}"
    open_bracket = content.count("[")
    close_bracket = content.count("]")
    assert open_bracket == close_bracket, \
        f"Unbalanced brackets: Open={open_bracket}, Close={close_bracket}"


# ---------------------------------------------------------------------------
# Prompt tests
# ---------------------------------------------------------------------------

def test_prompt_has_stealth_instructions():
    """Test that the apply prompt includes stealth instructions."""
    prompt_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "prompt.py"
    content = prompt_path.read_text(encoding="utf-8")

    assert "stealth" in content.lower() or "stealth.js" in content.lower()
    assert "navigator.webdriver" in content
    assert "browser_evaluate" in content


def test_prompt_has_delay_instructions():
    """Test that the apply prompt includes action delay instructions."""
    prompt_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "prompt.py"
    content = prompt_path.read_text(encoding="utf-8")

    assert "action delay" in content.lower() or "anti-bot" in content.lower()
    assert "browser_wait_for" in content
    assert re.search(r"browser_wait_for.*time:", content) is not None


# ---------------------------------------------------------------------------
# Launcher tests
# ---------------------------------------------------------------------------

def test_launcher_has_inter_job_delay():
    """Test that launcher.py contains inter-job delay logic."""
    launcher_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "launcher.py"
    content = launcher_path.read_text(encoding="utf-8")

    assert "import random" in content
    assert "inter_job_delay" in content
    assert "random.uniform" in content
    assert "human timing" in content.lower()
    assert "config.DEFAULTS" in content


def test_launcher_worker_loop_signature():
    """Test that worker_loop function exists with correct signature."""
    launcher_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "launcher.py"
    content = launcher_path.read_text(encoding="utf-8")

    assert "def worker_loop(" in content
    assert "worker_id" in content


# ---------------------------------------------------------------------------
# Module import tests
# ---------------------------------------------------------------------------

def test_prompt_module_imports():
    """Test that prompt.py can be imported."""
    from applypilot.apply import prompt  # noqa: F401


def test_config_module_imports():
    """Test that config.py can be imported."""
    from applypilot import config  # noqa: F401


def test_launcher_module_imports():
    """Test that launcher.py can be imported."""
    from applypilot.apply import launcher  # noqa: F401


# ---------------------------------------------------------------------------
# Delay randomness test
# ---------------------------------------------------------------------------

def test_delay_ranges_produce_values():
    """Test that delay value ranges produce sensible output."""
    from applypilot import config

    defaults = config.DEFAULTS

    action_delays = [
        random.uniform(defaults["action_delay_min"], defaults["action_delay_max"])
        for _ in range(100)
    ]
    assert all(defaults["action_delay_min"] <= d <= defaults["action_delay_max"] for d in action_delays)

    inter_delays = [
        random.uniform(defaults["inter_job_delay_min"], defaults["inter_job_delay_max"])
        for _ in range(100)
    ]
    assert all(defaults["inter_job_delay_min"] <= d <= defaults["inter_job_delay_max"] for d in inter_delays)

    assert len(set(action_delays)) > 1, "Action delays should vary"
    assert len(set(inter_delays)) > 1, "Inter-job delays should vary"


# ---------------------------------------------------------------------------
# Syntax tests
# ---------------------------------------------------------------------------

def test_prompt_py_syntax():
    """Test that prompt.py has valid Python syntax."""
    prompt_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "prompt.py"
    content = prompt_path.read_text(encoding="utf-8")
    ast.parse(content)


def test_launcher_py_syntax():
    """Test that launcher.py has valid Python syntax."""
    launcher_path = Path(__file__).parent.parent / "src" / "applypilot" / "apply" / "launcher.py"
    content = launcher_path.read_text(encoding="utf-8")
    ast.parse(content)


def test_config_py_syntax():
    """Test that config.py has valid Python syntax."""
    config_path = Path(__file__).parent.parent / "src" / "applypilot" / "config.py"
    content = config_path.read_text(encoding="utf-8")
    ast.parse(content)


# ---------------------------------------------------------------------------
# Runner (for direct execution)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])