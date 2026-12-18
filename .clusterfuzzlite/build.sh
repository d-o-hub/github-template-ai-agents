#!/usr/bin/env bash
# Builds the standalone Atheris fuzz target for ClusterFuzzLite / OSS-Fuzz.
set -euo pipefail

readonly PROJECT_SRC="${SRC:?SRC must be set to the OSS-Fuzz source root}/project"
readonly OUT_DIR="${OUT:?OUT must be set to the OSS-Fuzz output directory}"
readonly WORK_DIR="${WORK:-/work}"

python3 -m pip install --no-cache-dir --only-binary=:all: --require-hashes \
  -r "${PROJECT_SRC}/fuzz/requirements.lock"

# Pure-Python targets need neither LD_PRELOAD nor sanitizer symbols, so package
# the fuzzer directly with PyInstaller and a minimal libFuzzer wrapper.
readonly PACKAGE_NAME="fuzz_skill_frontmatter.pkg"
pyinstaller \
  --distpath "${OUT_DIR}" \
  --workpath "${WORK_DIR}/fuzz_skill_frontmatter" \
  --specpath "${WORK_DIR}/fuzz_skill_frontmatter" \
  --onefile \
  --name "${PACKAGE_NAME}" \
  --paths "${PROJECT_SRC}/scripts/lib" \
  "${PROJECT_SRC}/fuzz/fuzz_skill_frontmatter.py"
chmod -x "${OUT_DIR}/${PACKAGE_NAME}"

cat > "${OUT_DIR}/fuzz_skill_frontmatter" <<WRAPPER
#!/bin/sh
# LLVMFuzzerTestOneInput for fuzzer detection.
this_dir=\$(dirname "\$0")
chmod +x "\$this_dir/${PACKAGE_NAME}"
exec "\$this_dir/${PACKAGE_NAME}" "\$@"
WRAPPER
chmod +x "${OUT_DIR}/fuzz_skill_frontmatter"

# Seed corpus distributed with the packaged fuzzer.
(
  cd "${PROJECT_SRC}/fuzz/corpus/skill_frontmatter"
  zip -qr "${OUT_DIR}/fuzz_skill_frontmatter_seed_corpus.zip" .
)
