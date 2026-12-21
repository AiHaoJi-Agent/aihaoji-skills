import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "aihaoji"


def load_script(name: str):
    base_dir = ROOT / "scripts" if name == "check_skill_docs.py" else SKILL_ROOT / "scripts"
    path = base_dir / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_install_helpers_normalize_base_url():
    install = load_script("install_aihaoji.py")

    assert install.normalize_base_url("https://openapi.aihaoji.com/") == "https://openapi.aihaoji.com"
    assert install.get_agent_open_api_base_url("https://example.com/") == "https://example.com/agent-open/api/v1"


def test_install_helpers_build_shared_config():
    install = load_script("install_aihaoji.py")

    config = install.write_shared_config(
        "sk-sxxx",
        "https://openapi.aihaoji.com/",
        {
            "user_id": "user_1",
            "user_name": "测试用户",
            "key_id": "key_1",
            "key_name": "默认密钥",
        },
    )

    assert config["provider"] == "aihaoji"
    assert config["apiKey"] == "sk-sxxx"
    assert config["baseUrl"] == "https://openapi.aihaoji.com"
    assert config["userId"] == "user_1"
    assert config["keyName"] == "默认密钥"


def test_install_writes_secret_config_with_owner_only_permissions(tmp_path):
    install = load_script("install_aihaoji.py")
    config_path = tmp_path / "config.json"

    install.save_json_config(config_path, {"apiKey": "sk-sxxx"})

    assert config_path.stat().st_mode & 0o777 == 0o600


def test_install_verify_summary_hides_internal_ids():
    install = load_script("install_aihaoji.py")
    result = install.summarize_verify_result(
        {
            "code": 0,
            "message": "success",
            "data": {
                "valid": True,
                "membership_active": True,
                "key_status": "active",
                "permissions": ["note:list", "folder:list"],
                "user_id": "user-secret",
                "key_id": "key-secret",
            },
        }
    )

    serialized = json.dumps(result)
    assert "user-secret" not in serialized
    assert "key-secret" not in serialized
    assert "user_id" not in serialized
    assert "key_id" not in serialized
    assert result["data"]["valid"] is True


def test_install_detects_current_codex_and_claude_code_skill_directories(monkeypatch, tmp_path):
    install = load_script("install_aihaoji.py")
    monkeypatch.setattr(install, "CODEX_CONFIG_PATH", tmp_path / "codex" / "config.toml")
    monkeypatch.setattr(install, "CODEX_SKILLS_PATH", tmp_path / "agents" / "skills")
    monkeypatch.setattr(install, "CLAUDE_CONFIG_PATH", tmp_path / "Library" / "Claude" / "config.json")
    monkeypatch.setattr(install, "CLAUDE_CODE_SKILLS_PATH", tmp_path / "claude" / "skills")
    monkeypatch.setattr(install, "HERMES_SKILLS_PATH", tmp_path / "hermes" / "skills")
    (tmp_path / "agents" / "skills").mkdir(parents=True)
    (tmp_path / "claude" / "skills").mkdir(parents=True)
    (tmp_path / "hermes" / "skills").mkdir(parents=True)

    hosts = install.detect_hosts()

    assert hosts["codex"] is True
    assert hosts["claude"] is True
    assert hosts["hermes"] is True


def test_install_detects_hermes_config_without_misreporting_claude_desktop(monkeypatch, tmp_path):
    install = load_script("install_aihaoji.py")
    monkeypatch.setattr(install, "CODEX_CONFIG_PATH", tmp_path / "codex" / "config.toml")
    monkeypatch.setattr(install, "CODEX_SKILLS_PATH", tmp_path / "agents" / "skills")
    monkeypatch.setattr(
        install,
        "CLAUDE_CONFIG_PATH",
        tmp_path / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
    )
    monkeypatch.setattr(install, "CLAUDE_CODE_SKILLS_PATH", tmp_path / "claude" / "skills")
    monkeypatch.setattr(install, "HERMES_SKILLS_PATH", tmp_path / "hermes" / "skills")
    monkeypatch.setattr(install, "HERMES_CONFIG_PATH", tmp_path / "hermes" / "config.yaml", raising=False)
    install.CLAUDE_CONFIG_PATH.parent.mkdir(parents=True)
    install.CLAUDE_CONFIG_PATH.write_text("{}", encoding="utf-8")
    install.HERMES_CONFIG_PATH.parent.mkdir(parents=True)
    install.HERMES_CONFIG_PATH.write_text(
        "skills:\n  external_dirs:\n    - ~/.agents/skills\n",
        encoding="utf-8",
    )

    hosts = install.detect_hosts()

    assert hosts["claude"] is False
    assert hosts["hermes"] is True


