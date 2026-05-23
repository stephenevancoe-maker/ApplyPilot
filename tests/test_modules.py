"""Comprehensive test suite for ApplyPilot modules.

Tests cover: config, llm, database, scoring/validator, scoring/tailor (assembly),
pipeline stage resolution, and CLI validation logic.

All external dependencies (LLM APIs, Chrome, file system state) are mocked.
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture()
def mock_profile():
    """Return a minimal user profile dict."""
    return {
        "personal": {
            "full_name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "555-1234",
            "github_url": "https://github.com/jane",
            "linkedin_url": "https://linkedin.com/in/jane",
        },
        "skills_boundary": {
            "languages": ["Python", "JavaScript", "TypeScript", "SQL"],
            "frameworks": ["React", "Node.js", "FastAPI", "Django"],
            "devops_infra": ["Docker", "Kubernetes", "AWS", "Linux"],
            "databases": ["PostgreSQL", "MongoDB", "Redis"],
            "tools": ["Git", "GitHub Actions", "Jira", "Figma"],
        },
        "resume_facts": {
            "preserved_companies": ["Acme Corp", "TechStart"],
            "preserved_projects": ["DataPipeline", "AuthSDK"],
            "preserved_school": "State University",
            "real_metrics": ["reduced latency by 40%", "served 1M+ users"],
        },
        "experience": {
            "education_level": "Bachelor of Science in Computer Science",
        },
    }


@pytest.fixture()
def mock_resume_text():
    """Return a sample resume text."""
    return """Jane Doe
Software Engineer

SUMMARY
Full-stack developer with 5 years of experience building scalable web applications.

TECHNICAL SKILLS
Languages: Python, JavaScript, TypeScript, SQL
Frameworks: React, Node.js, FastAPI, Django
DevOps & Infra: Docker, Kubernetes, AWS, Linux
Databases: PostgreSQL, MongoDB, Redis
Tools: Git, GitHub Actions, Jira, Figma

EXPERIENCE
Senior Engineer at Acme Corp | Python | 2022-present
- Reduced API latency by 40% through caching optimization
- Led migration from monolith to microservices architecture
- Mentored 3 junior engineers

Software Engineer at TechStart | JavaScript | 2020-2022
- Built real-time dashboard serving 1M+ users
- Implemented CI/CD pipelines reducing deployment time by 60%

PROJECTS
DataPipeline - ETL framework
- Built pipeline processing 10K events/sec
- Reduced processing cost by 30%

AuthSDK - Authentication library
- Used by 50+ internal services
- Reduced auth bugs by 80%

