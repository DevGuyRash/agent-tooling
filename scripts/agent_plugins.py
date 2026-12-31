#!/usr/bin/env python3
"""Reconcile agent plugins for Codex, Claude Code, Cursor and Antigravity from a declarative manifest.

Setup installs missing selections through the native clients and never uninstalls
existing plugins. Update mode updates installed eligible plugins, including manual
installations, without installing new catalog members. Disabled choices are
preserved; updates that would enable them are deferred. A selection can start
disabled: the setup run that installs it also turns it off, and the choice is the
user's from then on. Client consent is never pre-answered.

Cursor has no plugin install command: the selected plugins are fetched with Git and
copied into <cursor home>/plugins/local/<name>/ with receipts; Cursor loads new
copies after a window reload. Antigravity's command takes a folder, so its plugins
are fetched the same way, converted by agy and kept with the same receipts.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping, Sequence

if __package__:
    from . import agent_install, install_all, plugin_port
else:
    import agent_install
    import install_all
    import plugin_port


CLIENTS = ("codex", "claude-code", "cursor", "antigravity")
NATIVE_COMMAND = {"codex": "codex", "claude-code": "claude"}
SCOPES = ("user", "project", "local")
PROVENANCE = ("owner", "vendor-official", "platform-official")
READ_TIMEOUT = 30
OUTPUT_LIMIT = 8 * 1024 * 1024
METADATA_LIMIT = 1024 * 1024
AGENT_INTENT = ".agent-plugins-projections.json"
LOCAL_LEDGER = ".agent-plugins-local.json"
LOCAL_STAGE = ".agent-plugins-stage-"
LOCAL_LEDGER_STAGE = ".agent-plugins-ledger-"
LOCAL_KEPT = ".agent-plugins-kept-"
DISPLACED = ".previous"
LOCAL_MAX_ENTRIES = 16_384
LOCAL_MAX_BYTES = 256 * 1024 * 1024
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
NPM_PACKAGE = re.compile(r"(?:@[a-z0-9~][a-z0-9._~-]*/)?[a-z0-9~][a-z0-9._~-]*")
NPM_EXACT = re.compile(r"\d+\.\d+\.\d+(?:[-+][\w.+-]+)?")
EXTERNAL_UPGRADE = "native marketplace upgrade would also affect an external plugin"
# Refreshing a marketplace or updating an installed plugin converges to the same
# state when repeated, so a network-shaped failure is retried after a pause.
RETRYABLE_OPERATIONS = frozenset({"refresh-marketplace", "update-plugin"})
RETRY_DELAYS = (5, 20)
TRANSIENT_FAILURE = re.compile(
    r"timed out|could not resolve host|failed to connect|connection (?:reset|refused|timed out|closed)"
    r"|early eof|rpc failed|unexpected disconnect|temporary failure|network is unreachable"
    r"|\b(?:tls|ssl)\b|\bhttp(?:/[\d.]+)? 5\d\d\b|\b50[234]\b",
    re.IGNORECASE,
)


class PluginError(RuntimeError):
    pass


class Cancelled(PluginError):
    pass


class InventoryError(PluginError):
    """An unverified mutation must not be retried as a network failure."""


# --------------------------------------------------------------------------- manifest


@dataclasses.dataclass(frozen=True)
class PluginRef:
    name: str
    profiles: tuple[str, ...] = ()
    default_enabled: bool = True  # whether setup leaves a plugin it installs on


@dataclasses.dataclass(frozen=True)
class Registration:
    mode: str  # "source" or "existing"
    source: str | None = None
    ref: str | None = None
    sparse_paths: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Selection:
    mode: str  # "all" or "include"
    required: tuple[PluginRef, ...] = ()
    available: tuple[PluginRef, ...] = ()


@dataclasses.dataclass(frozen=True)
class ClientSpec:
    marketplace_id: str
    marketplace: str
    platforms: tuple[str, ...]
    scope: str
    registration: Registration
    selection: Selection


@dataclasses.dataclass
class Manifest:
    specs: dict[str, list[ClientSpec]]
    external_plugins: frozenset[str]
    external_marketplaces: dict[str, frozenset[str]]
    project_agents: bool
    agent_models: dict[str, dict[str, str]]

    def client_specs(self, client: str, platform: str) -> list[ClientSpec]:
        return [spec for spec in self.specs.get(client, []) if platform in spec.platforms]

    def external_marketplace(self, client: str, marketplace: str) -> bool:
        return marketplace in self.external_marketplaces.get(client, frozenset())

    def external_plugin(self, client: str, plugin: str) -> bool:
        parts = qualified(plugin)
        return plugin in self.external_plugins or (parts is not None and self.external_marketplace(client, parts[1]))


def qualified(plugin: str) -> tuple[str, str] | None:
    name, separator, marketplace = plugin.partition("@")
    if not separator or not name or not marketplace or "@" in marketplace:
        return None
    return name, marketplace


def identifier(value: object) -> bool:
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def normalize_source(source: str) -> str:
    value = source.strip().removesuffix(".git").removesuffix("/")
    for prefix in ("https://github.com/", "http://github.com/"):
        value = value.removeprefix(prefix)
    return value.lower()


def git_url(source: str) -> str:
    """What Git fetches for a source; the native clients also accept GitHub's owner/repository form."""
    return f"https://github.com/{source}.git" if re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", source) else source


def _fields(value: object, required: Sequence[str], optional: Sequence[str] = ()) -> dict:
    if not isinstance(value, dict) or any(key not in value for key in required) or any(
        key not in required and key not in optional for key in value
    ):
        raise PluginError("invalid plugin manifest field set")
    return value


