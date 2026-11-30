#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

printf "Verifying commitlint configuration syntax...\n"

# We don't have node_modules or a local commitlint setup easily testable
# without npm install, and we want to avoid environment changes, so we do:
# 1. A basic JS syntax check on the config file (node --check).
# 2. Consistency greps against AGENTS.md.
# 3. Verdict cases that load the real config in node and evaluate its
#    ignores/rules against representative messages (see below).

if command -v node >/dev/null; then
    node --check commitlint.config.cjs
    printf "✓ commitlint.config.cjs syntax OK\n"
else
    printf "node not found, skipping syntax check.\n"
fi

# Also check for consistency with AGENTS.md
AGENTS_MD="AGENTS.md"
CONFIG_FILE="commitlint.config.cjs"

check_consistency() {
    local key="$1"
    local value="$2"
    local name="$3"

    # Strict: require key and value on the same line (not just anywhere in file)
    if grep -q "${key}.*${value}" "$CONFIG_FILE"; then
        printf "✓ %s matches: %s\n" "$name" "$value"
    else
        if grep -q "$key" "$CONFIG_FILE"; then
            printf "✗ Error: %s key found but value '%s' not on same line\n" "$name" "$value" >&2
            grep "$key" "$CONFIG_FILE"
        else
            printf "✗ Error: %s key not found in %s\n" "$name" "$CONFIG_FILE" >&2
        fi
        exit 1
    fi
}


# Literal used for commitlint "disabled" rules ([0]); centralized to keep
# SonarCloud S1192 (duplicate string literal) below the threshold.
DISABLED_SET="\\[0\\]"

printf "Checking consistency with AGENTS.md...\n"
check_consistency "'header-max-length'" "150" "Header max length"
# body-max-length is intentionally disabled ([0]) because squash merges
# produce long commit bodies from PR descriptions. Enforced at PR level
# via lint-pr-title workflow body-length warning step.
check_consistency "'body-max-length'" "$DISABLED_SET" "Body max length (disabled)"
# body-max-line-length is intentionally disabled ([0]) because squash merge
# bodies from gh pr merge --squash naturally exceed 100 characters per line.
# The AGENTS.md "Wrap at 100 chars per line" is a recommendation, not enforced.
check_consistency "'body-max-line-length'" "$DISABLED_SET" "Body max line length (disabled)"
check_consistency "'footer-max-length'" "1000" "Footer max length"
# footer-max-line-length is intentionally disabled ([0]) because GitHub
# squash merges append the free-form PR body as the commit footer; markdown
# lines >100 chars are normal (2026-08-07 main Commit Lint failure on 8d673e1).
# Line length is enforced at PR level instead, same as body-max-line-length.
check_consistency "'footer-max-line-length'" "$DISABLED_SET" "Footer max line length (disabled)"
# subject-case is intentionally disabled ([0]) because identifiers like
# LESSON-017, SKILL.md, and technical references are valid commit subjects
check_consistency "'subject-case'" "$DISABLED_SET" "Subject case (disabled)"

printf "Checking dependabot commitlint exemption...\n"
if grep -q "ignores" "$CONFIG_FILE"; then
    if grep -q "Signed-off-by: dependabot\[bot\]" "$CONFIG_FILE"; then
        printf "✓ commitlint ignores rule exists for dependabot commits\n"
    else
        printf "✗ Error: ignores array exists but doesn't target dependabot commits\n" >&2
        exit 1
    fi
else
    printf "✗ Error: commitlint ignores rule missing for dependabot commits\n" >&2
    exit 1
fi

# Verdict cases: load the real config in node and evaluate its ignores and
# scope-empty rule against representative messages. Without a local
# commitlint install this exercises the actual config predicates; a missing
# or weakened rule makes the expected verdict flip and fails here.
printf "Checking commitlint verdicts on representative messages...\n"
if command -v node >/dev/null; then
    if node - <<'EOF'
const cfg = require('./commitlint.config.cjs');

const isIgnored = (msg) => (cfg.ignores || []).some((fn) => {
  try {
    return fn(msg);
  } catch {
    return false;
  }
});

// Minimal conventional-header reading: enough to derive the scope for the
// simple subjects below. Returns null when the header is not conventional
// (an emoji prefix never matches), '' for a present-but-empty scope.
const scopeOf = (header) => {
  const m = /^\w+(?:\(([^)]*)\))?!?:\s/.exec(header);
  if (m === null) return null;
  return m[1] === undefined ? '' : m[1];
};