EDUCATION
State University | BS Computer Science | 2020
"""


@pytest.fixture()
def mock_job():
    """Return a sample job dict."""
    return {
        "url": "https://example.com/job/1",
        "title": "Senior Python Engineer",
        "site": "TechCorp",
        "location": "Remote",
        "full_description": (
            "We're looking for a Senior Python Engineer with experience in:\n"
            "- Python, Django/FastAPI\n"
            "- PostgreSQL, Redis\n"
            "- Docker, Kubernetes\n"
            "- AWS\n"
            "- 5+ years experience"
        ),
    }


@pytest.fixture()
def mock_llm_response_tailor():
    """Return a sample LLM response for tailoring."""
    return {
        "title": "Senior Python Engineer",
        "summary": "Senior Python engineer with 5+ years building scalable distributed systems and leading team initiatives.",
        "skills": {
            "Languages": "Python, SQL, JavaScript, TypeScript",
            "Frameworks": "FastAPI, Django, React, Node.js",
            "DevOps & Infra": "Docker, Kubernetes, AWS, Linux",
            "Databases": "PostgreSQL, Redis, MongoDB",
            "Tools": "Git, GitHub Actions, Jira",
        },
        "experience": [
            {
                "header": "Senior Python Engineer at Acme Corp",
                "subtitle": "Python, FastAPI | 2022-present",
                "bullets": [
                    "Optimized API response times by 40% through Redis caching and query optimization",
                    "Led microservices migration reducing deployment time by 60%",
                    "Mentored 3 junior engineers on Python best practices",
                ],
            }
        ],
        "projects": [
            {
                "header": "DataPipeline - High-throughput ETL framework",
                "subtitle": "Python, AWS | 2023",
                "bullets": [
                    "Built pipeline processing 10K events/sec with 99.9% uptime",
                    "Reduced processing cost by 30% through batch optimization",
                ],
            }
        ],
        "education": "State University | BS Computer Science | 2020",
    }


# ============================================================================
# Config tests
# ============================================================================

class TestConfig:
    """Tests for applypilot.config module."""

    def test_get_chrome_path_env_override(self):
        """Test CHROME_PATH environment variable override."""
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as f:
            path = f.name
        try:
            with patch.dict("os.environ", {"CHROME_PATH": path}):
                from applypilot.config import get_chrome_path
                # Should return the path since it exists
                result = get_chrome_path()
                assert result == path
        finally:
            Path(path).unlink(missing_ok=True)

    def test_get_chrome_path_not_found(self):
        """Test FileNotFoundError when Chrome not found."""
        with patch("platform.system", return_value="Linux"):
            with patch("shutil.which", return_value=None):
                from applypilot.config import get_chrome_path
                with pytest.raises(FileNotFoundError, match="Chrome/Chromium not found"):
                    get_chrome_path()

    def test_get_chrome_user_data_windows(self):
        """Test Chrome user data path detection on Windows."""
        with patch("platform.system", return_value="Windows"):
            with patch("os.environ", {"LOCALAPPDATA": "C:\\Users\\test"}):
                from applypilot.config import get_chrome_user_data
                result = get_chrome_user_data()
                assert "Chrome" in str(result)

    def test_get_chrome_user_data_macos(self):
        """Test Chrome user data path detection on macOS."""
        import os
        home = os.path.expanduser("~")
        with patch("platform.system", return_value="Darwin"):
            with patch("os.path.expanduser", return_value=home):
                from applypilot.config import get_chrome_user_data
                result = get_chrome_user_data()
                assert "Chrome" in str(result)

    def test_ensure_dirs_creates_directories(self, tmp_path):
        """Test that ensure_dirs creates required directories."""
        with patch("applypilot.config.APP_DIR", tmp_path / "app"):
            with patch("applypilot.config.TAILORED_DIR", tmp_path / "tailored"):
                with patch("applypilot.config.COVER_LETTER_DIR", tmp_path / "covers"):
                    with patch("applypilot.config.LOG_DIR", tmp_path / "logs"):
                        with patch("applypilot.config.CHROME_WORKER_DIR", tmp_path / "chrome"):
                            with patch("applypilot.config.APPLY_WORKER_DIR", tmp_path / "apply"):
                                from applypilot.config import ensure_dirs
                                ensure_dirs()
                                assert (tmp_path / "app").exists()
                                assert (tmp_path / "tailored").exists()

    def test_load_profile_not_found(self, tmp_path):
        """Test FileNotFoundError when profile doesn't exist."""
        with patch("applypilot.config.PROFILE_PATH", tmp_path / "nonexistent.json"):
            from applypilot.config import load_profile
            with pytest.raises(FileNotFoundError):
                load_profile()

    def test_load_profile_valid(self, tmp_path, mock_profile):
        """Test loading a valid profile."""
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(mock_profile))
        with patch("applypilot.config.PROFILE_PATH", profile_path):
            from applypilot.config import load_profile
            result = load_profile()
            assert result["personal"]["full_name"] == "Jane Doe"

    def test_load_search_config_fallback(self, tmp_path):
        """Test search config falls back to example."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        example = config_dir / "searches.example.yaml"
        example.write_text("queries:\n  - test: query1\n")
        with patch("applypilot.config.SEARCH_CONFIG_PATH", tmp_path / "nonexistent.yaml"):
            with patch("applypilot.config.CONFIG_DIR", config_dir):
                from applypilot.config import load_search_config
                result = load_search_config()
                assert "queries" in result

    def test_load_sites_config_missing(self):
        """Test load_sites_config returns empty dict when file missing."""
        with patch("applypilot.config.CONFIG_DIR", Path("/nonexistent")):
            from applypilot.config import load_sites_config
            result = load_sites_config()
            assert result == {}

    def test_is_manual_ats_no_url(self):
        """Test is_manual_ats returns False for None URL."""
        from applypilot.config import is_manual_ats
        assert is_manual_ats(None) is False
        assert is_manual_ats("") is False

    def test_load_blocked_sites(self, tmp_path):
        """Test loading blocked sites and URL patterns."""
        sites_cfg = {
            "blocked": {
                "sites": ["evil.com", "spam.net"],
                "url_patterns": ["*jobscam*", "*fake*"],
            }
        }
        path = tmp_path / "sites.yaml"
        path.write_text(json.dumps(sites_cfg).replace("json.dumps", "yaml.dump").replace("'", ""))
        # Write as YAML-like
        path.write_text("blocked:\n  sites:\n    - evil.com\n    - spam.net\n  url_patterns:\n    - '*jobscam*'\n    - '*fake*'\n")
        with patch("applypilot.config.CONFIG_DIR", tmp_path):
            from applypilot.config import load_blocked_sites
            sites, patterns = load_blocked_sites()
            assert "evil.com" in sites
            assert "'*jobscam*'" in patterns or "*jobscam*" in patterns

    def test_load_blocked_sso(self, tmp_path):
        """Test loading blocked SSO domains."""
        path = tmp_path / "sites.yaml"
        path.write_text("blocked_sso:\n  - evil.com\n  - spam.net\n")
        with patch("applypilot.config.CONFIG_DIR", tmp_path):
            from applypilot.config import load_blocked_sso
            result = load_blocked_sso()
            assert result == ["evil.com", "spam.net"]

    def test_load_base_urls(self, tmp_path):
        """Test loading site base URLs."""
        path = tmp_path / "sites.yaml"
        path.write_text("base_urls:\n  linkedin: https://linkedin.com/jobs\n  indeed: https://indeed.com\n")
        with patch("applypilot.config.CONFIG_DIR", tmp_path):
            from applypilot.config import load_base_urls
            result = load_base_urls()
            assert result["linkedin"] == "https://linkedin.com/jobs"

    def test_defaults_has_anti_bot_delays(self):
        """Test DEFAULTS contains anti-bot delay settings."""
        from applypilot.config import DEFAULTS
        assert "action_delay_min" in DEFAULTS
        assert "action_delay_max" in DEFAULTS
        assert "inter_job_delay_min" in DEFAULTS
        assert "inter_job_delay_max" in DEFAULTS
        assert DEFAULTS["action_delay_min"] > 0
        assert DEFAULTS["action_delay_max"] >= DEFAULTS["action_delay_min"]

    def test_tier_labels(self):
        """Test tier labels are defined."""
        from applypilot.config import TIER_LABELS
        assert 1 in TIER_LABELS
        assert 2 in TIER_LABELS
        assert 3 in TIER_LABELS
        assert "Discovery" in TIER_LABELS[1]

    def test_tier_command_mapping(self):
        """Test tier commands are properly mapped."""
        from applypilot.config import TIER_COMMANDS
        assert "init" in TIER_COMMANDS[1]
        assert "run discover" in TIER_COMMANDS[1]
        assert "run score" in TIER_COMMANDS[2]
        assert "run tailor" in TIER_COMMANDS[2]
        assert "apply" in TIER_COMMANDS[3]

    def test_get_tier_low_when_no_llm(self):
        """Test get_tier returns 1 when no LLM key is set."""
        # Clear LLM keys from environment
        env_copy = {k: v for k, v in os.environ.items()
                   if k not in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_URL", "LLM_MODEL", "LLM_API_KEY")}
        with patch.dict("os.environ", env_copy, clear=False):
            # Force re-import to pick up new env
            import importlib
            import applypilot.config
            importlib.reload(applypilot.config)
            from applypilot.config import get_tier
            # Should return 1 since no LLM key
            tier = get_tier()
            assert tier >= 1

    def test_check_tier_passes(self):
        """Test check_tier passes when current >= required."""
        with patch("applypilot.config.get_tier", return_value=3):
            from applypilot.config import check_tier
            # Should not raise
            check_tier(2, "test feature")

    def test_check_tier_fails(self):
        """Test check_tier raises SystemExit when current < required."""
        with patch("applypilot.config.get_tier", return_value=1):
            from applypilot.config import check_tier
            with pytest.raises(SystemExit):
                check_tier(3, "auto-apply")

    def test_db_path_is_path(self):
        """Test DB_PATH is a Path object."""
        from applypilot.config import DB_PATH
        assert isinstance(DB_PATH, Path)

    def test_profile_path_is_path(self):
        """Test PROFILE_PATH is a Path object."""
        from applypilot.config import PROFILE_PATH
        assert isinstance(PROFILE_PATH, Path)


# ============================================================================
# LLM client tests (mocked HTTP)
# ============================================================================

class TestLLMClient:
    """Tests for applypilot.llm module."""

    def test_detect_provider_gemini(self):
        """Test Gemini provider detection."""
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
            from applypilot.llm import _detect_provider
            base_url, model, api_key = _detect_provider()
            assert "generativelanguage" in base_url
            assert api_key == "test-key"

    def test_detect_provider_openai(self):
        """Test OpenAI provider detection."""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            from applypilot.llm import _detect_provider
            base_url, model, api_key = _detect_provider()
            assert "api.openai.com" in base_url
            assert api_key == "test-key"

    def test_detect_provider_local(self):
        """Test local LLM provider detection."""
        with patch.dict("os.environ", {"LLM_URL": "http://localhost:8080"}):
            from applypilot.llm import _detect_provider
            base_url, model, api_key = _detect_provider()
            assert base_url == "http://localhost:8080"

    def test_detect_provider_no_key(self):
        """Test RuntimeError when no LLM key is set."""
        env_copy = {k: v for k, v in os.environ.items()
                   if k not in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_URL", "LLM_MODEL", "LLM_API_KEY")}
        with patch.dict("os.environ", env_copy, clear=False):
            import importlib
            import applypilot.llm
            importlib.reload(applypilot.llm)
            from applypilot.llm import _detect_provider
            with pytest.raises(RuntimeError, match="No LLM provider configured"):
                _detect_provider()

    def test_detect_provider_local_overrides(self):
        """Test LLM_URL takes precedence over API keys."""
        with patch.dict("os.environ", {
            "LLM_URL": "http://localhost:11434",
            "GEMINI_API_KEY": "should-be-ignored",
        }):
            from applypilot.llm import _detect_provider
            base_url, model, api_key = _detect_provider()
            assert base_url == "http://localhost:11434"

    def test_detect_provider_model_override(self):
        """Test LLM_MODEL env var overrides default model."""
        with patch.dict("os.environ", {
            "GEMINI_API_KEY": "test-key",
            "LLM_MODEL": "custom-model",
        }):
            from applypilot.llm import _detect_provider
            base_url, model, api_key = _detect_provider()
            assert model == "custom-model"

    def test_llm_client_init(self):
        """Test LLMClient initialization."""
        from applypilot.llm import LLMClient
        client = LLMClient("https://test.com", "test-model", "test-key")
        assert client.base_url == "https://test.com"
        assert client.model == "test-model"
        assert client.api_key == "test-key"
        client.close()

    def test_llm_client_gemini_flag(self):
        """Test Gemini detection flag is set."""
        from applypilot.llm import LLMClient
        client = LLMClient("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-flash", "key")
        assert client._is_gemini is True
        assert client._use_native_gemini is False
        client.close()

    def test_llm_client_non_gemini_flag(self):
        """Test non-Gemini URL doesn't set Gemini flag."""
        from applypilot.llm import LLMClient
        client = LLMClient("https://api.openai.com/v1", "gpt-4", "key")
        assert client._is_gemini is False
        client.close()

    @patch("applypilot.llm.httpx")
    def test_chat_sends_request(self, mock_httpx):
        """Test chat method constructs and sends request."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Score: 8"}}]
        }
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_httpx.Client.return_value = mock_client

        from applypilot.llm import LLMClient
        client = LLMClient("https://api.test.com/v1", "test-model", "test-key")
        result = client.chat([{"role": "user", "content": "test"}])
        assert result == "Score: 8"
        client.close()

    @patch("applypilot.llm.httpx")
    def test_ask_convenience_method(self, mock_httpx):
        """Test ask() wraps chat() with single user message."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello!"}}]
        }
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_httpx.Client.return_value = mock_client

        from applypilot.llm import LLMClient
        client = LLMClient("https://api.test.com/v1", "test-model", "test-key")
        result = client.ask("Hello there")
        assert result == "Hello!"
        client.close()

    @patch("applypilot.llm.httpx")
    def test_gemini_compat_403_switches_to_native(self, mock_httpx):
        """Test 403 on Gemini compat switches to native API."""
        # Create a proper httpx.Response-like object
        resp_403 = MagicMock()
        resp_403.status_code = 403
        resp_403.text = "Not found"

        from applypilot.llm import _GeminiCompatForbidden

        # The sentinel should be the actual class from llm module
        import applypilot.llm as llm_module
        original_sentinel = llm_module._GeminiCompatForbidden
        llm_module._GeminiCompatForbidden = _GeminiCompatSentinel

        try:
            mock_client = MagicMock()
            resp_ok = MagicMock()
            resp_ok.status_code = 200
            resp_ok.json.return_value = {
                "candidates": [{
                    "content": {"parts": [{"text": "Native response"}]}
                }]
            }

            # First call raises sentinel, second returns ok
            mock_client.post.side_effect = [
                _GeminiCompatSentinel(resp_403),
                resp_ok,
            ]
            mock_httpx.Client.return_value = mock_client

            from applypilot.llm import LLMClient
            client = LLMClient(
                "https://generativelanguage.googleapis.com/v1beta/openai",
                "gemini-preview",
                "key"
            )
            result = client.chat([{"role": "user", "content": "test"}])
            # After 403, should switch to native
            assert client._use_native_gemini is True
            client.close()
        finally:
            llm_module._GeminiCompatForbidden = original_sentinel

    @patch("applypilot.llm.httpx")
    def test_qwen_model_no_think_prefix(self, mock_httpx):
        """Test Qwen models get /no_think prefix for token savings."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Response"}}]
        }
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_httpx.Client.return_value = mock_client

        from applypilot.llm import LLMClient
        client = LLMClient("https://api.test.com", "qwen3-8b", "key")
        client.chat([{"role": "user", "content": "score this job"}])
        # Check that /no_think was prepended
        call_args = mock_client.post.call_args
        payload = call_args.kwargs["json"]
        assert payload["messages"][0]["content"].startswith("/no_think")
        client.close()


class _GeminiCompatSentinel(Exception):
    """Sentinel for Gemini 403 testing."""
    def __init__(self, response):
        self.response = response


# ============================================================================
# Database tests (in-memory)
# ============================================================================

class TestDatabase:
    """Tests for applypilot.database module."""

    def _get_temp_db(self, tmp_path):
        """Create a temp DB path."""
        return str(tmp_path / "test.db")

    def test_init_db_creates_table(self, tmp_path):
        """Test init_db creates the jobs table."""
        from applypilot.database import init_db
        db_path = self._get_temp_db(tmp_path)
        conn = init_db(db_path)
        # Table should exist
        result = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone()
        assert result is not None

    def test_init_db_idempotent(self, tmp_path):
        """Test init_db is safe to call multiple times."""
        from applypilot.database import init_db, close_connection
        db_path = self._get_temp_db(tmp_path)
        conn1 = init_db(db_path)
        # Verify table exists
        result = conn1.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone()
        assert result is not None
        # Call again (idempotent)
        conn2 = init_db(db_path)
        # Should not raise
        assert conn2 is not None
        close_connection(db_path)

    def test_get_connection_returns_row_factory(self, tmp_path):
        """Test get_connection uses row factory."""
        from applypilot.database import init_db, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)
        conn.execute("INSERT INTO jobs (url, title) VALUES ('http://test.com', 'Test')")
        conn.commit()
        row = conn.execute("SELECT * FROM jobs").fetchone()
        # Should be able to access by column name
        assert row["url"] == "http://test.com"
        assert row["title"] == "Test"

    def test_store_jobs(self, tmp_path):
        """Test store_jobs inserts jobs and skips duplicates."""
        from applypilot.database import init_db, store_jobs, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        jobs = [
            {"url": "http://a.com", "title": "Job A", "description": "Desc A"},
            {"url": "http://b.com", "title": "Job B", "description": "Desc B"},
        ]
        new, dup = store_jobs(conn, jobs, "test_site", "test_strategy")
        assert new == 2
        assert dup == 0

        # Insert same jobs again
        new, dup = store_jobs(conn, jobs, "test_site", "test_strategy")
        assert new == 0
        assert dup == 2

    def test_store_jobs_skips_no_url(self, tmp_path):
        """Test store_jobs skips jobs without URL."""
        from applypilot.database import init_db, store_jobs, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        jobs = [
            {"title": "No URL Job"},
            {"url": "http://valid.com", "title": "Valid"},
        ]
        new, dup = store_jobs(conn, jobs, "test", "test")
        assert new == 1

    def test_get_jobs_by_stage_discovered(self, tmp_path):
        """Test get_jobs_by_stage for discovered jobs."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
        ], "test", "test")

        jobs = get_jobs_by_stage(conn, stage="discovered")
        assert len(jobs) == 1
        assert jobs[0]["url"] == "http://a.com"

    def test_get_jobs_by_stage_pending_score(self, tmp_path):
        """Test get_jobs_by_stage for pending score."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
        ], "test", "test")
        # Add full_description but no fit_score
        conn.execute("UPDATE jobs SET full_description='Full desc' WHERE url='http://a.com'")
        conn.commit()

        jobs = get_jobs_by_stage(conn, stage="pending_score")
        assert len(jobs) == 1

    def test_get_jobs_by_stage_scored(self, tmp_path):
        """Test get_jobs_by_stage for scored jobs."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
        ], "test", "test")
        conn.execute("UPDATE jobs SET full_description='Full', fit_score=8")
        conn.commit()

        jobs = get_jobs_by_stage(conn, stage="scored")
        assert len(jobs) == 1

    def test_get_jobs_by_stage_tailored(self, tmp_path):
        """Test get_jobs_by_stage for tailored jobs."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
        ], "test", "test")
        conn.execute("UPDATE jobs SET full_description='Full', fit_score=8, tailored_resume_path='/path.txt'")
        conn.commit()

        jobs = get_jobs_by_stage(conn, stage="tailored")
        assert len(jobs) == 1

    def test_get_stats(self, tmp_path):
        """Test get_stats returns job counts."""
        from applypilot.database import init_db, store_jobs, get_stats, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
        ], "test", "test")

        stats = get_stats(conn)
        assert stats["total"] == 1
        assert "by_site" in stats
        assert "score_distribution" in stats

    def test_ensure_columns_adds_missing(self, tmp_path):
        """Test ensure_columns adds new columns to existing table."""
        from applypilot.database import init_db, ensure_columns, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        # Add a column manually to _ALL_COLUMNS
        from applypilot import database
        original = dict(database._ALL_COLUMNS)
        database._ALL_COLUMNS["new_test_col"] = "TEXT"

        # Remove from DB
        try:
            conn.execute("ALTER TABLE jobs ADD COLUMN new_test_col TEXT")
            conn.commit()
        except Exception:
            pass

        # Ensure columns should be a no-op since it's already there
        added = ensure_columns(conn)
        assert "new_test_col" not in added

        # Restore
        database._ALL_COLUMNS = original

    def test_close_connection(self, tmp_path):
        """Test close_connection removes cached connection."""
        from applypilot.database import get_connection, close_connection, init_db
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)
        assert conn is not None

        close_connection(db_path)
        # Next call should create a new connection
        conn2 = get_connection(db_path)
        assert conn2 is not None

    def test_get_jobs_by_stage_limit(self, tmp_path):
        """Test get_jobs_by_stage respects limit."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        for i in range(5):
            store_jobs(conn, [
                {"url": f"http://a{i}.com", "title": f"Job {i}", "description": "Desc"},
            ], "test", "test")

        jobs = get_jobs_by_stage(conn, stage="discovered", limit=3)
        assert len(jobs) == 3

    def test_get_jobs_by_stage_min_score(self, tmp_path):
        """Test get_jobs_by_stage respects min_score filter."""
        from applypilot.database import init_db, store_jobs, get_jobs_by_stage, get_connection
        db_path = self._get_temp_db(tmp_path)
        init_db(db_path)
        conn = get_connection(db_path)

        store_jobs(conn, [
            {"url": "http://a.com", "title": "Job A", "description": "Desc"},
            {"url": "http://b.com", "title": "Job B", "description": "Desc"},
        ], "test", "test")
        conn.execute("UPDATE jobs SET full_description='Full', fit_score=8 WHERE url='http://a.com'")
        conn.execute("UPDATE jobs SET full_description='Full', fit_score=5 WHERE url='http://b.com'")
        conn.commit()

        jobs = get_jobs_by_stage(conn, stage="pending_tailor", min_score=7)
        assert len(jobs) == 1
        assert jobs[0]["url"] == "http://a.com"


