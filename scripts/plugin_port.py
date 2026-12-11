#!/usr/bin/env python3
"""Convert Codex and Claude Code plugin packages and marketplaces.

The converter is intentionally conservative: it copies the entire source tree
first, rewrites only the active target-host surfaces, and records any semantic
loss or preserved-only component in .plugin-portability/report.json.
"""

from __future__ import annotations

import argparse
import errno
import datetime
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

try:
    import yaml
except Exception:  # pragma: no cover - exercised only on minimal hosts
    yaml = None  # type: ignore[assignment]


CODEX_MANIFEST = Path(".codex-plugin/plugin.json")
CLAUDE_MANIFEST = Path(".claude-plugin/plugin.json")
AGENT_PLUGIN_MANIFEST = Path("plugin.json")
AGENT_PLUGIN_SCHEMA_PREFIX = "https://agent-plugins.org/schemas/"
AGENT_PLUGIN_SCHEMA = f"{AGENT_PLUGIN_SCHEMA_PREFIX}1.0.0/plugin.schema.json"
AGENT_PLUGIN_CODEX_HOOKS = "extensions.com.openai.hooks"
CODEX_MARKETPLACE = Path(".agents/plugins/marketplace.json")
CLAUDE_MARKETPLACE = Path(".claude-plugin/marketplace.json")
PORTABILITY_DIR = Path(".plugin-portability")
REPORT_NAME = "report.json"
REPORT_SCHEMA_VERSION = "1.0"
SKILL_ENTRYPOINT_NAMES = ("SKILL.md", "skill.md")
GENERATED_JUNK_DIRECTORY_NAMES = frozenset({"__pycache__"})
GENERATED_JUNK_FILE_NAMES = frozenset({".DS_Store", "Thumbs.db"})
GENERATED_JUNK_FILE_SUFFIXES = frozenset({".pyc", ".pyo", ".pyd"})

EXIT_USER_ERROR = 2
EXIT_VALIDATION_FAILED = 3
EXIT_EXTERNAL_TOOL_UNAVAILABLE = 4

SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\."
    r"(0|[1-9]\d*)\."
    r"(0|[1-9]\d*)"
    r"(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\."
    r"(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
HEX_COLOR_RE = re.compile(r"^#[0-9A-F]{6}$", re.IGNORECASE)

CODEX_ALLOWED_MANIFEST_KEYS = {
    "id",
    "name",
    "version",
    "description",
    "skills",
    "apps",
    "mcpServers",
    "interface",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
}

CODEX_ALLOWED_INTERFACE_KEYS = {
    "displayName",
    "shortDescription",
    "longDescription",
    "developerName",
    "category",
    "capabilities",
    "websiteURL",
    "privacyPolicyURL",
    "termsOfServiceURL",
    "brandColor",
    "composerIcon",
    "logo",
    "screenshots",
    "defaultPrompt",
    "default_prompt",
}

CODEX_EVENTS = {
    "SessionStart",
    "SubagentStart",
    "PreToolUse",
    "PermissionRequest",
    "PostToolUse",
    "PreCompact",
    "PostCompact",
    "UserPromptSubmit",
    "SubagentStop",
    "Stop",
}

CLAUDE_DEFAULT_COMPONENTS = {
    "skills": Path("skills"),
    "commands": Path("commands"),
    "agents": Path("agents"),
    "hooks": Path("hooks/hooks.json"),
    "mcpServers": Path(".mcp.json"),
    "lspServers": Path(".lsp.json"),
    "outputStyles": Path("output-styles"),
    "themes": Path("themes"),
    "monitors": Path("monitors/monitors.json"),
    "bin": Path("bin"),
    "settings": Path("settings.json"),
}


class PluginPortError(RuntimeError):
    """Expected, user-facing converter failure."""

    def __init__(self, message: str, *, exit_code: int = EXIT_USER_ERROR) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@dataclass
class Report:
    source: str
    target: str
    source_root: str
    output_root: str
    mode: str
    schema_version: str = REPORT_SCHEMA_VERSION
    status: str = "success"
    support_level: str = "supported"
    warnings: list[str] = field(default_factory=list)
    unsupported: list[dict[str, Any]] = field(default_factory=list)
    preserved_only: list[dict[str, Any]] = field(default_factory=list)
    mappings: list[dict[str, Any]] = field(default_factory=list)
    files_copied: list[str] = field(default_factory=list)
    validations: list[dict[str, Any]] = field(default_factory=list)
    validation_summary: dict[str, Any] = field(default_factory=dict)
    executable_surfaces: list[dict[str, Any]] = field(default_factory=list)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def add_unsupported(self, kind: str, path: str, reason: str, *, active: bool = False) -> None:
        item = {"kind": kind, "path": path, "reason": reason, "active_in_target": active}
        if item not in self.unsupported:
            self.unsupported.append(item)

    def add_preserved(self, kind: str, path: str, reason: str) -> None:
        item = {"kind": kind, "path": path, "reason": reason}
        if item not in self.preserved_only:
            self.preserved_only.append(item)

    def add_mapping(self, source: str, target: str, reason: str) -> None:
        self.mappings.append({"source": source, "target": target, "reason": reason})

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "source": self.source,
            "target": self.target,
            "source_root": self.source_root,
            "output_root": self.output_root,
            "mode": self.mode,
            "status": self.status,
            "support_level": self.support_level,
            "warnings": self.warnings,
            "unsupported": self.unsupported,
            "preserved_only": self.preserved_only,
            "mappings": self.mappings,
            "files_copied": self.files_copied,
            "validations": self.validations,
            "validation_summary": self.validation_summary,
            "executable_surfaces": self.executable_surfaces,
        }

    def summary_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "source": self.source,
            "target": self.target,
            "source_root": self.source_root,
            "output_root": self.output_root,
            "mode": self.mode,
            "status": self.status,
            "support_level": self.support_level,
            "warnings_count": len(self.warnings),
            "unsupported_count": len(self.unsupported),
            "preserved_only_count": len(self.preserved_only),
            "executable_surfaces_count": len(self.executable_surfaces),
            "validation_summary": self.validation_summary,
        }


@dataclass
class PluginPackage:
    root: Path
    host: str
    name: str
    codex_manifest: dict[str, Any] | None
    claude_manifest: dict[str, Any] | None
    components: dict[str, list[str]]
    files: list[str]
    agent_plugin_manifest: dict[str, Any] | None = None


@dataclass(frozen=True)
class AgentDocument:
    name: str
    source_name: str
    source_path: Path
    path: Path
    content: str
    warnings: tuple[str, ...] = ()
    origin: str = ""


def _agent_files(root: Path, host: str) -> list[Path]:
    directory = root / (".codex/agents" if host == "codex" else "agents")
    suffix = "*.toml" if host == "codex" else "*.md"
    files = set(directory.rglob(suffix)) if directory.is_dir() else set()
    manifest_path = root / CLAUDE_MANIFEST
    if not manifest_path.is_file() and not (root / CODEX_MANIFEST).is_file():
        manifest_path = root / "plugin.json"
    if host == "claude" and manifest_path.is_file():
        declared = load_json(manifest_path).get("agents", [])
        if isinstance(declared, str):
            declared = [declared]
        if not isinstance(declared, list) or any(not isinstance(item, str) for item in declared):
            die(f"{manifest_path}: agents must be a path or list of paths")
        for item in declared:
            path = root / item
            if not item.startswith("./") or ".." in Path(item).parts or not path.resolve().is_relative_to(root.resolve()):
                die(f"{manifest_path}: agent path escapes the plugin root, climbs with .., or lacks ./ prefix: {item}")
            if not path.is_file() or path.suffix != ".md":
                die(f"{manifest_path}: agent path must name an existing Markdown file: {item}")
            files.add(path)
    for path in files:
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
            die(f"{path}: agent definitions must be regular files inside the plugin root")
    return sorted(files)


def _agent_string(value: Any, field_name: str, path: Path) -> str:
    if not isinstance(value, str) or not value.strip():
        die(f"{path}: agent {field_name} must be a non-empty string")
    return value


def _agent_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeError as exc:
        die(f"{path}: agent file must be UTF-8: {exc}")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
    if match is None:
        if text.startswith(("---\n", "---\r\n")):
            die(f"{path}: agent frontmatter has no closing delimiter")
        return {}, text
    return load_yaml_text(match.group(1), path=path), text[match.end():]


def _toml_string(value: str) -> str:
    # JSON escapes every control character TOML forbids except DEL, which a TOML basic string must escape too.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def _toml_value(value: Any) -> str:
    if isinstance(value, str):
        return _toml_string(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (datetime.date, datetime.time)):  # datetime.datetime is a date; isoformat is TOML's own form
        return value.isoformat()
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{_toml_string(key)} = {_toml_value(item)}" for key, item in value.items()) + " }"
    die(f"unsupported agent TOML value: {type(value).__name__}")


# The only concepts both hosts' agents share. Conversion translates these and nothing else: every other key belongs to
# its own host, and a host that does not know a key cannot honor it. Same-host projection keeps every key unchanged.
PORTABLE_AGENT_FIELDS = {"claude": {"name", "description", "model", "effort"},
                         "codex": {"name", "description", "developer_instructions", "model", "model_reasoning_effort"}}
# Keys whose loss changes no permission: conversion drops them with a warning instead of refusing the agent.
ADVISORY_AGENT_FIELDS = {"claude": {"background", "is_background", "color"}, "codex": {"nickname_candidates"}}


def _read_agent(root: Path, host: str, path: Path, *, relocating: bool) -> tuple[str, dict[str, Any], str, str]:
    """Return (identity, fields, description, instructions); identity is the name the host registers, without a plugin prefix."""
    if host == "claude":
        metadata, body = _agent_frontmatter(path)
        name = _agent_string(metadata.get("name", path.stem), "name", path).strip()
        description = _agent_string(metadata.get("description", first_text_paragraph(body) or f"{name} agent."), "description", path)
        _agent_string(body, "instructions", path)
        # Claude registers agents/review/security.md named internal-label as plugin:review:internal-label.
        agent_root = root / "agents"
        subdirectories = path.parent.relative_to(agent_root).parts if path.is_relative_to(agent_root) else ()
        return ":".join((*subdirectories, name)), dict(metadata), description, body
    try:
        fields = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeError) as exc:
        die(f"{path}: invalid agent TOML: {exc}")
    # Codex ignores a discovered role file without these, so a projection without them would register nothing.
    name = _agent_string(fields.get("name"), "name", path).strip()
    description = _agent_string(fields.get("description"), "description", path)
    body = _agent_string(fields.get("developer_instructions"), "developer_instructions", path)
    skills = fields.get("skills")
    entries = skills.get("config") if isinstance(skills, dict) else None
    if relocating and isinstance(entries, list) and any(isinstance(entry, dict) and isinstance(entry.get("path"), str) and not Path(entry["path"]).is_absolute() for entry in entries):
        die(f"{path.relative_to(root)}: cannot preserve relative skills.config paths when projecting an agent; use absolute skill paths")
    return name, fields, description, body


def agent_documents(
    root: Path,
    target: str,
    model_map: dict[str, str] | None = None,
    *,
    namespace: str | None = None,
    source_host: str | None = None,
) -> list[AgentDocument]:
    """Render native definitions without registering them or modifying the source.

    A package's own host is authoritative when it names one. A dual package uses each agent's native definition for the
    target and converts only the agents that have none, so shipping a native file is how an author keeps an agent whose
    settings cannot be converted.
    """
    if target not in {"codex", "claude"} or source_host not in {None, "dual", "codex", "claude"}:
        die("agent host must be codex or claude")
    if namespace is not None and (target != "codex" or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", namespace)):
        die("agent namespace requires Codex and a lowercase plugin identifier")
    root = root.resolve()
    other = "claude" if target == "codex" else "codex"
    if source_host in {target, other}:
        # A single-host package's own definitions are its agents, even when there are none: the other host's files are stale.
        plan = [(source_host, path) for path in _agent_files(root, source_host)]
    else:
        plan = [(target, path) for path in _agent_files(root, target)] + [(other, path) for path in _agent_files(root, other)]
    documents: list[AgentDocument] = []
    native_identities: set[str] = set()
    names: set[str] = set()
    outputs: set[Path] = set()
    for origin, path in plan:
        source_path = path.relative_to(root)
        identity, fields, description, body = _read_agent(root, origin, path, relocating=namespace is not None)
        if origin == target:
            native_identities.add(identity)
        elif identity in native_identities:
            continue  # this agent's native definition for the target supersedes converting it
        warnings: list[str] = []
        if origin != target:
            unsupported = set(fields) - PORTABLE_AGENT_FIELDS[origin] - ADVISORY_AGENT_FIELDS[origin]
            if unsupported:
                die(f"{source_path}: cannot preserve agent fields in {target}: {', '.join(sorted(unsupported))}; "
                    f"keep this agent on {origin}, or add a native {target} definition for it, which is used instead of converting it")
            for key in sorted(set(fields) & ADVISORY_AGENT_FIELDS[origin]):
                warnings.append(f"{source_path}: {key} is advisory metadata and is not enforced in {target}")
            converted: dict[str, Any] = {"name": identity, "description": description}
            model = fields.get("model")
            if model is not None:
                _agent_string(model, "model", path)
                if model != "inherit":
                    mapped = (model_map or {}).get(model)
                    if not isinstance(mapped, str) or not mapped.strip():
                        die(f"{source_path}: model {model!r} requires an explicit --agent-model SOURCE=TARGET mapping for {target}")
                    if mapped != "inherit":
                        converted["model"] = mapped
                    warnings.append(f"{source_path}: model {model!r} mapped explicitly to {mapped!r}; target availability is not verified")
            effort_key = "effort" if origin == "claude" else "model_reasoning_effort"
            if effort_key in fields:
                effort = fields[effort_key]
                if effort not in {"low", "medium", "high", "xhigh", "max"}:
                    die(f"{source_path}: cannot preserve agent effort {effort!r} in {target}")
                converted["model_reasoning_effort" if target == "codex" else "effort"] = effort
                warnings.append(f"{source_path}: effort {effort!r} retains its label; support depends on the target model")
            fields = converted
        if target == "codex":
            invocation = f"{namespace}:{identity}" if namespace else identity
            fields = {**fields, "name": invocation, "description": description, "developer_instructions": body}
            content = "".join(f"{_toml_string(key)} = {_toml_value(value)}\n" for key, value in fields.items())
            base = root / (".codex/agents" if origin == "codex" else "agents")
            relative = path.relative_to(base) if path.is_relative_to(base) else Path(path.name)
            destination = Path(".codex/agents") / relative.with_suffix(".toml")
        else:
            parts = identity.split(":")
            if any(part in {"", ".", ".."} or any(character in part for character in ("/", "\\", "\x00")) for part in parts):
                die(f"{source_path}: cannot preserve agent name {identity!r} as a Claude filename")
            name = parts[-1]
            if name.startswith("-") or len(name) > 256:
                die(f"{source_path}: cannot preserve agent name {name!r} in Claude; use a name without colons, at most 256 characters")
            fields = {key: value for key, value in fields.items() if key != "developer_instructions"}
            fields.update(name=name, description=description)
            content = f"---\n{dump_yaml_data(fields)}\n---\n{body}"
            if origin == "claude":
                destination = source_path  # a native Claude agent stays where its plugin declares it
            else:
                destination = Path("agents", *parts[:-1], name + ".md")
            invocation = identity
        real_destination = (root / destination).resolve()  # a folder alias can give two spellings one file
        if invocation in names or real_destination in outputs:
            die(f"{root}: duplicate agent name or output path: {invocation}")
        names.add(invocation)
        outputs.add(real_destination)
        documents.append(AgentDocument(invocation, identity, source_path, destination, content, tuple(warnings), origin))
    return documents


def die(message: str, *, exit_code: int = EXIT_USER_ERROR) -> None:
    raise PluginPortError(message, exit_code=exit_code)


def load_json(path: Path, *, exit_code: int = EXIT_USER_ERROR) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"{path}: invalid JSON: {exc}", exit_code=exit_code)
    if not isinstance(data, dict):
        die(f"{path}: expected a JSON object", exit_code=exit_code)
    return data