def _string(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PluginError("plugin manifest string must be nonempty")
    return value.strip()


def _strings(value: object, *, allow_empty: bool) -> list[str]:
    if not isinstance(value, list) or (not value and not allow_empty):
        raise PluginError("plugin manifest string list is invalid")
    result = [_string(item) for item in value]
    if len(set(result)) != len(result):
        raise PluginError("plugin manifest string list has duplicates")
    return result


def _refs(value: object) -> tuple[PluginRef, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise PluginError("plugin selection must be an array")
    result: list[PluginRef] = []
    for item in value:
        if isinstance(item, str):
            ref = PluginRef(_string(item))
        else:
            data = _fields(item, ("name",), ("profiles", "default_enabled"))
            profiles = tuple(_strings(data["profiles"], allow_empty=False)) if "profiles" in data else ()
            ref = PluginRef(_string(data["name"]), profiles, data.get("default_enabled", True))
            if not isinstance(ref.default_enabled, bool):
                raise PluginError("plugin default_enabled must be boolean")
        if "@" in ref.name or any(existing.name == ref.name for existing in result):
            raise PluginError("plugin selection needs unique bare names")
        result.append(ref)
    return tuple(result)


def _registration(value: object) -> Registration:
    mode = _string(value.get("mode") if isinstance(value, dict) else None)
    if mode == "existing":
        _fields(value, ("mode",))
        return Registration("existing")
    if mode != "source":
        raise PluginError("unsupported plugin registration mode")
    data = _fields(value, ("mode", "source"), ("ref", "sparse_paths"))
    ref = None if data.get("ref") is None else _string(data["ref"])
    sparse = tuple(_strings(data.get("sparse_paths", []), allow_empty=True))
    for path in sparse:
        if path.startswith(("/", "\\")) or path[1:2] == ":" or ".." in re.split(r"[/\\]", path):
            raise PluginError("plugin sparse paths must remain repository relative")
    return Registration("source", _string(data["source"]), ref, sparse)


def _selection(value: object) -> Selection:
    mode = _string(value.get("mode") if isinstance(value, dict) else None)
    if mode == "all":
        _fields(value, ("mode",))
        return Selection("all")
    if mode != "include":
        raise PluginError("unsupported plugin selection mode")
    data = _fields(value, ("mode",), ("plugins", "available_plugins"))
    required, available = _refs(data.get("plugins")), _refs(data.get("available_plugins"))
    if not required and not available:
        raise PluginError("plugin include selection is empty")
    if {item.name for item in required} & {item.name for item in available}:
        raise PluginError("required and available plugin selections overlap")
    if not all(item.default_enabled for item in available):
        raise PluginError("default_enabled applies to installed plugins; available_plugins are never installed")
    return Selection("include", required, available)


def parse_manifest(raw: bytes) -> Manifest:
    if len(raw) > METADATA_LIMIT:
        raise PluginError("plugin selection manifest is too large")
    try:
        root = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise PluginError("plugin selection manifest is not valid JSON") from exc
    root = _fields(root, ("schema_version", "resource", "policies", "marketplaces"))
    if root["schema_version"] != 5 or root["resource"] != "agent-plugins":
        raise PluginError("unsupported plugin manifest schema or resource")
    policy = _fields(
        root["policies"],
        ("enabled_unmanaged_plugins", "externally_managed_plugins", "externally_managed_marketplaces"),
        ("project_plugin_agents", "project_agent_models"),
    )
    if policy["enabled_unmanaged_plugins"] not in {"preserve", "error"}:
        raise PluginError("unsupported unmanaged plugin policy")
    project_agents = policy.get("project_plugin_agents", False)
    if not isinstance(project_agents, bool):
        raise PluginError("plugin agent projection policy must be boolean")
    model = re.compile(r"[A-Za-z0-9._-]{1,128}")
    agent_models: dict[str, dict[str, str]] = {}
    models = policy.get("project_agent_models", {})
    if not isinstance(models, dict):
        raise PluginError("agent model mappings must be keyed by plugin")
    for owner, values in models.items():
        if qualified(owner) is None or not isinstance(values, dict):
            raise PluginError("agent model mapping requires an exact plugin identifier and an object")
        for source, target in values.items():
            if not model.fullmatch(source) or not isinstance(target, str) or not model.fullmatch(target):
                raise PluginError("invalid projected agent model mapping")
        agent_models[owner] = dict(values)
    external_plugins = frozenset(_strings(policy["externally_managed_plugins"], allow_empty=True))
    if any(qualified(plugin) is None for plugin in external_plugins):
        raise PluginError("external plugin must be an exact qualified identifier")
    by_client = policy["externally_managed_marketplaces"]
    if not isinstance(by_client, dict) or any(client not in CLIENTS for client in by_client):
        raise PluginError("external plugin marketplaces must be client scoped")
    external_marketplaces = {client: frozenset(_strings(values, allow_empty=False)) for client, values in by_client.items()}
    if any(not identifier(name) for names in external_marketplaces.values() for name in names):
        raise PluginError("external marketplace must be an exact identifier")
    marketplaces = root["marketplaces"]
    if not isinstance(marketplaces, list) or not marketplaces:
        raise PluginError("plugin marketplaces must be a nonempty array")
    specs: dict[str, list[ClientSpec]] = {client: [] for client in CLIENTS}
    ids: set[str] = set()
    for item in marketplaces:
        item = _fields(item, ("id", "provenance", "clients"))
        marketplace_id = _string(item["id"])
        if marketplace_id in ids:
            raise PluginError("duplicate plugin marketplace identifier")
        ids.add(marketplace_id)
        provenance = _fields(item["provenance"], ("kind", "evidence_url"))
        kind, evidence = _string(provenance["kind"]), _string(provenance["evidence_url"])
        if kind not in PROVENANCE:
            raise PluginError("unsupported plugin provenance kind")
        if not evidence.startswith("https://"):
            raise PluginError("plugin provenance requires HTTPS")
        clients = item["clients"]
        if not isinstance(clients, dict) or not clients:
            raise PluginError("plugin marketplace clients must be a nonempty object")
        for client, data in clients.items():
            if client not in CLIENTS:
                raise PluginError(f"unsupported plugin client: {client}")
            data = _fields(data, ("marketplace", "platforms", "registration", "selection"), ("scope",) if client == "claude-code" else ())
            marketplace = _string(data["marketplace"])
            if not identifier(marketplace):
                raise PluginError("plugin marketplace name must be an exact identifier")
            if marketplace in external_marketplaces.get(client, frozenset()):
                raise PluginError("external plugin marketplace overlaps declared authority")
            if any(spec.marketplace == marketplace for spec in specs[client]):
                raise PluginError("duplicate client plugin marketplace")
            platforms = tuple(_strings(data["platforms"], allow_empty=False))
            if any(platform not in {"linux", "windows", "darwin"} for platform in platforms):
                raise PluginError("unsupported plugin platform")
            scope = data.get("scope", "user")
            if scope not in SCOPES:
                raise PluginError("unsupported plugin installation scope")
            registration = _registration(data["registration"])
            if client == "cursor" and registration.mode != "source":
                raise PluginError("cursor plugin marketplaces require a source registration")
            if registration.mode == "source" and kind != "platform-official" and normalize_source(registration.source or "") != normalize_source(evidence):
                raise PluginError("plugin source differs from provenance repository")
            selection = _selection(data["selection"])
            if client == "cursor" and not all(item.default_enabled for item in selection.required):
                raise PluginError("default_enabled is unsupported for cursor: its local copies have no disabled state")
            if client == "antigravity" and registration.mode == "existing":
                if marketplace not in {"antigravity-plugins-official", "antigravity-plugins-partners"}:
                    raise PluginError("unknown built-in Antigravity marketplace")
                if selection.mode != "include" or selection.available:
                    raise PluginError("built-in Antigravity marketplaces require explicit plugin names")
            specs[client].append(ClientSpec(marketplace_id, marketplace, platforms, scope, registration, selection))
    for plugin in external_plugins:
        name, marketplace = qualified(plugin) or ("", "")
        for spec in (spec for values in specs.values() for spec in values if spec.marketplace == marketplace):
            if spec.registration.mode == "source":
                raise PluginError("external plugin overlaps source-managed marketplace")
            if spec.selection.mode == "all":
                raise PluginError("external plugin overlaps all-plugin selection")
            if any(item.name == name for item in spec.selection.required):
                raise PluginError("external plugin is also required")
    return Manifest(specs, external_plugins, external_marketplaces, project_agents, agent_models)


def active_refs(refs: Iterable[PluginRef], profiles: frozenset[str]) -> list[str]:
    return [item.name for item in refs if not item.profiles or any(profile in profiles for profile in item.profiles)]


# --------------------------------------------------------------------------- report


@dataclasses.dataclass
class Action:
    client: str
    operation: str
    resource: str
    applied: bool = False


@dataclasses.dataclass
class Report:
    actions: list[Action] = dataclasses.field(default_factory=list)
    deferred: list[str] = dataclasses.field(default_factory=list)
    failures: list[str] = dataclasses.field(default_factory=list)
    changed: bool = False
    verified: bool = True

    def succeeded(self) -> bool:
        return not self.failures

    def append(self, other: "Report") -> None:
        self.actions += other.actions
        self.deferred += other.deferred
        self.failures += other.failures
        self.changed |= other.changed
        self.verified &= other.verified

    def outcome(self, dry_run: bool) -> str:
        if self.failures:
            return "failed"
        if self.deferred:
            return "deferred"
        if self.changed or (not dry_run and any(a.applied and a.operation in {"update-plugin", "refresh-marketplace"} for a in self.actions)):
            return "updated"
        return "no_op"

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class Options:
    client: str
    platform: str
    profiles: frozenset[str]
    update: bool
    dry_run: bool
    verify_only: bool
    timeout: int


# --------------------------------------------------------------------------- native clients


@dataclasses.dataclass(frozen=True)
class Installed:
    marketplace: str
    enabled: bool
    version: str | None
    root: Path | None
    scope: str | None
    app_provided: bool = False
    delisted: bool = False  # Claude Code reports its marketplace no longer offers it
    project: str | None = None


@dataclasses.dataclass(frozen=True)
class Marketplace:
    source: str | None


@dataclasses.dataclass(frozen=True)
class Task:
    operation: str
    resource: str
    arguments: tuple[str, ...]
    request: tuple[str, dict] | None = None  # a Codex app-server method and its parameters


def _text(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PluginError("plugin inventory text field has invalid type")
    return value or None


def _path(value: object) -> Path | None:
    text = _text(value)
    return Path(text) if text is not None and Path(text).is_absolute() else None


def _identity(item: object) -> tuple[str, str]:
    if not isinstance(item, dict):
        raise PluginError("plugin inventory entry must be an object")
    plugin = next((text for key in ("pluginId", "id", "name") if (text := _text(item.get(key)))), None)
    if plugin is None:
        raise PluginError("plugin inventory identity is missing")
    marketplace = next((text for key in ("marketplaceName", "marketplace") if (text := _text(item.get(key)))), None)
    if "@" in plugin:
        parts = qualified(plugin)
        if parts is None or (marketplace is not None and marketplace != parts[1]):
            raise PluginError("plugin inventory identity is malformed")
        return plugin, parts[1]
    if marketplace is None or "@" in marketplace:
        raise PluginError("bare plugin inventory identity requires a marketplace")
    return f"{plugin}@{marketplace}", marketplace


def installed_rows(client: str, payload: object, manifest: Manifest | None = None) -> Iterator[tuple[str, Installed]]:
    items = payload if client == "claude-code" and isinstance(payload, list) else payload.get("installed") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise PluginError("invalid installed plugin inventory envelope")
    for item in items:
        plugin, marketplace = _identity(item)
        if manifest is not None and manifest.external_plugin(client, plugin):
            continue
        enabled = item.get("enabled", item.get("installed", True))
        if not isinstance(enabled, bool):
            raise PluginError("plugin enabled state must be boolean")
        scope = None
        if client == "claude-code":
            scope = _text(item.get("scope"))
            if scope is not None and scope not in (*SCOPES, "managed"):
                raise PluginError("unsupported observed plugin scope")
        root = _path(item.get("installPath")) or (_path(item.get("cachePath")) if client == "codex" else None)
        yield plugin, Installed(marketplace, enabled, _text(item.get("version")), root, scope,
                                app_provided=client == "claude-code" and install_all.claude_builtin(item),
                                delisted=client == "claude-code" and _delisted(item, plugin, marketplace),
                                project=_text(item.get("projectPath")) if scope in ("project", "local") else None)


def decode_installed(manifest: Manifest, client: str, payload: object) -> dict[str, Installed]:
    result = {}
    for plugin, entry in installed_rows(client, payload, manifest):
        if plugin in result:
            raise PluginError(f"duplicate installed plugin identity: {inventory_name(plugin)}")
        result[plugin] = entry
    return result


def _delisted(item: Mapping[str, object], plugin: str, marketplace: str) -> bool:
    """Claude Code keeps an installed plugin its marketplace dropped and reports this exact error."""
    errors = item.get("errors")
    name = plugin.partition("@")[0]
    return isinstance(errors, list) and f"Plugin {name} not found in marketplace {marketplace}" in errors


def decode_marketplaces(manifest: Manifest, client: str, payload: object) -> dict[str, Marketplace]:
    items = payload if isinstance(payload, list) else payload.get("marketplaces") if client == "codex" and isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise PluginError("invalid marketplace inventory envelope")
    result: dict[str, Marketplace] = {}
    for item in items:
        if not isinstance(item, dict) or not (name := _text(item.get("name"))):
            raise PluginError("marketplace inventory entry is invalid")
        if manifest.external_marketplace(client, name):
            continue
        if client == "codex":
            nested = item.get("marketplaceSource")
            if nested is not None and not isinstance(nested, dict):
                raise PluginError("marketplace source observation must be an object")
            source = _text(nested.get("source")) if isinstance(nested, dict) else _text(item.get("source"))
        else:
            source = next((text for key in ("repo", "url", "path") if (text := _text(item.get(key)))), None)
        if name in result:
            raise PluginError(f"duplicate marketplace inventory identity: {name}")
        result[name] = Marketplace(source)
    return result


def decode_catalogs(selected: set[str], payload: object) -> dict[str, list[str]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("installed"), list) or not isinstance(payload.get("available"), list):
        raise PluginError("plugin catalog must report installed and available arrays")
    result: dict[str, set[str]] = {}
    for item in [*payload["installed"], *payload["available"]]:
        plugin, marketplace = _identity(item)
        if marketplace in selected:
            result.setdefault(marketplace, set()).add(plugin)
    return {marketplace: sorted(plugins) for marketplace, plugins in result.items()}


def operand(value: str) -> str:
    if not value or len(value) > 4096 or value.startswith("-") or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise PluginError("plugin command operand is not admitted")
    return value


CREDENTIALS = (
    (re.compile(r"(?<=://)[^/\s@]+@"), "***@"),
    (re.compile(r"\b(?:gh[pousr]_|github_pat_|npm_|glpat-|xox[abpr]-)[A-Za-z0-9_-]{12,}"), "***"),
    (re.compile(r"(?i)\b(authorization|bearer|token|password)([=: ]+)\S+"), r"\1\2***"),
)


def redact(text: str) -> str:
    for pattern, replacement in CREDENTIALS:
        text = pattern.sub(replacement, text)
    return text


def failure_detail(completed: subprocess.CompletedProcess) -> str:
    """The native client's own error text, the actionable part of a failure, without credentials."""
    text = (completed.stderr or "").strip() or (completed.stdout or "").strip()
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return redact(text)[-600:]


def _kill_group(process: subprocess.Popen) -> None:
    with contextlib.suppress(OSError):
        if os.name == "nt":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(subprocess.TimeoutExpired, OSError, ValueError):
        process.communicate(timeout=5)


def bounded_run(argv: Sequence[str], *, environment: Mapping[str, str], cwd: Path | None, timeout: int,
                stop: Callable[[], None]) -> subprocess.CompletedProcess:
    """Run one command in its own process group; a timeout or cancellation ends the whole group.

    Output goes to unlinked temporary files, not pipes: some client releases exit before a pipe drains,
    which cut Claude Code 2.1.160's JSON at 64 KiB. Reading stops one byte past OUTPUT_LIMIT so callers
    still detect oversized output."""
    options: dict = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            process = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                       env=dict(environment), cwd=cwd, **options)
        except OSError as exc:
            raise PluginError(f"cannot run {Path(argv[0]).name}: {exc}") from exc
        deadline = time.monotonic() + timeout
        while True:
            try:
                process.wait(timeout=0.25)
                streams = []
                for stream in (out, err):
                    stream.seek(0)
                    streams.append(stream.read(OUTPUT_LIMIT + 1).decode("utf-8", errors="replace"))
                return subprocess.CompletedProcess(list(argv), process.returncode, *streams)
            except subprocess.TimeoutExpired:
                pass
            _settle_wait(process, stop, deadline, argv, timeout)


def _settle_wait(process: subprocess.Popen, stop: Callable[[], None], deadline: float, argv: Sequence[str], timeout: int) -> None:
    try:
        stop()
    except Cancelled:
        _kill_group(process)
        raise
    if time.monotonic() > deadline:
        _kill_group(process)
        raise PluginError(f"`{' '.join(Path(argv[0]).name if i == 0 else a for i, a in enumerate(argv[:4]))}` timed out after {timeout}s")


class NativeClient:
    """One native CLI with an explicit environment; output is bounded and never trusted."""

    def __init__(self, client: str, executable: Path, environment: Mapping[str, str], cwd: Path, stop: Callable[[], None]):
        self.client, self.executable, self.environment, self.cwd, self.stop = client, executable, environment, cwd, stop

    def capture(self, arguments: Sequence[str], timeout: int, *, check: bool = True) -> str:
        self.stop()
        completed = bounded_run([str(self.executable), *arguments], environment=self.environment, cwd=self.cwd, timeout=timeout, stop=self.stop)
        self.stop()
        if check and completed.returncode:
            detail = failure_detail(completed)
            raise PluginError(f"exit {completed.returncode}" + (f": {detail}" if detail else ""))
        if len(completed.stdout) > OUTPUT_LIMIT:
            raise PluginError("native client output exceeds its bound")
        return completed.stdout

    def capture_json(self, arguments: Sequence[str], timeout: int = READ_TIMEOUT, *, check: bool = True) -> object:
        try:
            return json.loads(self.capture(arguments, timeout, check=check))
        except ValueError as exc:
            raise PluginError(f"`{' '.join(arguments)}` returned malformed JSON") from exc

    def request(self, arguments: Sequence[str], method: str, params: dict, timeout: int) -> None:
        """Make one app-server request and wait for its reply.

        The server drops an unanswered request when its input closes and still exits 0, so the input stays
        open until the reply arrives. Output goes to files for the reason given in bounded_run."""
        self.stop()
        argv = [str(self.executable), *arguments]
        options: dict = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        deadline = time.monotonic() + timeout
        with tempfile.TemporaryDirectory(prefix="agent-plugins-") as raw, (Path(raw) / "out").open("wb") as out, \
                (Path(raw) / "out").open("rb") as replies, tempfile.TemporaryFile() as err:
            try:
                process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=out, stderr=err, env=dict(self.environment), cwd=self.cwd, **options)
            except OSError as exc:
                raise PluginError(f"cannot run {Path(argv[0]).name}: {exc}") from exc

            def send(message: dict) -> None:
                with contextlib.suppress(OSError):  # an exited server is reported while waiting for its reply
                    process.stdin.write(json.dumps(message).encode() + b"\n")
                    process.stdin.flush()

            def answer(identifier: int) -> dict:
                partial = b""
                while True:
                    ended = process.poll() is not None
                    *lines, partial = (partial + replies.read(OUTPUT_LIMIT)).split(b"\n")
                    for line in lines:
                        with contextlib.suppress(ValueError):
                            reply = json.loads(line)
                            if isinstance(reply, dict) and reply.get("id") == identifier:
                                return reply
                    if ended or len(partial) >= OUTPUT_LIMIT:
                        err.seek(0)
                        detail = failure_detail(subprocess.CompletedProcess(argv, process.returncode, "", err.read(OUTPUT_LIMIT).decode("utf-8", errors="replace")))
                        raise PluginError("app-server ended without answering" + (f": {detail}" if detail else ""))
                    _settle_wait(process, self.stop, deadline, argv, timeout)
                    time.sleep(0.05)

            try:
                send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "agent-plugins", "title": "agent-plugins", "version": "1"}}})
                reply = answer(1)
                if "error" not in reply:
                    send({"method": "initialized"})
                    send({"id": 2, "method": method, "params": params})
                    reply = answer(2)
                if "error" in reply:
                    error = reply["error"]
                    raise PluginError(redact(str(error.get("message") if isinstance(error, dict) else error))[:600])
            finally:
                with contextlib.suppress(OSError):
                    process.stdin.close()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    _kill_group(process)
                    process.wait()

    def execute(self, task: Task, timeout: int) -> None:
        if task.request is not None:
            self.request(task.arguments, *task.request, timeout)
            return
        output = self.capture(task.arguments, timeout)
        if "--json" in task.arguments:
            try:
                result = json.loads(output)
            except ValueError as exc:
                raise PluginError("native plugin command returned malformed JSON") from exc
            if not isinstance(result, dict):
                raise PluginError("native plugin command result must be an object")
            if result.get("errors") not in (None, []):
                raise PluginError(f"native plugin command reported errors: {redact(json.dumps(result['errors']))[:400]}")

    def installed(self, manifest: Manifest) -> dict[str, Installed]:
        arguments = ["plugin", "list", "--json"] + (["--disable", "remote_plugin"] if self.client == "codex" else [])
        return decode_installed(manifest, self.client, self.capture_json(arguments))

    def marketplaces(self, manifest: Manifest) -> dict[str, Marketplace]:
        return decode_marketplaces(manifest, self.client, self.capture_json(["plugin", "marketplace", "list", "--json"]))

    def catalogs(self, manifest: Manifest, platform: str) -> dict[str, list[str]]:
        selected = [spec.marketplace for spec in manifest.client_specs(self.client, platform)]
        if not selected:
            return {}
        if self.client == "claude-code":
            return decode_catalogs(set(selected), self.capture_json(["plugin", "list", "--available", "--json"]))
        result = {}
        for marketplace in selected:
            catalogs = decode_catalogs({marketplace}, self.capture_json(["plugin", "list", "--marketplace", operand(marketplace), "--available", "--json"]))
            result[marketplace] = catalogs.get(marketplace, [])
        return result


def without_absent_optional_marketplaces(manifest: Manifest, client: str, platform: str, profiles: frozenset[str],
                                        observed: Mapping[str, Marketplace]) -> tuple[Manifest, list[str]]:
    """Drop app-registered marketplaces that this host lacks while nothing is required from them.

    An existing registration belongs to the application that provides it, so an absent one has
    nothing to install or verify; its available-only plugins stay optional. A required plugin
    still needs the marketplace and keeps failing in registration_tasks.
    """
    absent = [spec.marketplace for spec in manifest.client_specs(client, platform)
              if spec.registration.mode == "existing" and spec.marketplace not in observed
              and spec.selection.mode == "include" and not active_refs(spec.selection.required, profiles)]
    if not absent:
        return manifest, []
    specs = {**manifest.specs, client: [spec for spec in manifest.specs.get(client, []) if spec.marketplace not in absent]}
    return dataclasses.replace(manifest, specs=specs), absent


def registration_tasks(manifest: Manifest, client: str, platform: str, observed: Mapping[str, Marketplace]) -> list[Task]:
    tasks = []
    for spec in manifest.client_specs(client, platform):
        registration = spec.registration
        if spec.marketplace in observed:
            current = observed[spec.marketplace].source
            if registration.mode == "source" and (current is None or normalize_source(current) != normalize_source(registration.source or "")):
                raise PluginError(f"{spec.marketplace}: registered marketplace source {current!r} differs from the selection {registration.source!r}")
            continue
        if registration.mode != "source":
            raise PluginError(f"{spec.marketplace}: required existing marketplace is unavailable")
        source = operand(registration.source or "")
        for value in (registration.ref, *registration.sparse_paths):
            if value is not None:
                operand(value)
        if client == "codex":
            arguments = ["plugin", "marketplace", "add", source]
            if registration.ref:
                arguments += ["--ref", registration.ref]
            for path in registration.sparse_paths:
                arguments += ["--sparse", path]
            arguments.append("--json")
        else:
            arguments = ["plugin", "marketplace", "add", f"{source}@{registration.ref}" if registration.ref else source, "--scope", spec.scope]
            if registration.sparse_paths:
                arguments += ["--sparse", *registration.sparse_paths]
        tasks.append(Task("add-marketplace", spec.marketplace, tuple(arguments)))
    return tasks