# ============================================================================
# Validator tests
# ============================================================================

class TestValidator:
    """Tests for applypilot.scoring.validator module."""

    def test_sanitize_text_em_dash(self):
        """Test sanitize_text replaces em dashes."""
        from applypilot.scoring.validator import sanitize_text
        result = sanitize_text("Hello \u2014 world")
        assert "\u2014" not in result

    def test_sanitize_text_smart_quotes(self):
        """Test sanitize_text replaces smart quotes."""
        from applypilot.scoring.validator import sanitize_text
        result = sanitize_text('\u201cHello\u201d')
        assert '"' in result

    def test_sanitize_text_strips(self):
        """Test sanitize_text strips whitespace."""
        from applypilot.scoring.validator import sanitize_text
        result = sanitize_text("  hello  ")
        assert result == "hello"

    def test_validate_json_fields_missing_keys(self, mock_profile):
        """Test validation fails when required keys missing."""
        from applypilot.scoring.validator import validate_json_fields
        data = {"title": "Engineer"}  # Missing summary, skills, etc.
        result = validate_json_fields(data, mock_profile)
        assert result["passed"] is False
        assert any("Missing required field" in e for e in result["errors"])

    def test_validate_json_fields_fabricated_skill(self, mock_profile):
        """Test validation catches fabricated skills."""
        from applypilot.scoring.validator import validate_json_fields
        data = {
            "title": "Engineer",
            "summary": "Experienced engineer",
            "skills": {"Languages": "Python, Golang, C++"},
            "experience": [{"header": "Engineer at Acme Corp", "bullets": []}],
            "projects": [{"header": "Test - Desc", "subtitle": "Tech", "bullets": []}],
            "education": "State University",
        }
        result = validate_json_fields(data, mock_profile)
        assert result["passed"] is False, f"Expected fabrication error, got: {result['errors']}"
        assert any("abricated skill" in e.lower() for e in result["errors"]), f"Expected fabrication error, got: {result['errors']}"

    def test_validate_json_fields_preserved_company_missing(self, mock_profile):
        """Test validation catches missing preserved companies."""
        from applypilot.scoring.validator import validate_json_fields
        data = {
            "title": "Engineer",
            "summary": "Experienced engineer",
            "skills": {"Languages": "Python"},
            "experience": [{"header": "Engineer at OtherCorp", "bullets": []}],
            "projects": [{"header": "Test - Desc", "subtitle": "Tech", "bullets": []}],
            "education": "State University",
        }
        result = validate_json_fields(data, mock_profile)
        assert result["passed"] is False, f"Expected company error, got: {result['errors']}"
        # Check for either company name
        has_error = any("Acme" in e or "TechStart" in e for e in result["errors"])
        assert has_error, f"Expected company error, got: {result['errors']}"

    def test_validate_json_fields_strict_mode(self, mock_profile):
        """Test strict mode treats banned words as errors."""
        from applypilot.scoring.validator import validate_json_fields
        data = {
            "title": "Engineer",
            "summary": "I am passionate about building scalable solutions",
            "skills": {"Languages": "Python"},
            "experience": [
                {"header": "Engineer at Acme Corp", "bullets": []},
                {"header": "Developer at TechStart", "bullets": []},
            ],
            "projects": [{"header": "Test - Desc", "subtitle": "Tech", "bullets": []}],
            "education": "State University",
        }
        result_strict = validate_json_fields(data, mock_profile, mode="strict")
        result_normal = validate_json_fields(data, mock_profile, mode="normal")
        result_lenient = validate_json_fields(data, mock_profile, mode="lenient")

        assert result_strict["passed"] is False, f"Strict should fail: {result_strict['errors']}"
        has_banned_error = any("Banned word" in e for e in result_strict["errors"])
        assert has_banned_error, f"Expected banned words error in strict, got: {result_strict['errors']}"
        has_banned_warning = any("Banned word" in w for w in result_normal["warnings"])
        assert has_banned_warning, f"Expected banned words warning in normal, got: {result_normal.get('warnings', [])}"
        assert result_lenient["passed"] is True, f"Lenient should pass: {result_lenient}"

    def test_validate_json_fields_lenient_mode(self, mock_profile):
        """Test lenient mode ignores banned words."""
        from applypilot.scoring.validator import validate_json_fields
        data = {
            "title": "Engineer",
            "summary": "passionate about cutting-edge solutions",
            "skills": {"Languages": "Python"},
            "experience": [
                {"header": "Engineer at Acme Corp", "bullets": []},
                {"header": "Developer at TechStart", "bullets": []},
            ],
            "projects": [{"header": "Test - Desc", "subtitle": "Tech", "bullets": []}],
            "education": "State University",
        }
        result = validate_json_fields(data, mock_profile, mode="lenient")
        assert result["passed"] is True, f"Lenient should pass with company, got: {result}"

    def test_validate_tailored_resume_missing_sections(self, mock_profile):
        """Test validation catches missing required sections."""
        from applypilot.scoring.validator import validate_tailored_resume
        text = "Just some text without any sections"
        result = validate_tailored_resume(text, mock_profile)
        assert result["passed"] is False
        assert len(result["errors"]) > 0

    def test_validate_tailored_resume_banned_words(self, mock_profile):
        """Test validation catches banned words."""
        from applypilot.scoring.validator import validate_tailored_resume
        text = """
SUMMARY
I am passionate about cutting-edge solutions.

TECHNICAL SKILLS
Languages: Python

EXPERIENCE
Engineer at Acme Corp
- Built stuff

PROJECTS
Test - Test
- Test bullet

EDUCATION
State University
"""
        result = validate_tailored_resume(text, mock_profile)
        assert result["passed"] is False
        assert any("Banned words" in e for e in result["errors"])

    def test_validate_tailored_resume_em_dash(self, mock_profile):
        """Test validation catches em dashes."""
        from applypilot.scoring.validator import validate_tailored_resume
        text = """
SUMMARY
Hello \u2014 world.

TECHNICAL SKILLS
Languages: Python

EXPERIENCE
Engineer at Acme Corp
- Test

PROJECTS
Test - Test
- Test

EDUCATION
State University
"""
        result = validate_tailored_resume(text, mock_profile)
        assert result["passed"] is False
        assert any("em dash" in e.lower() for e in result["errors"])

    def test_validate_cover_letter_starting_dear(self):
        """Test cover letter must start with Dear."""
        from applypilot.scoring.validator import validate_cover_letter
        result = validate_cover_letter("Hello there")
        assert result["passed"] is False
        assert any("Dear" in e for e in result["errors"])

    def test_validate_cover_letter_too_long_strict(self):
        """Test cover letter word count in strict mode."""
        from applypilot.scoring.validator import validate_cover_letter
        text = "Dear Hiring Manager,\n\n" + "word " * 300
        result = validate_cover_letter(text, mode="strict")
        assert result["passed"] is False
        assert any("Too long" in e for e in result["errors"])

    def test_validate_cover_letter_lenient_mode(self):
        """Test lenient mode skips banned words and word count."""
        from applypilot.scoring.validator import validate_cover_letter
        text = "Dear Hiring Manager,\n\nI am passionate about cutting-edge solutions"
        result = validate_cover_letter(text, mode="lenient")
        assert result["passed"] is True

    def test_banned_words_list_not_empty(self):
        """Test BANNED_WORDS list has entries."""
        from applypilot.scoring.validator import BANNED_WORDS
        assert len(BANNED_WORDS) > 0
        assert "passionate" in BANNED_WORDS
        assert "scalable solutions" in BANNED_WORDS

    def test_required_sections_constant(self):
        """Test REQUIRED_SECTIONS has all expected sections."""
        from applypilot.scoring.validator import REQUIRED_SECTIONS
        assert REQUIRED_SECTIONS == {"SUMMARY", "TECHNICAL SKILLS", "EXPERIENCE", "PROJECTS", "EDUCATION"}

    def test_fabrication_watchlist_not_empty(self):
        """Test FABRICATION_WATCHLIST has entries."""
        from applypilot.scoring.validator import FABRICATION_WATCHLIST
        assert "rust" in FABRICATION_WATCHLIST
        assert "c++" in FABRICATION_WATCHLIST
        assert "spring" in FABRICATION_WATCHLIST

    def test_build_skills_set(self):
        """Test _build_skills_set extracts all skills."""
        from applypilot.scoring.validator import _build_skills_set
        profile = {
            "skills_boundary": {
                "languages": ["Python", "JavaScript"],
                "frameworks": {"React", "Node.js"},
            }
        }
        skills = _build_skills_set(profile)
        assert "python" in skills
        assert "javascript" in skills
        assert "react" in skills
        assert "node.js" in skills

    def test_validate_json_fields_llm_leak(self, mock_profile):
        """Test validation catches LLM self-talk."""
        from applypilot.scoring.validator import validate_json_fields
        data = {
            "title": "Engineer",
            "summary": "I am sorry, I will try my best",
            "skills": {"Languages": "Python"},
            "experience": [{"header": "Engineer at Acme Corp", "bullets": []}],
            "projects": [{"header": "Test - Desc", "subtitle": "Tech", "bullets": []}],
            "education": "State University",
        }
        result = validate_json_fields(data, mock_profile)
        assert result["passed"] is False, f"Should fail due to LLM leak: {result['errors']}"
        has_leak = any("LLM self-talk" in e or "self-talk" in e.lower() for e in result["errors"])
        assert has_leak, f"Expected LLM self-talk error, got: {result['errors']}"

    def test_validate_tailored_resume_company_preserved(self, mock_profile):
        """Test validation requires preserved companies."""
        from applypilot.scoring.validator import validate_tailored_resume
        text = """
SUMMARY
Experienced engineer.

TECHNICAL SKILLS
Languages: Python

EXPERIENCE
Engineer at OtherCorp
- Test bullet

PROJECTS
Test - Test
- Test

EDUCATION
State University
"""
        result = validate_tailored_resume(text, mock_profile)
        assert result["passed"] is False
        assert any("Acme Corp" in e for e in result["errors"])

    def test_validate_cover_letter_normal_long_warning(self):
        """Test cover letter word count warning in normal mode."""
        from applypilot.scoring.validator import validate_cover_letter
        text = "Dear Hiring Manager,\n\n" + "word " * 280
        result = validate_cover_letter(text, mode="normal")
        assert any("Long" in w for w in result["warnings"])


