"""backend/.env loading. Uses temporary files only: never reads a real .env."""
import os
import sys

from config import env


def test_load_env_reads_file_without_overriding_shell(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("CAP_TEST_FROM_FILE=file\nCAP_TEST_SHELL_WINS=file\n", encoding="utf-8")
    monkeypatch.setenv("CAP_TEST_SHELL_WINS", "shell")
    monkeypatch.delenv("CAP_TEST_FROM_FILE", raising=False)
    try:
        assert env.load_env(f) is True
        assert os.environ["CAP_TEST_FROM_FILE"] == "file"
        assert os.environ["CAP_TEST_SHELL_WINS"] == "shell"  # terminal value is kept
    finally:
        os.environ.pop("CAP_TEST_FROM_FILE", None)


def test_missing_env_file_is_fine(tmp_path):
    assert env.load_env(tmp_path / "nope.env") is False


def test_tests_do_not_load_dotenv():
    # Settings must not load .env; only manage.py / wsgi.py do. pytest never runs those.
    import config.settings  # noqa: F401
    assert "manage" not in sys.modules and "config.wsgi" not in sys.modules
    src = open(config.settings.__file__, encoding="utf-8").read()
    assert "dotenv" not in src and "load_env" not in src


def test_env_example_has_provider_and_empty_key():
    text = open(os.path.join(os.path.dirname(env.ENV_FILE), ".env.example"), encoding="utf-8").read()
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]
    assert "CAP_LLM_PROVIDER=groq" in lines and "GROQ_API_KEY=" in lines
