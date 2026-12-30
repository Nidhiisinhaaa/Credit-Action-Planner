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


def _settings_in_child(env_extra):
    """Import settings in a fresh process with a clean environment; print what we check."""
    import json
    import subprocess
    child_env = {k: v for k, v in os.environ.items()
                 if not k.startswith(("DJANGO_", "GROQ_", "ANTHROPIC_", "RENDER", "CAP_"))}
    child_env.update(env_extra, DJANGO_SETTINGS_MODULE="config.settings")
    code = ("import json, django; django.setup(); from django.conf import settings as s; "
            "print(json.dumps({'debug': s.DEBUG, 'hosts': s.ALLOWED_HOSTS, 'csrf': s.CSRF_TRUSTED_ORIGINS, "
            "'ssl': s.SECURE_SSL_REDIRECT, 'proxy': s.SECURE_PROXY_SSL_HEADER, 'dbs': s.DATABASES}))")
    res = subprocess.run([sys.executable, "-c", code], env=child_env, capture_output=True, text=True,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return res, (json.loads(res.stdout) if res.returncode == 0 else None)


def test_debug_defaults_to_false_and_no_database():
    res, s = _settings_in_child({})
    assert res.returncode == 0, res.stderr
    assert s["debug"] is False and s["dbs"] == {} and s["ssl"] is False  # laptop: no HTTPS redirect


def test_render_without_secret_key_refuses_to_start():
    res, _ = _settings_in_child({"RENDER": "true", "RENDER_EXTERNAL_HOSTNAME": "cap.onrender.com"})
    assert res.returncode != 0 and "DJANGO_SECRET_KEY" in res.stderr


def test_render_settings():
    res, s = _settings_in_child({"RENDER": "true", "RENDER_EXTERNAL_HOSTNAME": "cap.onrender.com",
                                 "DJANGO_SECRET_KEY": "x" * 60,
                                 "DJANGO_CSRF_TRUSTED_ORIGINS": "https://demo.example.com"})
    assert res.returncode == 0, res.stderr
    assert "cap.onrender.com" in s["hosts"]
    assert s["csrf"] == ["https://demo.example.com", "https://cap.onrender.com"]
    assert s["ssl"] is True and s["proxy"] == ["HTTP_X_FORWARDED_PROTO", "https"] and s["debug"] is False


def test_hosts_and_debug_from_env():
    res, s = _settings_in_child({"DJANGO_DEBUG": "true", "DJANGO_ALLOWED_HOSTS": " a.com , b.com ,"})
    assert res.returncode == 0, res.stderr
    assert s["debug"] is True and s["hosts"] == ["a.com", "b.com"]
