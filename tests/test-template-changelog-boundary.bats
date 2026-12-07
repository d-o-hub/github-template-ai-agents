#!/usr/bin/env bats

# ADR-047: root CHANGELOG.md is the adopting product's placeholder. Template
# release history lives in .template/CHANGELOG-TEMPLATE.md, so no workflow may
# generate, stage, or merge changes into the root changelog.

@test "release drafter only drafts GitHub releases" {
    grep -q "draft-release:" .github/workflows/release-drafter.yml
    grep -q "release-drafter/release-drafter@" .github/workflows/release-drafter.yml
    ! grep -q "update-changelog" .github/workflows/release-drafter.yml
}

@test "workflows do not generate the root CHANGELOG.md" {
    ! grep -rnE '(conventional-changelog|git add[^#]*CHANGELOG\.md|--subject[^#]*CHANGELOG\.md)' \
        .github/workflows
}

@test "root CHANGELOG.md stays a consumer placeholder" {
    grep -qF "This file is the **adopting product's** changelog" CHANGELOG.md
    ! grep -q "All notable changes to this template" CHANGELOG.md
    grep -q "# Changelog (Template)" .template/CHANGELOG-TEMPLATE.md
}
