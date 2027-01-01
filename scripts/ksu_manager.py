#!/usr/bin/env python3
"""获取与所选 KernelSU 变体、构建管理器通道匹配的上游管理器 APK。

用法:
    python3 scripts/ksu_manager.py <KernelSU 变体> <构建管理器通道>

变体:
    BakaSU           Baka-SU/BakaSU
    KernelSU         tiann/KernelSU（官方版）
    KernelSU-Next    KernelSU-Next/KernelSU-Next
    SukiSU-Nova      SukiSU-Nova/SukiSU-Nova（即原 SukiSU / SukiSU-Ultra，Forgejo 为主源）
    FinaSU           LyraVoid/FinaSU

通道:
    正式 (Release)   官方最新发行版（发行标签）的管理器 APK
    最新 (HEAD)      上游最新可用的 CI 管理器；SukiSU-Nova 使用 Forgejo 的 manager-ci 滚动发行版

输出:
    manager-artifacts/<apk 文件名>，并写入 $GITHUB_OUTPUT：
    manager_ver / manager_name / ksu_commit / channel_tag / cert_size / cert_hash
    （cert_size、cert_hash 仅 FinaSU 有值，用于内核第二签名信任槽对齐）
"""
from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "finasu_compat"))
from extract_manager_cert import extract_certificates  # noqa: E402

GITHUB_API = "https://api.github.com"
FORGEJO = "https://git.nya.shirkneko.top:20003"
USER_AGENT = "K50-Kernel-Build-ManagerFetcher/1.0"
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
SHA_RE = re.compile(r"[0-9a-f]{40}")
HEAD_PREFIXES = ("最新", "测试", "latest", "test", "HEAD")


@dataclasses.dataclass(frozen=True)
class Variant:
    repo: str
    branch: str
    prefix: str
    workflow: str = "build-manager.yml"
    artifact: str = "manager"
    forgejo: bool = False
    abi_suffixes: tuple = ("",)


VARIANTS = {
    "BakaSU": Variant("Baka-SU/BakaSU", "main", "BakaSU", artifact="Manager-release", abi_suffixes=("-arm64-v8a",)),
    "KernelSU": Variant("tiann/KernelSU", "main", "KernelSU"),
    "KernelSU-Next": Variant("KernelSU-Next/KernelSU-Next", "dev", "KernelSU_Next", workflow="build-manager-ci.yml"),
    "SukiSU-Nova": Variant("shirkneko/SukiSU", "main", "SukiSU_Nova", forgejo=True,
                           abi_suffixes=("-arm64-v8a", "", "-universal")),
    "FinaSU": Variant("LyraVoid/FinaSU", "master", "FinaSU", abi_suffixes=("", "-universal", "-arm64-v8a")),
}


class FetchError(RuntimeError):
    pass


def _request(url, headers=None, timeout=60):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "identity", **(headers or {})},
    )
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (403, 429) or 500 <= exc.code < 600:
                time.sleep(2 ** attempt)
                continue
            raise FetchError(f"HTTP {exc.code} {url}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise FetchError(f"请求失败 {url}: {last}")


def _gh_headers(extra=None):
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    if extra:
        h.update(extra)
    return h


def gh_json(path):
    return json.loads(_request(GITHUB_API + path, headers=_gh_headers()))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirect)


