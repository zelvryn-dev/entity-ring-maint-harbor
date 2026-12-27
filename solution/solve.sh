#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail

WORK="${HARBOR_WORKSPACE:-/workspace}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "${WORK}"
patch -p1 --forward < "${SCRIPT_DIR}/reference.patch"
echo "Applied reference.patch cleanly to ${WORK}/environment"
