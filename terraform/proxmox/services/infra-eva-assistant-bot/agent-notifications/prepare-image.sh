#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
SHA=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || { echo 'image build requires a clean worktree' >&2; exit 2; }
test "${1:-}" = --commit && test "${2:-}" = "$SHA" || { echo 'usage: prepare-image.sh --commit CURRENT_HEAD_SHA' >&2; exit 2; }
IMAGE="eva-backend:sha-$SHA"
docker build -t "$IMAGE" terraform/proxmox/services/infra-eva-assistant-bot/compose/api
printf 'EVA_BACKEND_IMAGE=%s\n' "$IMAGE"
docker image inspect -f 'IMAGE_ID={{.Id}}' "$IMAGE"