def gh_download(path):
    """下载 Actions 产物 zip。

    产物接口只接受标准的 GitHub JSON Accept（传 application/octet-stream 会得到 415），
    并且只返回 302 签名下载地址：先在 API 主机上取 Location，再不带 Authorization 去取文件。
    """
    url = GITHUB_API + path
    req = urllib.request.Request(url, headers=_gh_headers())
    location = None
    last = None
    for attempt in range(3):
        try:
            with _NO_REDIRECT_OPENER.open(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (301, 302, 303, 307, 308):
                location = exc.headers.get("Location")
                if location:
                    break
            if exc.code in (403, 429) or 500 <= exc.code < 600:
                time.sleep(2 ** attempt)
                continue
            raise FetchError(f"HTTP {exc.code} {url}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            time.sleep(2 ** attempt)
    if not location:
        raise FetchError(f"请求失败 {url}: {last}")
    return _request(location, headers={"Accept": "*/*"}, timeout=300)


def forgejo_json(path):
    return json.loads(_request(FORGEJO + path))


def forgejo_download(url):
    if not url.startswith(FORGEJO + "/"):
        raise FetchError(f"非预期的 Forgejo 下载地址: {url}")
    return _request(url, timeout=300)


def resolve_tag_commit(repo, tag, forgejo=False):
    """把发行标签解析为 40 位提交 SHA（自动剥离附注标签）。"""
    if forgejo:
        commits = forgejo_json(f"/api/v1/repos/{repo}/commits?sha={urllib.parse.quote(tag)}&limit=1")
        if not commits or not SHA_RE.fullmatch(commits[0].get("sha", "")):
            raise FetchError(f"无法解析 {repo} 标签 {tag} 对应的提交")
        return commits[0]["sha"]
    try:
        out = subprocess.check_output(
            ["git", "ls-remote", f"https://github.com/{repo}.git", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
            text=True, timeout=120,
        )
        direct = peeled = None
        for line in out.splitlines():
            sha, _, ref = line.partition("\t")
            if ref == f"refs/tags/{tag}^{{}}":
                peeled = sha
            elif ref == f"refs/tags/{tag}":
                direct = sha
        sha = peeled or direct
        if sha and SHA_RE.fullmatch(sha):
            return sha
    except (subprocess.SubprocessError, OSError) as exc:
        print(f"::warning::git ls-remote 解析 {repo} 标签失败，改用 GitHub API: {exc}", file=sys.stderr)
    commit = gh_json(f"/repos/{repo}/commits/{urllib.parse.quote(tag)}")
    return commit["sha"]


def select_apk(variant, names):
    """按 APK 命名规则挑出 arm64 手机管理器，排除 wear/spoofed/debug 等其他产物。"""
    for suffix in variant.abi_suffixes:
        pattern = re.compile(
            rf"{re.escape(variant.prefix)}_v\d+(?:\.\d+)+(?:-\d+-g[0-9a-f]+)?_(\d+){re.escape(suffix)}-release\.apk"
        )
        for name in names:
            match = pattern.fullmatch(name)
            if match:
                return name, match.group(1)
    return None


def check_apk(name, data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.getinfo("AndroidManifest.xml")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise FetchError(f"{name} 不是有效的 APK: {exc}") from exc


def fetch_release(variant, rolling=False):
    """正式通道取最新发行版；SukiSU-Nova 的最新通道取 manager-ci 滚动发行版。"""
    if variant.forgejo:
        endpoint = (f"/api/v1/repos/{variant.repo}/releases/tags/manager-ci" if rolling
                    else f"/api/v1/repos/{variant.repo}/releases/latest")
        rel = forgejo_json(endpoint)
        tag = rel.get("tag_name", "")
        if rel.get("draft"):
            raise FetchError(f"{variant.repo} Release 为草稿: {tag}")
        if rolling:
            if tag != "manager-ci":
                raise FetchError(f"{variant.repo} 滚动发行版标签异常: {tag}")
        elif rel.get("prerelease") or not re.fullmatch(r"v?\d+(?:\.\d+)+", tag):
            raise FetchError(f"{variant.repo} 最新 Release 不是正式发行版: {tag}")
        assets = {a["name"]: a for a in rel.get("assets", []) if a.get("name")}
        selected = select_apk(variant, list(assets))
        if not selected:
            raise FetchError(f"{variant.repo} {tag} 中没有找到管理器 APK")
        name, ver = selected
        asset = assets[name]
        url = asset.get("browser_download_url")
        if not url:
            url = f"{FORGEJO}/{variant.repo}/releases/download/{urllib.parse.quote(tag)}/{urllib.parse.quote(name)}"
        data = forgejo_download(url)
        if rolling:
            match = re.search(r"(?m)^- Commit: `([0-9a-f]{40})`", rel.get("body") or "")
            if not match:
                raise FetchError("manager-ci 发行说明中缺少构建提交（- Commit: `...`）")
            sha = match.group(1)
        else:
            sha = resolve_tag_commit(variant.repo, tag, forgejo=True)
        return name, ver, data, sha, tag

    rel = gh_json(f"/repos/{variant.repo}/releases/latest")
    tag = rel.get("tag_name", "")
    if rel.get("draft") or rel.get("prerelease") or not re.fullmatch(r"v?\d+(?:\.\d+)+", tag):
        raise FetchError(f"{variant.repo} 最新 Release 不是正式发行版: {tag}")
    assets = {a["name"]: a for a in rel.get("assets", [])
              if a.get("name") and a.get("state", "uploaded") == "uploaded"}
    selected = select_apk(variant, list(assets))
    if not selected:
        raise FetchError(f"{variant.repo} {tag} 中没有找到管理器 APK")
    name, ver = selected
    data = _request(assets[name]["browser_download_url"], headers={"Accept": "application/octet-stream"}, timeout=300)
    sha = resolve_tag_commit(variant.repo, tag)
    return name, ver, data, sha, tag


def iter_artifacts(variant):
    page = 1
    while True:
        batch = gh_json(
            f"/repos/{variant.repo}/actions/artifacts?name={urllib.parse.quote(variant.artifact)}&per_page=100&page={page}"
        )
        artifacts = batch.get("artifacts", []) or []
        for artifact in sorted(artifacts, key=lambda x: (x.get("created_at", ""), x.get("id", 0)), reverse=True):
            yield artifact
        total = batch.get("total_count", 0) or 0
        if not artifacts or page * 100 >= total:
            break
        page += 1


def fetch_head(variant):
    """最新通道：取上游对应分支最新一次成功 Actions 构建的管理器产物。"""
    if variant.forgejo:
        return fetch_release(variant, rolling=True)
    for artifact in iter_artifacts(variant):
        if artifact.get("expired"):
            continue
        run_ref = artifact.get("workflow_run") or {}
        branch = run_ref.get("head_branch")
        sha = run_ref.get("head_sha") or ""
        if branch != variant.branch or not SHA_RE.fullmatch(sha):
            continue
        if run_ref.get("head_repository_id") != run_ref.get("repository_id"):
            continue
        run_id = run_ref.get("id")
        if not run_id:
            continue
        try:
            run = gh_json(f"/repos/{variant.repo}/actions/runs/{run_id}")
        except FetchError as exc:
            print(f"::warning::无法读取 Actions run {run_id}: {exc}", file=sys.stderr)
            continue
        if run.get("path") != f".github/workflows/{variant.workflow}":
            continue
        if run.get("conclusion") != "success" or run.get("event") not in ("push", "workflow_dispatch"):
            continue
        if run.get("head_sha") != sha or run.get("head_branch") != variant.branch:
            continue
        head_repo = ((run.get("head_repository") or {}).get("full_name") or "").lower()
        if head_repo != variant.repo.lower():
            continue
        try:
            archive = gh_download(f"/repos/{variant.repo}/actions/artifacts/{artifact['id']}/zip")
            with zipfile.ZipFile(io.BytesIO(archive)) as zf:
                entries = {Path(i.filename).name: i for i in zf.infolist() if not i.is_dir()}
                selected = select_apk(variant, list(entries))
                if not selected:
                    continue
                name, ver = selected
                data = zf.read(entries[name])
        except (FetchError, zipfile.BadZipFile, KeyError, OSError) as exc:
            print(f"::warning::读取 Actions 产物 {artifact.get('id')} 失败: {exc}", file=sys.stderr)
            continue
        print(f"{variant.repo} 使用 Actions 产物 {artifact.get('name')}（{artifact.get('created_at')}，提交 {sha[:12]}）")
        return name, ver, data, sha, ""
    raise FetchError(f"{variant.repo} 没有找到符合条件的 Actions 管理器产物（分支 {variant.branch}，工作流 {variant.workflow}）")


def build_outputs(variant_key, name, ver, data, sha, tag):
    outputs = {
        "manager_ver": ver,
        "manager_name": name,
        "ksu_commit": sha,
        "channel_tag": tag,
        "cert_size": "",
        "cert_hash": "",
    }
    if variant_key == "FinaSU":
        seen = set()
        cert = None
        for der in extract_certificates(data):
            digest = hashlib.sha256(der).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            cert = der
            break
        if not cert:
            raise FetchError("FinaSU 管理器 APK 中未找到 v2/v3 签名证书，无法注入内核第二信任槽")
        outputs["cert_size"] = f"0x{len(cert):04x}"
        outputs["cert_hash"] = hashlib.sha256(cert).hexdigest()
    return outputs


def write_outputs(outputs):
    lines = [f"{key}={value}" for key, value in outputs.items()]
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            for line in lines:
                fh.write(line + "\n")
    for line in lines:
        print(line)


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    variant_key, channel = argv[1], argv[2]
    variant = VARIANTS.get(variant_key)
    if not variant:
        print(f"::error::未知 KernelSU 变体: {variant_key}（可选: {', '.join(VARIANTS)}）", file=sys.stderr)
        return 2

    rolling = channel.startswith(HEAD_PREFIXES)
    print(f"获取上游管理器: 变体={variant_key} 通道={channel}（{'最新 HEAD' if rolling else '正式 Release'}）")
    if rolling:
        name, ver, data, sha, tag = fetch_head(variant)
    else:
        name, ver, data, sha, tag = fetch_release(variant)

    if not SHA_RE.fullmatch(sha or ""):
        raise FetchError(f"无法确定管理器构建提交: {sha!r}")
    check_apk(name, data)

    out_dir = Path("manager-artifacts")
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.apk"):
        old.unlink()
    (out_dir / name).write_bytes(data)

    outputs = build_outputs(variant_key, name, ver, data, sha, tag)
    write_outputs(outputs)
    print(f"已保存管理器 APK: manager-artifacts/{name}（版本 {ver}，提交 {sha[:12]}，标签 {tag or '无'}）")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FetchError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        sys.exit(1)