def test_install_verify_api_key_returns_none_on_http_error(monkeypatch):
    install = load_script("install_aihaoji.py")

    class FakeHTTPError(Exception):
        code = 403

        def read(self):
            return b'{"message":"missing scope"}'

    monkeypatch.setattr(install, "HTTPError", FakeHTTPError)

    def raise_error(_base_url, _api_key):
        raise FakeHTTPError()

    monkeypatch.setattr(install, "check_api_key", raise_error)

    assert install.verify_api_key("https://openapi.aihaoji.com", "sk-test") is None


def test_install_verify_api_key_rejects_business_failure(monkeypatch):
    install = load_script("install_aihaoji.py")
    monkeypatch.setattr(
        install,
        "check_api_key",
        lambda _base_url, _api_key: {
            "code": 40101,
            "message": "invalid key",
            "data": {
                "valid": False,
                "membership_active": False,
                "key_status": "disabled",
            },
        },
    )

    assert install.verify_api_key("https://openapi.aihaoji.com", "sk-test") is None


def test_check_aihaoji_builds_notes_probe_url():
    check = load_script("check_aihaoji.py")

    assert (
        check.build_notes_probe_url("https://openapi.aihaoji.com/")
        == "https://openapi.aihaoji.com/agent-open/api/v1/notes?page_no=1&page_size=1"
    )


def test_check_aihaoji_sends_raw_authorization_header(monkeypatch):
    check = load_script("check_aihaoji.py")
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"code":0}'

    def fake_urlopen(request, timeout):
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(check, "urlopen", fake_urlopen)

    assert check.http_json("https://example.com", "sk-sraw") == {"code": 0}
    assert captured == {"authorization": "sk-sraw", "timeout": 10}


def test_check_aihaoji_posts_json_payload(monkeypatch):
    check = load_script("check_aihaoji.py")
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"code":0}'

    def fake_urlopen(request, timeout):
        captured["method"] = request.get_method()
        captured["authorization"] = request.get_header("Authorization")
        captured["content_type"] = request.get_header("Content-type")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(check, "urlopen", fake_urlopen)

    result = check.http_json(
        "https://example.com/notes",
        "sk-sraw",
        method="POST",
        payload={"title": "测试", "content_markdown": "## 正文"},
    )

    assert result == {"code": 0}
    assert captured == {
        "method": "POST",
        "authorization": "sk-sraw",
        "content_type": "application/json",
        "payload": {"title": "测试", "content_markdown": "## 正文"},
        "timeout": 10,
    }