def write_generated_text(path: Path, text: str) -> None:
    """Write a file the converter produces as a regular file, replacing a link a package left there, never following it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        path.unlink()
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, data: dict[str, Any]) -> None:
    write_generated_text(path, json.dumps(data, indent=2, sort_keys=False) + "\n")


def slugify(value: str, *, fallback: str = "plugin") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        slug = fallback
    return slug[:64].strip("-") or fallback


def display_name(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-") if part)


def first_text_paragraph(markdown: str) -> str:
    for block in re.split(r"\n\s*\n", markdown.strip()):
        text = " ".join(line.strip("#*` -") for line in block.splitlines()).strip()
        if text:
            return text
    return ""


def safe_description(value: str, fallback: str) -> str:
    value = " ".join(str(value or "").split())
    if not value:
        value = fallback
    return value[:1024]


def ensure_yaml() -> None:
    if yaml is None:
        die("PyYAML is required for plugin YAML/frontmatter conversion")


def load_yaml_text(text: str, *, path: Path) -> dict[str, Any]:
    ensure_yaml()
    if not text.strip():
        return {}
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        die(f"{path}: YAML frontmatter failed to parse: {exc}")
    if data is None:
        return {}
    if not isinstance(data, dict):
        die(f"{path}: YAML frontmatter must be a mapping")
    return dict(data)


def dump_yaml_data(data: dict[str, Any]) -> str:
    ensure_yaml()
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=False).strip()


def split_frontmatter(path: Path) -> tuple[dict[str, Any], str, bool, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text, False, ""
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text, False, ""
    raw = text[4:end]
    after = text[end + len("\n---") :]
    if after.startswith("\n"):
        after = after[1:]
    return load_yaml_text(raw, path=path), after, True, raw


def split_frontmatter_unparsed(path: Path) -> tuple[str, str, bool]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return "", text, False
    end = text.find("\n---", 4)
    if end == -1:
        return "", text, False
    raw = text[4:end]
    after = text[end + len("\n---") :]
    if after.startswith("\n"):
        after = after[1:]
    return raw, after, True


def split_component_frontmatter(
    path: Path,
    root: Path,
    report: Report,
    *,
    kind: str,
    mode: str,
) -> tuple[dict[str, Any], str, bool, str]:
    try:
        return split_frontmatter(path)
    except PluginPortError as exc:
        if mode == "strict":
            raise
        raw_frontmatter, body, had_frontmatter = split_frontmatter_unparsed(path)
        rel = path.relative_to(root).as_posix()
        report.warn(f"{rel}: invalid Claude {kind} frontmatter ignored during best-effort conversion")
        detail = str(exc).replace(str(root), report.output_root)
        report.add_unsupported(
            f"{kind}-frontmatter",
            rel,
            f"Frontmatter could not be parsed and was replaced with generated metadata: {detail}",
            active=True,
        )
        return {}, body, had_frontmatter, raw_frontmatter


def write_frontmatter(path: Path, data: dict[str, Any], body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_generated_text(path, f"---\n{dump_yaml_data(data)}\n---\n\n{body.lstrip()}")


# A command already written against the dual-host fallback is correct on BOTH
# hosts; rewriting either variable inside it degrades portability (observed:
# claude->codex turned it into the degenerate ${PLUGIN_ROOT:-${PLUGIN_ROOT}}).
DUAL_HOST_ROOT = "${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT}}"
_DUAL_HOST_SENTINEL = "\x00plugin-port-dual-root\x00"


def recursive_replace(value: Any, replacements: dict[str, str]) -> Any:
    if isinstance(value, str):
        result = value.replace(DUAL_HOST_ROOT, _DUAL_HOST_SENTINEL)
        for old, new in replacements.items():
            result = result.replace(old, new)
        return result.replace(_DUAL_HOST_SENTINEL, DUAL_HOST_ROOT)
    if isinstance(value, list):
        return [recursive_replace(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: recursive_replace(item, replacements) for key, item in value.items()}
    return value


def is_relative_file_ref(value: str) -> bool:
    return value.startswith("./") or value.startswith("../")


def mcp_path_escapes_plugin(value: str) -> bool:
    normalized = value.replace("\\", "/")
    root_prefixes = (
        "${PLUGIN_ROOT}/",
        "$PLUGIN_ROOT/",
        "${CLAUDE_PLUGIN_ROOT}/",
        "$CLAUDE_PLUGIN_ROOT/",
    )
    candidate: str | None = None
    if normalized in {"..", "."} or normalized.startswith(("./", "../")):
        candidate = normalized
    else:
        for prefix in root_prefixes:
            if normalized.startswith(prefix):
                candidate = normalized[len(prefix) :]
                break
    if candidate is None:
        return False
    return ".." in PurePosixPath(candidate).parts


def validate_mcp_runtime_paths(servers: dict[str, Any]) -> None:
    for server_name, server in servers.items():
        if not isinstance(server, dict):
            continue
        values: list[str] = []
        for field_name in ("cwd", "command"):
            value = server.get(field_name)
            if isinstance(value, str):
                values.append(value)
        args = server.get("args")
        if isinstance(args, list):
            values.extend(value for value in args if isinstance(value, str))
        for value in values:
            if mcp_path_escapes_plugin(value):
                die(f"MCP server {server_name!r} path escapes the plugin root")


def claude_plugin_root_ref(value: str) -> str:
    if value.startswith("./"):
        return "${CLAUDE_PLUGIN_ROOT}/" + value[2:]
    if value.startswith("../"):
        return "${CLAUDE_PLUGIN_ROOT}/" + value
    return value


def normalize_claude_mcp_servers(servers: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for name, server in servers.items():
        if not isinstance(server, dict):
            normalized[name] = server
            continue
        server_out = dict(server)
        cwd = server_out.get("cwd")
        if isinstance(cwd, str) and cwd.strip() in ("", ".", "./"):
            server_out["cwd"] = "${CLAUDE_PLUGIN_ROOT}"
        command = server_out.get("command")
        if isinstance(command, str) and is_relative_file_ref(command):
            server_out["command"] = claude_plugin_root_ref(command)
        args = server_out.get("args")
        if isinstance(args, list):
            server_out["args"] = [
                claude_plugin_root_ref(arg) if isinstance(arg, str) and is_relative_file_ref(arg) else arg
                for arg in args
            ]
        normalized[name] = server_out
    return normalized


def normalize_mcp_config(data: dict[str, Any], *, target: str) -> dict[str, Any]:
    if "mcpServers" in data and isinstance(data["mcpServers"], dict):
        servers = data["mcpServers"]
    elif "mcp_servers" in data and isinstance(data["mcp_servers"], dict):
        servers = data["mcp_servers"]
    else:
        ignored = {"metadata", "$schema"}
        servers = {key: value for key, value in data.items() if key not in ignored}
    validate_mcp_runtime_paths(servers)
    replacements = (
        {
            "${CLAUDE_PLUGIN_ROOT}": "${PLUGIN_ROOT}",
            "$CLAUDE_PLUGIN_ROOT": "$PLUGIN_ROOT",
            "${CLAUDE_PLUGIN_DATA}": "${PLUGIN_DATA}",
            "$CLAUDE_PLUGIN_DATA": "$PLUGIN_DATA",
        }
        if target == "codex"
        else {
            "${PLUGIN_ROOT}": "${CLAUDE_PLUGIN_ROOT}",
            "$PLUGIN_ROOT": "${CLAUDE_PLUGIN_ROOT}",
            "${PLUGIN_DATA}": "${CLAUDE_PLUGIN_DATA}",
            "$PLUGIN_DATA": "${CLAUDE_PLUGIN_DATA}",
        }
    )
    normalized = recursive_replace(servers, replacements)
    if target == "claude":
        normalized = normalize_claude_mcp_servers(normalized)
    return {"mcpServers": normalized}


def is_private_operational(path: Path, root: Path) -> bool:
    """Repository-local evidence and runtime state are not plugin payloads."""
    return any(part == ".local" or part.startswith(".local-") for part in path.relative_to(root).parts)


def is_generated_junk(path: Path, root: Path) -> bool:
    if is_private_operational(path, root):
        return True
    relative = path.relative_to(root)
    if relative.name in GENERATED_JUNK_DIRECTORY_NAMES:
        return True
    if any(part in GENERATED_JUNK_DIRECTORY_NAMES for part in relative.parent.parts):
        return True
    is_directory = not path.is_symlink() and path.is_dir()
    if is_directory:
        return False
    return (
        relative.name in GENERATED_JUNK_FILE_NAMES
        or relative.suffix in GENERATED_JUNK_FILE_SUFFIXES
    )


def copytree_generated_junk_ignore(source_root: Path) -> Callable[[str, list[str]], list[str]]:
    def ignore(directory: str, names: list[str]) -> list[str]:
        parent = Path(directory)
        return [name for name in names if is_generated_junk(parent / name, source_root)]

    return ignore


def validate_symlink_tree(root: Path, *, exit_code: int = EXIT_USER_ERROR) -> None:
    walk_error: OSError | None = None

    def remember_walk_error(exc: OSError) -> None:
        nonlocal walk_error
        if walk_error is None:
            walk_error = exc

    for directory, directory_names, file_names in os.walk(
        root,
        topdown=True,
        onerror=remember_walk_error,
        followlinks=False,
    ):
        directory_names[:] = [name for name in directory_names if not is_private_operational(Path(directory) / name, root)]
        for name in sorted((*directory_names, *file_names)):
            link = Path(directory) / name
            if is_private_operational(link, root):
                continue
            if not link.is_symlink():
                continue
            relative = link.relative_to(root).as_posix()
            try:
                target = link.resolve(strict=True)
            except FileNotFoundError:
                die(
                    f"{root}: symlink '{relative}' is broken because its target does not exist",
                    exit_code=exit_code,
                )
            except RuntimeError:
                die(f"{root}: symlink '{relative}' contains a symlink loop", exit_code=exit_code)
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    die(f"{root}: symlink '{relative}' contains a symlink loop", exit_code=exit_code)
                die(f"{root}: symlink '{relative}' cannot be resolved: {exc}", exit_code=exit_code)
            try:
                target.relative_to(root)
            except ValueError:
                die(
                    f"{root}: symlink '{relative}' resolves outside the plugin root to {target}",
                    exit_code=exit_code,
                )
    if walk_error is not None:
        die(f"{root}: cannot inspect the complete plugin tree: {walk_error}", exit_code=exit_code)


def rel_files(root: Path) -> list[str]:
    files: list[str] = []
    for path in sorted(root.rglob("*")):
        if is_generated_junk(path, root):
            continue
        if path.is_file() or path.is_symlink():
            files.append(path.relative_to(root).as_posix())
    return files


def report_support_level(report: Report) -> str:
    if report.unsupported:
        return "best-effort-lossy" if report.mode == "best-effort" else "unsupported"
    if report.preserved_only:
        return "supported-with-preserved-surfaces"
    return "supported"


def add_surface(surfaces: list[dict[str, Any]], kind: str, path: Path, root: Path, reason: str, *, active: bool) -> None:
    if not path.exists():
        return
    item = {
        "kind": kind,
        "path": path.relative_to(root).as_posix(),
        "active_in_target": active,
        "reason": reason,
    }
    if item not in surfaces:
        surfaces.append(item)


def add_executable_payloads(
    surfaces: list[dict[str, Any]],
    directory: Path,
    root: Path,
    reason: str,
) -> None:
    if not directory.is_dir():
        return
    for path in sorted(directory.rglob("*")):
        if is_generated_junk(path, root) or not path.is_file():
            continue
        if not path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH):
            continue
        add_surface(surfaces, "binary", path, root, reason, active=True)


def collect_executable_surfaces(
    root: Path, target: str, *, native_hook_sources: tuple[str, ...] | None = None,
) -> list[dict[str, Any]]:
    surfaces: list[dict[str, Any]] = []
    if native_hook_sources is not None:
        for path in dict.fromkeys(native_hook_sources):
            surfaces.append({
                "kind": "hooks",
                "path": path,
                "active_in_target": True,
                "reason": "Declared by the root Agent Plugin; hook execution and approval depend on Codex",
            })
    else:
        for path in ("hooks/hooks.json", "hooks.json"):
            add_surface(
                surfaces,
                "hooks",
                root / path,
                root,
                "Hook command handlers may execute during plugin runtime",
                active=True,
            )
    add_surface(
        surfaces,
        "mcp",
        root / ".mcp.json",
        root,
        "MCP server definitions may launch local or remote processes",
        active=True,
    )
    add_surface(
        surfaces,
        "apps",
        root / ".app.json",
        root,
        "Codex app connector mappings may require install-time or use-time auth",
        active=target == "codex",
    )
    add_surface(
        surfaces,
        "bin",
        root / "bin",
        root,
        "Plugin bin files may be invoked by plugin commands or runtime helpers",
        active=target == "claude",
    )
    add_surface(
        surfaces,
        "scripts",
        root / "scripts",
        root,
        "Copied scripts may be invoked by hooks, commands, or MCP servers",
        active=True,
    )
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for skill_dir in sorted(skills_dir.iterdir(), key=lambda path: path.name):
            if not skill_dir.is_dir() or skill_entrypoint_path(skill_dir) is None:
                continue
            add_surface(
                surfaces,
                "scripts",
                skill_dir / "scripts",
                root,
                "Skill-local scripts may be invoked while the skill is active",
                active=True,
            )
            add_executable_payloads(
                surfaces,
                skill_dir / "dist",
                root,
                "Skill-local packaged binaries may be invoked by skill launchers",
            )
    add_surface(
        surfaces,
        "settings",
        root / "settings.json",
        root,
        "Claude settings may affect plugin runtime behavior",
        active=target == "claude",
    )
    for rel in (
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "pyproject.toml",
        "requirements.txt",
        "requirements-dev.txt",
        "uv.lock",
    ):
        add_surface(
            surfaces,
            "dependency-manifest",
            root / rel,
            root,
            "Dependency manifest may influence runtime installation or execution",
            active=False,
        )
    return surfaces


def finalize_report(
    report: Report, root: Path, *, native_hook_sources: tuple[str, ...] | None = None,
) -> Report:
    target_host = report.target.removesuffix("-marketplace").removesuffix("-validation")
    report.executable_surfaces = collect_executable_surfaces(root, target_host, native_hook_sources=native_hook_sources)
    report.support_level = report_support_level(report)
    report.files_copied = rel_files(root)
    return report


def skill_entrypoint_path(skill_dir: Path) -> Path | None:
    for filename in SKILL_ENTRYPOINT_NAMES:
        path = skill_dir / filename
        if path.is_file():
            return path
    return None


def skill_entrypoint_paths(root: Path) -> list[Path]:
    paths: list[Path] = []
    root_skill = skill_entrypoint_path(root)
    if root_skill is not None:
        paths.append(root_skill)
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for skill_dir in sorted(skills_dir.iterdir(), key=lambda path: path.name):
            if not skill_dir.is_dir():
                continue
            skill = skill_entrypoint_path(skill_dir)
            if skill is not None:
                paths.append(skill)
    return paths


def component_inventory(root: Path) -> dict[str, list[str]]:
    components: dict[str, list[str]] = {
        "skills": [],
        "commands": [],
        "agents": [],
        "hooks": [],
        "mcpServers": [],
        "apps": [],
        "lspServers": [],
        "outputStyles": [],
        "themes": [],
        "monitors": [],
        "bin": [],
        "settings": [],
        "assets": [],
    }
    for skill in skill_entrypoint_paths(root):
        components["skills"].append(skill.relative_to(root).as_posix())
    commands_dir = root / "commands"
    if commands_dir.exists():
        for command in sorted(commands_dir.rglob("*.md")):
            components["commands"].append(command.relative_to(root).as_posix())
    agents_dir = root / "agents"
    if agents_dir.exists():
        for agent in sorted(agents_dir.rglob("*.md")):
            components["agents"].append(agent.relative_to(root).as_posix())
    for hook in (root / "hooks").glob("*.json") if (root / "hooks").exists() else []:
        components["hooks"].append(hook.relative_to(root).as_posix())
    if (root / "hooks.json").exists():
        components["hooks"].append("hooks.json")
    if (root / ".mcp.json").exists():
        components["mcpServers"].append(".mcp.json")
    if (root / ".app.json").exists():
        components["apps"].append(".app.json")
    if (root / ".lsp.json").exists():
        components["lspServers"].append(".lsp.json")
    output_styles = root / "output-styles"
    if output_styles.exists():
        components["outputStyles"].extend(
            path.relative_to(root).as_posix() for path in sorted(output_styles.rglob("*.md"))
        )
    themes = root / "themes"
    if themes.exists():
        components["themes"].extend(
            path.relative_to(root).as_posix() for path in sorted(themes.rglob("*.json"))
        )
    monitors = root / "monitors"
    if monitors.exists():
        components["monitors"].extend(
            path.relative_to(root).as_posix() for path in sorted(monitors.rglob("*.json"))
        )
    bin_dir = root / "bin"
    if bin_dir.exists():
        components["bin"].extend(
            path.relative_to(root).as_posix() for path in sorted(bin_dir.rglob("*")) if path.is_file()
        )
    if (root / "settings.json").exists():
        components["settings"].append("settings.json")
    assets = root / "assets"
    if assets.exists():
        components["assets"].extend(
            path.relative_to(root).as_posix() for path in sorted(assets.rglob("*")) if path.is_file()
        )
    return {key: values for key, values in components.items() if values}


def load_root_agent_plugin_manifest(
    root: Path, *, require_agent_schema: bool, codex_target: bool, exit_code: int,
) -> dict[str, Any] | None:
    path = root / AGENT_PLUGIN_MANIFEST
    if path.is_symlink():
        # Codex will not fall back to a legacy overlay when the root manifest is a link.
        die(f"{path}: the root Agent Plugin manifest must be a regular file, not a symlink", exit_code=exit_code)
    if codex_target:
        # Codex considers an existing non-file root entry authoritative enough to
        # refuse discovery; even a valid legacy overlay does not override it.
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            return None
        except OSError as exc:
            die(f"{path}: cannot inspect root plugin.json for Codex: {exc}", exit_code=exit_code)
        if not stat.S_ISREG(metadata.st_mode):
            die(f"{path}: root plugin.json must be a regular file for Codex", exit_code=exit_code)
    elif not path.is_file():
        return None
    try:
        manifest = load_json(path, exit_code=exit_code)
    except (OSError, UnicodeError, PluginPortError) as exc:
        # A legacy package may have an unrelated plugin.json alongside its real manifest.
        if require_agent_schema:
            die(str(exc), exit_code=exit_code)
        return None
    schema = manifest.get("$schema")
    if schema != AGENT_PLUGIN_SCHEMA:
        if codex_target and isinstance(schema, str) and schema.startswith(AGENT_PLUGIN_SCHEMA_PREFIX):
            die(
                f"{path}: unsupported Agent Plugin schema {schema!r} for Codex; supported schema: {AGENT_PLUGIN_SCHEMA}",
                exit_code=exit_code,
            )
        if require_agent_schema:
            die(f"{path}: unrecognized portable plugin schema", exit_code=exit_code)
        return None
    return manifest


def codex_agent_plugin_extension(pkg: PluginPackage) -> dict[str, Any]:
    extensions = (pkg.agent_plugin_manifest or {}).get("extensions")
    extension = extensions.get("com.openai") if isinstance(extensions, dict) else None
    return extension if isinstance(extension, dict) else {}


def require_agent_plugin_hook_target(pkg: PluginPackage, target: str, *, exit_code: int = EXIT_USER_ERROR) -> None:
    if target != "codex" and "hooks" in codex_agent_plugin_extension(pkg):
        die(
            f"{pkg.root / AGENT_PLUGIN_MANIFEST}: {AGENT_PLUGIN_CODEX_HOOKS} declares native Codex hooks "
            "that cannot be preserved safely for Claude; keep this package on Codex",
            exit_code=exit_code,
        )


def native_agent_plugin_name(pkg: PluginPackage, *, exit_code: int = EXIT_USER_ERROR) -> str:
    name = (pkg.agent_plugin_manifest or {}).get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?", name) or ".." in name or "--" in name:
        die(
            f"{pkg.root / AGENT_PLUGIN_MANIFEST}: invalid Agent Plugin name for native Codex preservation",
            exit_code=exit_code,
        )
    return name


def validate_native_hook_wrapper(payload: dict[str, Any], label: str, *, exit_code: int) -> None:
    # Codex's HooksFile wrapper has optional description and hooks fields. Keep handler
    # definitions opaque: this is structural validation, not a hook runtime validator.
    if (
        set(payload) - {"description", "hooks"}
        or payload.get("description") is not None and not isinstance(payload["description"], str)
        or not isinstance(payload.get("hooks", {}), dict)
    ):
        die(f"{label}: expected a hook-file object with a hooks map and optional string description", exit_code=exit_code)
    for groups in payload.get("hooks", {}).values():
        if not isinstance(groups, list) or any(
            not isinstance(group, dict)
            or group.get("matcher") is not None and not isinstance(group["matcher"], str)
            or not isinstance(group.get("hooks", []), list)
            or any(not isinstance(handler, dict) for handler in group.get("hooks", []))
            for group in groups
        ):
            die(f"{label}: hook events must contain lists of matcher groups and handler objects", exit_code=exit_code)


def read_native_hook_file(root: Path, reference: str, label: str, *, exit_code: int) -> str:
    relative = PurePosixPath(reference.removeprefix("./"))
    if (
        not reference.startswith("./") or not relative.parts or relative.is_absolute()
        or any(part == ".." or ":" in part for part in relative.parts)
        or "\\" in reference or "\x00" in reference
    ):
        die(f"{label}: expected a ./-relative hooks file path inside the plugin root: {reference!r}", exit_code=exit_code)
    path = root.joinpath(*relative.parts)
    if relative.parts[0].casefold() == PORTABILITY_DIR.name.casefold() or is_private_operational(path, root):
        die(f"{label}: declared hooks file is in converter-owned or private state: {reference!r}", exit_code=exit_code)
    current = root
    for part in relative.parts:
        current /= part
        try:
            metadata = current.lstat()
        except OSError as exc:
            die(f"{label}: cannot read declared hooks file {reference!r}: {exc}", exit_code=exit_code)
        is_reparse = getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        is_expected = stat.S_ISREG if current == path else stat.S_ISDIR
        if is_reparse or not is_expected(metadata.st_mode):
            die(
                f"{label}: declared hooks path must name a regular file without symlink traversal: {reference!r}",
                exit_code=exit_code,
            )
    if is_generated_junk(path, root):
        die(f"{label}: declared hooks file would be excluded from the output: {reference!r}", exit_code=exit_code)
    try:
        payload = load_json(path, exit_code=exit_code)
    except (OSError, UnicodeError, PluginPortError) as exc:
        die(f"{label}: invalid or unreadable declared hooks file {reference!r}: {exc}", exit_code=exit_code)
    validate_native_hook_wrapper(payload, f"{label} ({reference})", exit_code=exit_code)
    return relative.as_posix()


def native_agent_plugin_hook_sources(pkg: PluginPackage, *, exit_code: int = EXIT_USER_ERROR) -> tuple[str, ...] | None:
    extension = codex_agent_plugin_extension(pkg)
    if "hooks" not in extension:
        return None
    native_agent_plugin_name(pkg, exit_code=exit_code)
    declaration = extension["hooks"]
    values = declaration if isinstance(declaration, list) else [declaration]
    label = f"{pkg.root / AGENT_PLUGIN_MANIFEST}#{AGENT_PLUGIN_CODEX_HOOKS}"
    if all(isinstance(value, str) for value in values):
        return tuple(read_native_hook_file(pkg.root, value, label, exit_code=exit_code) for value in values)
    if all(isinstance(value, dict) for value in values):
        sources = []
        for index, value in enumerate(values):
            suffix = f"[{index}]" if isinstance(declaration, list) else ""
            source = f"{AGENT_PLUGIN_MANIFEST}#{AGENT_PLUGIN_CODEX_HOOKS}{suffix}"
            validate_native_hook_wrapper(value, f"{label}{suffix}", exit_code=exit_code)
            sources.append(source)
        return tuple(sources)
    die(f"{label}: expected a hooks file path, an inline hook-file object, or a homogeneous list of either", exit_code=exit_code)


def detect_plugin(
    root: Path,
    *,
    explicit_host: str | None = None,
    codex_target: bool = False,
    symlink_error_code: int = EXIT_USER_ERROR,
) -> PluginPackage:
    root = root.resolve()
    if not root.exists() or not root.is_dir():
        die(f"{root}: plugin path must be an existing directory")
    validate_symlink_tree(root, exit_code=symlink_error_code)
    codex_manifest = load_json(root / CODEX_MANIFEST) if (root / CODEX_MANIFEST).exists() else None
    claude_manifest = load_json(root / CLAUDE_MANIFEST) if (root / CLAUDE_MANIFEST).exists() else None
    portable = load_root_agent_plugin_manifest(
        root, require_agent_schema=not codex_manifest and not claude_manifest,
        codex_target=codex_target, exit_code=symlink_error_code,
    )
    if portable is not None and not codex_manifest and not claude_manifest:
        _agent_string(portable.get("name"), "plugin name", root / AGENT_PLUGIN_MANIFEST)
        claude_manifest = portable
    components = component_inventory(root)

    if explicit_host:
        host = explicit_host
    elif codex_manifest and not claude_manifest:
        host = "codex"
    elif claude_manifest and not codex_manifest:
        host = "claude"
    elif codex_manifest and claude_manifest:
        host = "dual"
    elif any((root / rel).exists() for rel in CLAUDE_DEFAULT_COMPONENTS.values()):
        host = "claude"
    else:
        die(f"{root}: no Codex or Claude plugin manifest/components found")

    manifest = codex_manifest or claude_manifest or {}
    name = slugify(str(manifest.get("name") or root.name))
    return PluginPackage(
        root=root,
        host=host,
        name=name,
        codex_manifest=codex_manifest,
        claude_manifest=claude_manifest,
        components=components,
        files=rel_files(root),
        agent_plugin_manifest=portable,
    )


def target_manifest_name(pkg: PluginPackage, target: str) -> str:
    if target == "codex":
        if "hooks" in codex_agent_plugin_extension(pkg):
            return native_agent_plugin_name(pkg)
        source = pkg.codex_manifest or {}
        claude = pkg.claude_manifest or {}
        return slugify(str(source.get("name") or claude.get("name") or pkg.name))
    source = pkg.claude_manifest or {}
    codex = pkg.codex_manifest or {}
    return slugify(str(source.get("name") or codex.get("name") or pkg.name))


def preflight_report_slot(source: Path) -> None:
    """Reject copied converter state that cannot hold the new report."""
    state = source / PORTABILITY_DIR
    for path, expected, kind in (
        (state, stat.S_ISDIR, "a directory"),
        (state / REPORT_NAME, stat.S_ISREG, "a regular file"),
    ):
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return
        except OSError as exc:
            raise PluginPortError(f"{path}: could not check the reserved conversion-report path: {exc.strerror or exc}") from exc
        # copy_plugin_tree removes symlinks in either slot without following them.
        if stat.S_ISLNK(mode):
            return
        if not expected(mode):
            die(f"{path}: reserved conversion-report path must be {kind}; move it aside before converting")


def overlap_stat(path: Path) -> os.stat_result | None:
    try:
        return path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise PluginPortError(f"{path}: could not check output separation: {exc.strerror or exc}") from exc


def path_is_within(path: Path, parent: Path) -> bool:
    if path.is_relative_to(parent):
        return True
    # Some filesystems accept spellings resolve() does not canonicalize. Match
    # existing ancestors by identity without guessing case sensitivity or
    # requiring the full output path to exist.
    expected = overlap_stat(parent)
    if expected is None or not expected.st_ino:
        return False
    for ancestor in (path, *path.parents):
        actual = overlap_stat(ancestor)
        if actual is not None and os.path.samestat(actual, expected):
            return True
    return False


def output_contains_source_alias(output: Path, source: Path) -> bool:
    """A source's resolved data can survive while a link used to reach it is lost."""
    pending = [source.absolute()]
    seen: set[Path] = set()
    while pending:
        path = pending.pop()
        for reference in (path, *path.parents):
            if not reference.is_symlink():
                continue
            alias = reference.parent.resolve() / reference.name
            if alias in seen:
                continue
            # The link's directory entry, not its referent, is at risk here.
            if path_is_within(alias.parent, output):
                return True
            seen.add(alias)
            pending.append(alias.parent / alias.readlink())
    return False