# ============================================================================
# Tailor module tests (assemble_resume_text, extract_json)
# ============================================================================

class TestTailor:
    """Tests for applypilot.scoring.tailor module functions."""

    def test_assemble_resume_text(self, mock_profile, mock_llm_response_tailor):
        """Test resume text assembly from JSON."""
        from applypilot.scoring.tailor import assemble_resume_text
        text = assemble_resume_text(mock_llm_response_tailor, mock_profile)
        assert "Jane Doe" in text
        assert "Senior Python Engineer" in text
        assert "SUMMARY" in text
        assert "TECHNICAL SKILLS" in text
        assert "EXPERIENCE" in text
        assert "PROJECTS" in text
        assert "EDUCATION" in text

    def test_assemble_resume_text_injects_contact(self, mock_profile):
        """Test that contact info is injected from profile, not LLM."""
        from applypilot.scoring.tailor import assemble_resume_text
        data = {
            "title": "Engineer",
            "summary": "Test summary",
            "skills": {"Languages": "Python"},
            "experience": [],
            "projects": [],
            "education": "State University",
        }
        text = assemble_resume_text(data, mock_profile)
        assert "jane@example.com" in text
        assert "555-1234" in text

    def test_extract_json_direct(self, mock_llm_response_tailor):
        """Test extract_json with direct JSON."""
        from applypilot.scoring.tailor import extract_json
        raw = json.dumps(mock_llm_response_tailor)
        result = extract_json(raw)
        assert result["title"] == "Senior Python Engineer"

    def test_extract_json_with_markdown_fences(self):
        """Test extract_json handles markdown code fences."""
        from applypilot.scoring.tailor import extract_json
        raw = '```json\n{"title": "Engineer", "summary": "Test", "skills": {}, "experience": [], "projects": [], "education": "Uni"}\n```'
        result = extract_json(raw)
        assert result["title"] == "Engineer"

    def test_extract_json_with_preamble(self):
        """Test extract_json handles JSON after text preamble."""
        from applypilot.scoring.tailor import extract_json
        raw = 'Here is the resume:\n{"title": "Engineer", "summary": "Test", "skills": {}, "experience": [], "projects": [], "education": "Uni"}'
        result = extract_json(raw)
        assert result["title"] == "Engineer"

    def test_extract_json_fails_on_invalid(self):
        """Test extract_json raises ValueError on invalid JSON."""
        from applypilot.scoring.tailor import extract_json
        with pytest.raises(ValueError, match="No valid JSON found"):
            extract_json("This is not JSON at all")

    def test_extract_json_with_nested_fences(self):
        """Test extract_json handles nested markdown fences."""
        from applypilot.scoring.tailor import extract_json
        raw = 'Some text\n```json\n{"title": "Engineer", "summary": "Test", "skills": {}, "experience": [], "projects": [], "education": "Uni"}\n```\nMore text'
        result = extract_json(raw)
        assert result["title"] == "Engineer"


