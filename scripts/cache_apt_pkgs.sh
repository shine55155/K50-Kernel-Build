#!/bin/bash
# 缓存 APT 软件包安装结果，加速后续构建（极速编译）。
#
# 用法: cache_apt_pkgs.sh <缓存目录> <软件包>...
#
# 缓存命中且请求的软件包列表未变时，直接把上次打包的文件解压回根目录；
# 未命中则正常 apt-get 安装，并把新安装的软件包（含依赖）逐个打包保存。
set -euo pipefail

CACHE_DIR="${1:-}"
if [ -z "$CACHE_DIR" ]; then
  echo "用法: cache_apt_pkgs.sh <缓存目录> <软件包>..." >&2
  exit 2
fi
shift

PACKAGES=("$@")
if [ "${#PACKAGES[@]}" -eq 0 ]; then
  echo "未指定要安装的软件包" >&2
  exit 2
fi

REQUEST_MANIFEST="$CACHE_DIR/request.manifest"
FULL_MANIFEST="$CACHE_DIR/packages.manifest"
EXPECTED_REQUEST="$(printf '%s\n' "${PACKAGES[@]}" | sort -u)"

mkdir -p "$CACHE_DIR"

cache_hit=false
if [ -f "$REQUEST_MANIFEST" ] && [ -f "$FULL_MANIFEST" ] && [ "$(cat "$REQUEST_MANIFEST")" = "$EXPECTED_REQUEST" ]; then
  cache_hit=true
  while IFS= read -r pkg; do
    [ -z "$pkg" ] && continue
    if [ ! -f "$CACHE_DIR/$pkg.tar" ]; then
      cache_hit=false
      break
    fi
  done < "$FULL_MANIFEST"
fi

if [ "$cache_hit" = true ]; then
  count=0
  while IFS= read -r pkg; do
    [ -z "$pkg" ] && continue
    sudo tar -xf "$CACHE_DIR/$pkg.tar" -C /
    count=$((count + 1))
  done < "$FULL_MANIFEST"
  sudo ldconfig 2>/dev/null || true
  echo "APT 缓存命中：已恢复 $count 个软件包"
  exit 0
fi

echo "APT 缓存未命中：执行 apt-get 安装并重建缓存"
BEFORE="$(dpkg-query -W -f='${Package}\n' 2>/dev/null | sort -u)"
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${PACKAGES[@]}"
AFTER="$(dpkg-query -W -f='${Package}\n' 2>/dev/null | sort -u)"

NEW_PACKAGES="$(comm -13 <(printf '%s\n' "$BEFORE") <(printf '%s\n' "$AFTER"))"
FULL_SET="$(printf '%s\n%s\n' "$NEW_PACKAGES" "$(printf '%s\n' "${PACKAGES[@]}")" | sort -u)"

rm -f "$CACHE_DIR"/*.tar
count=0
filelist="$(mktemp)"
while IFS= read -r pkg; do
  [ -z "$pkg" ] && continue
  dpkg -s "$pkg" >/dev/null 2>&1 || continue
  : > "$filelist"
  while IFS= read -r path; do
    [ -f "$path" ] && echo "${path#/}" >> "$filelist"
  done < <(dpkg -L "$pkg")
  if [ -s "$filelist" ]; then
    tar -cf "$CACHE_DIR/$pkg.tar" -C / -T "$filelist"
    count=$((count + 1))
  fi
done <<< "$FULL_SET"
rm -f "$filelist"

printf '%s\n' "$EXPECTED_REQUEST" > "$REQUEST_MANIFEST"
printf '%s\n' "$FULL_SET" | sed '/^$/d' | sort -u > "$FULL_MANIFEST"
echo "APT 缓存已更新：共 $count 个软件包"
