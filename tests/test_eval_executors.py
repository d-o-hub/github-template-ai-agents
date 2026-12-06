import sys
import importlib.util
from pathlib import Path
import pytest

# Add scripts directory to path for internal imports
REPO_ROOT = Path(__file__).parent.parent
scripts_dir = REPO_ROOT / "scripts"
sys.path.append(str(scripts_dir))

# Import eval_executors using importlib
spec = importlib.util.spec_from_file_location("eval_executors", scripts_dir / "lib" / "eval_executors.py")
eval_executors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eval_executors)


def test_run_command_check_no_scripts_dir(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.SKIP
    assert result.message == "No scripts directory found"

def test_run_command_check_no_scripts(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.SKIP
    assert result.message == "No executable scripts found"

def test_run_command_check_no_recognized_command(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "other.py").touch()
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.SKIP
    assert result.message == "No recognized command found to execute"

def test_run_command_check_success(tmp_path, monkeypatch):
    import subprocess
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    check_structure = scripts_dir / "check_structure.py"
    check_structure.touch()

    class MockResult:
        returncode = 0
        stdout = "success"
        stderr = ""

    def mock_run(*args, **kwargs):
        return MockResult()

    monkeypatch.setattr(subprocess, "run", mock_run)
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.PASS
    assert result.message == "Command executed successfully"

def test_run_command_check_fail(tmp_path, monkeypatch):
    import subprocess
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    check_structure = scripts_dir / "check_structure.py"
    check_structure.touch()

    class MockResult:
        returncode = 1
        stdout = "output"
        stderr = "error"

    def mock_run(*args, **kwargs):
        return MockResult()

    monkeypatch.setattr(subprocess, "run", mock_run)
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL
    assert result.message == "Command failed"
    assert result.details == ["output", "error"]

def test_run_command_check_timeout(tmp_path, monkeypatch):
    import subprocess
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    check_structure = scripts_dir / "check_structure.py"
    check_structure.touch()

    def mock_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="cmd", timeout=30)

    monkeypatch.setattr(subprocess, "run", mock_run)
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.ERROR
    assert result.message == "Command timed out after 30 seconds"

def test_run_command_check_error(tmp_path, monkeypatch):
    import subprocess
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    scripts_dir = skill_path / "scripts"
    scripts_dir.mkdir()
    check_structure = scripts_dir / "check_structure.py"
    check_structure.touch()

    def mock_run(*args, **kwargs):
        raise RuntimeError("Something went wrong")

    monkeypatch.setattr(subprocess, "run", mock_run)
    result = eval_executors.run_command_check({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.ERROR
    assert "Command execution error: Something went wrong" in result.message

def test_run_file_validation_no_files(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    result = eval_executors.run_file_validation({"id": 1}, skill_path, False)
    assert result.status == eval_executors.EvalStatus.SKIP
    assert result.message == "No files to validate"

def test_run_file_validation_all_found(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "test1.py").touch()
    (skill_path / "test2.py").touch()

    eval_case = {"id": 1, "files": ["test1.py", "test2.py"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.PASS
    assert result.message == "All 2 file(s) validated"
    assert result.details == ["Found: test1.py", "Found: test2.py"]

def test_run_file_validation_missing_files(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "test1.py").touch()

    eval_case = {"id": 1, "files": ["test1.py", "missing.py"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL
    assert result.message == "Missing 1 file(s)"
    assert result.details == ["Missing: missing.py", "Found: test1.py"]

def test_run_file_validation_path_traversal(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path.parent / "secret.txt").touch()

    eval_case = {"id": 1, "files": ["../secret.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL
    assert result.message == "Missing 1 file(s)"
    assert result.details == ["Missing: ../secret.txt"]


def test_run_file_validation_forbidden_path(tmp_path):
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".env").touch()

    eval_case = {"id": 1, "files": [".env"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 1 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .env"]  # nosec B101 -- test assertion


def test_run_file_validation_curlrc_wgetrc_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local download-tool rc files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".curlrc").write_text("test-content", encoding="utf-8")
    (skill_path / ".wgetrc").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": [".curlrc", ".wgetrc"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 2 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .curlrc", "Missing: .wgetrc"]  # nosec B101 -- test assertion


def test_run_file_validation_kubeconfig_yaml_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local kubeconfig.yaml/yml."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "cluster.kubeconfig.yaml").write_text("test-content", encoding="utf-8")
    (skill_path / "cluster.kubeconfig.yml").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["cluster.kubeconfig.yaml", "cluster.kubeconfig.yml"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 2 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: cluster.kubeconfig.yaml", "Missing: cluster.kubeconfig.yml"]  # nosec B101 -- test assertion


def test_run_file_validation_token_app_secret_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local token/app-secret files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "access_token.json").write_text("test-content", encoding="utf-8")
    (skill_path / "app_secret.json").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["access_token.json", "app_secret.json"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 2 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: access_token.json", "Missing: app_secret.json"]  # nosec B101 -- test assertion


def test_run_file_validation_m2_netrc_bak_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local .m2 and .netrc.bak files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".m2").mkdir()
    (skill_path / ".netrc.bak").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": [".m2", ".netrc.bak"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 2 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .m2", "Missing: .netrc.bak"]  # nosec B101 -- test assertion


def test_run_file_validation_key_token_prefixes_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local api-key, id-token, oauth and jwt files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    names = [
        "api-key.json", "id-token.txt", "oauth_token.json",
        "oauth-token.txt", "jwt_token.json", "jwt-token.txt",
    ]
    for name in names:
        (skill_path / name).write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": names}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 6 file(s)"  # nosec B101 -- test assertion
    assert result.details == [f"Missing: {name}" for name in names]  # nosec B101 -- test assertion


def test_run_file_validation_gradle_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local .gradle files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".gradle").mkdir()

    eval_case = {"id": 1, "files": [".gradle"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 1 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .gradle"]  # nosec B101 -- test assertion


def test_run_file_validation_bak_credentials_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject backup credential/env files (.npmrc.bak, .yarnrc.bak, .env.bak)."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".npmrc.bak").write_text("test-content", encoding="utf-8")
    (skill_path / ".yarnrc.bak").write_text("test-content", encoding="utf-8")
    (skill_path / ".env.bak").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": [".npmrc.bak", ".yarnrc.bak", ".env.bak"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .npmrc.bak", "Missing: .yarnrc.bak", "Missing: .env.bak"]  # nosec B101 -- test assertion


def test_run_file_validation_pip_bundle_sops_json_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local .pip, .bundle, and .sops.json directories and files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".pip").mkdir()
    (skill_path / ".bundle").mkdir()
    (skill_path / ".sops.json").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": [".pip", ".bundle", ".sops.json"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: .pip", "Missing: .bundle", "Missing: .sops.json"]  # nosec B101 -- test assertion


def test_run_file_validation_yarn_composer_helm_serverless_gitmodules_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local .yarn, .composer, .helm, .serverless, and .gitmodules."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / ".yarn").mkdir()
    (skill_path / ".composer").mkdir()
    (skill_path / ".helm").mkdir()
    (skill_path / ".serverless").mkdir()
    (skill_path / ".gitmodules").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": [".yarn", ".composer", ".helm", ".serverless", ".gitmodules"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 5 file(s)"  # nosec B101 -- test assertion
    assert result.details == [
        "Missing: .yarn",
        "Missing: .composer",
        "Missing: .helm",
        "Missing: .serverless",
        "Missing: .gitmodules",
    ]  # nosec B101 -- test assertion


def test_run_file_validation_password_passwd_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local password and passwd files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "password.json").write_text("test-content", encoding="utf-8")
    (skill_path / "passwd.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["password.json", "passwd.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 2 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: password.json", "Missing: passwd.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_access_key_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local access key files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "access_key.json").write_text("test-content", encoding="utf-8")
    (skill_path / "access-key.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "accesskey.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["access_key.json", "access-key.txt", "accesskey.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: access_key.json", "Missing: access-key.txt", "Missing: accesskey.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_client_secret_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local client secret file variants."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "client_secret.json").write_text("test-content", encoding="utf-8")
    (skill_path / "client-secret.json").write_text("test-content", encoding="utf-8")
    (skill_path / "clientsecret.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["client_secret.json", "client-secret.json", "clientsecret.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: client_secret.json", "Missing: client-secret.json", "Missing: clientsecret.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_master_key_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local master key files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "master_key.json").write_text("test-content", encoding="utf-8")
    (skill_path / "master-key.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "masterkey.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["master_key.json", "master-key.txt", "masterkey.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: master_key.json", "Missing: master-key.txt", "Missing: masterkey.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_encryption_key_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local encryption key files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "encryption_key.json").write_text("test-content", encoding="utf-8")
    (skill_path / "encryption-key.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "encryptionkey.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["encryption_key.json", "encryption-key.txt", "encryptionkey.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: encryption_key.json", "Missing: encryption-key.txt", "Missing: encryptionkey.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_passcode_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local passcode files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "passcode.json").write_text("test-content", encoding="utf-8")
    (skill_path / "passcode_backup.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "passcode.txt").write_text("test-content", encoding="utf-8")

    eval_case = {"id": 1, "files": ["passcode.json", "passcode_backup.txt", "passcode.txt"]}
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 3 file(s)"  # nosec B101 -- test assertion
    assert result.details == ["Missing: passcode.json", "Missing: passcode_backup.txt", "Missing: passcode.txt"]  # nosec B101 -- test assertion


def test_run_file_validation_api_and_app_token_rejected(tmp_path):
    """Consumer regression: eval file-validation must reject repo-local api and app token files."""
    skill_path = tmp_path / "skill"
    skill_path.mkdir()
    (skill_path / "api_token.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "api-token.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "apitoken.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "app_token.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "app-token.txt").write_text("test-content", encoding="utf-8")
    (skill_path / "apptoken.txt").write_text("test-content", encoding="utf-8")

    eval_case = {
        "id": 1,
        "files": [
            "api_token.txt", "api-token.txt", "apitoken.txt",
            "app_token.txt", "app-token.txt", "apptoken.txt",
        ],
    }
    result = eval_executors.run_file_validation(eval_case, skill_path, False)
    assert result.status == eval_executors.EvalStatus.FAIL  # nosec B101 -- test assertion
    assert result.message == "Missing 6 file(s)"  # nosec B101 -- test assertion
    assert result.details == [
        "Missing: api_token.txt", "Missing: api-token.txt", "Missing: apitoken.txt",
        "Missing: app_token.txt", "Missing: app-token.txt", "Missing: apptoken.txt",
    ]  # nosec B101 -- test assertion