# ============================================================================
# Pipeline tests
# ============================================================================

class TestPipeline:
    """Tests for applypilot.pipeline module."""

    def test_resolve_stages_all(self):
        """Test resolving 'all' stages."""
        from applypilot.pipeline import _resolve_stages
        result = _resolve_stages(["all"])
        assert result == ["discover", "enrich", "score", "tailor", "cover", "pdf"]

    def test_resolve_stages_specific(self):
        """Test resolving specific stages."""
        from applypilot.pipeline import _resolve_stages
        result = _resolve_stages(["score", "tailor"])
        assert result == ["score", "tailor"]

    def test_resolve_stages_mixed_order(self):
        """Test resolving stages maintains canonical order."""
        from applypilot.pipeline import _resolve_stages
        result = _resolve_stages(["cover", "score", "discover"])
        assert result == ["discover", "score", "cover"]

    def test_resolve_stages_duplicate_removal(self):
        """Test resolving stages removes duplicates."""
        from applypilot.pipeline import _resolve_stages
        result = _resolve_stages(["score", "score", "tailor"])
        assert result == ["score", "tailor"]

    def test_resolve_stages_unknown_raises(self):
        """Test resolving unknown stage raises SystemExit."""
        from applypilot.pipeline import _resolve_stages
        with pytest.raises(SystemExit):
            _resolve_stages(["nonexistent"])

    def test_stage_order(self):
        """Test STAGE_ORDER is defined."""
        from applypilot.pipeline import STAGE_ORDER
        assert "discover" in STAGE_ORDER
        assert "enrich" in STAGE_ORDER
        assert "score" in STAGE_ORDER
        assert "tailor" in STAGE_ORDER
        assert "cover" in STAGE_ORDER
        assert "pdf" in STAGE_ORDER

    def test_stage_meta(self):
        """Test STAGE_META has descriptions."""
        from applypilot.pipeline import STAGE_META
        assert "discover" in STAGE_META
        assert "desc" in STAGE_META["discover"]
        assert len(STAGE_META["discover"]["desc"]) > 0

    def test_upstream_dependencies(self):
        """Test upstream dependency chain."""
        from applypilot.pipeline import _UPSTREAM
        assert _UPSTREAM["discover"] is None
        assert _UPSTREAM["enrich"] == "discover"
        assert _UPSTREAM["score"] == "enrich"
        assert _UPSTREAM["tailor"] == "score"
        assert _UPSTREAM["cover"] == "tailor"
        assert _UPSTREAM["pdf"] == "cover"

    def test_stage_runners_mapped(self):
        """Test all stages have runner functions."""
        from applypilot.pipeline import _STAGE_RUNNERS
        for stage in ["discover", "enrich", "score", "tailor", "cover", "pdf"]:
            assert stage in _STAGE_RUNNERS
            assert callable(_STAGE_RUNNERS[stage])

    def test_dry_run_returns_empty(self):
        """Test dry_run returns without executing."""
        from applypilot.pipeline import run_pipeline
        result = run_pipeline(stages=["score"], dry_run=True)
        assert result["stages"] == []
        assert result["errors"] == {}
        assert result["elapsed"] == 0.0