def reject_output_overlap(
    output: Path, source: Path, label: str, *, reference: Path, allow_inside: bool = False,
    option: str = "--out",
) -> None:
    """Compare resolved paths, while protecting links used by the original reference."""
    if (
        path_is_within(source, output)
        or (not allow_inside and path_is_within(output, source))
        or output_contains_source_alias(output, reference)
    ):
        die(f"{output}: output path overlaps {label} {reference}; choose a separate {option} directory")


def publish_export(output: Path, *, overwrite: bool, render: Callable[[Path], Report]) -> Report:
    """Render privately on the destination filesystem; only then replace the previous export."""
    prior = overlap_stat(output)
    if prior is not None and not overwrite:
        die(f"{output}: output already exists; pass --overwrite to replace it")
    # A rejected first export must not leave a trail of empty output parents.
    # Its nearest existing ancestor is on the same filesystem as directories we create.
    parent = output.parent
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    try:
        work = Path(tempfile.mkdtemp(prefix=".plugin-port-", dir=parent))
    except OSError as exc:
        raise PluginPortError(f"{output}: could not stage conversion: {exc}") from exc
    # The root skill's generated name inherits the logical export basename.
    staging = work / "new" / output.name
    backup = work / "previous"
    keep_backup = False
    try:
        try:
            report = render(staging)
        except PluginPortError as exc:
            raise PluginPortError(str(exc).replace(str(staging), str(output)), exit_code=exc.exit_code) from exc
        output.parent.mkdir(parents=True, exist_ok=True)
        current = overlap_stat(output)
        if (prior is None) != (current is None) or (
            prior is not None and current is not None and not os.path.samestat(prior, current)
        ):
            die(f"{output}: output changed during conversion; refusing to replace it")
        # Two renames, not an atomic exchange. Retain the old output if promotion
        # fails; never delete a recoverable backup when restoration itself fails.
        if prior is not None:
            keep_backup = True
        try:
            if prior is not None:
                os.replace(output, backup)
            os.replace(staging, output)
        except BaseException as promotion:
            if os.path.lexists(backup):
                try:
                    if os.path.lexists(output):
                        raise FileExistsError(f"{output} is occupied")
                    os.replace(backup, output)
                except OSError as restore:
                    raise PluginPortError(
                        f"{output}: publication failed ({promotion}); could not restore the previous export "
                        f"({restore}); it is preserved at {backup}"
                    ) from promotion
            keep_backup = False
            raise
        keep_backup = False
        return report
    except OSError as exc:
        raise PluginPortError(f"{output}: could not finish conversion: {exc}") from exc
    finally:
        if not keep_backup:
            try:
                shutil.rmtree(work)
            except OSError as exc:
                print(f"warning: could not remove temporary conversion directory {work}: {exc}", file=sys.stderr)