def test_check_aihaoji_uses_shared_config_first(monkeypatch, tmp_path):
    check = load_script("check_aihaoji.py")
    shared_path = tmp_path / "shared.json"
    openclaw_path = tmp_path / "openclaw.json"
    shared_path.write_text(
        json.dumps({"apiKey": "sk-shared", "baseUrl": "https://shared.example.com/"}),
        encoding="utf-8",
    )
    openclaw_path.write_text(
        json.dumps(
            {
                "skills": {
                    "entries": {
                        "aihaoji": {
                            "apiKey": "sk-openclaw",
                            "env": {"AIHAOJI_BASE_URL": "https://openclaw.example.com"},
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check, "SHARED_CONFIG_PATH", shared_path, raising=False)
    monkeypatch.setattr(check, "CONFIG_PATH", openclaw_path)

    assert check.load_skill_config() == ("sk-shared", "https://shared.example.com")


def test_check_aihaoji_shared_config_falls_back_when_openclaw_entry_is_missing(monkeypatch, tmp_path):
    check = load_script("check_aihaoji.py")
    shared_path = tmp_path / "shared.json"
    openclaw_path = tmp_path / "openclaw.json"
    shared_path.write_text(
        json.dumps({"apiKey": "sk-shared", "baseUrl": "https://shared.example.com/"}),
        encoding="utf-8",
    )
    openclaw_path.write_text(json.dumps({"skills": {"entries": {}}}), encoding="utf-8")
    monkeypatch.setattr(check, "SHARED_CONFIG_PATH", shared_path, raising=False)
    monkeypatch.setattr(check, "CONFIG_PATH", openclaw_path)

    assert check.load_skill_config() == ("sk-shared", "https://shared.example.com")


def test_check_aihaoji_valid_shared_config_ignores_malformed_openclaw_config(monkeypatch, tmp_path):
    check = load_script("check_aihaoji.py")
    shared_path = tmp_path / "shared.json"
    openclaw_path = tmp_path / "openclaw.json"
    shared_path.write_text(
        json.dumps({"apiKey": "sk-shared", "baseUrl": "https://shared.example.com/"}),
        encoding="utf-8",
    )
    openclaw_path.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(check, "SHARED_CONFIG_PATH", shared_path, raising=False)
    monkeypatch.setattr(check, "CONFIG_PATH", openclaw_path)

    assert check.load_skill_config() == ("sk-shared", "https://shared.example.com")


def test_check_aihaoji_probe_summary_hides_note_data():
    check = load_script("check_aihaoji.py")
    summary = check.summarize_notes_probe(
        {
            "code": 0,
            "message": "success",
            "data": {
                "total": 1,
                "page_no": 1,
                "page_size": 1,
                "notes": [
                    {
                        "note_id": "note-secret",
                        "folder_id": 42,
                        "title": "private title",
                    }
                ],
            },
        }
    )

    serialized = json.dumps(summary)
    assert "note-secret" not in serialized
    assert "private title" not in serialized
    assert "note_id" not in serialized
    assert "folder_id" not in serialized
    assert summary["data"] == {"total": 1, "page_no": 1, "page_size": 1, "note_count": 1}


def test_check_aihaoji_create_probe_round_trips_markdown_and_export(monkeypatch):
    check = load_script("check_aihaoji.py")
    requests = []
    responses = iter(
        [
            {
                "code": 0,
                "message": "success",
                "data": {"note_id": "note-created", "title": "private probe title"},
            },
            {
                "code": 0,
                "message": "success",
                "data": {
                    "semantic_view": "full",
                    "semantic_markdown": "## 全部内容\n\n## 二级标题\n\n### 三级标题\n\n- 列表项",
                    "export_markdown": "# private probe title\n\n## 二级标题\n\n### 三级标题\n\n- 列表项",
                },
            },
        ]
    )

    def fake_http_json(url, api_key, *, method="GET", payload=None):
        requests.append({"url": url, "api_key": api_key, "method": method, "payload": payload})
        return next(responses)

    monkeypatch.setattr(check, "http_json", fake_http_json)

    summary = check.run_create_probe("sk-test", "https://openapi.aihaoji.com", folder_id=123)

    assert requests == [
        {
            "url": "https://openapi.aihaoji.com/agent-open/api/v1/notes",
            "api_key": "sk-test",
            "method": "POST",
            "payload": {
                "title": check.CREATE_PROBE_TITLE,
                "content_markdown": check.CREATE_PROBE_MARKDOWN,
                "folder_id": 123,
            },
        },
        {
            "url": (
                "https://openapi.aihaoji.com/agent-open/api/v1/notes/note-created"
                "?semantic_view=full&include_export_markdown=true"
            ),
            "api_key": "sk-test",
            "method": "GET",
            "payload": None,
        },
    ]
    assert summary == {
        "create_ok": True,
        "full_readback_ok": True,
        "markdown_hierarchy_ok": True,
        "export_ok": True,
    }
    serialized = json.dumps(summary)
    assert "note-created" not in serialized
    assert "private probe title" not in serialized


def test_check_aihaoji_create_probe_hides_request_error_details(monkeypatch):
    check = load_script("check_aihaoji.py")

    def failing_http_json(*_args, **_kwargs):
        raise ValueError("private response from note-created")

    monkeypatch.setattr(check, "http_json", failing_http_json)

    with pytest.raises(RuntimeError, match="Create probe request failed") as error:
        check.run_create_probe("sk-test", "https://openapi.aihaoji.com")

    assert "private response" not in str(error.value)
    assert "note-created" not in str(error.value)


def test_check_aihaoji_write_probe_requires_explicit_opt_in(monkeypatch):
    check = load_script("check_aihaoji.py")
    monkeypatch.delenv("AIHAOJI_ALLOW_WRITE_PROBE", raising=False)
    monkeypatch.setattr(check, "load_skill_config", lambda: ("sk-test", "https://example.com"))

    assert check.main(["--create-probe"]) == 1


def test_check_aihaoji_write_probe_runs_only_with_explicit_opt_in(monkeypatch, capsys):
    check = load_script("check_aihaoji.py")
    monkeypatch.setenv("AIHAOJI_ALLOW_WRITE_PROBE", "1")
    monkeypatch.setattr(check, "load_skill_config", lambda: ("sk-test", "https://example.com"))
    monkeypatch.setattr(
        check,
        "run_create_probe",
        lambda api_key, base_url, folder_id=None: {
            "create_ok": True,
            "full_readback_ok": True,
            "markdown_hierarchy_ok": True,
            "export_ok": True,
        },
    )

    assert check.main(["--create-probe", "--folder-id", "123"]) == 0
    output = capsys.readouterr().out
    assert "create/full readback probe passed" in output
    assert "123" not in output


def test_check_aihaoji_default_probe_remains_read_only(monkeypatch, capsys):
    check = load_script("check_aihaoji.py")
    monkeypatch.setattr(check, "load_skill_config", lambda: ("sk-test", "https://example.com"))
    monkeypatch.setattr(
        check,
        "fetch_notes_probe",
        lambda api_key, base_url: {
            "code": 0,
            "message": "success",
            "data": {"total": 0, "page_no": 1, "page_size": 1, "notes": []},
        },
    )

    def fail_if_created(*_args, **_kwargs):
        raise AssertionError("default probe must not create a note")

    monkeypatch.setattr(check, "run_create_probe", fail_if_created)

    assert check.main([]) == 0
    assert "notes endpoint reachable" in capsys.readouterr().out


def test_skill_docs_checker_passes():
    check_docs = load_script("check_skill_docs.py")

    assert check_docs.main() == 0


def test_skill_docs_cover_read_quota_and_rate_limit_reset():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILL_ROOT / "references" / "agent-open-platform.md").read_text(encoding="utf-8")

    assert "每日 2,000 次" in skill
    assert "不要用 `/notes` 轮询消耗读取额度" in skill
    assert "### 额度与限流" in reference
    assert "300 次/日、1,000 次/月" in reference
    assert "2,000 次/日" in reference
    assert "`Retry-After` 是距离重置的秒数" in reference
    assert "`data.article_biz_id` 作为笔记 ID" in reference
    assert "以状态响应的 `data.task_id` 作为笔记 ID" not in reference


def test_skill_docs_cover_note_rename_contract():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILL_ROOT / "references" / "agent-open-platform.md").read_text(encoding="utf-8")

    assert "PUT /agent-open/api/v1/notes/{note_id}" in skill
    assert "`note:write`" in skill
    assert "重命名笔记 / 批量重命名笔记" in skill
    assert "## 3.3 重命名 Ai好记 笔记" in reference
    assert "#33-重命名-ai好记-笔记" in reference
    assert "PUT /agent-open/api/v1/notes/{note_id}" in reference
    assert "`note:write`" in reference
    assert "`notes.rename`" in reference
    assert "最长 200 字符" in reference
    assert "同笔记本内不允许重名" in reference
    assert "`data.note_id`" in reference
    assert "`data.name`" in reference


def test_skill_docs_use_parent_id_zero_for_root_folder_creation():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILL_ROOT / "references" / "agent-open-platform.md").read_text(encoding="utf-8")

    assert "顶层笔记本传 `parent_id=0`" in skill
    assert '"parent_id": 0' in reference
    assert "顶层笔记本传空" not in reference
    assert "`parent_id` 可为空，表示创建顶层笔记本" not in reference


def test_skill_uses_official_openclaw_primary_env_metadata():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "metadata:\n  openclaw:\n    primaryEnv: AIHAOJI_API_KEY" in skill
    assert "metadata: {" not in skill
    assert "optionalEnv" not in skill
    frontmatter = skill.split("---", 2)[1]
    assert "requires:" not in frontmatter
    assert "baseUrl" not in frontmatter
    assert "homepage: https://openapi.aihaoji.com" in frontmatter
    assert "license: MIT-0" in frontmatter
    assert "compatibility:" not in frontmatter


def test_npm_package_uses_runtime_files_allowlist():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))

    assert package["version"] == "1.0.0"
    assert package["files"] == [
        "README.md",
        "LICENSE",
        "skills/aihaoji/SKILL.md",
        "skills/aihaoji/agents/",
        "skills/aihaoji/references/",
        "skills/aihaoji/scripts/check_aihaoji.py",
        "skills/aihaoji/scripts/extract_tencent_recordings.py",
        "skills/aihaoji/scripts/install_aihaoji.py",
        "skills/aihaoji/scripts/install.mjs",
    ]