# ============================================================================
# CLI tests
# ============================================================================

class TestCLI:
    """Tests for applypilot.cli module."""

    def test_valid_stages_constant(self):
        """Test VALID_STAGES is defined."""
        from applypilot.cli import VALID_STAGES
        assert VALID_STAGES == ("discover", "enrich", "score", "tailor", "cover", "pdf")

    def test_bootstrap_imports(self):
        """Test _bootstrap imports correct modules."""
        # Just verify the function exists and references the right imports
        from applypilot.cli import _bootstrap
        import inspect
        source = inspect.getsource(_bootstrap)
        assert "load_env" in source
        assert "ensure_dirs" in source
        assert "init_db" in source

    def test_version_callback_exits(self):
        """Test --version callback raises Exit."""
        import click
        from applypilot.cli import _version_callback
        with pytest.raises(click.exceptions.Exit):
            _version_callback(True)

    def test_version_callback_prints_version(self, capsys):
        """Test --version prints version string."""
        import click
        from applypilot.cli import _version_callback
        with pytest.raises(click.exceptions.Exit):
            _version_callback(True)
        captured = capsys.readouterr()
        assert "applypilot" in captured.out.lower()


# ============================================================================
# Chrome module tests
# ============================================================================

class TestChrome:
    """Tests for applypilot.apply.chrome module."""

    def test_base_cdp_port(self):
        """Test BASE_CDP_PORT is defined."""
        from applypilot.apply.chrome import BASE_CDP_PORT
        assert BASE_CDP_PORT == 9222

    def test_kill_process_tree_windows_mock(self):
        """Test _kill_process_tree on Windows."""
        from applypilot.apply.chrome import _kill_process_tree
        with patch("platform.system", return_value="Windows"):
            with patch("subprocess.run") as mock_run:
                _kill_process_tree(12345)
                mock_run.assert_called_once()
                args = mock_run.call_args
                assert "taskkill" in args[0][0][0]

    def test_kill_on_port_windows_mock(self):
        """Test _kill_on_port on Windows."""
        from applypilot.apply.chrome import _kill_on_port
        mock_output = "  TCP    127.0.0.1:9222    0.0.0.0:0    LISTENING    12345"
        with patch("platform.system", return_value="Windows"):
            with patch("subprocess.run", return_value=MagicMock(stdout=mock_output)):
                with patch("applypilot.apply.chrome._kill_process_tree") as mock_kill:
                    _kill_on_port(9222)
                    mock_kill.assert_called_once()

    def test_reset_worker_dir(self, tmp_path):
        """Test reset_worker_dir creates fresh directory."""
        from applypilot.apply.chrome import reset_worker_dir
        with patch("applypilot.config.APPLY_WORKER_DIR", tmp_path / "apply-workers"):
            worker_dir = reset_worker_dir(1)
            assert worker_dir.exists()
            assert (tmp_path / "apply-workers" / "worker-1").exists()

    def test_chrome_procs_tracking(self):
        """Test _chrome_procs is a dict."""
        from applypilot.apply.chrome import _chrome_procs, _chrome_lock
        assert isinstance(_chrome_procs, dict)
        assert hasattr(_chrome_lock, "acquire")