def copy_plugin_tree(source: Path, output: Path) -> None:
    """Copy into a new private staging directory, never into the published export."""
    preflight_report_slot(source)
    validate_symlink_tree(source)
    # The copy leaves generated output out, so a link to it would dangle in a package the converter itself rejects.
    # The portability folder is the converter's own state, so a link into it from elsewhere could steer what is
    # discovered or written there.
    state = source / PORTABILITY_DIR
    for link in [path for path in source.rglob("*") if path.is_symlink() and not is_generated_junk(path, source)]:
        resolved = link.resolve()
        if resolved != source and is_generated_junk(resolved, source):
            die(f"{link.relative_to(source)}: this link points at {resolved.relative_to(source)}, generated output the conversion leaves out; remove the link or point it at kept content")
        if not link.is_relative_to(state) and (resolved == state.resolve() or resolved.is_relative_to(state.resolve())):
            die(f"{link.relative_to(source)}: this link points into {PORTABILITY_DIR}, the converter's own state; remove the link")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        source,
        output,
        symlinks=True,
        ignore=copytree_generated_junk_ignore(source),
    )
    # The portability folder is the converter's own state; a package link there would steer its writes elsewhere.
    portability = output / PORTABILITY_DIR
    if portability.is_symlink():
        portability.unlink()
    elif portability.is_dir():
        for link in [path for path in portability.rglob("*") if path.is_symlink()]:
            link.unlink()
    # A copied link can still reach the source: absolute, spelled through ../source, or chained through another link.
    # Every source link resolves inside the source (validate_symlink_tree), so each copied link is pointed, relatively,
    # at the output path matching its source link's final destination, and no later write can leave the output.
    for link in [path for path in output.rglob("*") if path.is_symlink()]:
        resolved = (source / link.relative_to(output)).resolve()
        if resolved == source or resolved.is_relative_to(source):
            link.unlink()
            link.symlink_to(os.path.relpath(output / resolved.relative_to(source), link.parent))
    # Conversion rewrites active target-host surfaces. Frozen evaluation inputs
    # and release artifacts may legitimately be read-only, but preserving that
    # mode in the staging copy makes normalization fail before conversion can
    # establish the target artifact. Preserve execute bits and never follow
    # symlinks while adding only owner write authority to the copied tree.
    for directory, _, filenames in os.walk(output):
        directory_path = Path(directory)
        if not directory_path.is_symlink():
            directory_path.chmod(stat.S_IMODE(directory_path.stat().st_mode) | stat.S_IWUSR)
        for filename in filenames:
            path = directory_path / filename
            if path.is_symlink():
                continue
            path.chmod(stat.S_IMODE(path.stat().st_mode) | stat.S_IWUSR)


def read_skill_description(
    path: Path,
    root: Path,
    report: Report,
    *,
    mode: str,
) -> tuple[dict[str, Any], str, str, str]:
    try:
        frontmatter, body, _, raw_frontmatter = split_frontmatter(path)
    except PluginPortError as exc:
        if mode == "strict":
            raise
        raw_frontmatter, body, _ = split_frontmatter_unparsed(path)
        rel = path.relative_to(root).as_posix()
        report.warn(f"{rel}: invalid skill frontmatter ignored during best-effort conversion")
        detail = str(exc).replace(str(root), report.output_root)
        report.add_unsupported(
            "skill-frontmatter",
            rel,
            f"Frontmatter could not be parsed and was replaced with generated metadata: {detail}",
            active=True,
        )
        frontmatter = {}
    fallback = first_text_paragraph(body) or f"Skill converted from {path.parent.name}."
    description = safe_description(str(frontmatter.get("description", "")), fallback)
    return frontmatter, body, description, raw_frontmatter


def merge_openai_yaml_policy(skill_dir: Path, *, allow_implicit: bool, name: str, description: str) -> None:
    path = skill_dir / "agents/openai.yaml"
    data: dict[str, Any] = {}
    if path.exists():
        data = load_yaml_text(path.read_text(encoding="utf-8"), path=path)
    data.setdefault("interface", {})
    data["interface"].setdefault("display_name", display_name(name))
    data["interface"].setdefault("short_description", description[:160])
    data.setdefault("policy", {})
    data["policy"]["allow_implicit_invocation"] = allow_implicit
    path.parent.mkdir(parents=True, exist_ok=True)
    write_generated_text(path, dump_yaml_data(data) + "\n")


def normalize_skill_entrypoint_filenames(root: Path, report: Report) -> None:
    candidates = [root]
    skills_dir = root / "skills"
    if skills_dir.exists():
        candidates.extend(path for path in sorted(skills_dir.iterdir(), key=lambda item: item.name) if path.is_dir())
    for skill_dir in candidates:
        lower = skill_dir / "skill.md"
        target = skill_dir / "SKILL.md"
        if not lower.is_file() or target.exists():
            continue
        lower.rename(target)
        report.add_mapping(
            lower.relative_to(root).as_posix(),
            target.relative_to(root).as_posix(),
            "Lowercase Claude skill entrypoint normalized to Codex SKILL.md",
        )


def normalize_codex_skills(root: Path, report: Report, *, mode: str) -> None:
    normalize_skill_entrypoint_filenames(root, report)
    skill_paths: list[Path] = []
    if (root / "SKILL.md").exists():
        root_skill_name = slugify(root.name)
        target = root / "skills" / root_skill_name / "SKILL.md"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "SKILL.md", target)
            report.add_mapping("SKILL.md", target.relative_to(root).as_posix(), "Codex plugins use skills/<name>/SKILL.md")
        skill_paths.append(target)
    skill_paths.extend(sorted((root / "skills").glob("*/SKILL.md")) if (root / "skills").exists() else [])

    for path in skill_paths:
        frontmatter, body, description, raw_frontmatter = read_skill_description(
            path,
            root,
            report,
            mode=mode,
        )
        skill_slug = slugify(path.parent.name)
        disable_model = bool(
            frontmatter.pop("disable-model-invocation", False)
            or frontmatter.pop("disable_model_invocation", False)
        )
        if "name" not in frontmatter or not str(frontmatter.get("name", "")).strip():
            frontmatter["name"] = skill_slug
        frontmatter["description"] = description
        if raw_frontmatter:
            report.add_mapping(
                path.relative_to(root).as_posix(),
                f"{PORTABILITY_DIR.as_posix()}/{REPORT_NAME}",
                "Original skill frontmatter recorded in report before Codex normalization",
            )
        write_frontmatter(path, frontmatter, body)
        if disable_model:
            merge_openai_yaml_policy(
                path.parent,
                allow_implicit=False,
                name=skill_slug,
                description=description,
            )
            report.add_mapping(
                path.relative_to(root).as_posix(),
                (path.parent / "agents/openai.yaml").relative_to(root).as_posix(),
                "Claude disable-model-invocation mapped to Codex allow_implicit_invocation=false",
            )


def normalize_claude_skills(root: Path, report: Report, *, mode: str) -> None:
    for path in sorted((root / "skills").glob("*/SKILL.md")) if (root / "skills").exists() else []:
        frontmatter, body, description, _ = read_skill_description(
            path,
            root,
            report,
            mode=mode,
        )
        openai_yaml = path.parent / "agents/openai.yaml"
        if openai_yaml.exists():
            data = load_yaml_text(openai_yaml.read_text(encoding="utf-8"), path=openai_yaml)
            policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
            if policy.get("allow_implicit_invocation") is False:
                frontmatter["disable-model-invocation"] = True
                report.add_mapping(
                    openai_yaml.relative_to(root).as_posix(),
                    path.relative_to(root).as_posix(),
                    "Codex allow_implicit_invocation=false mapped to Claude disable-model-invocation",
                )
        frontmatter.setdefault("description", description)
        write_frontmatter(path, frontmatter, body)


def normalize_claude_markdown_components(root: Path, report: Report, *, mode: str) -> None:
    for dirname, kind in (("commands", "command"), ("agents", "agent")):
        directory = root / dirname
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*.md")):
            frontmatter, body, had_frontmatter, _ = split_component_frontmatter(
                path,
                root,
                report,
                kind=kind,
                mode=mode,
            )
            fallback = first_text_paragraph(body) or f"{display_name(slugify(path.stem))} {kind}."
            description = safe_description(str(frontmatter.get("description", "")), fallback)
            if frontmatter.get("description") == description and had_frontmatter:
                continue
            frontmatter["description"] = description
            write_frontmatter(path, frontmatter, body)
            report.add_mapping(
                path.relative_to(root).as_posix(),
                path.relative_to(root).as_posix(),
                f"Claude {kind} frontmatter normalized",
            )