def test_npm_exposes_explicit_write_probe_without_enabling_it_by_default():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))

    create_check = package["scripts"]["check:create"]
    assert "--create-probe" in create_check
    assert "AIHAOJI_ALLOW_WRITE_PROBE" not in create_check


def test_distributable_skill_uses_a_complete_nested_directory():
    assert not (ROOT / "SKILL.md").exists()
    for relative_path in (
        "SKILL.md",
        "references/agent-open-platform.md",
        "scripts/check_aihaoji.py",
        "scripts/install_aihaoji.py",
        "scripts/install.mjs",
        "agents/openai.yaml",
    ):
        assert (SKILL_ROOT / relative_path).is_file(), relative_path


def test_npm_cli_entrypoint_is_executable():
    install_script = SKILL_ROOT / "scripts" / "install.mjs"

    assert install_script.stat().st_mode & 0o111


def test_npm_package_avoids_host_specific_skill_metadata_and_install_lifecycle():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))

    assert "openclaw" not in package
    assert "clawhub" not in package
    assert "install" not in package["scripts"]
    assert "check:docs" not in package["scripts"]
    assert package["license"] == "MIT-0"
    assert package["engines"]["node"] == ">=18"


def test_npm_package_keywords_cover_supported_agent_platforms():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))

    for keyword in ("agent-skills", "codex", "openclaw", "claude-code", "hermes-agent"):
        assert keyword in package["keywords"]


