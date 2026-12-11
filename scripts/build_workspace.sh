#!/usr/bin/env bash
set -euo pipefail

set +u
source "/opt/ros/${ROS_DISTRO}/setup.bash"
set -u

cd ws

build_args=(--event-handlers console_direct+)
if [[ -n "${INPUT_PACKAGES_UP_TO:-}" ]]; then
  read -r -a pkgs <<< "$INPUT_PACKAGES_UP_TO"
  build_args+=(--packages-up-to "${pkgs[@]}")
fi
if [[ -n "${INPUT_PARALLEL_WORKERS:-}" ]]; then
  build_args+=(--parallel-workers "$INPUT_PARALLEL_WORKERS")
fi

echo "Running: colcon build ${build_args[*]}"
colcon build "${build_args[@]}"

if [[ -n "${INPUT_VERIFY_FILES:-}" ]]; then
  missing=0
  while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
    rel="${raw_line%$'\r'}"
    rel="${rel#"${rel%%[![:space:]]*}"}"
    rel="${rel%"${rel##*[![:space:]]}"}"
    [[ -z "$rel" || "$rel" == \#* ]] && continue

    if [[ "$rel" == /* || "$rel" == *".."* ]]; then
      echo "::error::verify_files entry must be a relative path under ws/: '${rel}'"
      missing=1
      continue
    fi

    if [[ ! -f "$rel" ]]; then
      echo "::error::Expected installed file not found: ws/${rel}"
      missing=1
    else
      echo "Verified: ws/${rel}"
    fi
  done <<< "$INPUT_VERIFY_FILES"

  if [[ "$missing" -ne 0 ]]; then
    exit 1
  fi
fi
