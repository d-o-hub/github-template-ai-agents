---
name: web-search-researcher
version: "0.2.10"
category: tool
description: Research topics using web search to find accurate, current information. Use this skill when you need modern information, official documentation, best practices, or technical solutions beyond training data — even if they just say "look this up" or "search for how to do X". Not for do-web-doc-resolver, agent-browser.
license: MIT
---

# Web Search Research

Find accurate, relevant information from web sources.

## When to Use

- Modern information not in training data
- Official documentation for APIs/libraries
- Best practices and recommendations
- Technical solutions
- Technology comparisons

## Date Context

**CRITICAL**: Check `<env>` for current date.
- Include current year in searches
- Evaluate freshness (12-18 months = recent)

## Core Process

### 1. Analyze Query

Identify key terms, source types, search angles.

### 2. Strategic Searches

- Start broad, refine
- Multiple variations
- Site-specific searches

### 3. Fetch Content

- WebFetch promising results
- Prioritize official docs
- Note publication dates

### 4. Synthesize

- Organize by relevance
- Include quotes with links
- Note gaps/conflicts

## Search Quick Reference

- Start broad, then narrow; include the current year for fast-moving topics
- Quote exact phrases, exclude terms, and use `site:` / `after:` operators
- Prefer official docs, maintainers, and recent experts; skip AI farms and aggregators
- Time-box rounds (broad, then targeted, then synthesize); most questions resolve by round 2

See [references/guide.md](references/guide.md) for complete strategies, source
priority, depth levels, workflow, examples, and troubleshooting.

## Output Format

```markdown
## Summary
[2-3 sentences]

## Findings

### [Source 1]
**Source**: [Link]
**Key Info**:
- Quote/finding

### [Source 2]
**Source**: [Link]
**Key Info**:
- Finding

## Resources
- [Link] - Description

## Gaps
[What not found]
```

## Quality Guidelines

- **Accuracy**: Quote with links
- **Relevance**: Focus on query
- **Currency**: Note dates, prefer recent
- **Authority**: Official first
- **Transparency**: Note gaps/conflicts

## See Also

- `do-web-doc-resolver` — Resolve web URLs to markdown
- `agent-browser` — Browser automation

## Rationalizations

| Rationalization | Reality |
|-----------------|---------|
| "The first search result is probably correct." | Top results are often SEO-optimized content farms, not authoritative sources — always cross-reference. |
| "I don't need to check the date — the info is probably still valid." | Technical information becomes outdated quickly; stale API docs or deprecated patterns cause real bugs. |

## Red Flags

- [ ] Stopping at the first search result without cross-referencing
- [ ] Omitting date checks — using outdated information as current fact
- [ ] Relying on AI-generated aggregator content instead of official documentation

## References

- `references/guide.md` - Complete guide with strategies, rounds, operators, depth levels, workflow, and examples

## Voice & Context

- **Default**: `professional` + `blog`
- **Reference**: `voice-profiles` skill for definitions and auto-detection.