def convert_commands_to_codex_skills(root: Path, report: Report, *, mode: str) -> None:
    commands_dir = root / "commands"
    if not commands_dir.exists():
        return
    for command in sorted(commands_dir.rglob("*.md")):
        frontmatter, body, _, _ = split_component_frontmatter(
            command,
            root,
            report,
            kind="command",
            mode=mode,
        )
        slug = slugify(command.stem)
        target = root / "skills" / slug / "SKILL.md"
        if target.exists():
            report.warn(f"Command {command.relative_to(root)} not converted because skill {slug} already exists")
            continue
        description = safe_description(
            str(frontmatter.get("description", "")),
            first_text_paragraph(body) or f"Command converted from /{slug}.",
        )
        write_frontmatter(
            target,
            {"name": slug, "description": description},
            body or f"Run the behavior previously exposed by /{slug}.\n",
        )
        report.add_mapping(
            command.relative_to(root).as_posix(),
            target.relative_to(root).as_posix(),
            "Claude flat command converted to Codex skill",
        )


def load_hooks_from_plugin(root: Path, manifest: dict[str, Any] | None) -> dict[str, Any] | None:
    default = root / "hooks/hooks.json"
    if default.exists():
        return load_json(default)
    root_hooks = root / "hooks.json"
    if root_hooks.exists():
        return load_json(root_hooks)
    if manifest and "hooks" in manifest:
        hooks = manifest["hooks"]
        if isinstance(hooks, dict):
            return {"hooks": hooks} if "hooks" not in hooks else hooks
        if isinstance(hooks, str):
            path = root / hooks.removeprefix("./")
            if path.exists():
                return load_json(path)
    return None


def quote_command_with_args(command: str, args: list[Any]) -> str:
    return " ".join([shlex.quote(str(command)), *(shlex.quote(str(arg)) for arg in args)])


def convert_hooks_to_codex(data: dict[str, Any], report: Report, *, mode: str) -> dict[str, Any]:
    hooks = data.get("hooks", data)
    if not isinstance(hooks, dict):
        die("hooks config must contain a hooks object")
    converted: dict[str, list[dict[str, Any]]] = {}
    for event, groups in hooks.items():
        if event not in CODEX_EVENTS:
            reason = f"Codex does not support Claude hook event {event}"
            if mode == "strict":
                die(reason)
            report.add_unsupported("hook-event", f"hooks.{event}", reason)
            continue
        if not isinstance(groups, list):
            report.add_unsupported("hook-event", f"hooks.{event}", "hook event value is not a list")
            continue
        converted_groups: list[dict[str, Any]] = []
        for group_index, group in enumerate(groups):
            if not isinstance(group, dict):
                report.add_unsupported("hook-group", f"hooks.{event}[{group_index}]", "hook group is not an object")
                continue
            out_group: dict[str, Any] = {}
            if "matcher" in group:
                out_group["matcher"] = group["matcher"]
            out_handlers: list[dict[str, Any]] = []
            handlers = group.get("hooks", [])
            if not isinstance(handlers, list):
                report.add_unsupported("hook-group", f"hooks.{event}[{group_index}].hooks", "handlers are not a list")
                continue
            for handler_index, handler in enumerate(handlers):
                ref = f"hooks.{event}[{group_index}].hooks[{handler_index}]"
                if not isinstance(handler, dict):
                    report.add_unsupported("hook-handler", ref, "handler is not an object")
                    continue
                if handler.get("type", "command") != "command":
                    reason = f"Codex only runs command hook handlers; got {handler.get('type')}"
                    if mode == "strict":
                        die(reason)
                    report.add_unsupported("hook-handler", ref, reason)
                    continue
                if handler.get("async") is True:
                    reason = "Codex parses but skips async command hooks"
                    if mode == "strict":
                        die(reason)
                    report.add_unsupported("hook-handler", ref, reason)
                    continue
                if "if" in handler:
                    reason = "Codex hooks do not support Claude handler-level if filters"
                    if mode == "strict":
                        die(reason)
                    report.add_unsupported("hook-handler", ref, reason)
                    continue
                out_handler: dict[str, Any] = {"type": "command"}
                if "command" not in handler:
                    report.add_unsupported("hook-handler", ref, "command hook missing command")
                    continue
                command = str(handler["command"])
                if "args" in handler:
                    args = handler["args"]
                    if not isinstance(args, list):
                        reason = "Codex cannot represent non-list Claude args"
                        if mode == "strict":
                            die(reason)
                        report.add_unsupported("hook-handler", ref, reason)
                        continue
                    command = quote_command_with_args(command, args)
                    report.warn(f"{ref}: Claude exec-form args were shell-quoted for Codex")
                command = recursive_replace(
                    command,
                    {
                        "${CLAUDE_PLUGIN_ROOT}": "${PLUGIN_ROOT}",
                        "$CLAUDE_PLUGIN_ROOT": "$PLUGIN_ROOT",
                        "${CLAUDE_PLUGIN_DATA}": "${PLUGIN_DATA}",
                        "$CLAUDE_PLUGIN_DATA": "$PLUGIN_DATA",
                    },
                )
                out_handler["command"] = command
                for key in ("timeout", "statusMessage", "commandWindows", "command_windows"):
                    if key in handler:
                        out_handler[key] = handler[key]
                out_handlers.append(out_handler)
            if out_handlers:
                out_group["hooks"] = out_handlers
                converted_groups.append(out_group)
        if converted_groups:
            converted[event] = converted_groups
    return {"hooks": converted}


def convert_hooks_to_claude(data: dict[str, Any], report: Report) -> dict[str, Any]:
    hooks = data.get("hooks", data)
    if not isinstance(hooks, dict):
        die("hooks config must contain a hooks object")
    converted = recursive_replace(
        {"hooks": hooks},
        {
            "${PLUGIN_ROOT}": "${CLAUDE_PLUGIN_ROOT}",
            "$PLUGIN_ROOT": "${CLAUDE_PLUGIN_ROOT}",
            "${PLUGIN_DATA}": "${CLAUDE_PLUGIN_DATA}",
            "$PLUGIN_DATA": "${CLAUDE_PLUGIN_DATA}",
        },
    )
    report.add_mapping("hooks", "hooks/hooks.json", "Hook placeholders normalized for Claude plugin runtime")
    return converted


def write_hooks(root: Path, data: dict[str, Any]) -> None:
    write_json(root / "hooks/hooks.json", data)
    if (root / "hooks.json").exists():
        (root / "hooks.json").unlink()


def move_within_output(source: Path, destination: Path) -> None:
    """Move a file inside the output; a moved link is rebased so it still names what it named."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        target = Path(os.path.normpath(source.parent / os.readlink(source)))
        source.unlink()
        destination.symlink_to(os.path.relpath(target, destination.parent))
    else:
        shutil.move(str(source), str(destination))


def quarantine_root_claude_context(root: Path, report: Report) -> None:
    context = root / "CLAUDE.md"
    if not context.exists():
        return
    target = root / PORTABILITY_DIR / "preserved" / "CLAUDE.md"
    move_within_output(context, target)
    report.add_mapping(
        "CLAUDE.md",
        target.relative_to(root).as_posix(),
        "Root CLAUDE.md moved because Claude plugin validation rejects plugin-root context files",
    )
    report.add_preserved(
        "claude-root-context",
        "CLAUDE.md",
        "Claude plugins do not load root CLAUDE.md; original file preserved under .plugin-portability/preserved/",
    )


def author_object(value: Any, fallback: str) -> dict[str, Any]:
    if isinstance(value, dict):
        name = value.get("name") or fallback
        result = {"name": str(name)}
        for key in ("email", "url"):
            if value.get(key):
                result[key] = str(value[key])
        return result
    if isinstance(value, str) and value.strip():
        return {"name": value.strip()}
    return {"name": fallback}


def build_codex_manifest(pkg: PluginPackage, root: Path) -> dict[str, Any]:
    source = dict(pkg.codex_manifest or {})
    claude = pkg.claude_manifest or {}
    name = slugify(str(source.get("name") or claude.get("name") or pkg.name))
    description = safe_description(
        str(source.get("description") or claude.get("description") or ""),
        f"{display_name(name)} converted plugin.",
    )
    interface = source.get("interface") if isinstance(source.get("interface"), dict) else {}
    display = str(interface.get("displayName") or claude.get("displayName") or display_name(name))
    manifest: dict[str, Any] = {
        "name": name,
        "version": str(source.get("version") or claude.get("version") or "1.0.0"),
        "description": description,
        "author": author_object(source.get("author") or claude.get("author"), display),
    }
    for key in ("homepage", "repository", "license", "keywords"):
        value = source.get(key, claude.get(key))
        if value:
            manifest[key] = value
    if (root / "skills").exists():
        manifest["skills"] = "./skills/"
    if (root / ".mcp.json").exists():
        manifest["mcpServers"] = "./.mcp.json"
    if (root / ".app.json").exists():
        manifest["apps"] = "./.app.json"
    manifest["interface"] = {
        "displayName": display,
        "shortDescription": str(interface.get("shortDescription") or description[:120]),
        "longDescription": str(interface.get("longDescription") or description),
        "developerName": str(interface.get("developerName") or display),
        "category": str(interface.get("category") or claude.get("category") or "Productivity"),
        "capabilities": interface.get("capabilities") or ["Read", "Write"],
        "defaultPrompt": interface.get("defaultPrompt")
        or interface.get("default_prompt")
        or [f"Use {display} when its plugin capabilities are relevant."],
    }
    return manifest


def build_claude_manifest(pkg: PluginPackage, root: Path) -> dict[str, Any]:
    source = dict(pkg.claude_manifest or {})
    codex = pkg.codex_manifest or {}
    codex_interface = codex.get("interface") if isinstance(codex.get("interface"), dict) else {}
    name = slugify(str(source.get("name") or codex.get("name") or pkg.name))
    manifest: dict[str, Any] = {"name": name}
    display = source.get("displayName") or codex_interface.get("displayName")
    if display:
        manifest["displayName"] = display
    for key in ("version", "description", "author", "homepage", "repository", "license", "keywords"):
        value = source.get(key, codex.get(key))
        if value:
            manifest[key] = value
    for key in ("skills", "commands", "agents"):
        if key in source:
            manifest[key] = source[key]
    if "hooks" in source:
        manifest["hooks"] = source["hooks"]
    if (root / ".mcp.json").exists():
        manifest["mcpServers"] = "./.mcp.json"
    if (root / ".lsp.json").exists():
        manifest["lspServers"] = "./.lsp.json"
    if (root / "output-styles").exists():
        manifest["outputStyles"] = "./output-styles/"
    experimental: dict[str, Any] = {}
    if (root / "themes").exists():
        experimental["themes"] = "./themes/"
    if (root / "monitors").exists():
        experimental["monitors"] = "./monitors/monitors.json"
    if experimental:
        manifest["experimental"] = experimental
    for key in ("dependencies", "userConfig", "channels", "defaultEnabled"):
        if key in source:
            manifest[key] = source[key]
    return manifest


def mark_preserved_host_specific(root: Path, target: str, report: Report) -> None:
    if target == "codex":
        for kind, rels in {
            "claude-lsp": [".lsp.json"],
            "claude-agents": ["agents"],
            "claude-output-style": ["output-styles"],
            "claude-theme": ["themes"],
            "claude-monitor": ["monitors"],
            "claude-bin": ["bin"],
            "claude-settings": ["settings.json"],
        }.items():
            for rel in rels:
                if (root / rel).exists():
                    report.add_preserved(kind, rel, "Claude-specific component preserved but not active in Codex")
    else:
        if (root / ".app.json").exists():
            report.add_preserved("codex-apps", ".app.json", "Codex app/connector mappings have no Claude plugin equivalent")
        if (root / ".codex-plugin/plugin.json").exists():
            report.add_preserved("codex-manifest", ".codex-plugin/plugin.json", "Codex manifest preserved for round-trip metadata")


def archive_superseded_agents(out_root: Path, host: str, report: Report, kind: str, note: str) -> None:
    """Move a host's superseded agent definitions out of discovery, each link to one with it.

    A link to a superseded definition is superseded too: it is archived beside the definition and still names it, so
    nothing outside the archive points into the converter's state and the archive stays out of discovery.
    """
    moved: dict[Path, Path] = {}
    archive_root = (out_root / PORTABILITY_DIR / "original-agents").resolve()
    for old_path in _agent_files(out_root, host):
        real_path = old_path.resolve()  # a retained link names the real path, which differs under a folder alias
        # The archive copies the real path's place in the package, never a spelling that could climb out of it.
        archive = archive_root / real_path.relative_to(out_root.resolve())
        if not archive.resolve().is_relative_to(archive_root):
            die(f"{old_path.relative_to(out_root)}: archiving this agent would write outside the converted package")
        move_within_output(old_path, archive)
        moved[old_path] = moved[real_path] = archive
        report.add_preserved(kind, archive.relative_to(out_root).as_posix(), note)
    if moved:
        for link in [path for path in out_root.rglob("*") if path.is_symlink()]:
            if link.is_relative_to(out_root / PORTABILITY_DIR):
                continue
            target = Path(os.path.normpath(link.parent / os.readlink(link)))
            if target in moved:
                archived_link = archive_root / link.relative_to(out_root)
                archived_link.parent.mkdir(parents=True, exist_ok=True)
                archived_link.symlink_to(os.path.relpath(moved[target], archived_link.parent))
                link.unlink()
                report.add_preserved(kind, archived_link.relative_to(out_root).as_posix(), note)


def convert_plugin(source: Path, target: str, output: Path, *, mode: str, overwrite: bool, explicit_host: str | None = None, model_map: dict[str, str] | None = None) -> Report:
    pkg = detect_plugin(source, explicit_host=explicit_host, codex_target=target == "codex")
    final = output.resolve()
    reject_output_overlap(final, pkg.root, "plugin source", reference=source)
    return publish_export(final, overwrite=overwrite, render=lambda stage: render_plugin(
        pkg, target, stage, final, mode=mode, model_map=model_map,
    ))


def render_plugin(pkg: PluginPackage, target: str, out_root: Path, final: Path, *, mode: str, model_map: dict[str, str] | None) -> Report:
    require_agent_plugin_hook_target(pkg, target)
    native_hooks = native_agent_plugin_hook_sources(pkg)
    # A native hook file can be at any regular ./-relative path. Applying unrelated
    # transforms (e.g. writing .mcp.json or the legacy overlay) could clobber it.
    agents = [] if native_hooks is not None else agent_documents(pkg.root, target, model_map, source_host=pkg.host)
    copy_plugin_tree(pkg.root, out_root)
    report = Report(
        source="agent-plugin" if native_hooks is not None else pkg.host,
        target=target,
        source_root=str(pkg.root),
        output_root=str(final),
        mode=mode,
        files_copied=rel_files(out_root),
    )

    if native_hooks is not None:
        report.add_mapping(
            AGENT_PLUGIN_MANIFEST.as_posix(), AGENT_PLUGIN_MANIFEST.as_posix(),
            "Native Codex Agent Plugin preserved without rewriting the manifest or declared hooks",
        )
    elif target == "codex":
        if pkg.host == "claude":  # Claude definitions are authoritative, so copied Codex ones are superseded
            archive_superseded_agents(out_root, "codex", report, "original-codex-agent", "Superseded agent source is inactive; the current Claude definition supplies the Codex agent")
        convert_commands_to_codex_skills(out_root, report, mode=mode)
        normalize_codex_skills(out_root, report, mode=mode)
        # A genuine root manifest never discovers legacy/default hooks implicitly in Codex.
        if pkg.agent_plugin_manifest is None:
            hooks = load_hooks_from_plugin(out_root, pkg.claude_manifest or pkg.codex_manifest)
            if hooks:
                write_hooks(out_root, convert_hooks_to_codex(hooks, report, mode=mode))
        if (out_root / ".mcp.json").exists():
            write_json(out_root / ".mcp.json", normalize_mcp_config(load_json(out_root / ".mcp.json"), target="codex"))
        write_json(out_root / CODEX_MANIFEST, build_codex_manifest(pkg, out_root))
    elif target == "claude":
        from_native_codex = pkg.host == "codex"  # Codex definitions are authoritative, so copied Claude ones are superseded
        if from_native_codex:
            archive_superseded_agents(out_root, "claude", report, "original-claude-agent", "Superseded agent source is inactive; the current Codex definition supplies the Claude agent")
        quarantine_root_claude_context(out_root, report)
        normalize_claude_skills(out_root, report, mode=mode)
        normalize_claude_markdown_components(out_root, report, mode=mode)
        hooks = load_hooks_from_plugin(out_root, pkg.codex_manifest or pkg.claude_manifest)
        if hooks:
            write_hooks(out_root, convert_hooks_to_claude(hooks, report))
        if (out_root / ".mcp.json").exists():
            write_json(out_root / ".mcp.json", normalize_mcp_config(load_json(out_root / ".mcp.json"), target="claude"))
        manifest = build_claude_manifest(pkg, out_root)
        if from_native_codex:
            manifest.pop("agents", None)
        write_json(out_root / CLAUDE_MANIFEST, manifest)
    else:
        die(f"unsupported target host: {target}")

    written: set[Path] = set()
    for document in agents:
        destination = out_root / document.path
        if destination.is_symlink() or not destination.resolve().is_relative_to(out_root):
            die(f"{document.path}: writing this agent would follow a link outside the converted package; replace the link with the files it points to")
        if destination.resolve() in written:
            die(f"{document.path}: duplicate agent output path through a link; two agents would write one file")
        written.add(destination.resolve())
    for document in agents:
        destination = out_root / document.path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(document.content, encoding="utf-8")
        report.add_mapping(document.source_path.as_posix(), document.path.as_posix(), "Native custom-agent definition rendered")
        for warning in document.warnings:
            report.warn(warning)
    if agents and target == "codex":
        report.warn("Codex plugin manifests do not register agents; these definitions require registration in CODEX_HOME/agents or a trusted project's .codex/agents")

    if native_hooks is None:
        mark_preserved_host_specific(out_root, target, report)
    finalize_report(
        report, out_root,
        native_hook_sources=(native_hooks or ()) if pkg.agent_plugin_manifest is not None and target == "codex" else None,
    )
    write_json(out_root / PORTABILITY_DIR / REPORT_NAME, report.as_dict())
    return report


def marketplace_manifest_path(root_or_file: Path, host: str | None = None) -> tuple[str, Path, Path]:
    path = root_or_file.resolve()
    if path.is_file():
        if path.name != "marketplace.json":
            die(f"{path}: expected a marketplace.json file")
        if path.parent.name == "plugins" and path.parent.parent.name == ".agents":
            return "codex", path.parent.parent.parent, path
        if path.parent.name == ".claude-plugin":
            return "claude", path.parent.parent, path
        die(f"{path}: cannot infer marketplace host; pass a marketplace root instead")
    if host == "codex":
        manifest = path / CODEX_MARKETPLACE
        if manifest.exists():
            return "codex", path, manifest
        die(f"{path}: no Codex marketplace manifest found")
    if host == "claude":
        manifest = path / CLAUDE_MARKETPLACE
        if manifest.exists():
            return "claude", path, manifest
        die(f"{path}: no Claude marketplace manifest found")
    if (path / CODEX_MARKETPLACE).exists():
        return "codex", path, path / CODEX_MARKETPLACE
    if (path / CLAUDE_MARKETPLACE).exists():
        return "claude", path, path / CLAUDE_MARKETPLACE
    die(f"{path}: no Codex or Claude marketplace manifest found")


def local_plugin_source(entry: dict[str, Any], source_host: str, marketplace_root: Path) -> tuple[Path, Path] | None:
    """Return a local child's declared path and resolved directory candidate."""
    source = entry.get("source")
    rel: str | None = None
    if isinstance(source, str) and source.startswith("./"):
        rel = source
    elif isinstance(source, dict):
        if source_host == "codex" and source.get("source") == "local" and isinstance(source.get("path"), str):
            rel = str(source["path"])
        elif source_host == "claude" and source.get("source") in {"path", "local"} and isinstance(source.get("path"), str):
            rel = str(source["path"])
    if not rel:
        return None
    declared = marketplace_root / rel.removeprefix("./")
    candidate = declared.resolve()
    try:
        candidate.relative_to(marketplace_root.resolve())
    except ValueError:
        die(f"marketplace source escapes root: {rel}")
    return (declared, candidate) if candidate.exists() else None


