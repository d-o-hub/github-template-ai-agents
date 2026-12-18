# Pinned digest for gcr.io/oss-fuzz-base/base-builder-python:v1
# (Python 3.11.13, verified 2026-12-17).
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:0a8320abad554f96ef9101c8bb4d084c64ce65102309a873567ce19a4bc2675f
COPY . $SRC/project
COPY .clusterfuzzlite/build.sh $SRC/build.sh
WORKDIR $SRC/project
