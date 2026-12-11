#!/usr/bin/env bash
set -euo pipefail

trim_line() {
  local line="$1"
  line="${line%$'\r'}"
  line="${line#"${line%%[![:space:]]*}"}"
  line="${line%"${line##*[![:space:]]}"}"
  printf '%s' "$line"
}

clone_extra_repos() {
  [[ -z "${INPUT_EXTRA_REPOS:-}" ]] && return 0
  mkdir -p ws/src

  while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
    line="$(trim_line "$raw_line")"
    [[ -z "$line" || "$line" == \#* ]] && continue

    if [[ "$line" == *@* ]]; then
      repo_spec="${line%@*}"
      branch="${line##*@}"
    else
      repo_spec="$line"
      branch="${ROS_DISTRO}-devel"
    fi
    repo_spec="${repo_spec%/}"

    if [[ "$repo_spec" == https://* ]]; then
      clone_url="$repo_spec"
    else
      clone_url="https://github.com/${repo_spec%.git}.git"
    fi

    dest="${repo_spec##*/}"
    dest="${dest%.git}"
    if [[ -z "$dest" || "$dest" == "." || "$dest" == ".." ]]; then
      echo "::error::Invalid repository specification: '${line}'"
      exit 1
    fi

    echo "Cloning ${clone_url} (branch: ${branch}) -> ws/src/${dest}"
    git clone --depth 1 --branch "$branch" "$clone_url" "ws/src/${dest}"
  done <<< "$INPUT_EXTRA_REPOS"
}

apply_colcon_ignore() {
  [[ -z "${INPUT_COLCON_IGNORE_PATHS:-}" ]] && return 0

  while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
    rel="$(trim_line "$raw_line")"
    [[ -z "$rel" || "$rel" == \#* ]] && continue

    if [[ "$rel" == /* || "$rel" == *".."* ]]; then
      echo "::error::colcon_ignore_paths entry must be a relative path under ws/src/: '${rel}'"
      exit 1
    fi

    target_path="ws/src/${rel}"
    if [[ ! -d "$target_path" ]]; then
      echo "::error::colcon_ignore_paths target directory not found: '${target_path}'"
      exit 1
    fi

    touch "${target_path}/COLCON_IGNORE"
    echo "Created ${target_path}/COLCON_IGNORE"
  done <<< "$INPUT_COLCON_IGNORE_PATHS"
}

install_dependencies() {
  apt-get update
  rosdep update --rosdistro "$ROS_DISTRO"

  rosdep_args=(--from-paths ws/src --ignore-src -y --rosdistro "$ROS_DISTRO")
  if [[ -n "${INPUT_ROSDEP_SKIP_KEYS:-}" ]]; then
    skip_keys=()
    while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
      line="$(trim_line "$raw_line")"
      [[ -z "$line" || "$line" == \#* ]] && continue
      read -r -a tokens <<< "$line"
      skip_keys+=("${tokens[@]}")
    done <<< "$INPUT_ROSDEP_SKIP_KEYS"

    for key in "${skip_keys[@]}"; do
      rosdep_args+=(--skip-keys "$key")
    done
    if [[ ${#skip_keys[@]} -gt 0 ]]; then
      echo "Skipping rosdep keys: ${skip_keys[*]}"
    fi
  fi

  rosdep install "${rosdep_args[@]}"
  dpkg -s python3-pytest >/dev/null 2>&1 || apt-get install -y --no-install-recommends python3-pytest

  if [[ -n "${INPUT_APT_PACKAGES:-}" ]]; then
    apt_pkgs=()
    while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
      line="$(trim_line "$raw_line")"
      [[ -z "$line" || "$line" == \#* ]] && continue
      read -r -a tokens <<< "$line"
      apt_pkgs+=("${tokens[@]}")
    done <<< "$INPUT_APT_PACKAGES"

    if [[ ${#apt_pkgs[@]} -gt 0 ]]; then
      echo "Installing apt packages: ${apt_pkgs[*]}"
      apt-get install -y --no-install-recommends "${apt_pkgs[@]}"
    fi
  fi

  if [[ -n "${INPUT_PIP_PACKAGES:-}" ]]; then
    pip_pkgs=()
    while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
      line="$(trim_line "$raw_line")"
      [[ -z "$line" || "$line" == \#* ]] && continue
      read -r -a tokens <<< "$line"
      pip_pkgs+=("${tokens[@]}")
    done <<< "$INPUT_PIP_PACKAGES"

    if [[ ${#pip_pkgs[@]} -gt 0 ]]; then
      dpkg -s python3-pip >/dev/null 2>&1 || apt-get install -y --no-install-recommends python3-pip
      pip_args=()
      [[ "${INPUT_PIP_NO_DEPS:-true}" == "true" ]] && pip_args+=(--no-deps)
      [[ "$ROS_DISTRO" == "jazzy" ]] && pip_args+=(--break-system-packages)
      echo "Installing pip packages: ${pip_pkgs[*]}"
      pip3 install --no-cache-dir "${pip_args[@]}" "${pip_pkgs[@]}"
    fi
  fi
}

case "${1:-all}" in
  extra-repos) clone_extra_repos ;;
  colcon-ignore) apply_colcon_ignore ;;
  deps) install_dependencies ;;
  all)
    clone_extra_repos
    apply_colcon_ignore
    install_dependencies
    ;;
  *)
    echo "::error::Unknown subcommand: ${1}"
    exit 1
    ;;
esac