def convert_marketplace(source: Path, target: str, output: Path, *, mode: str, overwrite: bool, explicit_host: str | None = None, model_map: dict[str, str] | None = None) -> Report:
    source_host, marketplace_root, manifest_path = marketplace_manifest_path(source, explicit_host)
    out_root = output.resolve()
    reject_output_overlap(out_root, marketplace_root, "source marketplace", reference=source, allow_inside=True)
    reject_output_overlap(out_root, manifest_path.resolve(), "source marketplace manifest", reference=manifest_path,
                          allow_inside=True)
    data = load_json(manifest_path)
    name = slugify(str(data.get("name") or marketplace_root.name), fallback="marketplace")
    report = Report(
        source=source_host,
        target=f"{target}-marketplace",
        source_root=str(marketplace_root),
        output_root=str(out_root),
        mode=mode,
    )
    planned: list[tuple[dict[str, Any], PluginPackage, str]] = []
    planned_names: set[str] = set()
    plugins = data.get("plugins", [])
    if not isinstance(plugins, list):
        die(f"{manifest_path}: plugins must be a list")
    for entry in plugins:
        if not isinstance(entry, dict):
            continue
        plugin_paths = local_plugin_source(entry, source_host, marketplace_root)
        plugin_name_for_error = slugify(str(entry.get("name") or "plugin"))
        if plugin_paths is None:
            reason = f"unsupported or non-local marketplace source for {plugin_name_for_error}"
            if mode == "strict":
                die(reason)
            report.add_unsupported("marketplace-source", plugin_name_for_error, reason)
            continue
        declared, plugin_source = plugin_paths
        # A known local child remains an input even if best-effort would skip its duplicate target name.
        reject_output_overlap(out_root, plugin_source, "local marketplace plugin", reference=declared)
        # A child keeps the host its own manifests declare; one without a manifest of its own takes the catalog's host.
        own_manifest = any((plugin_source / relative).is_file() for relative in (CLAUDE_MANIFEST, CODEX_MANIFEST, AGENT_PLUGIN_MANIFEST))
        child_host = explicit_host if explicit_host is not None or own_manifest else source_host
        child_pkg = detect_plugin(plugin_source, explicit_host=child_host, codex_target=target == "codex")
        require_agent_plugin_hook_target(child_pkg, target)
        native_agent_plugin_hook_sources(child_pkg)
        plugin_name = target_manifest_name(child_pkg, target)
        if plugin_name in planned_names:
            reason = f"duplicate target marketplace plugin name: {plugin_name}"
            if mode == "strict":
                die(reason)
            report.add_unsupported("marketplace-duplicate", plugin_name, reason)
            continue
        preflight_report_slot(child_pkg.root)
        planned.append((entry, child_pkg, plugin_name))
        planned_names.add(plugin_name)

    # A marketplace historically replaces directories, not files or a final
    # symlink; standalone plugin exports resolve that final link instead.
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        die(f"{output}: marketplace output must be a directory, not a file or symlink")
    return publish_export(out_root, overwrite=overwrite, render=lambda stage: render_marketplace(
        target, stage, out_root, name, data, report, planned, mode=mode, model_map=model_map,
    ))


def render_marketplace(
    target: str, output: Path, final: Path, name: str, data: dict[str, Any], report: Report,
    planned: list[tuple[dict[str, Any], PluginPackage, str]], *, mode: str, model_map: dict[str, str] | None,
) -> Report:
    output.mkdir(parents=True)
    target_entries: list[dict[str, Any]] = []
    native_hook_surfaces: list[dict[str, Any]] = []
    for entry, pkg, plugin_name in planned:
        rel_plugin = Path("plugins") / plugin_name
        out_plugin = output / rel_plugin
        child = render_plugin(pkg, target, out_plugin, final / rel_plugin, mode=mode, model_map=model_map)
        report.mappings.append(
            {
                "source": str(pkg.root),
                "target": out_plugin.relative_to(output).as_posix(),
                "reason": ("Native Codex Agent Plugin preserved" if child.source == "agent-plugin" else "Local marketplace plugin converted"),
            }
        )
        if child.source == "agent-plugin":
            prefix = out_plugin.relative_to(output).as_posix()
            native_hook_surfaces.extend(
                {**surface, "path": f"{prefix}/{surface['path']}"}
                for surface in child.executable_surfaces if surface["kind"] == "hooks"
            )
        report.unsupported.extend(child.unsupported)
        report.preserved_only.extend(child.preserved_only)
        description = str(entry.get("description") or "")
        if target == "codex":
            target_entries.append(
                {
                    "name": plugin_name,
                    "source": {"source": "local", "path": f"./plugins/{plugin_name}"},
                    "policy": {
                        "installation": "AVAILABLE",
                        "authentication": "ON_INSTALL",
                    },
                    "category": str(entry.get("category") or "Productivity"),
                }
            )
        else:
            target_entry: dict[str, Any] = {
                "name": plugin_name,
                "source": f"./plugins/{plugin_name}",
            }
            if description:
                target_entry["description"] = description
            if entry.get("version"):
                target_entry["version"] = entry["version"]
            target_entries.append(target_entry)

    if target == "codex":
        manifest = {
            "name": name,
            "interface": {"displayName": display_name(name)},
            "plugins": target_entries,
        }
        write_json(output / CODEX_MARKETPLACE, manifest)
    else:
        owner = data.get("owner") if isinstance(data.get("owner"), dict) else {}
        manifest = {
            "name": name,
            "owner": {"name": str(owner.get("name") or data.get("name") or display_name(name))},
            "plugins": target_entries,
        }
        if data.get("description"):
            manifest["description"] = data["description"]
        write_json(output / CLAUDE_MARKETPLACE, manifest)
    report.files_copied = rel_files(output)
    finalize_report(report, output.resolve())
    report.executable_surfaces.extend(native_hook_surfaces)
    write_json(output / PORTABILITY_DIR / REPORT_NAME, report.as_dict())
    return report


def inspect_path(path: Path, *, fmt: str, explicit_host: str | None = None) -> str:
    try:
        host, root, manifest_path = marketplace_manifest_path(path, explicit_host)
    except PluginPortError:
        pkg = detect_plugin(path, explicit_host=explicit_host)
        native_hooks = native_agent_plugin_hook_sources(pkg)
        components = dict(pkg.components)
        if pkg.agent_plugin_manifest is not None:
            components.pop("hooks", None)
            if native_hooks:
                components["hooks"] = list(native_hooks)
        payload = {
            "kind": "plugin",
            "host": "codex" if native_hooks is not None else pkg.host,
            "name": native_agent_plugin_name(pkg) if native_hooks is not None else pkg.name,
            "root": str(pkg.root),
            "components": components,
            "files": pkg.files,
        }
        if pkg.agent_plugin_manifest is not None:
            payload["manifest_format"] = "agent-plugin"
    else:
        data = load_json(manifest_path)
        payload = {
            "kind": "marketplace",
            "host": host,
            "name": data.get("name"),
            "root": str(root),
            "manifest": str(manifest_path),
            "plugins": data.get("plugins", []),
        }
    if fmt == "json":
        return json.dumps(payload, indent=2, sort_keys=False)
    lines = [f"# {payload['kind'].capitalize()} inventory", "", f"- Host: {payload['host']}", f"- Root: {payload['root']}"]
    if payload.get("name"):
        lines.append(f"- Name: {payload['name']}")
    if payload.get("manifest_format") == "agent-plugin":
        lines.append("- Manifest format: Agent Plugin (native Codex hook declarations)")
    if payload["kind"] == "plugin":
        lines.append("")
        lines.append("## Components")
        for kind, values in payload["components"].items():
            lines.append(f"- {kind}: {len(values)}")
            for value in values[:8]:
                lines.append(f"  - {value}")
            if len(values) > 8:
                lines.append(f"  - ... {len(values) - 8} more")
    else:
        lines.append(f"- Plugins: {len(payload.get('plugins') or [])}")
    return "\n".join(lines)


