#!/usr/bin/env bash
# Removes everything that install.sh created. Your maps and places are only deleted if you agree.
# Usage, from the project folder: bash scripts/uninstall.sh [--delete-data | --keep-data]

set -euo pipefail

project_folder="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
menu_folder="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
data_choice="${1:-ask}"

if [[ -d "$project_folder/data" && "$data_choice" == "ask" ]]; then
  read -r -p "Also delete your maps and places? This cannot be undone. Type yes to delete: " answer
  if [[ "$answer" == "yes" ]]; then data_choice="--delete-data"; fi
fi

rm -f "$menu_folder/menhir.desktop"
rm -rf "${project_folder:?}/.venv" "${project_folder:?}/tools"
if [[ "$data_choice" == "--delete-data" ]]; then rm -rf "${project_folder:?}/data"; fi

echo "Menhir was uninstalled. You can now delete the folder $project_folder"
if [[ -d "$project_folder/data" ]]; then
  echo "Your maps and places are still there, in the data folder."
fi