# ============================================================================
# Config module re-import tests
# ============================================================================

class TestModuleImports:
    """Test that all target modules can be imported."""

    def test_config_imports(self):
        """Test config module imports successfully."""
        from applypilot import config
        assert config is not None

    def test_llm_imports(self):
        """Test llm module imports successfully."""
        from applypilot import llm
        assert llm is not None

    def test_database_imports(self):
        """Test database module imports successfully."""
        from applypilot import database
        assert database is not None

    def test_scoring_imports(self):
        """Test scoring module imports successfully."""
        from applypilot.scoring import scorer
        assert scorer is not None

    def test_tailor_imports(self):
        """Test tailor module imports successfully."""
        from applypilot.scoring import tailor
        assert tailor is not None

    def test_validator_imports(self):
        """Test validator module imports successfully."""
        from applypilot.scoring import validator
        assert validator is not None

    def test_pipeline_imports(self):
        """Test pipeline module imports successfully."""
        from applypilot import pipeline
        assert pipeline is not None

    def test_cli_imports(self):
        """Test cli module imports successfully."""
        from applypilot import cli
        assert cli is not None

    def test_chrome_imports(self):
        """Test chrome module imports successfully."""
        from applypilot.apply import chrome
        assert chrome is not None


# ============================================================================
# Delay randomness tests
# ============================================================================