def validation_die(errors: list[str]) -> None:
    die("; ".join(errors), exit_code=EXIT_VALIDATION_FAILED)


def reject_unknown_fields(payload: dict[str, Any], allowed_keys: set[str], prefix: str, errors: list[str]) -> None:
    for key in sorted(set(payload) - allowed_keys):
        errors.append(f"plugin.json field `{prefix}.{key}` is not accepted by plugin validation")


def require_object(payload: dict[str, Any], key: str, errors: list[str]) -> dict[str, Any] | None:
    value = payload.get(key)
    if not isinstance(value, dict):
        errors.append(f"plugin.json field `{key}` must be an object")
        return None
    return value


def require_non_empty_string(
    payload: dict[str, Any],
    key: str,
    errors: list[str],
    *,
    prefix: str | None = None,
) -> str | None:
    value = payload.get(key)
    field = f"{prefix}.{key}" if prefix is not None else key
    if not isinstance(value, str) or not value.strip():
        errors.append(f"plugin.json field `{field}` must be a non-empty string")
        return None
    return value


def validate_optional_non_empty_string(
    payload: dict[str, Any],
    key: str,
    errors: list[str],
    *,
    prefix: str | None = None,
) -> None:
    value = payload.get(key)
    if value is None:
        return
    field = f"{prefix}.{key}" if prefix is not None else key
    if not isinstance(value, str) or not value.strip():
        errors.append(f"plugin.json field `{field}` must be a non-empty string")


def validate_optional_https_url(
    payload: dict[str, Any],
    key: str,
    errors: list[str],
    *,
    prefix: str,
) -> None:
    value = payload.get(key)
    if value is None:
        return
    parsed = urlparse(value) if isinstance(value, str) else None
    if parsed is None or parsed.scheme != "https" or not parsed.netloc:
        errors.append(f"plugin.json field `{prefix}.{key}` must be an absolute `https://` URL")


def normalize_contract_path(raw_path: str) -> str | None:
    path = Path(raw_path)
    if path.is_absolute():
        return None
    normalized = path.as_posix().rstrip("/")
    return normalized or None


def validate_optional_contract_path(
    payload: dict[str, Any],
    key: str,
    expected: str,
    errors: list[str],
) -> None:
    value = payload.get(key)
    if value is None:
        return
    normalized = normalize_contract_path(value) if isinstance(value, str) else None
    if normalized != expected:
        errors.append(f"plugin.json field `{key}` must resolve to `{expected}`")


def load_companion_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        errors.append(f"{label} is required when its plugin.json field is present")
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        errors.append(f"{label} must contain valid JSON")
        return None
    if not isinstance(payload, dict):
        errors.append(f"{label} must contain a JSON object")
        return None
    return payload


def reject_companion_unknown_fields(payload: dict[str, Any], allowed_keys: set[str], prefix: str, errors: list[str]) -> None:
    for key in sorted(set(payload) - allowed_keys):
        errors.append(f"{prefix} field `{key}` is not accepted by plugin validation")


def validate_app_manifest(path: Path, errors: list[str]) -> None:
    payload = load_companion_json_object(path, "`.app.json`", errors)
    if payload is None:
        return
    reject_companion_unknown_fields(payload, {"apps"}, "`.app.json`", errors)
    apps = payload.get("apps")
    if not isinstance(apps, dict):
        errors.append("`.app.json` field `apps` must be an object")
        return
    for key, value in apps.items():
        if not isinstance(value, dict):
            errors.append(f"`.app.json` app `{key}` must be an object")
            continue
        reject_companion_unknown_fields(value, {"id"}, f"`.app.json` app `{key}`", errors)
        app_id = value.get("id")
        if not isinstance(app_id, str) or not app_id.strip():
            errors.append(f"`.app.json` app `{key}` field `id` must be a non-empty string")


def validate_mcp_manifest(path: Path, errors: list[str]) -> None:
    payload = load_companion_json_object(path, "`.mcp.json`", errors)
    if payload is None:
        return
    reject_companion_unknown_fields(payload, {"mcpServers"}, "`.mcp.json`", errors)
    servers = payload.get("mcpServers")
    if not isinstance(servers, dict):
        errors.append("`.mcp.json` field `mcpServers` must be an object")
        return
    for key, value in servers.items():
        if not isinstance(key, str) or not key.strip():
            errors.append("`.mcp.json` server names must be non-empty strings")
        if not isinstance(value, dict):
            errors.append(f"`.mcp.json` server `{key}` must be an object")


def validate_asset_path(
    base_dir: Path,
    allowed_root: Path,
    raw_path: Any,
    field: str,
    errors: list[str],
) -> None:
    label = field if field.startswith("skill `") else f"plugin.json field `{field}`"
    if not isinstance(raw_path, str) or not raw_path.strip():
        errors.append(f"{label} must be a non-empty relative path")
        return
    candidate = PurePosixPath(raw_path.replace("\\", "/"))
    if candidate.is_absolute() or any(part in {"", ".", ".."} for part in candidate.parts):
        errors.append(f"{label} must stay inside the plugin archive")
        return
    resolved_path = (base_dir / candidate.as_posix()).resolve()
    try:
        resolved_path.relative_to(allowed_root.resolve())
    except ValueError:
        errors.append(f"{label} must stay inside the plugin archive")
        return
    if not resolved_path.is_file():
        errors.append(f"{label} points to a missing file")


def validate_optional_asset_path(
    base_dir: Path,
    allowed_root: Path,
    payload: dict[str, Any],
    key: str,
    errors: list[str],
    *,
    prefix: str = "interface",
) -> None:
    raw_path = payload.get(key)
    if raw_path is None:
        return
    validate_asset_path(base_dir, allowed_root, raw_path, f"{prefix}.{key}", errors)


def validate_skill_agent_manifest(plugin_root: Path, skill_root: Path, agent_yaml_path: Path, errors: list[str]) -> None:
    try:
        payload = yaml.safe_load(agent_yaml_path.read_text(encoding="utf-8")) if yaml is not None else None
    except OSError:
        errors.append(f"unable to read skill `{skill_root.name}` agent YAML")
        return
    except yaml.YAMLError:
        errors.append(f"skill `{skill_root.name}` agent YAML must be valid YAML")
        return
    if not isinstance(payload, dict):
        errors.append(f"skill `{skill_root.name}` agent YAML must be an object")
        return
    allowed_top = {"interface", "policy", "dependencies"}
    for key in sorted(set(payload) - allowed_top):
        errors.append(f"skill `{skill_root.name}` agent field `{key}` is not accepted by plugin validation")
    interface = payload.get("interface")
    if not isinstance(interface, dict):
        errors.append(f"skill `{skill_root.name}` agent field `interface` must be an object")
        return
    allowed_interface = {"display_name", "short_description", "icon_small", "icon_large", "brand_color", "default_prompt"}
    for key in sorted(set(interface) - allowed_interface):
        errors.append(f"skill `{skill_root.name}` agent field `interface.{key}` is not accepted by plugin validation")
    for field_name in ("display_name", "short_description"):
        value = interface.get(field_name)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"skill `{skill_root.name}` agent field `interface.{field_name}` must be non-empty")
    for field_name in ("icon_small", "icon_large"):
        validate_optional_asset_path(
            skill_root,
            plugin_root,
            interface,
            field_name,
            errors,
            prefix=f"skill `{skill_root.name}` agent field `interface",
        )
    brand_color = interface.get("brand_color")
    if brand_color is not None and (not isinstance(brand_color, str) or HEX_COLOR_RE.fullmatch(brand_color) is None):
        errors.append(f"skill `{skill_root.name}` agent field `interface.brand_color` must use `#RRGGBB`")
    default_prompt = interface.get("default_prompt")
    if default_prompt is not None and (not isinstance(default_prompt, str) or not default_prompt.strip()):
        errors.append(f"skill `{skill_root.name}` agent field `interface.default_prompt` must be non-empty")
    policy = payload.get("policy")
    if policy is not None:
        if not isinstance(policy, dict):
            errors.append(f"skill `{skill_root.name}` agent field `policy` must be an object")
        else:
            for key in sorted(set(policy) - {"allow_implicit_invocation"}):
                errors.append(f"skill `{skill_root.name}` agent field `policy.{key}` is not accepted by plugin validation")
            allow_implicit = policy.get("allow_implicit_invocation")
            if allow_implicit is not None and not isinstance(allow_implicit, bool):
                errors.append(f"skill `{skill_root.name}` agent field `policy.allow_implicit_invocation` must be a boolean")
    dependencies = payload.get("dependencies")
    if dependencies is not None:
        if not isinstance(dependencies, dict):
            errors.append(f"skill `{skill_root.name}` agent field `dependencies` must be an object")
        else:
            for key in sorted(set(dependencies) - {"tools"}):
                errors.append(f"skill `{skill_root.name}` agent field `dependencies.{key}` is not accepted by plugin validation")


def validate_skill_manifest(plugin_root: Path, skill_root: Path, errors: list[str]) -> None:
    skill_md_path = skill_root / "SKILL.md"
    if not skill_md_path.is_file():
        errors.append(f"skill `{skill_root.name}` is missing `SKILL.md`")
        return
    try:
        contents = skill_md_path.read_text(encoding="utf-8")
    except OSError:
        errors.append(f"unable to read skill `{skill_root.name}`")
        return
    if not contents.startswith("---\n"):
        errors.append(f"skill `{skill_root.name}` must start with YAML frontmatter")
        return
    frontmatter_end = contents.find("\n---", 4)
    if frontmatter_end == -1:
        errors.append(f"skill `{skill_root.name}` frontmatter is not closed")
        return
    try:
        frontmatter = yaml.safe_load(contents[4:frontmatter_end]) if yaml is not None else None
    except yaml.YAMLError:
        errors.append(f"skill `{skill_root.name}` frontmatter must be valid YAML")
        return
    if not isinstance(frontmatter, dict):
        errors.append(f"skill `{skill_root.name}` frontmatter must be an object")
        return
    skill_name = frontmatter.get("name")
    if not isinstance(skill_name, str) or not skill_name.strip():
        errors.append(f"skill `{skill_root.name}` frontmatter field `name` must be non-empty")
    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"skill `{skill_root.name}` frontmatter field `description` must be non-empty")
    disable_model_invocation = frontmatter.get("disable-model-invocation")
    if disable_model_invocation is None:
        disable_model_invocation = frontmatter.get("disable_model_invocation")
    if disable_model_invocation not in (None, False):
        errors.append(f"skill `{skill_root.name}` frontmatter field `disable-model-invocation` must be false")
    agent_yaml_path = skill_root / "agents" / "openai.yaml"
    if agent_yaml_path.is_file():
        validate_skill_agent_manifest(plugin_root, skill_root, agent_yaml_path, errors)


def validate_skill_manifests(plugin_root: Path, errors: list[str]) -> None:
    skills_root = plugin_root / "skills"
    if not skills_root.is_dir():
        return
    for skill_root in sorted(skills_root.iterdir(), key=lambda path: path.name):
        if skill_root.name.startswith(".") or not skill_root.is_dir():
            continue
        validate_skill_manifest(plugin_root, skill_root, errors)