def refresh_task(client: str, marketplace: str) -> Task:
    arguments = ["plugin", "marketplace", "upgrade" if client == "codex" else "update", operand(marketplace)]
    return Task("refresh-marketplace", marketplace, tuple(arguments + (["--json"] if client == "codex" else [])))


def plugin_task(client: str, plugin: str, scope: str, update: bool) -> Task:
    parts = qualified(plugin)
    if parts is None:
        raise PluginError("invalid plugin command identity")
    name, marketplace = operand(parts[0]), operand(parts[1])
    if client == "codex":
        arguments = ("plugin", "add", name, "--marketplace", marketplace, "--json")
    else:
        arguments = ("plugin", "update" if update else "install", plugin, "--scope", scope)
    return Task("update-plugin" if update else "install-plugin", plugin, arguments)


def disable_task(client: str, plugin: str, scope: str) -> Task:
    if client == "antigravity":  # one folder per name, so agy knows a plugin by its bare name
        return Task("disable-plugin", plugin, ("plugin", "disable", operand(plugin.split("@")[0])))
    if client != "codex":
        return Task("disable-plugin", plugin, ("plugin", "disable", operand(plugin), "--scope", scope))
    # Codex has no command for this; its app-server edits config.toml and keeps the rest of the file as written.
    if not all(identifier(part) for part in qualified(plugin) or ("",)):
        raise PluginError(f"{plugin}: cannot name this plugin in the Codex configuration")
    params = {"keyPath": f'plugins."{plugin}".enabled', "value": False, "mergeStrategy": "replace"}
    return Task("disable-plugin", plugin, ("app-server",), ("config/value/write", params))


def bulk_refresh_affects_external(manifest: Manifest, client: str, marketplace: str) -> bool:
    # Codex upgrades every plugin of a marketplace; Claude refreshes the catalog only.
    return client == "codex" and any((qualified(plugin) or ("", ""))[1] == marketplace for plugin in manifest.external_plugins)


def resolve_selection(manifest: Manifest, client: str, platform: str, profiles: frozenset[str], catalogs: Mapping[str, Sequence[str]]) -> dict[str, list[str]]:
    desired: dict[str, list[str]] = {}
    for spec in manifest.client_specs(client, platform):
        catalog: dict[str, str] = {}
        for plugin in catalogs.get(spec.marketplace, []):
            parts = qualified(plugin)
            if parts is not None and parts[1] != spec.marketplace:
                continue
            name = parts[0] if parts else plugin
            catalog[name] = f"{name}@{spec.marketplace}"
        if spec.selection.mode == "all":
            if not catalog:
                raise PluginError(f"{spec.marketplace}: selected marketplace has no available plugins")
            selected = sorted(catalog.values())
        else:
            for name in active_refs(spec.selection.available, profiles):
                if name not in catalog:
                    raise PluginError(f"{name}@{spec.marketplace}: selected available-only plugin is absent from its catalog")
            missing = [name for name in active_refs(spec.selection.required, profiles) if name not in catalog]
            if missing:
                raise PluginError(f"{', '.join(f'{name}@{spec.marketplace}' for name in missing)}: required plugin is absent from its catalog")
            selected = [catalog[name] for name in active_refs(spec.selection.required, profiles)]
        if any(manifest.external_plugin(client, plugin) for plugin in selected):
            raise PluginError("external plugin cannot become desired state")
        desired[spec.marketplace] = selected
    return desired


def setup_tasks(manifest: Manifest, client: str, platform: str, profiles: frozenset[str], installed: Mapping[str, Installed], catalogs: Mapping[str, Sequence[str]]) -> list[Task]:
    available = {key: list(values) for key, values in catalogs.items()}
    for spec in manifest.client_specs(client, platform):
        if spec.selection.mode == "include":
            for name in active_refs(spec.selection.required, profiles):
                plugin = f"{name}@{spec.marketplace}"
                if plugin in installed:  # an installed selection needs no catalog listing, even when delisted
                    available.setdefault(spec.marketplace, []).append(plugin)
    desired = resolve_selection(manifest, client, platform, profiles, available)
    return [plugin_task(client, plugin, spec.scope, False)
            for spec in manifest.client_specs(client, platform)
            for plugin in desired.get(spec.marketplace, []) if plugin not in installed]


def disable_tasks(manifest: Manifest, client: str, platform: str, profiles: frozenset[str], installed: Mapping[str, Installed]) -> list[Task]:
    """Selections that start disabled and are not installed yet; an installed one keeps the state its user chose."""
    return [disable_task(client, plugin, spec.scope)
            for spec in manifest.client_specs(client, platform)
            for name in active_refs((item for item in spec.selection.required if not item.default_enabled), profiles)
            if (plugin := f"{name}@{spec.marketplace}") not in installed]


def setup_refreshes(manifest: Manifest, client: str, platform: str, observed: Mapping[str, Marketplace], profiles: frozenset[str],
                    installed: Mapping[str, Installed], catalogs: Mapping[str, Sequence[str]]) -> tuple[list[Task], list[str]]:
    tasks, deferred = [], []
    for spec in manifest.client_specs(client, platform):
        listed = set(catalogs.get(spec.marketplace, []))
        def contains(name: str) -> bool:
            return name in listed or f"{name}@{spec.marketplace}" in listed
        if spec.selection.mode == "all":
            needed = True
        else:
            needed = any(f"{name}@{spec.marketplace}" not in installed and not contains(name) for name in active_refs(spec.selection.required, profiles)) \
                or any(not contains(name) for name in active_refs(spec.selection.available, profiles))
        source = observed.get(spec.marketplace)
        if not needed or source is None or (source.source is not None and Path(source.source).is_absolute()):
            continue
        if bulk_refresh_affects_external(manifest, client, spec.marketplace):
            deferred.append(f"{spec.marketplace}: {EXTERNAL_UPGRADE}")
            continue
        tasks.append(refresh_task(client, spec.marketplace))
    return tasks, deferred


def update_tasks(manifest: Manifest, client: str, installed: Iterable[tuple[str, Installed]], observed: Mapping[str, Marketplace]) -> tuple[list[Task], list[str]]:
    deferred: list[str] = []
    marketplaces: set[str] = set()
    plugins: list[Task] = []
    for plugin, entry in sorted(installed, key=lambda pair: pair[0]):
        if manifest.external_plugin(client, plugin):
            continue
        parts = qualified(plugin)
        if parts is None or parts[1] != entry.marketplace:
            raise PluginError(f"installed plugin marketplace disagrees with its identity: {plugin}")
        if client == "claude-code":
            if entry.app_provided or entry.marketplace not in observed:
                continue
            if entry.scope != "user":
                deferred.append(f"{inventory_name(plugin)}: outside user scope")
                continue
            marketplaces.add(entry.marketplace)
            if entry.delisted:
                # Updates never uninstall; a stale local catalog recovers after this refresh.
                deferred.append(f"{plugin}: no longer offered by its marketplace; remove it with: claude plugin uninstall {plugin}")
                continue
        else:
            source = observed.get(entry.marketplace)
            if source is None or source.source is None:
                deferred.append(f"{plugin}: marketplace source is unavailable")
                continue
            if not Path(source.source).is_absolute():
                if bulk_refresh_affects_external(manifest, client, entry.marketplace):
                    deferred.append(f"{plugin}: {EXTERNAL_UPGRADE}")
                else:
                    marketplaces.add(entry.marketplace)
                continue
            if not entry.enabled:
                deferred.append(f"{plugin}: disabled; the native local add command would enable it")
                continue
        plugins.append(plugin_task(client, plugin, entry.scope or "user", True))
    return [refresh_task(client, marketplace) for marketplace in sorted(marketplaces)] + plugins, deferred


def inventory_name(plugin: str) -> str:
    parts = qualified(plugin)
    if parts and all(identifier(part) for part in parts):
        return redact(plugin)[:100]
    return "<unrecognized plugin id>"


def verify_inventory(before: Mapping[str, Installed], after: Mapping[str, Installed], update: bool, report: Report) -> None:
    added = any(plugin not in before for plugin in after)
    # Confirmed partial progress stays reported even when a native command broke a rule.
    report.changed |= added or any(
        plugin not in after or (entry.enabled, entry.version) != (after[plugin].enabled, after[plugin].version)
        for plugin, entry in before.items()
    )
    for plugin, entry in before.items():
        current = after.get(plugin)
        if current is None:
            raise PluginError(f"native command removed an existing plugin: {plugin}")
        if entry.enabled != current.enabled:
            raise PluginError(f"native command {'disabled an enabled' if entry.enabled else 'enabled a disabled'} plugin: {plugin}")
    if update and added:
        raise PluginError("native update command installed a previously absent plugin")


# A Claude update observes the whole profile, including entries outside our
# authority to update. Project paths distinguish installations but stay private.
ScopeKey = tuple[str, str | None, str | None]


def claude_inventory(native: NativeClient) -> dict[ScopeKey, Installed]:
    result = {}
    for plugin, entry in installed_rows(native.client, native.capture_json(["plugin", "list", "--json"])):
        key = (plugin, entry.scope, entry.project)
        if key in result:
            raise PluginError(f"duplicate installation: {inventory_name(plugin)} ({entry.scope or 'unspecified'})")
        result[key] = entry
    return result


def verify_claude(before: Mapping[ScopeKey, Installed], after: Mapping[ScopeKey, Installed], report: Report) -> None:
    changes = []
    for key, previous in before.items():
        current = after.get(key)
        name = inventory_name(key[0])
        label = previous.scope or "unspecified"
        if current is None:
            changes.append(f"{name} ({label} -> absent)")
        elif previous.app_provided != current.app_provided:
            changes.append(f"{name} ({label}, app ownership changed)")
        elif previous.enabled != current.enabled:
            changes.append(f"{'disabled an enabled' if previous.enabled else 'enabled a disabled'} plugin: {name} ({label})")
        elif previous.version != current.version:
            report.changed = True
    for key in after:
        if key not in before:
            plugin, scope, _ = key
            changes.append(f"{inventory_name(plugin)} (absent -> {scope or 'unspecified'})")
    if changes:
        report.changed = True
        detail = ", ".join(changes[:8])
        raise InventoryError(f"{len(changes)} inventory change(s): {detail}" + (", ..." if len(changes) > 8 else ""))


def retry_transient(attempt: Callable[[], object], delays: Sequence[int], label: str, stop: Callable[[], None]) -> object:
    """Repeat a step that converges when repeated, while it fails in a network-shaped way."""
    for index in range(len(delays) + 1):
        try:
            return attempt()
        except (Cancelled, InventoryError):
            raise
        except PluginError as exc:
            if index == len(delays) or not TRANSIENT_FAILURE.search(str(exc)):
                raise
            print(f"{label}: transient failure, retrying (attempt {index + 2} of {len(delays) + 1})", file=sys.stderr)
            pause(delays[index], stop)
    raise AssertionError("unreachable")


def apply_task(native: NativeClient | AntigravityClient, options: Options, task: Task, report: Report, admission: Callable[[], None],
               check_inventory: Callable[[], None] | None = None) -> None:
    action = Action(options.client, task.operation, redact(task.resource))
    report.actions.append(action)
    if options.dry_run:
        return
    admission()
    delays = RETRY_DELAYS if task.operation in RETRYABLE_OPERATIONS else ()

    def check(phase: str, failure: PluginError | None = None) -> None:
        if check_inventory is None:
            return
        try:
            check_inventory()
        except Cancelled:
            raise
        except PluginError as exc:
            scope = f" --scope {task.arguments[-1]}" if "--scope" in task.arguments else ""
            detail = f"; command error: {failure}" if failure else ""
            if not isinstance(exc, InventoryError):
                phase = f"unavailable {phase}"
            raise InventoryError(f"inventory {phase} {task.operation} {action.resource}{scope}: {exc}{detail}") from exc

    def attempt() -> None:
        check("before")
        try:
            native.execute(task, options.timeout)
        except Cancelled:
            raise
        except PluginError as exc:
            check("after failed", exc)
            raise
        check("after")

    try:
        retry_transient(attempt, delays, f"{options.client} {task.operation} {action.resource}", native.stop)
    except (Cancelled, InventoryError):
        raise
    except PluginError as exc:
        raise PluginError(f"{task.operation} {action.resource} failed: {exc}") from exc
    action.applied = True


def disable_failure(reason: str, client: str, plugins: Sequence[str]) -> PluginError:
    return PluginError(f"{reason}; may still be enabled, so turn off in {client}: {', '.join(plugins)}")


def setup_failure(exc: PluginError, options: Options, disables: Sequence[Task], report: Report) -> None:
    if not disables:
        raise exc
    if isinstance(exc, Cancelled):
        if options.dry_run:
            raise exc
        # Cancellation also stops the inventory and disable commands.
        raise disable_failure(str(exc), options.client, [task.resource for task in disables]) from exc
    report.failures.append(f"{options.client}: {exc}")  # still turn off what did install


def turn_off(native: NativeClient | AntigravityClient, manifest: Manifest, options: Options, tasks: Sequence[Task], report: Report, admission: Callable[[], None]) -> None:
    """Turn off the plugins this run installed that start disabled, once nothing more will be installed.

    Installing a plugin also turns on the ones it depends on, and Claude Code refuses to turn off a plugin that an
    enabled one needs, so refused tasks are tried again while others succeed. Later runs leave these plugins alone,
    so a failure names every one that may have stayed on."""
    waiting, left_on = list(tasks), [task.resource for task in tasks]
    try:
        while True:
            refused: list[tuple[Task, str]] = []
            report.actions[:] = [action for action in report.actions if action.applied or action.operation != "disable-plugin"]
            for task in waiting:
                entry = native.installed(manifest).get(task.resource)
                if entry is None or not entry.enabled:
                    continue
                try:
                    apply_task(native, options, task, report, admission)
                except Cancelled:
                    raise
                except PluginError as exc:
                    refused.append((task, str(exc)))
            if not refused or len(refused) == len(waiting):
                break
            waiting = [task for task, _ in refused]
        after = native.installed(manifest)
        left_on = [plugin for plugin in left_on if plugin in after and after[plugin].enabled]
        reason = "; ".join(text for _, text in refused) or "the client accepted the change and left it enabled"
    except PluginError as exc:
        reason = str(exc)
    if left_on:
        raise disable_failure(reason, options.client, left_on)


def pause(seconds: float, stop: Callable[[], None]) -> None:
    """Wait between retries; cancellation raises from `stop` immediately."""
    deadline = time.monotonic() + seconds
    while True:
        stop()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(0.25, remaining))


def run_native(manifest: Manifest, native: NativeClient, options: Options, admission: Callable[[], None]) -> Report:
    report = Report()
    try:
        _run_native(manifest, native, options, report, admission)
    except PluginError as exc:
        report.failures.append(f"{options.client}: {exc}")
    report.changed |= any(action.applied and action.operation == "install-plugin" for action in report.actions)
    report.verified = report.succeeded() and not report.deferred and not options.dry_run
    return report


MISSING_COPIES = re.compile(r"failed to load (?:configured )?marketplace")
MISSING_COPY_NAME = re.compile(r"- `([^`]+)` at ")


