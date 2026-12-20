#!/usr/bin/env bash
# Installs Menhir inside its own folder and adds it to the applications menu. No sudo needed.
# Usage, from the project folder: bash scripts/install.sh

set -euo pipefail

uv_version="0.14.0"
uv_url="https://github.com/astral-sh/uv/releases/download/$uv_version/uv-x86_64-unknown-linux-musl.tar.gz"
uv_sha256="faea6f7a44be208b108a0356a889cad02491e558920276c8622cf8c9d2caca08"

project_folder="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tools_folder="$project_folder/tools"
uv_folder="$tools_folder/uv-$uv_version"
menu_folder="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

install_uv() {
  if [[ -x "$uv_folder/uv" ]]; then return; fi
  echo "Downloading the installation tool (uv)..."
  mkdir -p "$uv_folder"
  local archive_file="$tools_folder/uv.tar.gz"
  curl --fail --location --silent --show-error --output "$archive_file" "$uv_url"
  if ! echo "$uv_sha256  $archive_file" | sha256sum --check --status; then
    rm -f "$archive_file"
    echo "The downloaded file is not the expected one. Nothing was installed." >&2
    exit 1
  fi
  tar --extract --gzip --file "$archive_file" --directory "$uv_folder" --strip-components=1
  rm -f "$archive_file"
}

install_app() {
  echo "Installing Python and the app libraries..."
  export UV_PYTHON_INSTALL_DIR="$tools_folder/python"
  export UV_PYTHON_INSTALL_BIN=0
  # --inexact keeps the development tools of people who also work on the code.
  "$uv_folder/uv" sync --directory "$project_folder" --managed-python --locked --no-dev --inexact
}

add_menu_entry() {
  mkdir -p "$menu_folder"
  cat > "$menu_folder/menhir.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Menhir
Comment=Personal offline city maps
Exec="$project_folder/.venv/bin/menhir"
Icon=$project_folder/src/menhir/web/static/icons/menhir.svg
Categories=Utility;Maps;
ENTRY
}

if [[ "$(uname -sm)" != "Linux x86_64" ]]; then
  echo "This script only supports 64-bit Linux on Intel and AMD processors." >&2
  exit 1
fi
install_uv
install_app
add_menu_entry
echo "Menhir is installed. Open it from your applications menu."
