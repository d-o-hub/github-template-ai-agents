#!/usr/bin/env bash

# File-hash cache for linters to skip unchanged files.
# Stored in .git/lint-cache/

# Ensure REPO_ROOT is set
if [[ -z "${REPO_ROOT:-}" ]]; then
    REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fi

# Define CACHE_DIR - relative to .git
# We use git rev-parse to find the real .git dir (handles worktrees/submodules)
if command -v git &> /dev/null && git -C "$REPO_ROOT" rev-parse --git-dir &> /dev/null; then
    GIT_DIR=$(git -C "$REPO_ROOT" rev-parse --git-dir)
    # If GIT_DIR is relative, make it absolute relative to REPO_ROOT
    if [[ "$GIT_DIR" != /* ]]; then
        GIT_DIR="$REPO_ROOT/$GIT_DIR"
    fi
    CACHE_DIR="$GIT_DIR/lint-cache"
else
    # Fallback if not in a git repo (unlikely for a pre-commit hook)
    CACHE_DIR="$REPO_ROOT/.lint-cache"
fi

mkdir -p -- "$CACHE_DIR"

# Global associative array for config hash caching (Bash 4+)
# This avoids re-hashing the same config file hundreds of times
if ((BASH_VERSINFO[0] >= 4)); then
    declare -A _CONFIG_HASH_CACHE
    _LINT_CACHE_HAS_ASSOC=true
else
    _LINT_CACHE_HAS_ASSOC=false
fi

# Helper for portable sha256
_get_hash_internal() {
    local file="$1"
    if [[ ! -f "$file" ]]; then
        printf "none\n"
        return
    fi
    # Optimization: Use internal Bash variables if we can avoid external tools
    # but for content hashing, external tool is safer.
    if command -v sha256sum &> /dev/null; then
        local res
        res=$(sha256sum -- "$file")
        printf "%s\n" "${res%% *}"
    elif command -v shasum &> /dev/null; then
        local res
        res=$(shasum -a 256 -- "$file")
        printf "%s\n" "${res%% *}"
    else
        # Fallback to just timestamp + size if no shasum tool
        # Security: Use -- to prevent option injection
        # shellcheck disable=SC2012
        ls -l -- "$file" | awk '{print $5 "_" $6 "_" $7 "_" $8}'
    fi
}

lint_if_changed() {
    local file="$1"
    local tool_id="$2"
    local config_file="$3"
    shift 3
    # The remaining arguments are the command to run

    # Performance optimization: Compute cache key early for timestamp fast-path
    # Replace characters that might be problematic in filenames
    # Use native Bash parameter expansion instead of tr subshell
    local safe_file="${file//[\/\. ]/_}"
    local cache_key="$CACHE_DIR/${tool_id}_${safe_file}"

    # Fast-path: Check if cache_key exists and is newer than the source file
    # This avoids expensive sha256sum calls for unchanged files (~3.5ms vs ~0.01ms per call)
    # Accepted window: the mtime comparison is trusted without verifying the
    # content hash on this path, so a file rewritten with an mtime <= the cache
    # entry's mtime (same-second edit, timestamp restored from an archive) is
    # wrongly treated as unchanged and not re-linted until the next content
    # change. Accepted because the cache is local-only (.git/lint-cache/,
    # never shared or committed): a stale hit suppresses at most one local
    # run, and any edit that does move mtime forward re-verifies by hash.
    if [[ -f "$cache_key" ]] && [[ "$cache_key" -nt "$file" ]]; then
        local skip=1
        if [[ -n "$config_file" ]]; then
            local real_config=""
            if [[ -f "$config_file" ]]; then
                real_config="$config_file"
            elif [[ -f "$REPO_ROOT/$config_file" ]]; then
                real_config="$REPO_ROOT/$config_file"
            fi

            # If config file is newer than our cache, we cannot skip
            if [[ -n "$real_config" ]] && [[ ! "$cache_key" -nt "$real_config" ]]; then
                skip=0
            fi
        fi
        [[ $skip -eq 1 ]] && return 0
    fi

    # Compute hashes
    local file_hash
    file_hash=$(_get_hash_internal "$file")

    local config_hash="none"
    if [[ -n "$config_file" ]]; then
        # Check if config_file is in memory cache
        # Using associative array lookup directly for robustness with keys containing dots
        local cached_val=""
        if [[ "$_LINT_CACHE_HAS_ASSOC" == "true" ]]; then
            cached_val="${_CONFIG_HASH_CACHE["$config_file"]-}"
        fi
        if [[ -n "$cached_val" ]]; then
            config_hash="$cached_val"
        else
            # Check if config_file is absolute or relative to REPO_ROOT
            local real_config=""
            if [[ -f "$config_file" ]]; then
                real_config="$config_file"
            elif [[ -f "$REPO_ROOT/$config_file" ]]; then
                real_config="$REPO_ROOT/$config_file"
            fi

            if [[ -n "$real_config" ]]; then
                config_hash=$(_get_hash_internal "$real_config")
                if [[ "$_LINT_CACHE_HAS_ASSOC" == "true" ]]; then
                    _CONFIG_HASH_CACHE["$config_file"]="$config_hash"
                fi
            fi
        fi
    fi

    local cache_value="${file_hash}:${config_hash}"

    # Check cache (secondary check against content hash for robustness)
    # Performance optimization: Use read instead of cat subshell
    if [[ -f "$cache_key" ]]; then
        local cached_content
        read -r cached_content < "$cache_key" || true
        if [[ "$cached_content" == "$cache_value" ]]; then
            return 0  # Unchanged, skip
        fi
    fi

    # Run the command
    if "$@"; then
        printf "%s\n" "$cache_value" > "$cache_key"
        return 0
    else
        # If it failed, we don't update the cache, so it runs again next time
        # Also remove existing cache entry to be safe
        rm -f -- "$cache_key"
        return 1
    fi
}

lint_batch_if_changed() {
    local tmp_file_list="$1"
    local tool_id="$2"
    local config_file="$3"
    shift 3
    # The remaining arguments are the command to run via xargs

    if [[ ! -s "$tmp_file_list" ]]; then
        return 0
    fi

    # Try resolving config file hash early
    local config_hash="none"
    local real_config=""
    if [[ -n "$config_file" ]]; then
        if [[ -f "$config_file" ]]; then
            real_config="$config_file"
        elif [[ -f "$REPO_ROOT/$config_file" ]]; then
            real_config="$REPO_ROOT/$config_file"
        fi

        if [[ -n "$real_config" ]]; then
            local cached_val=""
            if [[ "$_LINT_CACHE_HAS_ASSOC" == "true" ]]; then
                cached_val="${_CONFIG_HASH_CACHE["$config_file"]-}"
            fi
            if [[ -n "$cached_val" ]]; then
                config_hash="$cached_val"
            else
                config_hash=$(_get_hash_internal "$real_config")
                if [[ "$_LINT_CACHE_HAS_ASSOC" == "true" ]]; then
                    _CONFIG_HASH_CACHE["$config_file"]="$config_hash"
                fi
            fi
        fi
    fi

    local tmp_misses
    tmp_misses=$(mktemp)

    local -a keys_to_cache=()
    local -a vals_to_cache=()

    while IFS= read -r -d '' file; do
        [[ -n "$file" ]] || continue

        local safe_file="${file//[\/\. ]/_}"
        local cache_key="$CACHE_DIR/${tool_id}_${safe_file}"

        # Fast-path cache hit check
        # Accepted window: same as lint_if_changed above - the -nt mtime test
        # skips the content-hash verification, so a rewrite with mtime <= the
        # cache entry's mtime is missed for one local run. The cache is
        # local-only (.git/lint-cache/), never shared or committed.
        local skip=0
        if [[ -f "$cache_key" ]] && [[ "$cache_key" -nt "$file" ]]; then
            skip=1
            if [[ -n "$real_config" ]] && [[ ! "$cache_key" -nt "$real_config" ]]; then
                skip=0
            fi
        fi

        if [[ $skip -eq 1 ]]; then
            continue
        fi

        # Compute hash for robust check
        local file_hash
        file_hash=$(_get_hash_internal "$file")
        local cache_value="${file_hash}:${config_hash}"

        if [[ -f "$cache_key" ]]; then
            local cached_content
            read -r cached_content < "$cache_key" || true
            if [[ "$cached_content" == "$cache_value" ]]; then
                continue # Unchanged, skip
            fi
        fi

        # We have a miss
        printf "%s\0" "$file" >> "$tmp_misses"
        # We need to save the cache_value mapped to the file securely
        keys_to_cache+=("$cache_key")
        vals_to_cache+=("$cache_value")
    done < "$tmp_file_list"

    if [[ ! -s "$tmp_misses" ]]; then
        rm -f -- "$tmp_misses"
        return 0
    fi

    if xargs -0 "$@" < "$tmp_misses"; then
        # Success, update cache for all processed files
        local i
        for ((i=0; i<${#keys_to_cache[@]}; i++)); do
            local c_key="${keys_to_cache[i]}"
            local c_val="${vals_to_cache[i]}"
            printf "%s\n" "$c_val" > "$c_key"
        done
        rm -f -- "$tmp_misses"
        return 0
    else
        # Failed, do not update cache
        rm -f -- "$tmp_misses"
        return 1
    fi
}