def missing_copies(native: NativeClient, manifest: Manifest, platform: str) -> list[str]:
    """Selected registered marketplaces whose local copy is absent, such as a config copied from another home.

    Codex refuses to list anything until the copy is fetched and names it in that refusal; Claude lists the
    marketplace with an installLocation that no longer exists. Both are repaired by the client's own refresh."""
    selected = {spec.marketplace for spec in manifest.client_specs(native.client, platform)}
    if native.client == "codex":
        try:
            native.capture(["plugin", "marketplace", "list", "--json"], READ_TIMEOUT)
            return []
        except PluginError as exc:
            if not MISSING_COPIES.search(str(exc)):
                raise
            names = list(dict.fromkeys(MISSING_COPY_NAME.findall(str(exc))))
            # An unselected copy is not this manifest's to fetch; keep Codex's own refusal.
            if not names or any(name not in selected for name in names):
                raise
            return names
    listing = native.capture_json(["plugin", "marketplace", "list", "--json"])
    if not isinstance(listing, list):
        return []
    return [entry["name"] for entry in listing
            if isinstance(entry, dict) and entry.get("name") in selected and isinstance(entry.get("installLocation"), str)
            and not Path(entry["installLocation"]).exists()]


def update_claude(manifest: Manifest, native: NativeClient, options: Options, report: Report,
                  admission: Callable[[], None], missing: Sequence[str]) -> None:
    baseline = current = claude_inventory(native)

    def check() -> None:
        nonlocal current
        current = claude_inventory(native)
        verify_claude(baseline, current, report)

    # A repair refresh can also change membership. Observe it before planning.
    for marketplace in missing:
        apply_task(native, options, refresh_task(native.client, marketplace), report, admission, check)
    if missing and options.dry_run:
        report.deferred.append("plugin discovery requires the planned marketplace refresh")
        return
    observed = native.marketplaces(manifest) if current else {}
    entries = ((plugin, entry) for (plugin, _, _), entry in current.items())
    tasks, deferred = update_tasks(manifest, native.client, entries, observed)
    report.deferred += deferred
    for task in tasks:
        apply_task(native, options, task, report, admission, check)
    if not options.dry_run:
        check()


def _run_native(manifest: Manifest, native: NativeClient, options: Options, report: Report, admission: Callable[[], None]) -> None:
    client, platform, profiles = options.client, options.platform, options.profiles
    missing = missing_copies(native, manifest, platform)
    if client == "claude-code" and options.update:
        update_claude(manifest, native, options, report, admission, missing)
        return
    for marketplace in missing:
        apply_task(native, options, refresh_task(client, marketplace), report, admission)
    if missing and options.dry_run:
        report.deferred.append("plugin discovery requires the planned marketplace refresh")
        return
    before = native.installed(manifest)
    disables: list[Task] = []
    if options.update:
        observed = native.marketplaces(manifest) if before else {}
        tasks, deferred = update_tasks(manifest, client, before.items(), observed)
        report.deferred += deferred
    else:
        observed = native.marketplaces(manifest)
        manifest, absent = without_absent_optional_marketplaces(manifest, client, platform, profiles, observed)
        report.deferred += [f"{name}: optional existing marketplace is not registered on this host" for name in absent]
        registration = registration_tasks(manifest, client, platform, observed)
        if options.verify_only and registration:
            raise PluginError("selected marketplace is missing")
        for task in registration:
            apply_task(native, options, task, report, admission)
        if registration:
            if options.dry_run:
                report.deferred.append("plugin discovery requires the planned marketplace registration")
                return
            if registration_tasks(manifest, client, platform, native.marketplaces(manifest)):
                raise PluginError("client did not register the selected marketplace")
            report.changed = True
        catalogs = native.catalogs(manifest, platform)
        if not options.verify_only:
            refreshes, deferred = setup_refreshes(manifest, client, platform, observed, profiles, native.installed(manifest), catalogs)
            report.deferred += deferred
            if deferred:
                report.deferred.append("setup for this client remains incomplete until required marketplace discovery is available")
                return
            for task in refreshes:
                apply_task(native, options, task, report, admission)
            if refreshes:
                if options.dry_run:
                    report.deferred.append("plugin discovery requires the planned marketplace refresh")
                    return
                catalogs = native.catalogs(manifest, platform)
        tasks = setup_tasks(manifest, client, platform, profiles, native.installed(manifest), catalogs)
        disables = [] if options.verify_only else disable_tasks(manifest, client, platform, profiles, before)
    if options.verify_only and tasks:
        raise PluginError("selected plugin is missing")
    try:
        for task in tasks:
            if not options.dry_run and task.operation in {"install-plugin", "update-plugin"}:
                current = native.installed(manifest)
                if task.operation == "install-plugin" and task.resource in current:
                    continue
                if task.operation == "update-plugin" and not (task.resource in current and current[task.resource].enabled):
                    report.deferred.append(f"{task.resource}: no longer eligible for this native update command")
                    continue
            apply_task(native, options, task, report, admission)
    except PluginError as exc:
        setup_failure(exc, options, disables, report)
    if options.dry_run:
        for task in disables:
            apply_task(native, options, task, report, admission)
        return
    if disables:
        turn_off(native, manifest, options, disables, report, admission)
    if report.failures:
        return
    after = native.installed(manifest)
    verify_inventory(before, after, options.update, report)
    if not options.update and setup_tasks(manifest, client, platform, profiles, after, native.catalogs(manifest, platform)):
        raise PluginError("client did not install the selected plugins")


# --------------------------------------------------------------------------- Claude npm acquisition

NPM_SHIM = r'''"""Hand Claude Code's registry tarball fetch to npm as the equivalent registry spec."""
import os, re, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
path = os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep) if p and os.path.abspath(p) != here)
os.environ["PATH"] = path
if os.name == "nt":
    # npm.cmd prefers a user-upgraded npm over the bundled CLI.
    prefix_js = os.path.join(os.path.dirname(command[1]), "npm-prefix.js")
    if os.path.isfile(prefix_js):
        prefix = subprocess.run([command[0], prefix_js], capture_output=True, encoding="utf-8").stdout.strip()
        preferred = os.path.join(prefix, "node_modules", "npm", "bin", "npm-cli.js")
        if os.path.isabs(prefix) and os.path.isfile(preferred):
            command[1] = preferred

def configured(key, flags):
    result = subprocess.run([*command, "config", "get", key, *flags], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""

args = sys.argv[1:]
if args.count("pack") == 1 and "--" in args and args.index("--") == len(args) - 2 and args[-1].startswith("https://"):
    flags = args[:-2]
    flags.remove("pack")
    registry = configured("registry", flags)
    scope = re.search(r"/(@[a-z0-9][a-z0-9._~-]*)/", args[-1])
    if scope:
        override = configured(scope.group(1) + ":registry", flags)
        if override != "undefined":
            registry = override
    name = r"(?:@[a-z0-9][a-z0-9._~-]*/)?([a-z0-9][a-z0-9._~-]*)"
    match = re.fullmatch(re.escape(registry.rstrip("/") + "/") + "(" + name + r")/-/([a-z0-9][a-z0-9._~-]*)-([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]*)?)\.tgz", args[-1])
    if match and match.group(2) == match.group(3):
        args[-1] = match.group(1) + "@" + match.group(4)
if os.name == "nt":
    sys.exit(subprocess.call([*command, *args]))
os.execv(command[0], ["npm", *args])
'''


@contextlib.contextmanager
def claude_npm_environment(environment: Mapping[str, str]) -> Iterator[dict[str, str]]:
    """Let Claude acquire npm-hosted plugins while npm's remote-URL policy stays closed.

    Claude Code resolves an npm plugin's dist.tarball and then runs `npm pack -- <URL>`;
    npm 12 refuses every URL under its default `allow-remote=none`, including the
    registry's own tarball. The shim rewrites exactly that registry tarball URL back to
    the `name@version` it was resolved from, which npm fetches from the same registry;
    every other npm invocation passes through unchanged.
    """
    real = shutil.which("npm", path=environment.get("PATH"))
    if real is None:
        yield dict(environment)
        return
    command = [os.path.abspath(real)]
    if os.name == "nt":
        # Invoke npm through Node to avoid a second pass through cmd.exe.
        root = Path(command[0]).parent
        cli = root / "node_modules" / "npm" / "bin" / "npm-cli.js"
        node = str(root / "node.exe") if (root / "node.exe").is_file() else shutil.which("node.exe", path=environment.get("PATH"))
        if (not cli.is_file() or not node or Path(real).name.lower() not in {"npm", "npm.cmd"}
                or not (root / "npm.cmd").is_file()):
            yield dict(environment)
            return
        command = [node, str(cli)]
    with tempfile.TemporaryDirectory(prefix="agent-plugins-npm-") as raw:
        program = Path(raw) / "npm.py"
        program.write_text(f"command = {command!r}\n" + NPM_SHIM, encoding="utf-8")
        if os.name == "nt":
            shim = Path(raw) / "npm.cmd"
            shim.write_text(
                '@echo off\nsetlocal DisableDelayedExpansion\n"%AGENT_PLUGINS_PYTHON%" -I "%~dp0npm.py" %*\nexit /b %errorlevel%\n',
                encoding="ascii",
            )
        else:
            shim = Path(raw) / "npm"
            quote = lambda value: "'" + str(value).replace("'", "'\\''") + "'"
            shim.write_text(f"#!/bin/sh\nexec {quote(sys.executable)} -I {quote(program)} \"$@\"\n", encoding="utf-8")
            shim.chmod(0o700)
        result = dict(environment)
        if os.name == "nt":
            result["AGENT_PLUGINS_PYTHON"] = sys.executable
        result["PATH"] = raw + os.pathsep + environment.get("PATH", os.defpath)
        yield result


# --------------------------------------------------------------------------- Codex agents


def _read_optional(path: Path) -> bytes | None:
    if path.is_symlink():
        raise PluginError(f"{path} must not be a link")
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    if len(data) > METADATA_LIMIT:
        raise PluginError(f"{path} exceeds its size bound")
    return data