def validate_codex_manifest_shape(plugin_root: Path, manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in sorted(set(manifest) - CODEX_ALLOWED_MANIFEST_KEYS):
        errors.append(f"plugin.json field `{key}` is not accepted by plugin validation")
    validate_optional_non_empty_string(manifest, "id", errors)
    require_non_empty_string(manifest, "name", errors)
    version = require_non_empty_string(manifest, "version", errors)
    if version is not None and SEMVER_RE.fullmatch(version) is None:
        errors.append("plugin.json field `version` must be strict semver")
    require_non_empty_string(manifest, "description", errors)
    author = require_object(manifest, "author", errors)
    if author is not None:
        reject_unknown_fields(author, {"name", "email", "url"}, "author", errors)
        require_non_empty_string(author, "name", errors, prefix="author")
        validate_optional_non_empty_string(author, "email", errors, prefix="author")
        validate_optional_https_url(author, "url", errors, prefix="author")
    validate_optional_contract_path(manifest, "skills", "skills", errors)
    if manifest.get("skills") is not None and not (plugin_root / "skills").is_dir():
        errors.append("plugin.json field `skills` requires an existing skills directory")
    validate_optional_contract_path(manifest, "apps", ".app.json", errors)
    validate_optional_contract_path(manifest, "mcpServers", ".mcp.json", errors)
    if manifest.get("apps") is not None:
        validate_app_manifest(plugin_root / ".app.json", errors)
    if manifest.get("mcpServers") is not None:
        validate_mcp_manifest(plugin_root / ".mcp.json", errors)
    validate_skill_manifests(plugin_root, errors)
    interface = require_object(manifest, "interface", errors)
    if interface is None:
        return errors
    reject_unknown_fields(interface, CODEX_ALLOWED_INTERFACE_KEYS, "interface", errors)
    for field_name in ("displayName", "shortDescription", "longDescription", "developerName", "category"):
        require_non_empty_string(interface, field_name, errors, prefix="interface")
    if "defaultPrompt" not in interface and "default_prompt" not in interface:
        errors.append("plugin.json field `interface.defaultPrompt` or `interface.default_prompt` is required")
    capabilities = interface.get("capabilities")
    if not isinstance(capabilities, list) or not all(isinstance(value, str) and value.strip() for value in capabilities):
        errors.append("plugin.json field `interface.capabilities` must be an array of strings")
    for field_name in ("websiteURL", "privacyPolicyURL", "termsOfServiceURL"):
        validate_optional_https_url(interface, field_name, errors, prefix="interface")
    brand_color = interface.get("brandColor")
    if brand_color is not None and (not isinstance(brand_color, str) or HEX_COLOR_RE.fullmatch(brand_color) is None):
        errors.append("plugin.json field `interface.brandColor` must use `#RRGGBB`")
    for field_name in ("composerIcon", "logo"):
        validate_optional_asset_path(plugin_root, plugin_root, interface, field_name, errors)
    screenshots = interface.get("screenshots", [])
    if not isinstance(screenshots, list):
        errors.append("plugin.json field `interface.screenshots` must be an array")
    else:
        for index, raw_path in enumerate(screenshots):
            validate_asset_path(plugin_root, plugin_root, raw_path, f"interface.screenshots[{index}]", errors)
    return errors


def internal_validate(path: Path, host: str, *, ignore_legacy_hooks: bool = False) -> list[str]:
    warnings: list[str] = []
    if host == "codex":
        manifest = path / CODEX_MANIFEST
        if not manifest.exists():
            die(f"{path}: missing {CODEX_MANIFEST}", exit_code=EXIT_VALIDATION_FAILED)
        data = load_json(manifest, exit_code=EXIT_VALIDATION_FAILED)
        errors = validate_codex_manifest_shape(path, data)
        if errors:
            validation_die(errors)
        hooks = None if ignore_legacy_hooks else load_hooks_from_plugin(path, data)
        if hooks:
            temp_report = Report("codex", "codex", str(path), str(path), "strict")
            try:
                convert_hooks_to_codex(hooks, temp_report, mode="strict")
            except PluginPortError as exc:
                die(str(exc), exit_code=EXIT_VALIDATION_FAILED)
    else:
        if not (path / CLAUDE_MANIFEST).exists():
            die(f"{path}: missing {CLAUDE_MANIFEST}", exit_code=EXIT_VALIDATION_FAILED)
    return warnings


def run_external_validator(path: Path, host: str) -> dict[str, Any] | None:
    if host == "codex":
        codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
        validator = codex_home / "skills/.system/plugin-creator/scripts/validate_plugin.py"
        if not validator.exists():
            return None
        cmd = ["python3", str(validator), str(path)]
    else:
        if shutil.which("claude") is None:
            return None
        cmd = ["claude", "plugin", "validate", "--strict", str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def validate_plugin(path: Path, host: str, *, external: bool = True, require_external: bool = False) -> Report:
    path = path.resolve()
    report = Report(host, f"{host}-validation", str(path), str(path), "strict")
    report.validation_summary = {
        "internal": {"available": True, "passed": False},
        "external": {"requested": external, "required": require_external, "available": False, "passed": None},
    }
    pkg = detect_plugin(path, explicit_host=host, codex_target=host == "codex", symlink_error_code=EXIT_VALIDATION_FAILED)
    require_agent_plugin_hook_target(pkg, host, exit_code=EXIT_VALIDATION_FAILED)
    native_hooks = native_agent_plugin_hook_sources(pkg, exit_code=EXIT_VALIDATION_FAILED)
    if native_hooks is not None:
        report.validation_summary["internal"]["scope"] = "native Agent Plugin identity and declared hook structure, not hook execution"
        report.validation_summary["external"]["applicable"] = False
        warnings = []
    else:
        warnings = internal_validate(path, host, ignore_legacy_hooks=pkg.agent_plugin_manifest is not None)
    report.validation_summary["internal"]["passed"] = True
    for warning in warnings:
        report.warn(warning)
    if native_hooks is not None and (external or require_external):
        reason = (
            "external codex validator unavailable for Agent Plugin root manifests: "
            "the configured plugin-creator validator validates legacy .codex-plugin/plugin.json"
        )
        if require_external:
            die(f"{reason}; external validation is required", exit_code=EXIT_EXTERNAL_TOOL_UNAVAILABLE)
        report.warn(f"{reason}; internal validation only")
    elif external:
        result = run_external_validator(path, host)
        if result is not None:
            report.validation_summary["external"]["available"] = True
            report.validation_summary["external"]["passed"] = result["returncode"] == 0
            report.validations.append(result)
            if result["returncode"] != 0:
                detail = (result.get("stderr") or result.get("stdout") or "").strip()
                suffix = f": {detail}" if detail else ""
                die(f"external {host} validator failed for {path}{suffix}", exit_code=EXIT_VALIDATION_FAILED)
        elif require_external:
            die(f"external {host} validator is required but unavailable", exit_code=EXIT_EXTERNAL_TOOL_UNAVAILABLE)
        else:
            report.warn(f"external {host} validator unavailable; internal validation only")
            report.validation_summary["external"]["passed"] = None
    finalize_report(
        report, path,
        native_hook_sources=(native_hooks or ()) if pkg.agent_plugin_manifest is not None and host == "codex" else None,
    )
    return report


def report_summary_md(report: Report) -> str:
    lines = [
        f"# Plugin Port Summary",
        "",
        f"- Source: {report.source}",
        f"- Target: {report.target}",
        f"- Mode: {report.mode}",
        f"- Status: {report.status}",
        f"- Support: {report.support_level}",
        f"- Output: {report.output_root}",
        f"- Warnings: {len(report.warnings)}",
        f"- Unsupported: {len(report.unsupported)}",
        f"- Preserved only: {len(report.preserved_only)}",
        f"- Executable/runtime surfaces: {len(report.executable_surfaces)}",
    ]
    external = report.validation_summary.get("external") if isinstance(report.validation_summary, dict) else None
    if isinstance(external, dict) and external:
        lines.append(
            f"- External validator: requested={external.get('requested')} "
            f"available={external.get('available')} passed={external.get('passed')}"
        )
    return "\n".join(lines)


def print_report(report: Report, summary: str) -> None:
    if summary == "full":
        print(json.dumps(report.as_dict(), indent=2, sort_keys=False))
    elif summary == "json":
        print(json.dumps(report.summary_dict(), indent=2, sort_keys=False))
    elif summary == "md":
        print(report_summary_md(report))
    else:
        die(f"unsupported summary format: {summary}")


def cmd_inspect(args: argparse.Namespace) -> int:
    print(inspect_path(Path(args.path), fmt=args.format, explicit_host=args.from_host))
    return 0


def cmd_install_agents(args: argparse.Namespace) -> int:
    from agent_install import main as install_agents_main

    return int(install_agents_main(args.arguments))


def agent_model_map(values: list[str]) -> dict[str, str]:
    mappings: dict[str, str] = {}
    for value in values:
        source, separator, target = value.partition("=")
        if not separator or not source.strip() or not target.strip():
            die("--agent-model must use SOURCE=TARGET; use TARGET=inherit to retain the parent model")
        source, target = source.strip(), target.strip()
        if source in mappings and mappings[source] != target:
            die(f"conflicting --agent-model mappings for {source!r}")
        mappings[source] = target
    return mappings


def cmd_convert(args: argparse.Namespace) -> int:
    report = convert_plugin(
        Path(args.path),
        args.to,
        Path(args.out),
        mode=args.mode,
        overwrite=args.overwrite,
        explicit_host=args.from_host,
        model_map=agent_model_map(args.agent_model),
    )
    print_report(report, args.summary)
    return 0


def cmd_convert_marketplace(args: argparse.Namespace) -> int:
    report = convert_marketplace(
        Path(args.path),
        args.to,
        Path(args.out),
        mode=args.mode,
        overwrite=args.overwrite,
        explicit_host=args.from_host,
        model_map=agent_model_map(args.agent_model),
    )
    print_report(report, args.summary)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    if args.no_external and args.require_external_validator:
        die("--require-external-validator cannot be used with --no-external")
    report = validate_plugin(
        Path(args.path),
        args.host,
        external=not args.no_external,
        require_external=args.require_external_validator,
    )
    print_report(report, args.summary)
    return 0


def cmd_roundtrip(args: argparse.Namespace) -> int:
    source_reference = Path(args.path)
    source = source_reference.resolve()
    pkg = detect_plugin(source, explicit_host=args.from_host, codex_target=True)  # Each roundtrip includes Codex.
    require_agent_plugin_hook_target(pkg, "claude")
    first = Path(args.tmp).resolve() / f"{pkg.name}-{args.to}"
    back_host = "claude" if args.to == "codex" else "codex"
    second = Path(args.tmp).resolve() / f"{pkg.name}-{back_host}"
    models = agent_model_map(args.agent_model)
    reverse_models: dict[str, str] = {}
    for original, mapped in models.items():
        if mapped in reverse_models and reverse_models[mapped] != original:
            die("roundtrip requires one-to-one --agent-model mappings")
        reverse_models[mapped] = original
    # The second conversion reads the intermediate plugin, not the original.
    # Check both destinations against the original before either conversion.
    for destination in (first, second):
        reject_output_overlap(destination.resolve(), source, "original roundtrip plugin source",
                              reference=source_reference, option="--tmp")
    first_report = convert_plugin(source, args.to, first, mode=args.mode, overwrite=True, explicit_host=args.from_host, model_map=models)
    second_report = convert_plugin(first, back_host, second, mode=args.mode, overwrite=True, explicit_host=args.to, model_map=reverse_models)
    second_validation = validate_plugin(second, back_host, external=False)
    payload = {
        "first": first_report.as_dict(),
        "second": second_report.as_dict(),
        "second_validation": second_validation.as_dict(),
        "roundtrip_root": str(second),
    }
    if args.summary == "full":
        print(json.dumps(payload, indent=2, sort_keys=False))
    elif args.summary == "json":
        print(
            json.dumps(
                {
                    "first": first_report.summary_dict(),
                    "second": second_report.summary_dict(),
                    "second_validation": second_validation.summary_dict(),
                    "roundtrip_root": str(second),
                },
                indent=2,
                sort_keys=False,
            )
        )
    elif args.summary == "md":
        print("# Plugin Port Roundtrip Summary\n")
        print(report_summary_md(first_report))
        print("\n---\n")
        print(report_summary_md(second_report))
        print("\n---\n")
        print(report_summary_md(second_validation))
    else:
        die(f"unsupported summary format: {args.summary}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    agents_p = sub.add_parser("install-agents", help="Register or remove supplemental native Codex agents", add_help=False)
    agents_p.add_argument("arguments", nargs=argparse.REMAINDER)
    agents_p.set_defaults(func=cmd_install_agents)

    inspect_p = sub.add_parser("inspect", help="Inspect a plugin or marketplace")
    inspect_p.add_argument("path")
    inspect_p.add_argument("--format", choices=("json", "md"), default="md")
    inspect_p.add_argument("--from", dest="from_host", choices=("codex", "claude"))
    inspect_p.set_defaults(func=cmd_inspect)

    convert_p = sub.add_parser("convert", help="Convert a plugin package")
    convert_p.add_argument("path")
    convert_p.add_argument("--to", choices=("codex", "claude"), required=True)
    convert_p.add_argument("--out", required=True)
    convert_p.add_argument("--mode", choices=("strict", "best-effort"), default="strict")
    convert_p.add_argument("--from", dest="from_host", choices=("codex", "claude"))
    convert_p.add_argument("--overwrite", action="store_true")
    convert_p.add_argument("--summary", choices=("full", "json", "md"), default="full")
    convert_p.add_argument("--agent-model", action="append", default=[], metavar="SOURCE=TARGET", help="Explicit cross-host agent model mapping; repeat as needed")
    convert_p.set_defaults(func=cmd_convert)

    market_p = sub.add_parser("convert-marketplace", help="Convert a plugin marketplace")
    market_p.add_argument("path")
    market_p.add_argument("--to", choices=("codex", "claude"), required=True)
    market_p.add_argument("--out", required=True)
    market_p.add_argument("--mode", choices=("strict", "best-effort"), default="strict")
    market_p.add_argument("--from", dest="from_host", choices=("codex", "claude"))
    market_p.add_argument("--overwrite", action="store_true")
    market_p.add_argument("--plugins-dir", default="plugins", help="Reserved for CLI compatibility; target uses plugins/")
    market_p.add_argument("--summary", choices=("full", "json", "md"), default="full")
    market_p.add_argument("--agent-model", action="append", default=[], metavar="SOURCE=TARGET")
    market_p.set_defaults(func=cmd_convert_marketplace)

    validate_p = sub.add_parser("validate", help="Validate a converted plugin")
    validate_p.add_argument("path")
    validate_p.add_argument("--host", choices=("codex", "claude"), required=True)
    validate_p.add_argument("--no-external", action="store_true")
    validate_p.add_argument("--require-external-validator", action="store_true")
    validate_p.add_argument("--summary", choices=("full", "json", "md"), default="full")
    validate_p.set_defaults(func=cmd_validate)

    roundtrip_p = sub.add_parser("roundtrip", help="Convert to a target host and back")
    roundtrip_p.add_argument("path")
    roundtrip_p.add_argument("--to", choices=("codex", "claude"), required=True)
    roundtrip_p.add_argument("--tmp", required=True)
    roundtrip_p.add_argument("--mode", choices=("strict", "best-effort"), default="strict")
    roundtrip_p.add_argument("--from", dest="from_host", choices=("codex", "claude"))
    roundtrip_p.add_argument("--summary", choices=("full", "json", "md"), default="full")
    roundtrip_p.add_argument("--agent-model", action="append", default=[], metavar="SOURCE=TARGET")
    roundtrip_p.set_defaults(func=cmd_roundtrip)
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "install-agents":
        return cmd_install_agents(argparse.Namespace(arguments=argv[1:]))
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except PluginPortError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())

