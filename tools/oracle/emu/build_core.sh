#!/usr/bin/env bash
set -euo pipefail

source_dir=${1:?Pass the pinned Mupen64Plus-Next checkout}
revision=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from record import COMMIT; print(COMMIT)' "$(dirname "$0")")
if [[ $(git -C "$source_dir" rev-parse HEAD) != "$revision" ]] ||
   [[ -n $(git -C "$source_dir" status --porcelain --untracked-files=no) ]]; then
    printf 'Expected a clean checkout at %s\n' "$revision" >&2
    exit 1
fi

flags=(-C "$source_dir" platform=unix LLE=1 HAVE_THR_AL=1 WITH_DYNAREC=x86_64
       "GIT_VERSION=$revision"
       "CPUOPTS=-O3 -DNDEBUG -fsigned-char -fno-strict-aliasing -ffp-contract=off -fvisibility=hidden -fcommon")
make "${flags[@]}" clean
make "${flags[@]}" -j "${JOBS:-$(nproc)}"