const scopeRule = (cfg.rules && cfg.rules['scope-empty']) || [];
const scopeRequired = scopeRule[0] === 2 && scopeRule[1] === 'never';

const EMOJI = '\u{1F680}';
const cases = [
  // Human scopeless subject: must FAIL (scope-empty [2, 'never']).
  { name: "human scopeless 'fix: x' FAILS", msg: 'fix: x\n', want: 'FAIL' },
  // Human emoji prefix without bot markers: must FAIL (bot-only exemption).
  {
    name: 'human emoji prefix FAILS',
    msg: `${EMOJI} feat(scope): x\n`,
    want: 'FAIL',
  },
  // Human emoji + human co-author trailer: still no [bot] marker, must FAIL.
  {
    name: 'human emoji + human co-author FAILS',
    msg: `${EMOJI} feat(scope): x\n\nCo-authored-by: Bob <bob@example.com>\n`,
    want: 'FAIL',
  },
  // Bot-authored emoji (Co-authored-by trailer ending in [bot]): ignored, PASSes.
  {
    name: 'bot emoji via [bot] co-author PASSes',
    msg: `${EMOJI} feat(scope): x\n\nCo-authored-by: copilot[bot] <1067927+copilot@users.noreply.github.com>\n`,
    want: 'PASS',
  },
  // Bot-authored emoji (dependabot sign-off): ignored, PASSes.
  {
    name: 'bot emoji via dependabot sign-off PASSes',
    msg: `${EMOJI} chore(deps): x\n\nSigned-off-by: dependabot[bot] <support@github.com>\n`,
    want: 'PASS',
  },
  // Scoped human subject: must PASS.
  { name: "scoped human 'fix(ci): x' PASSes", msg: 'fix(ci): x\n', want: 'PASS' },
];

let bad = 0;
for (const c of cases) {
  const ignored = isIgnored(c.msg);
  const header = c.msg.split('\n')[0];
  const scope = scopeOf(header);
  let verdict = 'PASS';
  if (!ignored) {
    if (scope === null) verdict = 'FAIL';
    else if (scope === '' && scopeRequired) verdict = 'FAIL';
  }
  const ok = verdict === c.want;
  console.log(`${ok ? '  ✓' : '  ✗'} ${c.name}: got ${verdict}`);
  if (!ok) bad += 1;
}
// Skip-marker rule (plugin): the rule must exist and confine markers to the
// subject. Body-prose markers silently skip CI validation of the commit,
// which is why they fail even when the rest of the message is conventional.
const markerRuleEntry = (cfg.plugins || [])
  .flatMap((p) => Object.entries(p.rules || {}))
  .find(([name]) => name === 'skip-marker-confined-to-subject');
if (!markerRuleEntry) {
  console.log('  ✗ skip-marker-confined-to-subject rule missing from config');
  process.exit(1);
}
const markerRule = markerRuleEntry[1];
const markerRuleConfigured =
  (cfg.rules && cfg.rules['skip-marker-confined-to-subject'] || [])[0] === 2;
const markerCases = [
  {
    name: 'body-prose marker FAILS',
    msg: 'fix(ci): t\n\nmentions [skip ci] in prose\n',
    want: 'FAIL',
  },
  {
    name: 'backticked body marker FAILS (brackets still match)',
    msg: 'fix(ci): t\n\nthe bots used to say `[skip ci]`\n',
    want: 'FAIL',
  },
  {
    name: 'subject-line marker PASSes (artifact-commit pattern)',
    msg: 'ci: update artifacts [skip ci]\n\nbody prose\n',
    want: 'PASS',
  },
  {
    name: 'clean body PASSes',
    msg: 'fix(ci): t\n\nbody prose without markers\n',
    want: 'PASS',
  },
];
if (!markerRuleConfigured) {
  console.log('  ✗ skip-marker-confined-to-subject not configured at level 2');
  bad += 1;
}
for (const c of markerCases) {
  const [ok] = markerRule({ raw: c.msg });
  const verdict = ok ? 'PASS' : 'FAIL';
  const good = verdict === c.want;
  console.log(`  ${good ? '✓' : '✗'} ${c.name}: got ${verdict}`);
  if (!good) bad += 1;
}

process.exit(bad > 0 ? 1 : 0);
EOF
    then
        printf "✓ commitlint verdict cases pass\n"
    else
        printf "✗ Error: commitlint verdict cases failed\n" >&2
        exit 1
    fi
else
    printf "node not found, skipping verdict cases.\n"
fi

exit 0
