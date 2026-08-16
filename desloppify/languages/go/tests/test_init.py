"""Sanity tests for Go language plugin.

Go plugin originally contributed by tinker495 (PR #128).
"""

from __future__ import annotations

from desloppify.engine.policy.zones import FileZoneMap, Zone
from desloppify.engine.hook_registry import get_lang_hook
from desloppify.languages import get_lang


def test_config_name():
    cfg = get_lang("go")
    assert cfg.name == "go"


def test_config_extensions():
    cfg = get_lang("go")
    assert ".go" in cfg.extensions


def test_detect_markers():
    cfg = get_lang("go")
    assert "go.mod" in cfg.detect_markers


def test_detect_commands_non_empty():
    cfg = get_lang("go")
    assert cfg.detect_commands


def test_has_core_phases():
    cfg = get_lang("go")
    labels = {p.label for p in cfg.phases}
    assert "Structural analysis" in labels
    assert "Security" in labels
    assert "golangci-lint" in labels
    assert "go vet" in labels


def test_golangci_lint_json_command_selects_v1_and_v2_flags():
    from desloppify.languages.go import (
        GOLANGCI_LINT_V1_JSON_CMD,
        GOLANGCI_LINT_V2_JSON_CMD,
        golangci_lint_json_command,
    )

    assert (
        golangci_lint_json_command(version_output="golangci-lint has version 1.64.5")
        == GOLANGCI_LINT_V1_JSON_CMD
    )
    assert (
        golangci_lint_json_command(version_output="golangci-lint has version 2.1.6")
        == GOLANGCI_LINT_V2_JSON_CMD
    )
    assert (
        golangci_lint_json_command(version_output="golangci-lint has version v2.3.0")
        == GOLANGCI_LINT_V2_JSON_CMD
    )
    assert golangci_lint_json_command(version_output="") == GOLANGCI_LINT_V1_JSON_CMD


def test_golangci_lint_phase_uses_v2_flags(monkeypatch, tmp_path):
    import subprocess

    from desloppify.languages import get_lang
    from desloppify.languages._framework.generic_parts import tool_factories
    from desloppify.languages._framework.generic_parts.tool_runner import ToolRunResult
    from desloppify.languages.go import GOLANGCI_LINT_V2_JSON_CMD

    captured = {}

    def fake_run_tool_result(cmd, path, parser):
        captured["cmd"] = cmd
        return ToolRunResult(entries=[], status="empty")

    def fake_subprocess_run(argv, **_kwargs):
        if list(argv[:2]) == ["golangci-lint", "version"]:
            return subprocess.CompletedProcess(
                argv, 0, stdout="golangci-lint has version 2.1.6\n", stderr=""
            )
        raise AssertionError(argv)

    monkeypatch.setattr(tool_factories, "run_tool_result", fake_run_tool_result)
    monkeypatch.setattr("desloppify.languages.go.subprocess.run", fake_subprocess_run)
    phase = next(phase for phase in get_lang("go").phases if phase.label == "golangci-lint")
    phase.run(tmp_path, object())
    assert captured["cmd"] == GOLANGCI_LINT_V2_JSON_CMD


def test_integration_depth_full():
    cfg = get_lang("go")
    assert cfg.integration_depth == "full"


def test_test_coverage_hooks_registered():
    assert get_lang_hook("go", "test_coverage") is not None


def test_go_test_files_classified_as_test_zone():
    cfg = get_lang("go")
    zone_map = FileZoneMap(
        ["pkg/foo.go", "pkg/foo_test.go"],
        cfg.zone_rules,
        rel_fn=lambda path: path,
    )
    assert zone_map.get("pkg/foo.go") == Zone.PRODUCTION
    assert zone_map.get("pkg/foo_test.go") == Zone.TEST


def test_go_vendor_classified_as_vendor():
    cfg = get_lang("go")
    zone_map = FileZoneMap(
        ["pkg/foo.go", "vendor/lib/bar.go"],
        cfg.zone_rules,
        rel_fn=lambda path: path,
    )
    assert zone_map.get("vendor/lib/bar.go") == Zone.VENDOR


def test_strip_test_markers():
    hook = get_lang_hook("go", "test_coverage")
    assert hook.strip_test_markers("utils_test.go") == "utils.go"
    assert hook.strip_test_markers("utils.go") is None


def test_map_test_to_source():
    hook = get_lang_hook("go", "test_coverage")
    prod = {"pkg/foo.go", "pkg/bar.go"}
    assert hook.map_test_to_source("pkg/foo_test.go", prod) == "pkg/foo.go"
    assert hook.map_test_to_source("pkg/baz_test.go", prod) is None
    assert hook.map_test_to_source("pkg/helpers.go", prod) is None