def _save_guarded(path: Path, data: object, original: bytes | None) -> bytes:
    if _read_optional(path) != original:
        raise PluginError(f"{path} changed during reconciliation")
    encoded = (json.dumps(data, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=f".{path.name}.", delete=False) as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return encoded


def codex_payload_root(codex_home: Path, owner: str, entry: Installed) -> Path:
    name, marketplace = qualified(owner) or ("", "")
    if not identifier(name) or not identifier(marketplace):
        raise PluginError(f"invalid agent projection owner: {owner}")
    if entry.version is not None and not re.fullmatch(r"[A-Za-z0-9._+-]{1,256}", entry.version) or entry.version in {".", ".."}:
        raise PluginError(f"{owner}: installed plugin has an invalid payload version")
    base = codex_home / "plugins" / "cache" / marketplace / name
    if entry.root is not None:
        root = entry.root
    elif entry.version is not None:
        root = base / entry.version
    else:
        raise PluginError(f"{owner}: installed plugin has no usable payload version")
    if root == base or base not in root.parents or not root.is_dir() or root.is_symlink():
        raise PluginError(f"{owner}: installed plugin payload is outside its native cache owner")
    for relative in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json", "plugin.json"):
        candidate = root / relative
        if candidate.is_file():
            try:
                metadata = json.loads(candidate.read_bytes())
            except ValueError as exc:
                raise PluginError(f"{owner}: installed plugin manifest is unreadable") from exc
            if not isinstance(metadata, dict) or metadata.get("name") != name:
                raise PluginError(f"{owner}: installed plugin payload identity differs from native inventory")
            if entry.version is not None and metadata.get("version") != entry.version:
                raise PluginError(f"{owner}: installed plugin payload version differs from native inventory")
            return root
    raise PluginError(f"{owner}: installed plugin payload lacks a plugin manifest")


def run_agents(manifest: Manifest, native: NativeClient, options: Options, codex_home: Path, admission: Callable[[], None]) -> Report:
    """Project the custom agents of selected, enabled Codex plugins into Codex discovery."""
    report = Report()
    try:
        _run_agents(manifest, native, options, codex_home, admission, report)
    except Cancelled as exc:
        report.failures.append(str(exc))
    except (PluginError, agent_install.AgentInstallError, plugin_port.PluginPortError, OSError) as exc:
        report.failures.append(f"codex agents: {exc}")
    report.verified = report.succeeded() and not options.dry_run
    return report


def _run_agents(manifest: Manifest, native: NativeClient, options: Options, codex_home: Path, admission: Callable[[], None], report: Report) -> None:
    ledger = codex_home / AGENT_INTENT
    original = _read_optional(ledger)
    try:
        intent = json.loads(original) if original is not None else {"schema_version": 1, "owners": []}
    except ValueError as exc:
        raise PluginError("invalid agent projection intent") from exc
    if not isinstance(intent, dict) or set(intent) != {"schema_version", "owners"} or intent["schema_version"] != 1 \
            or not isinstance(intent["owners"], list) or any(not isinstance(owner, str) or qualified(owner) is None for owner in intent["owners"]):
        raise PluginError("invalid agent projection intent")
    owners_intent = set(intent["owners"])
    if not manifest.project_agents and not owners_intent:
        return
    installed = native.installed(manifest)
    desired: dict[str, Path] = {}
    if manifest.project_agents:
        for spec in manifest.client_specs("codex", options.platform):
            required = set(active_refs(spec.selection.required, options.profiles))
            for owner, entry in installed.items():
                name, marketplace = qualified(owner) or ("", "")
                if marketplace == spec.marketplace and entry.enabled and (spec.selection.mode == "all" or name in required):
                    desired[owner] = codex_payload_root(codex_home, owner, entry)

    def plan(owner: str) -> agent_install.AgentPlan:
        documents: dict[str, str] = {}
        if owner in desired:
            package = plugin_port.detect_plugin(desired[owner])
            models = dict(manifest.agent_models.get(owner, {}))
            for document in plugin_port.agent_documents(package.root, "codex", models, namespace=owner.split("@", 1)[0], source_host=package.host):
                documents[agent_install.document_filename(document.path)] = document.content
        return agent_install.plan(codex_home, owner, documents)

    def count(planned: agent_install.AgentPlan) -> int:
        return len(planned.changes) - (agent_install.RECEIPT in planned.changes)

    def save() -> None:
        nonlocal original
        original = _save_guarded(ledger, {"schema_version": 1, "owners": sorted(owners_intent)}, original)

    for owner in sorted(owners_intent | set(desired)):
        present = owner in desired
        operation = "project-plugin-agents" if present else "remove-plugin-agents"
        planned = plan(owner)
        if options.verify_only:
            if count(planned) or not present:
                raise PluginError("selected plugin agents require reconciliation")
            continue
        if options.dry_run:
            if count(planned):
                report.actions.append(Action("codex", operation, owner))
            continue
        if present and owner not in owners_intent:
            admission()
            owners_intent.add(owner)
            save()
            report.changed = True
        action = Action("codex", operation, owner)
        report.actions.append(action)
        if planned.changes:
            admission()
            agent_install.apply(planned)
            report.changed = True
        if count(plan(owner)):
            raise PluginError(f"{owner}: agent projection did not converge; intent retained")
        action.applied = True
        if not present:
            admission()
            owners_intent.discard(owner)
            save()
            report.changed = True


# --------------------------------------------------------------------------- Local plugin folders


@dataclasses.dataclass(frozen=True)
class Origin:
    marketplace: str
    source: str
    ref: str | None
    sparse_paths: tuple[str, ...]

    def same_source(self, receipt: Mapping[str, object]) -> bool:
        previous = str(receipt["source"])
        if Path(self.source).is_absolute() or Path(previous).is_absolute():
            return previous == self.source
        return normalize_source(previous) == normalize_source(self.source)

    def records(self, receipt: Mapping[str, object]) -> bool:
        # Sparse paths only narrow the checkout; they never change a plugin's bytes.
        return self.same_source(receipt) and receipt.get("ref") == self.ref


@dataclasses.dataclass(frozen=True)
class Hosted:
    """Where a marketplace says a plugin it lists is published: another Git repository, a folder of one, or an npm package."""
    kind: str  # git or npm
    location: str
    revision: str | None  # a commit, ref or npm version
    fixed: bool  # the revision always names the same content
    path: str | None = None
    registry: str | None = None
    described: str = ""  # identifies the marketplace's own description, which can end up in the installed manifest

    def __str__(self) -> str:
        """The receipt's record of it: unchanged text with a fixed revision means unchanged content."""
        return f"{self.kind}:{self.location}@{self.revision or 'latest'}" + (f"#{self.path}" if self.path else "") \
            + (f" from {self.registry}" if self.registry else "") + (f" described {self.described}" if self.described else "")


PublishedAt = str | Hosted  # a folder of the marketplace's own repository, or somewhere else


@dataclasses.dataclass
class Checkout:
    root: Path
    sparse: bool
    commit: str
    catalog: dict[str, tuple[PublishedAt | None, bool]]  # name -> (source, incompatible)
    local: bool = False  # the marketplace itself is a folder on this machine


def _relative(path: object) -> str:
    if not isinstance(path, str) or not path or "\\" in path or len(path) > 4096:
        raise PluginError("plugin source must name a repository directory")
    parts = [part for part in path.split("/") if part not in ("", ".")]
    if not parts or path.startswith("/") or ".." in parts:
        raise PluginError("plugin source must stay inside its repository")
    return "/".join(parts)


def hosted_source(value: object) -> Hosted | None:
    """Read a catalog's source object as Claude Code defines it; None for a form that is not supported here.

    A `command` source stays unsupported: it runs the marketplace's own program, which needs the user's consent."""
    if not isinstance(value, dict):
        return None
    fields = {key: item for key, item in value.items() if item is not None}
    if not all(isinstance(item, str) and item for item in fields.values()):
        return None
    kind = fields.get("source")
    try:
        for item in fields.values():
            operand(item)
        if kind in ("url", "github", "git-subdir"):
            location = git_url(fields["repo" if kind == "github" else "url"])
            commit = fields.get("sha")
            if commit is not None and not COMMIT.fullmatch(commit):
                return None
            hosted = Hosted("git", location, commit or fields.get("ref"), commit is not None, _relative(fields["path"]) if kind == "git-subdir" else None)
        elif kind == "npm":
            package, version, registry = fields["package"], fields.get("version"), fields.get("registry")
            # A version or range only: npm would also read a URL, a folder or a Git repository here.
            if not NPM_PACKAGE.fullmatch(package) or (version is not None and not re.fullmatch(r"[\w.+~^-]+", version)) \
                    or (registry is not None and not registry.startswith("https://")):
                return None
            hosted = Hosted("npm", package, version, NPM_EXACT.fullmatch(version or "") is not None, registry=registry)
        else:
            return None
        _relative(str(hosted))  # receipts hold it in the field for a path
        return hosted
    except (KeyError, PluginError):
        return None


def listed_manifest(entry: Mapping[str, object]) -> dict:
    """The plugin manifest that a marketplace entry amounts to."""
    return {key: value for key, value in entry.items() if key not in {"source", "strict", "category", "tags"}}


def tree_entries(root: Path) -> list[tuple[str, Path, os.stat_result | None]]:
    """Every entry below root sorted by its /-joined UTF-8 path; links and special files are refused."""
    entries: list[tuple[str, Path, os.stat_result | None]] = []
    pending = [(root, "")]
    total = 0
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as listing:
            items = list(listing)
        for item in items:
            relative = f"{prefix}/{item.name}" if prefix else item.name
            try:
                relative.encode("utf-8")
            except UnicodeError as exc:
                raise PluginError("plugin payload names must be UTF-8") from exc
            metadata = item.stat(follow_symlinks=False)
            if stat.S_ISLNK(metadata.st_mode):
                raise PluginError("plugin payload contains a symbolic link")
            if stat.S_ISDIR(metadata.st_mode):
                pending.append((Path(item.path), relative))
                entries.append((relative, Path(item.path), None))
            elif stat.S_ISREG(metadata.st_mode):
                total += metadata.st_size
                entries.append((relative, Path(item.path), metadata))
            else:
                raise PluginError("plugin payload contains a special file")
            if len(entries) > LOCAL_MAX_ENTRIES or total > LOCAL_MAX_BYTES:
                raise PluginError("plugin payload exceeds its size bound")
    return sorted(entries, key=lambda entry: entry[0].encode("utf-8"))


def gather(source: Path, destination: Path, boundary: Path) -> list[str]:
    """Copy a plugin folder without its links: what they name inside `boundary` is copied, the rest is left out and returned.

    Claude Code follows a plugin's links within its marketplace too; agy refuses a plugin that has any other."""
    boundary = boundary.resolve()
    skipped: list[str] = []
    entries = total = 0

    def visit(directory: Path, target: Path, above: tuple[Path, ...]) -> None:
        nonlocal entries, total
        target.mkdir(mode=0o755)
        for item in sorted(directory.iterdir()):
            if item.name == ".git":
                continue
            place = target / item.name
            real = item
            if item.is_symlink():
                try:
                    real = item.resolve(strict=True)
                except (OSError, RuntimeError):
                    real = Path()
                if not real.is_relative_to(boundary) or ".git" in real.relative_to(boundary).parts or real in above:
                    skipped.append(place.relative_to(destination).as_posix())
                    continue
            entries += 1
            if real.is_dir():
                visit(real, place, (*above, real.resolve()))
            elif real.is_file():
                total += real.stat().st_size
                if total <= LOCAL_MAX_BYTES:
                    shutil.copyfile(real, place)
                    place.chmod(0o755 if real.stat().st_mode & 0o111 else 0o644)
            else:
                raise PluginError("plugin payload contains a special file")
            if entries > LOCAL_MAX_ENTRIES or total > LOCAL_MAX_BYTES:
                raise PluginError("plugin payload exceeds its size bound")

    visit(source, destination, (source.resolve(),))
    return skipped


def tree_digest(root: Path) -> str:
    """SHA-256 over sorted entries: d\\0<path>\\0 per directory, f\\0<path>\\0<x|->\\0<length>\\0<bytes> per file."""
    digest = hashlib.sha256()
    for relative, path, metadata in tree_entries(root):
        if metadata is None:
            digest.update(b"d\0" + relative.encode() + b"\0")
            continue
        executable = os.name != "nt" and bool(metadata.st_mode & 0o111)
        digest.update(b"f\0" + relative.encode() + (b"\0x\0" if executable else b"\0-\0") + str(metadata.st_size).encode() + b"\0")
        read = 0
        with path.open("rb") as handle:
            while chunk := handle.read(64 * 1024):
                read += len(chunk)
                digest.update(chunk)
        if read != metadata.st_size:
            raise PluginError("plugin payload changed during observation")
    return "sha256:" + digest.hexdigest()


def copy_tree(source: Path, destination: Path) -> None:
    entries = tree_entries(source)
    destination.mkdir(mode=0o755)
    for relative, path, metadata in entries:
        target = destination / relative
        if metadata is None:
            target.mkdir(mode=0o755)
        else:
            shutil.copyfile(path, target)
            target.chmod(0o755 if metadata.st_mode & 0o111 else 0o644)


def _renameat2(source: Path, target: Path, flag: int) -> bool:
    """Linux renameat2(2); False when the platform or filesystem lacks it, so the caller falls back."""
    if not sys.platform.startswith("linux"):
        return False
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is None:
        return False
    at_fdcwd = -100
    if function(at_fdcwd, os.fsencode(source), at_fdcwd, os.fsencode(target), flag) == 0:
        return True
    error = ctypes.get_errno()
    if error in (22, 38, 95):  # EINVAL, ENOSYS, EOPNOTSUPP: unsupported here
        return False
    raise OSError(error, os.strerror(error), str(target))


def rename_noreplace(source: Path, target: Path) -> None:
    if _renameat2(source, target, 1):  # RENAME_NOREPLACE
        return
    if target.exists() or target.is_symlink():
        raise FileExistsError(17, "an entry appeared at the target", str(target))
    os.rename(source, target)


def exchange(staged: Path, target: Path, displaced: Path) -> Path:
    """Swap staged into target; return where the previous target now is.

    Linux exchanges atomically. Elsewhere the previous copy moves aside first and is put
    back if the second move fails; an interruption between the two moves is repaired by
    the next run, which restores the displaced copy before clearing staging.
    """
    if _renameat2(staged, target, 2):  # RENAME_EXCHANGE
        return staged
    os.rename(target, displaced)
    try:
        os.rename(staged, target)
    except OSError:
        os.rename(displaced, target)
        raise
    return displaced


class LocalClient:
    catalog_directory = ".cursor-plugin"
    plugin_manifest = ".cursor-plugin/plugin.json"
    client = "cursor"
    looks_up_when_verifying = False  # --verify-only answers from the receipts alone
    follows_selected_source = True  # only this updater installs the copies, so the manifest decides where they come from

    def __init__(self, home: Path, git: Path | None, environment: Mapping[str, str], stop: Callable[[], None]):
        self.home, self.git_command, self.environment, self.stop = home, git, environment, stop
        self.plugins = home / "plugins"
        self.local_root = self.plugins / "local" if self.client == "cursor" else self.plugins
        self.ledger_path = self.plugins / LOCAL_LEDGER

    def read_ledger(self) -> tuple[dict, bytes | None]:
        for directory in dict.fromkeys((self.plugins, self.local_root)):
            if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
                raise PluginError("Local plugin directories must be real directories")
        raw = _read_optional(self.ledger_path)
        if raw is None:
            return {"schema_version": 1, "plugins": {}, "pending": {}}, None
        try:
            ledger = json.loads(raw)
        except ValueError as exc:
            raise PluginError("unsupported local plugin receipt ledger") from exc
        if not isinstance(ledger, dict) or ledger.get("schema_version") != 1 or set(ledger) - {"schema_version", "plugins", "pending"} \
                or not isinstance(ledger.get("plugins"), dict) or not isinstance(ledger.setdefault("pending", {}), dict):
            raise PluginError("unsupported local plugin receipt ledger")
        fields = {"plugin", "marketplace_id", "source", "ref", "sparse_paths", "commit", "path", "version", "digest"}
        for name, receipt in [*ledger["plugins"].items(), *ledger["pending"].items()]:
            parts = qualified(receipt.get("plugin", "")) if isinstance(receipt, dict) else None
            if not isinstance(receipt, dict) or set(receipt) != fields or parts is None or parts[0] != name \
                    or not identifier(name) or not identifier(parts[1]) or not COMMIT.fullmatch(str(receipt["commit"])) \
                    or not re.fullmatch(r"sha256:[0-9a-f]{64}", str(receipt["digest"])) \
                    or not isinstance(receipt["source"], str) or not isinstance(receipt["marketplace_id"], str) \
                    or not (receipt["ref"] is None or isinstance(receipt["ref"], str)) \
                    or not (receipt["version"] is None or isinstance(receipt["version"], str)) \
                    or not isinstance(receipt["sparse_paths"], list) or any(not isinstance(item, str) for item in receipt["sparse_paths"]):
                raise PluginError("invalid local plugin receipt")
            _relative(receipt["path"])
        return ledger, raw

    def save(self, ledger: dict, original: bytes | None) -> bytes:
        if _read_optional(self.ledger_path) != original:
            raise PluginError("Local plugin receipts changed during reconciliation")
        stored = {"schema_version": 1, "plugins": ledger["plugins"]}
        if ledger["pending"]:
            stored["pending"] = ledger["pending"]
        encoded = (json.dumps(stored, indent=2) + "\n").encode()
        with tempfile.NamedTemporaryFile("wb", dir=self.plugins, prefix=LOCAL_LEDGER_STAGE, delete=False) as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
            temporary = Path(handle.name)
        try:
            os.replace(temporary, self.ledger_path)
        finally:
            temporary.unlink(missing_ok=True)
        return encoded

    def clear_residue(self) -> None:
        if not self.plugins.is_dir():
            return
        for entry in self.plugins.iterdir():
            if entry.name.startswith(LOCAL_STAGE) and entry.is_dir() and not entry.is_symlink():
                # An interrupted fallback replacement leaves the previous copy here; put it back first.
                for displaced in entry.glob("*" + DISPLACED):
                    target = self.local_root / displaced.name.removesuffix(DISPLACED)
                    if displaced.is_dir() and not displaced.is_symlink() and not target.exists() and not target.is_symlink():
                        os.rename(displaced, target)
                shutil.rmtree(entry)
            elif entry.name.startswith(LOCAL_LEDGER_STAGE) and entry.is_file() and not entry.is_symlink():
                entry.unlink()

    def ensure_directories(self) -> None:
        if not self.home.is_dir():
            self.home.mkdir(parents=True)
        for directory in dict.fromkeys((self.plugins, self.local_root)):
            if directory.is_symlink():
                raise PluginError("Local plugin directories must be real directories")
            directory.mkdir(exist_ok=True)

    def local(self, ledger: dict, name: str, marketplace: str) -> tuple[str, dict | None, bool]:
        """Classify a plugin directory: absent, managed (with its receipt and cleanliness) or occupied."""
        target = self.local_root / name
        if not target.exists() and not target.is_symlink():
            return "absent", None, True
        if target.is_symlink() or not target.is_dir():
            return "occupied:an entry that is not a real directory", None, False
        receipt = ledger["plugins"].get(name)
        if receipt is None:
            return "occupied:an unmanaged directory", None, False
        if receipt["plugin"] != f"{name}@{marketplace}":
            return "occupied:another marketplace's managed plugin", None, False
        try:
            clean = tree_digest(target) == receipt["digest"]
        except (PluginError, OSError, UnicodeError):
            clean = False  # anything unreadable counts as a local edit and is never overwritten
        return "managed", receipt, clean

    def git(self, step: str, arguments: Sequence[str], timeout: int) -> str:
        if self.git_command is None:
            raise PluginError("Git is required to fetch plugin marketplaces")
        self.stop()
        try:
            completed = bounded_run([str(self.git_command), *arguments], environment=self.environment, cwd=None, timeout=timeout, stop=self.stop)
        except Cancelled:
            raise
        except PluginError as exc:
            raise PluginError(f"Git {step}: {exc}") from exc
        if completed.returncode:
            detail = failure_detail(completed)
            raise PluginError(f"Git {step} failed" + (f": {detail}" if detail else ""))
        return completed.stdout

    def fetch(self, origin: Origin, timeout: int, scratch: Path) -> Checkout:
        for value in (origin.source, origin.ref, *origin.sparse_paths):
            if value is not None:
                operand(value)
        sparse = bool(origin.sparse_paths)
        # Cone mode keeps top-level files and named directories; plugin directories follow on demand.
        paths = [self.catalog_directory, *(path for path in origin.sparse_paths if path.rstrip("/") != self.catalog_directory)] if sparse else []
        root, commit = self.clone(origin.source, origin.ref, paths, timeout, scratch)
        return Checkout(root, sparse, commit, self.catalog(root, origin.marketplace), Path(origin.source).is_absolute())

    def clone(self, source: str, ref: str | None, sparse: Sequence[str], timeout: int, scratch: Path) -> tuple[Path, str]:
        """Check out one commit of a repository in a new folder."""
        root = Path(tempfile.mkdtemp(prefix="plugin-marketplace-", dir=scratch)) / "checkout"
        self.git("init", ["init", "--quiet", "--template=", str(root)], READ_TIMEOUT)
        fetch = ["-C", str(root), "fetch", "--quiet", "--depth", "1", "--no-tags", "--", git_url(source), ref or "HEAD"]
        retry_transient(lambda: self.git("fetch", fetch, timeout), RETRY_DELAYS, f"{self.client} fetch {redact(source)}", self.stop)
        commit = self.git("rev-parse", ["-C", str(root), "rev-parse", "--verify", "--end-of-options", "FETCH_HEAD^{commit}"], READ_TIMEOUT).strip()
        if not COMMIT.fullmatch(commit):
            raise PluginError("Git returned an invalid commit")
        if sparse:
            self.git("sparse-checkout", ["-C", str(root), "sparse-checkout", "set", *sparse], READ_TIMEOUT)
        self.git("checkout", ["-C", str(root), "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", commit], timeout)
        return root, commit

    def catalog(self, root: Path, marketplace: str) -> dict[str, tuple[str | None, bool]]:
        path = root / self.catalog_directory / "marketplace.json"
        if not path.is_file() or path.is_symlink():
            raise PluginError(f"fetched source has no {self.catalog_directory}/marketplace.json")
        try:
            value = json.loads(path.read_bytes())
        except ValueError as exc:
            raise PluginError("fetched plugin marketplace is not valid JSON") from exc
        if not isinstance(value, dict) or value.get("name") != marketplace:
            raise PluginError("fetched plugin marketplace name differs from the selection")
        if not isinstance(value.get("plugins"), list):
            raise PluginError("Plugin marketplace plugins must be an array")
        catalog: dict[str, tuple[PublishedAt | None, bool]] = {}
        for item in value["plugins"]:
            name = item.get("name") if isinstance(item, dict) else None
            if not identifier(name) or len(name) > 256:
                raise PluginError("Plugin marketplace lists an invalid plugin name")
            if name in catalog:
                raise PluginError("Plugin marketplace lists a plugin twice")
            try:
                source = _relative(item.get("source")) if isinstance(item.get("source"), str) else self.hosted(item)
            except PluginError:
                source = None
            versions = item.get("minClientVersions")
            # Minimum versions are not compared: which client build will load the copy is unknown.
            catalog[name] = (source, isinstance(versions, dict) and versions.get(self.client) == "never")
        return catalog

    def hosted(self, entry: Mapping[str, object]) -> Hosted | None:
        return None

    def published(self, checkout: Checkout, path: str) -> Path:
        path = _relative(path)
        if checkout.sparse and not (checkout.root / path).exists():
            self.git("sparse-checkout", ["-C", str(checkout.root), "sparse-checkout", "add", path], READ_TIMEOUT)
        current = checkout.root
        for part in path.split("/"):
            current = current / part
            if current.is_symlink() or not current.is_dir():
                raise PluginError("plugin source is absent from the fetched marketplace or is not a real directory")
        return current

    def payload(self, checkout: Checkout, path: PublishedAt, name: str, timeout: int) -> Path:
        assert isinstance(path, str)  # this client's catalog admits no other source
        return self.published(checkout, path)

    def verify(self, observed: Mapping[str, tuple[str, dict | None, bool]]) -> None:
        pass

    def absent(self, name: str) -> bool:
        """Whether a folder that is not ours holds no such plugin, as far as this client can tell."""
        return False


class AntigravityClient(LocalClient):
    """Use agy as the converter in a private home. Publish only verified, receipted folders."""

    client = "antigravity"
    catalog_directory = ".claude-plugin"
    plugin_manifest = "plugin.json"
    looks_up_when_verifying = True
    follows_selected_source = False  # install-all installs here too, and its --source lasts until someone replaces it

    def __init__(self, home: Path, git: Path, environment: Mapping[str, str], stop: Callable[[], None], executable: Path, scratch: Path):
        super().__init__(home / ".gemini" / "config", git, environment, stop)
        self.native = NativeClient(self.client, executable, {**environment, "HOME": str(home)}, home, stop)
        self.scratch = scratch
        self.converted: dict[tuple[Path, PublishedAt, str], Path] = {}
        self.builtin: dict[str, str] = {}  # plugins of Google's marketplaces that this run installed, by name

    def hosted(self, entry: Mapping[str, object]) -> Hosted | None:
        source = hosted_source(entry.get("source"))
        described = hashlib.sha256(json.dumps(listed_manifest(entry), sort_keys=True).encode()).hexdigest()[:16]
        return source and dataclasses.replace(source, described=described)

    def retrieve(self, checkout: Checkout, source: Hosted, timeout: int) -> tuple[Path, Path]:
        """Fetch a plugin that is published outside its marketplace; returns its folder and what its links may reach."""
        if source.kind == "npm":
            root = self.unpack(source, timeout)
            return root, root
        if not source.location.startswith("https://") and not (checkout.local and Path(source.location).is_absolute()):
            raise PluginError(f"its marketplace names a repository that is not an HTTPS address: {redact(source.location)}")
        root, _ = self.clone(source.location, source.revision, [], timeout, self.scratch)
        return (self.published(Checkout(root, False, "", {}), source.path) if source.path else root), root

    def unpack(self, source: Hosted, timeout: int) -> Path:
        """Download a package from its registry as Claude Code does: npm checks its integrity, and none of its scripts run."""
        npm = shutil.which("npm", path=self.environment["PATH"])
        if npm is None:
            raise PluginError(f"npm is required to fetch {source.location}")
        folder = Path(tempfile.mkdtemp(prefix="plugin-package-", dir=self.scratch))
        command = ["pack", "--ignore-scripts", "--allow-git=none", "--loglevel=error", *([f"--registry={source.registry}"] if source.registry else []),
                   "--", f"{source.location}@{source.revision or 'latest'}"]
        client = NativeClient("npm", Path(npm), self.environment, folder, self.stop)
        try:
            retry_transient(lambda: client.capture(command, timeout), RETRY_DELAYS, f"{self.client} fetch {source}", self.stop)
        except Cancelled:
            raise
        except PluginError as exc:
            raise PluginError(f"npm pack {source.location}: {exc}") from exc
        archives = list(folder.glob("*.tgz"))
        if len(archives) != 1:
            raise PluginError(f"npm did not provide one archive for {source.location}")
        if not hasattr(tarfile, "data_filter"):
            raise PluginError("unpacking npm packages safely needs Python 3.11.4 or newer")
        contents = folder / "contents"
        try:
            with tarfile.open(archives[0]) as bundle:
                members = bundle.getmembers()
                if len(members) > LOCAL_MAX_ENTRIES or sum(member.size for member in members) > LOCAL_MAX_BYTES:
                    raise PluginError("plugin payload exceeds its size bound")
                bundle.extractall(contents, members, filter="data")
        except (tarfile.TarError, OSError) as exc:
            raise PluginError(f"cannot unpack {source.location}: {exc}") from exc
        roots = [path for path in contents.iterdir() if path.is_dir()]
        if len(roots) != 1:
            raise PluginError(f"{source.location} is not laid out as an npm package")
        return roots[0]

    def complete_manifest(self, folder: Path, checkout: Checkout, name: str) -> None:
        """Give agy what Claude Code takes from the marketplace: a missing manifest or version."""
        path = folder / ".claude-plugin/plugin.json"
        if not path.exists() and (folder / "plugin.json").exists():
            return  # already in Antigravity's own format
        listing = json.loads((checkout.root / self.catalog_directory / "marketplace.json").read_bytes())
        listed = listed_manifest(next(item for item in listing["plugins"] if item["name"] == name))
        manifest = listed
        if path.exists():
            try:
                manifest = json.loads(path.read_bytes())
            except ValueError:
                return  # agy names the fault
            if not isinstance(manifest, dict):
                return
            if manifest.get("name", name) != name:
                # Claude Code would install it under the listed name. Here a mistaken listing must not replace one plugin with another.
                raise PluginError(f"the marketplace lists it as {name}, but its own manifest names it {str(manifest['name'])[:256]!r}")
            absent = {key: listed[key] for key in ("name", "version") if key in listed and key not in manifest}
            if not absent:
                return  # a complete manifest stays as its publisher wrote it
            manifest = {**absent, **manifest}
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(manifest), encoding="utf-8")

    def payload(self, checkout: Checkout, path: PublishedAt, name: str, timeout: int) -> Path:
        key = (checkout.root, path, name)
        if key in self.converted:
            return self.converted[key]
        found, boundary = (self.published(checkout, path), checkout.root) if isinstance(path, str) else self.retrieve(checkout, path, timeout)
        source = Path(tempfile.mkdtemp(dir=self.scratch)) / name
        links = gather(found, source, boundary)
        if links and checkout.sparse and isinstance(path, str):  # they may lead to a folder that was not checked out
            self.git("sparse-checkout", ["-C", str(checkout.root), "sparse-checkout", "disable"], timeout)
            checkout.sparse = False
            source = Path(tempfile.mkdtemp(dir=self.scratch)) / name
            links = gather(found, source, boundary)
        for link in links:
            sys.stderr.write(f"agent-plugins: {name}: {link}: left out, because the link leads outside what its publisher provides\n")
        self.complete_manifest(source, checkout, name)
        home = Path(tempfile.mkdtemp(dir=self.scratch))
        # A new home has no record of the last update check, so every conversion could start an update of agy.
        env = {"HOME": str(home), "USERPROFILE": str(home), "PATH": self.environment["PATH"], "XDG_CONFIG_HOME": str(home / ".config"),
               "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
        converter = NativeClient(self.client, self.native.executable, env, home, self.stop)
        converter.capture(["plugin", "install", str(source)], timeout)
        result = home / ".gemini/config/plugins" / name
        if not result.is_dir() or result.is_symlink():
            raise PluginError(f"agy did not stage {name}")
        # agy also exits 1 when it only skips a part, such as one agent. A plugin it cannot load at all has no name here.
        validated = converter.capture_json(["plugin", "validate", str(result), "--json"], check=False)
        findings = validated.get("findings") if isinstance(validated, dict) else None
        errors = [" ".join(f"{item.get('file')}: {item.get('message')}".split())[:600] for item in findings or []
                  if isinstance(item, dict) and item.get("severity") == "error"]
        if not isinstance(validated, dict) or validated.get("name") != name:
            raise PluginError(f"agy cannot load {name}" + (f": {'; '.join(errors)}" if errors else ""))
        for error in errors:
            sys.stderr.write(f"agent-plugins: {name}: {error}\n")
        self.converted[key] = result
        return result

    def inventory(self) -> list[dict]:
        if not self.local_root.is_dir():
            return []  # listing would create the directory, also in a dry run
        rows = self.native.capture_json(["plugin", "list", "--json"])
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise PluginError("expected an array of objects from agy plugin list")
        return rows

    def listed(self, name: str) -> dict | None:
        return next((row for row in self.inventory() if row.get("name") == name), None)

    def installed(self, manifest: Manifest) -> dict[str, Installed]:
        ledger, _ = self.read_ledger()
        known = {name: receipt["plugin"] for name, receipt in [*ledger["plugins"].items(), *ledger["pending"].items()]} | self.builtin
        result = {}
        for row in self.inventory():
            name, enabled, marketplace = row.get("name"), row.get("enabled"), str(row.get("marketplace", row.get("source")))
            if not isinstance(name, str) or not isinstance(enabled, bool):
                raise PluginError("agy plugin list reported a plugin without its name or state")
            result[known.get(name, f"{name}@{marketplace}")] = Installed(marketplace, enabled, _text(row.get("version")), _path(row.get("path")), None)
        return result

    def execute(self, task: Task, timeout: int) -> None:
        name = task.arguments[-1]
        for path in sorted(self.local_root.glob("*/plugin.json")):
            with contextlib.suppress(OSError, ValueError):
                other = json.loads(path.read_bytes())
                if path.parent.name != name and isinstance(other, dict) and other.get("name") == name:
                    raise PluginError(f"agy would also turn off the plugin in {path.parent}, whose manifest has the same name")
        self.native.capture(list(task.arguments), timeout)

    def absent(self, name: str) -> bool:
        return self.listed(name) is None

    def setup_builtin(self, spec: ClientSpec, options: Options, report: Report, admission: Callable[[], None]) -> None:
        # Google owns registration and refresh. agy has no marketplace enumeration or plugin update subcommand.
        for name in active_refs(spec.selection.required, options.profiles):
            plugin = f"{name}@{spec.marketplace}"
            if not identifier(name):
                raise PluginError("invalid Antigravity plugin name")
            target = self.local_root / name
            row = self.listed(name)
            if row is not None:
                if row.get("marketplace", row.get("source")) != spec.marketplace:
                    report.deferred.append(f"{plugin}: cannot establish the origin of the existing plugin, preserved")
                continue
            if options.verify_only:
                raise PluginError(f"{plugin}: selected plugin is missing")
            if target.exists() or target.is_symlink():
                raise PluginError(f"{plugin}: plugin directory already occupied")
            action = Action(self.client, "install-plugin", plugin)
            report.actions.append(action)
            if not options.dry_run:
                admission()
                self.builtin[name] = plugin
                self.native.capture(["plugin", "install", plugin], options.timeout)
                row = self.listed(name)
                if row is None:
                    raise PluginError(f"{plugin}: agy did not report the installed plugin")
                action.applied = report.changed = True
                if row.get("marketplace", row.get("source")) != spec.marketplace:
                    report.deferred.append(f"{plugin}: agy did not confirm the installed marketplace")

    def verify(self, observed: Mapping[str, tuple[str, dict | None, bool]]) -> None:
        versions = {row.get("path"): row.get("version") for row in self.inventory()}
        for plugin, (kind, receipt, clean) in observed.items():
            if kind != "managed" or not clean or not receipt:
                continue
            path = str(self.local_root / plugin.split("@")[0])
            if path not in versions or versions[path] != receipt["version"]:
                raise PluginError(f"agy did not discover {plugin} at the installed path and version")


class LocalRun:
    def __init__(self, manifest: Manifest, store: LocalClient, options: Options, report: Report, admission: Callable[[], None], scratch: Path):
        self.manifest, self.store, self.options, self.report, self.admission, self.scratch = manifest, store, options, report, admission, scratch
        self.ledger, self.original = store.read_ledger()
        self.observed: dict[str, tuple[str, dict | None, bool]] = {}
        self.blocked: set[str] = set()

    @property
    def mutating(self) -> bool:
        return not self.options.dry_run and not self.options.verify_only

    def prepare(self) -> None:
        if self.mutating:
            self.store.clear_residue()  # the coordination lock is held, so any staging here is stale
        self.settle_journal()

    def run(self, bootstrap: Checkout | None = None, *, replace: bool = False, force: bool = False) -> None:
        if self.options.update:
            self.update()
        else:
            try:
                if bootstrap is not None:
                    spec, = self.manifest.client_specs(self.options.client, self.options.platform)
                    self.setup_marketplace(spec, bootstrap, replace=replace, force=force)
                else:
                    self.setup()
            except PluginError as exc:
                setup_failure(exc, self.options, self.newly_disabled(), self.report)
            self.turn_off_new()
        if not self.options.dry_run:
            self.store.verify(self.observed)
        for plugin, (kind, _, clean) in sorted(self.observed.items()):
            if kind == "managed" and not clean:
                self.report.deferred.append(
                    f"{plugin}: local edits since installation block the available update; they are preserved" if plugin in self.blocked
                    else f"{plugin}: local edits since installation are preserved and will not be overwritten")

    def newly_disabled(self) -> list[Task]:
        """The steps that turn off what this run installed and its selection starts disabled."""
        installing = {action.resource for action in self.report.actions if action.operation == "install-plugin"}
        return [task for task in disable_tasks(self.manifest, self.options.client, self.options.platform, self.options.profiles, {})
                if task.resource in installing]

    def turn_off_new(self) -> None:
        if (tasks := self.newly_disabled()) and isinstance(self.store, AntigravityClient):
            if self.options.dry_run:
                for task in tasks:
                    apply_task(self.store, self.options, task, self.report, self.admission)
            else:
                turn_off(self.store, self.manifest, self.options, tasks, self.report, self.admission)

    def settle_journal(self) -> None:
        if not self.ledger["pending"]:
            return
        if self.options.verify_only:
            raise PluginError("an interrupted local plugin change needs a setup or update run to settle")
        recovered = []
        for name, receipt in list(self.ledger["pending"].items()):
            del self.ledger["pending"][name]
            target = self.store.local_root / name
            with contextlib.suppress(PluginError, OSError, UnicodeError):
                if target.is_dir() and not target.is_symlink() and tree_digest(target) == receipt["digest"]:
                    self.ledger["plugins"][name] = receipt
                    recovered.append(receipt["plugin"])
        for plugin in recovered:
            self.report.actions.append(Action(self.options.client, "recover-plugin", plugin))
        if self.mutating:
            self.admission()
            self.original = self.store.save(self.ledger, self.original)
            for action in self.report.actions:
                action.applied |= action.operation == "recover-plugin"
            self.report.changed |= bool(recovered)

    def observe(self, name: str, marketplace: str) -> tuple[str, dict | None, bool]:
        plugin = f"{name}@{marketplace}"
        if plugin not in self.observed:
            local = self.store.local(self.ledger, name, marketplace)
            if local[0].startswith("occupied:"):
                location = (self.store.local_root / name).relative_to(self.store.home)
                self.report.deferred.append(f"{plugin}: {local[0].split(':', 1)[1]} occupies {location}; it is preserved")
            self.observed[plugin] = local
        return self.observed[plugin]

    def from_another_source(self, origin: Origin, receipt: dict) -> bool:
        if self.store.follows_selected_source or origin.same_source(receipt):
            return False
        plugin = receipt["plugin"]
        self.report.failures.append(f"{self.options.client}: {plugin}: installed from {receipt['source']!r}, which differs from the selection "
                                    f"{origin.source!r}; to switch, uninstall it with `agy plugin uninstall {plugin.split('@')[0]}` and run setup again")
        return True

    def desired(self, name: str, marketplace: str) -> str:
        if not identifier(name):
            raise PluginError("local plugin name is not a safe directory name")
        plugin = f"{name}@{marketplace}"
        if self.manifest.external_plugin(self.options.client, plugin):
            raise PluginError(f"{plugin}: external plugin cannot become desired state")
        return plugin

    def setup(self) -> None:
        for spec in self.manifest.client_specs(self.options.client, self.options.platform):
            try:
                if isinstance(self.store, AntigravityClient) and spec.registration.mode == "existing":
                    self.store.setup_builtin(spec, self.options, self.report, self.admission)
                else:
                    self.setup_marketplace(spec)
            except PluginError as exc:
                if self.options.verify_only or isinstance(exc, Cancelled):
                    raise
                self.report.failures.append(f"{self.options.client}: {spec.marketplace}: {exc}")

    def setup_marketplace(self, spec: ClientSpec, checkout: Checkout | None = None, *, replace: bool = False, force: bool = False) -> None:
        origin = Origin(spec.marketplace, spec.registration.source or "", spec.registration.ref, spec.registration.sparse_paths)
        looks_up = not self.options.verify_only or self.store.looks_up_when_verifying
        if spec.selection.mode == "all":
            if not looks_up:
                self.report.failures.append(
                    f"{self.options.client}: {spec.marketplace}: cannot verify an all-plugin selection without marketplace discovery"
                )
                return
        else:
            missing, stale = self.gaps(active_refs(spec.selection.required, self.options.profiles), origin)
            discover = bool(active_refs(spec.selection.available, self.options.profiles))
            if self.options.verify_only:
                self.require_none(missing, stale)
                if discover and not looks_up:
                    self.report.deferred.append(f"{spec.marketplace}: validating available-only plugins requires marketplace discovery")
                    return
            if checkout is None and not (missing or stale or discover):
                return
        bootstrap = checkout is not None
        checkout = checkout or self.store.fetch(origin, self.options.timeout, self.scratch)
        if spec.selection.mode == "all":
            names = [name for name, (_, incompatible) in checkout.catalog.items() if not incompatible]
            if not names:
                raise PluginError("selected marketplace has no available plugins")
        else:
            for name in active_refs(spec.selection.available, self.options.profiles):
                plugin = self.desired(name, spec.marketplace)
                if name not in checkout.catalog:
                    raise PluginError(f"{plugin}: selected available-only plugin is absent from its marketplace")
                if checkout.catalog[name][1]:
                    self.report.deferred.append(f"{plugin}: its marketplace marks it incompatible with {self.options.client}; it is not installed")
            names = active_refs(spec.selection.required, self.options.profiles)
        if self.options.verify_only:
            self.require_none(*self.gaps(names, origin))
            return
        for name in names:
            plugin = self.desired(name, spec.marketplace)
            kind, receipt, clean = self.observe(name, spec.marketplace)
            if kind.startswith("occupied:") or (not bootstrap and kind == "managed" and origin.records(receipt)):
                continue
            if not bootstrap and receipt is not None and self.from_another_source(origin, receipt):
                continue
            path = self.publication(checkout, name, plugin, installed=receipt is not None)
            if path is None:
                continue
            change = ("install", None) if receipt is None else self.converge(checkout, path, receipt, clean, plugin)
            if bootstrap and receipt and clean:
                if force or replace:
                    change = "replace", receipt
                elif change and change[0] == "record" and origin.records(receipt):
                    continue
            if change is not None:
                self.apply(checkout, name, spec.marketplace_id, origin, path, change)

    def gaps(self, names: Iterable[str], origin: Origin) -> tuple[list[str], list[str]]:
        """The selected plugins that are absent, and those whose receipt names another source or ref."""
        missing, stale = [], []
        for name in names:
            plugin = self.desired(name, origin.marketplace)
            kind, receipt, _ = self.observe(name, origin.marketplace)
            if kind == "absent" or (self.options.verify_only and kind.startswith("occupied:") and self.store.absent(name)):
                missing.append(plugin)
            elif kind == "managed" and not origin.records(receipt):
                stale.append(plugin)
        return missing, stale

    @staticmethod
    def require_none(missing: Sequence[str], stale: Sequence[str]) -> None:
        if missing:
            raise PluginError(f"{', '.join(missing)}: selected plugin is missing")
        if stale:
            raise PluginError(f"{', '.join(stale)}: the installed copy does not record the selected source and ref")

    @staticmethod
    def settled(checkout: Checkout, path: PublishedAt, receipt: dict) -> bool:
        """Whether the marketplace still publishes exactly what the receipt records, as far as its catalog alone can tell."""
        if isinstance(path, Hosted):
            return path.fixed and receipt["path"] == str(path)
        return checkout.commit == receipt["commit"]

    def publication(self, checkout: Checkout, name: str, plugin: str, *, installed: bool) -> PublishedAt | None:
        if name not in checkout.catalog:
            if installed:
                self.report.deferred.append(f"{plugin}: no longer published by its marketplace; the installed copy is preserved")
            else:
                self.report.failures.append(f"{self.options.client}: {plugin}: required plugin is absent from its marketplace")
            return None
        source, incompatible = checkout.catalog[name]
        if incompatible:
            self.report.deferred.append(f"{plugin}: its marketplace marks it incompatible with {self.options.client}; "
                                        + ("the installed copy is preserved" if installed else "it is not installed"))
            return None
        if source is None:
            self.report.failures.append(f"{self.options.client}: {plugin}: unsupported marketplace source form")
            return None
        return source

    def converge(self, checkout: Checkout, path: PublishedAt, receipt: dict, clean: bool, plugin: str) -> tuple[str, dict | None] | None:
        try:
            candidate = tree_digest(self.store.payload(checkout, path, plugin.split("@")[0], self.options.timeout))
        except Cancelled:
            raise
        except PluginError as exc:
            self.report.failures.append(f"{self.options.client}: {plugin}: {exc}")
            return None
        if candidate == receipt["digest"]:
            return "record", receipt
        if not clean:
            self.blocked.add(plugin)
            return None
        return "replace", receipt

    def update(self) -> None:
        declared: dict[str, tuple[Origin, str]] = {}
        for spec in self.manifest.client_specs(self.options.client, self.options.platform):
            if spec.registration.mode != "source":
                continue
            declared[spec.marketplace] = (Origin(spec.marketplace, spec.registration.source or "", spec.registration.ref, spec.registration.sparse_paths), spec.marketplace_id)
        groups: dict[Origin, list[tuple[str, dict, bool, str]]] = {}
        for name, receipt in sorted(self.ledger["plugins"].items()):
            if self.manifest.external_plugin(self.options.client, receipt["plugin"]):
                continue
            marketplace = receipt["plugin"].split("@", 1)[1]
            try:
                kind, current, clean = self.observe(name, marketplace)
            except (PluginError, OSError) as exc:
                self.report.failures.append(f"{self.options.client}: {receipt['plugin']}: {exc}")
                continue
            if kind != "managed":
                continue
            origin, marketplace_id = declared.get(marketplace) or (
                Origin(marketplace, current["source"], current["ref"], tuple(current["sparse_paths"])), current["marketplace_id"])
            if not self.from_another_source(origin, current):
                groups.setdefault(origin, []).append((name, current, clean, marketplace_id))
        for origin, members in groups.items():
            try:
                checkout = self.store.fetch(origin, self.options.timeout, self.scratch)
            except PluginError as exc:
                if isinstance(exc, Cancelled):
                    raise
                self.report.failures.append(f"{self.options.client}: {origin.marketplace}: {exc}")
                continue
            for name, receipt, clean, marketplace_id in members:
                plugin = receipt["plugin"]
                recorded = origin.records(receipt)
                path = self.publication(checkout, name, plugin, installed=True)
                if path is None or (recorded and self.settled(checkout, path, receipt)):
                    continue
                change = self.converge(checkout, path, receipt, clean, plugin)
                if change is None or (change[0] == "record" and recorded and not (isinstance(path, Hosted) and path.fixed)):
                    continue  # same origin and bytes at a newer commit: nothing to do
                self.apply(checkout, name, marketplace_id, origin, path, change)

    def apply(self, checkout: Checkout, name: str, marketplace_id: str, origin: Origin, path: PublishedAt, change: tuple[str, dict | None]) -> None:
        plugin = f"{name}@{origin.marketplace}"
        kind, previous = change
        operation = {"install": "install-plugin", "replace": "update-plugin", "record": "record-plugin"}[kind]
        action = Action(self.options.client, operation, plugin)
        self.report.actions.append(action)
        if self.options.dry_run:
            return
        try:
            if kind == "record":
                self.admission()
                assert previous is not None
                self.ledger["plugins"][name] = {**previous, "marketplace_id": marketplace_id, "source": origin.source, "ref": origin.ref,
                                                "sparse_paths": list(origin.sparse_paths), "commit": checkout.commit, "path": str(path)}
                self.original = self.store.save(self.ledger, self.original)
                preserved = None
            else:
                preserved = self.install(checkout, name, marketplace_id, origin, path, previous)
        except Cancelled:
            raise
        except (PluginError, OSError) as exc:
            self.report.failures.append(f"{self.options.client}: {operation} {plugin} failed: {exc}")
            return
        if preserved is not None:
            self.report.actions.pop()
            self.report.deferred.append(f"{plugin}: {preserved}")
            return
        action.applied = True
        self.report.changed = True
        current = self.store.local(self.ledger, name, origin.marketplace)
        if current[0] != "managed" or current[1]["commit"] != checkout.commit or not (current[2] or kind == "record"):
            self.report.failures.append(f"{self.options.client}: {operation} {plugin} did not verify")
        elif current[2]:
            self.observed[plugin] = current

    def install(self, checkout: Checkout, name: str, marketplace_id: str, origin: Origin, path: PublishedAt, replacing: dict | None) -> str | None:
        """Stage a verified copy, journal its receipt, move it into place, then record it. Returns a preservation reason."""
        source = self.store.payload(checkout, path, name, self.options.timeout)
        expected = tree_digest(source)
        self.store.ensure_directories()
        stage = Path(tempfile.mkdtemp(prefix=LOCAL_STAGE, dir=self.store.plugins))
        keep_stage = False
        try:
            staged = stage / name
            copy_tree(source, staged)
            if tree_digest(staged) != expected:
                raise PluginError("staged plugin copy differs from the fetched source")
            try:
                metadata = json.loads((staged / self.store.plugin_manifest).read_bytes())
            except (OSError, ValueError) as exc:
                raise PluginError(f"plugin lacks a readable {self.store.plugin_manifest}") from exc
            if not isinstance(metadata, dict) or metadata.get("name") != name:
                raise PluginError("plugin manifest name differs from its marketplace entry")
            version = metadata.get("version")
            if version is not None and (not isinstance(version, str) or len(version) > 256):
                raise PluginError("plugin manifest version is invalid")
            receipt = {"plugin": f"{name}@{origin.marketplace}", "marketplace_id": marketplace_id, "source": origin.source, "ref": origin.ref,
                       "sparse_paths": list(origin.sparse_paths), "commit": checkout.commit, "path": str(path), "version": version, "digest": expected}
            target = self.store.local_root / name
            self.admission()
            if replacing is None and (target.exists() or target.is_symlink()):
                return "an entry appeared at the target during installation; it is preserved"
            if replacing is not None and self._digest_or_none(target) != replacing["digest"]:
                return "local edits appeared before the update; they are preserved"
            self.ledger["pending"][name] = receipt
            try:
                self.original = self.store.save(self.ledger, self.original)
            except PluginError:
                del self.ledger["pending"][name]
                raise
            try:
                if replacing is None:
                    rename_noreplace(staged, target)
                else:
                    displaced = exchange(staged, target, stage / f"{name}{DISPLACED}")
                    if self._digest_or_none(displaced) != replacing["digest"]:
                        # The replaced copy changed after the check: put it back and keep the new copy staged.
                        try:
                            exchange(displaced, target, stage / f"{name}.incoming")
                        except OSError as exc:
                            keep_stage = True
                            kept = stage.with_name(f"{LOCAL_KEPT}{name}-{stage.name.removeprefix(LOCAL_STAGE)}")
                            with contextlib.suppress(OSError):
                                os.rename(stage, kept)
                                stage = kept
                            raise PluginError(f"local edits appeared during the update and could not be swapped back ({exc}); the edited copy is kept at {stage}") from exc
                        del self.ledger["pending"][name]
                        with contextlib.suppress(PluginError):
                            self.original = self.store.save(self.ledger, self.original)
                        return "local edits appeared during the update; they are preserved"
            except OSError as exc:
                del self.ledger["pending"][name]
                with contextlib.suppress(PluginError):
                    self.original = self.store.save(self.ledger, self.original)
                raise PluginError(f"cannot move the staged copy into place: {exc}") from exc
            self.ledger["plugins"][name] = receipt
            del self.ledger["pending"][name]
            try:
                self.original = self.store.save(self.ledger, self.original)
            except PluginError as exc:
                raise PluginError(f"{exc}; the journaled receipt settles on the next run") from exc
            return None
        finally:
            if not keep_stage:
                shutil.rmtree(stage, ignore_errors=True)

    @staticmethod
    def _digest_or_none(path: Path) -> str | None:
        try:
            return tree_digest(path) if path.is_dir() and not path.is_symlink() else None
        except (PluginError, OSError, UnicodeError):
            return None


def run_local(manifest: Manifest, store: LocalClient, options: Options, admission: Callable[[], None]) -> Report:
    report = Report()
    try:
        if not store.home.is_absolute():
            raise PluginError("the plugin home must be absolute")
        with tempfile.TemporaryDirectory(prefix="agent-plugins-local-") as scratch:
            run = LocalRun(manifest, store, options, report, admission, Path(scratch))
            run.prepare()
            run.run()
    except Cancelled:
        report.failures.append("plugin task cancelled")
    except (PluginError, OSError) as exc:
        report.failures.append(f"{options.client}: {exc}")
    report.verified = report.succeeded() and not report.deferred and not options.dry_run
    return report


def bootstrap_antigravity(root: Path, selected: Mapping[str, install_all.Identity], args: argparse.Namespace,
                          git: Path, environment: Mapping[str, str], *, check_only: bool = False) -> None:
    """Reconcile the exact checkout install-all resolved, with the workstation updater's receipts.

    With check_only, change nothing and raise what would stop it, so that no other host is changed first."""
    executable = shutil.which("agy")
    if not executable:
        raise PluginError("missing required command: agy")
    market = install_all.MARKETPLACE
    source = args.resolved_source if args.source_local else args.source
    if not args.source_local and "://" not in source:
        source = f"https://github.com/{args.resolved_source}.git"
    registration = Registration("source", source, None if args.source_local else args.ref)
    names = tuple(PluginRef(plugin.split("@")[0], default_enabled=not args.start_disabled) for plugin in selected)
    platform = platform_name()
    spec = ClientSpec(market, market, (platform,), "user", registration, Selection("include", names))
    manifest = Manifest({"antigravity": [spec]}, frozenset(), {}, False, {})
    options = Options("antigravity", platform, frozenset(), False, args.dry_run or check_only, False, 600)
    report = Report()
    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        store = AntigravityClient(Path.home(), git, environment, lambda: None, Path(executable), scratch)
        run = LocalRun(manifest, store, options, report, lambda: None, scratch)
        run.prepare()
        # Local uncommitted sources have no commit ID. Use a content ID for the selected snapshot.
        commit = (hashlib.sha256(json.dumps({key: value.digest for key, value in selected.items()}, sort_keys=True).encode()).hexdigest()
                  if args.source_local else store.git("rev-parse", ["-C", str(root), "rev-parse", "HEAD"], READ_TIMEOUT).strip())
        checkout = Checkout(root, False, commit, store.catalog(root, market))
        for plugin, candidate in selected.items():
            name = plugin.split("@")[0]
            if not identifier(name):
                raise PluginError("invalid plugin name")
            kind, receipt, clean = run.observe(name, market)
            if kind.startswith("occupied:") or not clean:
                raise PluginError(f"{plugin}: occupied or locally edited plugin directory, preserved")
            if receipt and not args.replace_marketplace:
                if not Origin(market, source, registration.ref, ()).same_source(receipt):
                    raise PluginError(f"{plugin}: source mismatch, pass --replace-marketplace to switch")
                if not args.force and receipt["version"] != candidate.version:
                    old, new = install_all.semver_key(receipt["version"] or ""), install_all.semver_key(candidate.version)
                    if old is None or new is None or new < old:
                        raise PluginError(f"{plugin}: downgrade or incomparable version requires --force")
        if check_only:
            return
        try:
            run.run(checkout, replace=args.replace_marketplace, force=args.force)
        finally:
            for action in report.actions:
                install_all.log(f"antigravity: {action.operation} {action.resource}")
    if report.failures or report.deferred:
        raise PluginError(", ".join(report.failures + report.deferred))
    if not report.actions:
        install_all.log("all selected Antigravity plugins are current")


# --------------------------------------------------------------------------- command line


def platform_name() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "darwin"
    raise PluginError("unsupported plugin platform")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="agent-plugins", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", required=True, type=Path, help="Plugin selection manifest (schema_version 5).")
    parser.add_argument("--client", action="append", choices=CLIENTS, default=[], help="Client to reconcile; repeatable (default: all).")
    parser.add_argument("--profile", action="append", default=[], help="Active profile for profile-gated selections; repeatable.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--update", action="store_true", help="Update installed eligible plugins instead of installing selections.")
    modes.add_argument("--verify-only", action="store_true", help="Fail unless the selections are installed; never mutate.")
    parser.add_argument("--dry-run", action="store_true", help="Discover and report the operations without applying them.")
    parser.add_argument("--format", choices=("human", "json"), default="human")
    parser.add_argument("--result-protocol", action="store_true", help="Emit UPDATE_ALL_ITEM and UPDATE_ALL_RESULT records (update mode only).")
    parser.add_argument("--defer-missing-client", action="append", nargs="?", const="all", choices=("all", *CLIENTS), default=[],
                        help="Report an absent client as deferred instead of failed; repeatable (default: all).")
    parser.add_argument("--timeout-seconds", type=int, default=600, help="Bound for each native mutation (reads are bounded to 30s).")
    parser.add_argument("--public-git-command", help="Exact Git executable exposed to clients (default: /usr/bin/git or PATH).")
    parser.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.verify_only and args.dry_run:
        parser.error("--verify-only and --dry-run are mutually exclusive")
    if args.result_protocol and (not args.update or args.format == "json"):
        parser.error("--result-protocol requires --update and human output")
    if not 1 <= args.timeout_seconds <= 86400:
        parser.error("--timeout-seconds must be between 1 and 86400")
    args.client = [client for client in CLIENTS if client in args.client] or list(CLIENTS)
    args.manifest = args.manifest.expanduser().absolute()
    return args


@contextlib.contextmanager
def coordination_lock(home: Path) -> Iterator[None]:
    """The lock install-all also takes, so the two never mutate plugin state at once."""
    path = install_all.lifecycle_lock_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise PluginError("plugin coordination path is not a regular file")
    with path.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise PluginError(f"another agent-plugin operation is running: {path}") from exc
        yield


def cursor_present(home: Path, environment: Mapping[str, str]) -> bool:
    # A ~/.cursor directory proves nothing: configuration tools create it for rules and skills.
    config = Path(environment.get("XDG_CONFIG_HOME") or home / ".config")
    return shutil.which("cursor-agent", path=environment.get("PATH")) is not None or (sys.platform.startswith("linux") and (config / "Cursor").is_dir())


def emit(report: Report, args: argparse.Namespace) -> None:
    out = sys.stdout
    if args.format == "json":
        out.write(json.dumps(report.as_dict()) + "\n")
        return
    for action in report.actions:
        prefix = "would-" if args.dry_run else "" if action.applied else "failed-"
        out.write(f"{action.client} {prefix}{action.operation} {action.resource}\n")
    for item in report.deferred:
        out.write(f"deferred {item}\n")
    for item in report.failures:
        out.write(f"failed {item}\n")
    if not (report.actions or report.deferred or report.failures):
        out.write("agent-plugins up-to-date\n")
    if not args.result_protocol:
        return
    if not args.dry_run:
        for action in report.actions:
            item = {"subject": f"{action.client} / {action.resource}", "action": action.operation,
                    "outcome": "passed" if action.applied else "failed", "before": None, "after": None}
            out.write("UPDATE_ALL_ITEM " + json.dumps(item, separators=(",", ":")) + "\n")

    updates = " and ".join(
        f"{sum(a.applied and a.client in clients and a.operation in {'update-plugin', 'refresh-marketplace'} for a in report.actions)} {label}"
        for clients, label in ((NATIVE_COMMAND, "native plugin update command(s)"), (("cursor",), "Cursor plugin copy update(s)"),
                               (("antigravity",), "Antigravity plugin copy update(s)"))
        if any(client in clients for client in args.client)) + " completed"
    detail = f"{updates}; {len(report.deferred)} item(s) deferred; {len(report.failures)} failure(s)"
    reason = (report.failures or report.deferred or [None])[0]
    if reason:
        detail += ": " + "".join(c for c in reason if c.isprintable())[:320]
    out.write("UPDATE_ALL_RESULT " + json.dumps({"outcome": report.outcome(args.dry_run), "detail": detail}, separators=(",", ":")) + "\n")


def native_environment(public_git: Path | None, home: Path) -> dict[str, str]:
    """The native clients' environment: the caller's, with the selected public Git routed first.

    With a public Git, inherited Git settings, tokens and credential helpers are dropped so
    marketplace fetches cannot use private credentials; SSH and the clients' own sign-in remain.
    """
    environment = {**os.environ, "HOME": str(home)}
    if public_git is None:
        return environment
    environment = {key: value for key, value in environment.items() if not key.upper().startswith("GIT_")
                   and key.upper() not in {"GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"}}
    environment["PATH"] = str(public_git.parent) + os.pathsep + environment.get("PATH", os.defpath)
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                       GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="credential.helper", GIT_CONFIG_VALUE_0="")
    return environment


