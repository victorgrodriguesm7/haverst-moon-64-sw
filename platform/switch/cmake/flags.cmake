# Compiler flags for Harvest Moon 64 Switch and switch-sim builds.
# See docs/ANTI_DRIFT.md#compiler-discipline.
#
# Required on all game, patch, and runtime targets:
#   -fno-strict-aliasing
#   -ffp-contract=off
#
# Reproducibility: remap build/source prefixes so two clean builds in different
# directories produce identical debug info and __FILE__ strings.

set(HM64SW_REQUIRED_FLAGS
    -fno-strict-aliasing
    -ffp-contract=off
)

function(hm64sw_apply_repro_flags target_name worktree_dir repo_dir build_dir)
    target_compile_options(${target_name} PRIVATE
        ${HM64SW_REQUIRED_FLAGS}
        -ffile-prefix-map=${worktree_dir}=/src/worktree
        -ffile-prefix-map=${repo_dir}=/src/repo
        -ffile-prefix-map=${build_dir}=/src/build
        -fdebug-prefix-map=${worktree_dir}=/src/worktree
        -fdebug-prefix-map=${repo_dir}=/src/repo
        -fdebug-prefix-map=${build_dir}=/src/build
        -fmacro-prefix-map=${worktree_dir}=/src/worktree
        -fmacro-prefix-map=${repo_dir}=/src/repo
        -fmacro-prefix-map=${build_dir}=/src/build
    )
endfunction()
