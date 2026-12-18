# Pinned digest for gcr.io/oss-fuzz-base/base-builder-python:v1
# (Python 3.11.13, verified 2026-12-17).
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:0a8320abad554f96ef9101c8bb4d084c64ce65102309a873567ce19a4bc2675f
# Explicit allowlist: copy only what build.sh needs from the repository context.
# ClusterFuzzLite expects the base-builder image to run build.sh as root
# (compile switches users via BUILD_UID when configured), so the Dockerfile
# intentionally does not set USER.
COPY fuzz/fuzz_skill_frontmatter.py $SRC/project/fuzz/fuzz_skill_frontmatter.py
COPY fuzz/requirements.lock $SRC/project/fuzz/requirements.lock
COPY fuzz/corpus/skill_frontmatter/malformed.md $SRC/project/fuzz/corpus/skill_frontmatter/malformed.md
COPY fuzz/corpus/skill_frontmatter/valid-skill.md $SRC/project/fuzz/corpus/skill_frontmatter/valid-skill.md
COPY scripts/lib/skill_frontmatter.py $SRC/project/scripts/lib/skill_frontmatter.py
COPY .clusterfuzzlite/build.sh $SRC/build.sh
WORKDIR $SRC/project