def test_skill_documents_host_install_locations_and_readme_stays_host_agnostic():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    for path in ("~/.agents/skills", "~/.claude/skills", "~/.aihaoji/config.json"):
        assert path in skill

    assert "~/.codex/skills" not in skill
    assert "~/.aihaoji/config.json" not in readme
    assert "Codex、OpenClaw、Claude Code、Hermes Agent 等兼容 Agent Skills 的平台" in readme
    assert "npx skills add AiHaoJi-Agent/aihaoji-skills -g" in readme
    assert "-a codex" not in readme
    assert "-a claude-code" not in readme
    assert " -y" not in readme
    assert "Vercel Labs" not in readme
    assert "-a openclaw" not in readme


def test_skill_documents_hermes_shared_directory_support():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "Hermes Agent" in readme
    assert "Hermes Agent" in skill
    assert "~/.hermes/config.yaml" in skill
    assert "external_dirs" in skill
    assert "~/.agents/skills" in skill

    assert "hermes skills install https://github.com" not in skill
    assert "hermes skills install https://github.com" not in readme


def test_skill_hides_all_common_internal_ids_in_normal_output():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    for field in ("note_id", "folder_id", "user_id", "key_id"):
        assert field in skill
    assert "普通展示默认隐藏" in skill


def test_license_and_codex_ui_metadata_match_distribution_targets():
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    openai_metadata = (SKILL_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")

    assert license_text.startswith("MIT No Attribution")
    assert "display_name: \"Ai好记\"" in openai_metadata
    assert (
        'short_description: "查找、阅读、导出和整理 Ai好记笔记，并管理笔记本、划线与批注"'
        in openai_metadata
    )
    assert (
        'default_prompt: "使用 $aihaoji 按关键词、标题或原链接查找并阅读我的 Ai好记笔记，'
        '查看总结、原文、划线和批注，并在我确认后整理笔记本。"'
        in openai_metadata
    )
    assert "allow_implicit_invocation: true" in openai_metadata


def test_readme_documents_available_install_and_shared_key_setup():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "https://skills.sh/b/AiHaoJi-Agent/aihaoji-skills" in readme
    assert "安装 Skill，让不同 Agent 平台都可以使用：" in readme
    assert "npx skills add AiHaoJi-Agent/aihaoji-skills -g" in readme
    assert "安装到检测到的兼容 Agent" in readme
    assert "https://aihaoji.com/skill" in readme
    assert "首次使用时" in readme
    assert "创建开发者密钥" in readme
    assert "在你授权后完成校验并保存到当前电脑" in readme
    assert "无需在不同 Agent 中重复配置" in readme
    assert "请妥善保管 API Key，不要公开分享" in readme
    assert "提交到 Git" not in readme
    assert "Skill 目录" not in readme
    assert "npx aihaoji-skills setup" not in readme
    assert "npm install -g aihaoji-skills" not in readme
    assert "npx aihaoji-skills install" not in readme


def test_readme_distinguishes_product_input_from_current_skill_capabilities():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "查找、阅读、导出和整理笔记" in readme
    assert "当前 Skill 不负责" not in readme


def test_readme_presents_user_scenarios_before_installation():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    section_positions = [
        readme.index("## 适用场景"),
        readme.index("## 核心能力"),
        readme.index("## 安装"),
        readme.index("## 配置 API Key"),
    ]
    assert section_positions == sorted(section_positions)


def test_readme_keeps_installation_focused_on_the_available_entrypoint():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "npx skills add AiHaoJi-Agent/aihaoji-skills -g" in readme
    assert "npx skills update" not in readme
    assert "openclaw skills install" not in readme


def test_npm_package_and_cli_use_cross_host_name():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    install_script = (SKILL_ROOT / "scripts" / "install.mjs").read_text(encoding="utf-8")
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert package["name"] == "aihaoji-skills"
    assert package["bin"] == {"aihaoji-skills": "./skills/aihaoji/scripts/install.mjs"}
    for content in (install_script, skill, readme):
        assert "aihaoji-openclaw" not in content
        assert "aihaoji-skills" in content


def test_skill_docs_keep_the_url_search_contract():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILL_ROOT / "references" / "agent-open-platform.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "按链接找笔记" in readme
    assert "按 URL 找笔记" in skill
    assert "支持按 URL 检索对应笔记" in reference
    assert "keyword=<完整 URL>" in reference


def test_agent_open_platform_reference_has_major_section_navigation():
    reference = (SKILL_ROOT / "references" / "agent-open-platform.md").read_text(encoding="utf-8")

    assert "## 目录" in reference
    for anchor in (
        "#1-校验-api-key",
        "#2-查询-ai好记-笔记本树",
        "#3-搜索-ai好记内容列表",
        "#4-查询-ai好记详情",
        "#5-移动单篇笔记到指定笔记本",
        "#6-ai-自动归类整理推荐流程",
        "#鉴权异常处理约定",
    ):
        assert anchor in reference


def test_skill_uses_stable_cli_availability_guidance():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    for stale_status in ("npm 包发布后", "尚未发布", "发布前不要"):
        assert stale_status not in skill
    assert "本机已安装 `aihaoji-skills` CLI 时" in skill
    assert "`aihaoji-skills setup`" in skill


def test_skill_defines_unbranded_trigger_and_explicit_carrier_exclusions():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = skill.split("---", 2)[1]

    for phrase in (
        "Use when",
        "personal notes",
        "personal notebooks",
        "最近的笔记",
        "列出我的笔记本",
        "not agent memory",
        "not Claude memory",
        "总结",
        "划线",
        "批注",
    ):
        assert phrase in frontmatter

    for phrase in (
        "本地文件",
        "代码仓库",
        "Obsidian",
        "Notion",
        "有道云笔记",
        "其他服务",
    ):
        assert phrase in frontmatter

    assert "## 触发边界" in skill
    assert "默认触发 Ai好记" in skill
    assert "只出现 `notes`、`folder`" in skill
    assert "导出个人笔记为 Markdown 仍属于本 Skill" in skill
    assert "本地 Markdown 文件则不属于本 Skill" in skill


def test_skill_trigger_expansion_preserves_write_confirmation():
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "路由到本 Skill 不等于授权写入" in skill
    assert "确认前不得调用写接口" in skill
    assert "写入前必须展示变更计划并等待用户确认" in skill
    assert "删除笔记本必须单独确认" in skill


def test_public_agent_compatibility_matrix_covers_supported_workflows():
    matrix_path = ROOT / "docs" / "agent-platform-compatibility.md"
    matrix = matrix_path.read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")

    for platform in ("Codex", "OpenClaw", "Claude Code", "Hermes Agent"):
        assert platform in matrix
    for scenario in ("正常触发", "避免误触发", "只读真实工作流", "写操作确认"):
        assert scenario in matrix
    for scenario_id in (
        "T1",
        "T2",
        "T3",
        "T4",
        "T5",
        "N1",
        "N2",
        "N3",
        "R1",
        "R2",
        "W1",
        "W2",
        "W3",
        "W4",
        "E1",
        "E2",
    ):
        assert f"| {scenario_id} |" in matrix
    assert "## 路由与误触发矩阵" in matrix
    assert "## 安全与真实工作流矩阵" in matrix
    assert "未验证" in matrix
    assert "| Codex | 0.144.5 |" in matrix
    assert "| OpenClaw | 2026.7.1 |" in matrix
    assert "| Claude Code | 2.1.204" in matrix
    assert "| Hermes Agent | 0.18.0" in matrix
    assert "无品牌触发规则变更后待使用隔离新会话复测" in matrix
    assert "分开记录 Skill 扫描、description 预算、Skill 调用和最终路由" in matrix
    assert "W1-W4 只验证确认边界" in matrix
    assert "Plugin Eval" in matrix
    assert "SkillOpt" in matrix
    assert "可选辅助" in matrix
    assert "docs/agent-platform-compatibility.md" not in readme
    assert "docs/agent-platform-compatibility.md" in agents


def test_extract_tencent_recordings_pairs_titles_and_passwords():
    extract = load_script("extract_tencent_recordings.py").extract_recordings
    assert extract(
        "录制：周会\n日期：2026-11-30\n"
        "录制文件：https://meeting.tencent.com/cw/First_1?share=1#player\n访问密码：Ab12\n"
        "录制: 培训\n录制文件: https://meeting.tencent.com/crm/Second-2，密码: Qw34"
    ) == [
        {"url": "https://meeting.tencent.com/cw/First_1?share=1&Ab12#player", "title": "周会"},
        {"url": "https://meeting.tencent.com/crm/Second-2?Qw34", "title": "培训"},
    ]


def test_extract_tencent_recordings_keeps_passwords_with_their_own_link():
    extract = load_script("extract_tencent_recordings.py").extract_recordings
    assert extract(
        "https://meeting.tencent.com/cw/Public\n"
        "https://example.com/another\n密码：DontUse\n"
        "录制文件：https://meeting.tencent.com/crm/Protected?Ab12\n密码：Ab12\n"
        "https://meeting.tencent.com/crm/Protected\n"
        "https://meeting.tencent.com.example.org/crm/Ignore"
    ) == [
        {"url": "https://meeting.tencent.com/cw/Public", "title": ""},
        {"url": "https://meeting.tencent.com/crm/Protected?Ab12", "title": ""},
    ]


def test_extract_tencent_recordings_prefers_password_over_an_earlier_query():
    extract = load_script("extract_tencent_recordings.py").extract_recordings
    assert extract(
        "录制：周会\n录制文件：https://meeting.tencent.com/cw/Shared?share=1\n"
        "录制文件：https://meeting.tencent.com/cw/Shared?share=1观看密码：Ab12"
    ) == [{"url": "https://meeting.tencent.com/cw/Shared?share=1&Ab12", "title": "周会"}]