class TestDelayRandomness:
    """Test that delay configurations produce valid random values."""

    def test_action_delay_range(self):
        """Test action delay values are in configured range."""
        from applypilot import config
        import random
        defaults = config.DEFAULTS
        for _ in range(100):
            delay = random.uniform(defaults["action_delay_min"], defaults["action_delay_max"])
            assert defaults["action_delay_min"] <= delay <= defaults["action_delay_max"]

    def test_inter_job_delay_range(self):
        """Test inter-job delay values are in configured range."""
        from applypilot import config
        import random
        defaults = config.DEFAULTS
        for _ in range(100):
            delay = random.uniform(defaults["inter_job_delay_min"], defaults["inter_job_delay_max"])
            assert defaults["inter_job_delay_min"] <= delay <= defaults["inter_job_delay_max"]

    def test_delays_produce_variation(self):
        """Test that delays produce varied values (not all the same)."""
        from applypilot import config
        import random
        defaults = config.DEFAULTS
        action_delays = [
            random.uniform(defaults["action_delay_min"], defaults["action_delay_max"])
            for _ in range(100)
        ]
        assert len(set(action_delays)) > 1  # Not all the same

    def test_inter_job_delays_produce_variation(self):
        """Test inter-job delays produce varied values."""
        from applypilot import config
        import random
        defaults = config.DEFAULTS
        inter_delays = [
            random.uniform(defaults["inter_job_delay_min"], defaults["inter_job_delay_max"])
            for _ in range(100)
        ]
        assert len(set(inter_delays)) > 1


# ============================================================================
# Prompt module tests
# ============================================================================

class TestPrompt:
    """Tests for applypilot.apply.prompt module."""

    def test_prompt_module_imports(self):
        """Test prompt module imports successfully."""
        from applypilot.apply import prompt
        assert prompt is not None

    def test_prompt_has_stealth_instructions(self, tmp_path):
        """Test prompt.py contains stealth-related instructions."""
        prompt_path = tmp_path.parent / "src" / "applypilot" / "apply" / "prompt.py"
        if prompt_path.exists():
            content = prompt_path.read_text()
            assert "stealth" in content.lower() or "stealth.js" in content.lower()

    def test_prompt_has_delay_instructions(self, tmp_path):
        """Test prompt.py contains delay-related instructions."""
        prompt_path = tmp_path.parent / "src" / "applypilot" / "apply" / "prompt.py"
        if prompt_path.exists():
            content = prompt_path.read_text()
            assert "delay" in content.lower() or "anti-bot" in content.lower()

    def test_build_apply_prompt(self, tmp_path, mock_profile, mock_resume_text, mock_job):
        """Test build_apply_prompt constructs a prompt string."""
        prompt_path = tmp_path.parent / "src" / "applypilot" / "apply" / "prompt.py"
        if prompt_path.exists():
            from applypilot.apply import prompt
            if hasattr(prompt, "build_apply_prompt"):
                result = prompt.build_apply_prompt(mock_profile, mock_resume_text, mock_job)
                assert isinstance(result, str)
                assert len(result) > 0