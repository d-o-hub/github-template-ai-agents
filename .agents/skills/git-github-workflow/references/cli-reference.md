# Git-GitHub Workflow CLI Reference

## Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--message, -m` | Commit message | auto-generated |
| `--merge-method` | merge/squash/rebase | squash |
| `--branch-name` | Custom branch name | auto-generated |
| `--rebase` / `--no-rebase` | Auto-rebase if behind | true |
| `--check-all-actions` | Monitor repo-wide Actions | true |
| `--fail-on-warning` | Treat warnings as errors | true |
| `--cleanup-branch` | Delete branch after merge | false |
| `--fix-issues` | Auto-fix issues | false |
| `--close-issues` | Close related issues on merge | false |
| `--strict-validation` | ALL checks must pass | true |
| `--skip-issue-check` | Skip GitHub issues check | false |
| `--skip-ci` | Skip CI verification (emergency) | false |
| `--post-merge-validate` | Validate after merge | true |
| `--auto-research` | Web research on failures | true |
| `--dry-run` | Simulate without executing | false |
| `--max-retries` | Max fix attempts | 3 |
| `--timeout` | Actions timeout (seconds) | 3600 |
| `--base-branch` | Target branch for PR | main |

## Error Codes

| Code | Meaning | Phase |
|------|---------|-------|
| 0 | Success | - |
| 1 | General error | - |
| 2 | Quality gate failed | PRE_COMMIT |
| 3 | Commit failed | COMMIT |
| 4 | GitHub issues blocking | ISSUES |
| 5 | PR creation failed | PR |
| 6 | Actions checks failed | MONITOR |
| 7 | Max retries / timeout | FIX |
| 8 | Merge failed | MERGE |
| 9 | Post-merge validation failed | VALIDATE |

## Configuration

```bash
GIT_GITHUB_WORKFLOW_TIMEOUT=3600
GIT_GITHUB_WORKFLOW_MAX_RETRIES=3
GIT_GITHUB_WORKFLOW_STRICT_VALIDATION=1
GIT_GITHUB_WORKFLOW_AUTO_RESEARCH=1
GIT_GITHUB_WORKFLOW_POST_MERGE_VALIDATE=1
GIT_GITHUB_WORKFLOW_CLOSE_ISSUES=0
GIT_GITHUB_WORKFLOW_MERGE_METHOD=squash
GIT_GITHUB_WORKFLOW_REBASE=1
GIT_GITHUB_WORKFLOW_FAIL_ON_WARNING=1
GIT_GITHUB_WORKFLOW_CHECK_ALL_ACTIONS=1
GIT_GITHUB_WORKFLOW_CLEANUP_BRANCH=0
```