def execute(args: argparse.Namespace, stopped: Callable[[], bool]) -> Report:
    cancellation_raised = False

    def stop() -> None:
        nonlocal cancellation_raised
        if stopped():
            cancellation_raised = True
            raise Cancelled("plugin task cancelled")

    home = args.home
    try:
        manifest = parse_manifest(args.manifest.read_bytes())
    except OSError as exc:
        raise PluginError(f"plugin selection manifest is unavailable: {exc}") from exc
    platform = platform_name()
    profiles = frozenset(args.profile)
    public_git = install_all.resolve_public_git(args.public_git_command) if args.public_git_command else None
    report = Report()
    lock = contextlib.nullcontext() if args.dry_run or args.verify_only else coordination_lock(home)
    with lock:
        def admission() -> None:
            stop()

        for client in args.client:
            if cancellation_raised:  # the interrupted step already reported the failure
                break
            if stopped():
                report.failures.append("plugin task cancelled")  # what already ran stays reported
                report.verified = False
                break
            options = Options(client, platform, profiles, args.update, args.dry_run, args.verify_only, args.timeout_seconds)
            if client in ("cursor", "antigravity"):
                agy = shutil.which("agy") if client == "antigravity" else None
                receipts = client == "antigravity" and args.update and (home / ".gemini/config/plugins" / LOCAL_LEDGER).is_file()
                if client == "antigravity" and not receipts and not manifest.client_specs(client, platform):
                    continue
                if not (agy if client == "antigravity" else cursor_present(home, os.environ)):
                    (report.deferred if {"all", client} & set(args.defer_missing_client) else report.failures).append(f"{client}: missing client")
                    report.verified = False
                    continue
                found = public_git or (Path(git) if (git := shutil.which("git")) else None)
                if found is None:
                    report.failures.append(f"{client}: Git is required to fetch marketplaces; pass --public-git-command")
                    report.verified = False
                    continue
                # Local marketplace fetches are ours: no user Git configuration, credentials, SSH agent or prompts.
                with install_all.public_git_environment(found.resolve()) as isolated, tempfile.TemporaryDirectory() as scratch:
                    env = {**isolated, "HOME": str(home)}
                    store = (AntigravityClient(home, found, env, stop, Path(agy), Path(scratch))
                             if agy else LocalClient(home / ".cursor", found, env, stop))
                    report.append(run_local(manifest, store, options, admission))
                continue
            command = shutil.which(NATIVE_COMMAND[client], path=os.environ.get("PATH"))
            if command is None:
                (report.deferred if {"all", client} & set(args.defer_missing_client) else report.failures).append(f"{client}: missing client")
                report.verified = False
                continue
            base = native_environment(public_git, home)
            with (claude_npm_environment(base) if client == "claude-code" else contextlib.nullcontext(base)) as environment:
                native = NativeClient(client, Path(command), environment, home, stop)
                result = run_native(manifest, native, options, admission)
                report.append(result)
                if client == "codex" and result.succeeded():
                    if os.name == "nt":
                        if manifest.project_agents:
                            report.deferred.append("Codex agent projection requires a POSIX host")
                            report.verified = False
                        continue
                    codex_home = Path(os.environ.get("CODEX_HOME") or home / ".codex")
                    report.append(run_agents(manifest, native, options, codex_home, admission))
    return report


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    cancelled = False

    def handler(signum: int, frame: object) -> None:
        nonlocal cancelled
        cancelled = True

    for name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), handler)
    try:
        report = execute(args, lambda: cancelled)
    except (PluginError, install_all.InstallError, OSError) as exc:
        report = Report(failures=[str(exc)], verified=False)
    emit(report, args)
    # `outcome` counts every applied marketplace refresh as an update, because
    # update mode cannot tell; `changed` records real modifications only.
    if report.succeeded() and not args.dry_run and not report.deferred and not report.changed:
        report_hook_unchanged()
    return 0 if report.succeeded() else 1


def report_hook_unchanged() -> None:
    """Tell a sync-configs hook runner that this run changed nothing.

    sync-configs creates the file named by SYNC_CONFIGS_HOOK_RESULT for each
    user hook; writing exactly ``unchanged`` reports the hook as up to date.
    Without the variable (an older sync-configs, or not run as a hook) this
    does nothing, and it never creates a file or follows a replaced link.
    """
    path = os.environ.get("SYNC_CONFIGS_HOOK_RESULT")
    if not path:
        return
    flags = os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError:
        return
    try:
        status = os.fstat(descriptor)
        owner = getattr(os, "geteuid", lambda: status.st_uid)()
        if not stat.S_ISREG(status.st_mode) or status.st_uid != owner:
            return
        os.ftruncate(descriptor, 0)
        os.write(descriptor, b"unchanged")
    except OSError:
        return
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    raise SystemExit(main())
