#!/usr/bin/env node
// In-memory GraphQL mock for PR review-thread logic.
//
// Usage: node mock-graphql.js <extracted-script.js> <scenario.json>
//
// Runs the github-script body of `auto-merge-non-deps.yml` or
// `auto-resolve-comments.yml` against scenario state and prints, as JSON, every
// mutation the script performed plus its logs. Review threads and their
// comments are paginated with `pageSize` so multi-page cases are exercised.
const fs = require('fs');

const [scriptPath, scenarioPath] = process.argv.slice(2);
const scenario = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'));
const pageSize = scenario.pageSize || 100;

function expand(list) {
  const out = [];
  for (const entry of list || []) {
    if (entry && typeof entry.repeat === 'number') {
      for (let i = 0; i < entry.repeat; i += 1) {
        out.push(JSON.parse(JSON.stringify(entry.item).replace(/\{i\}/g, String(i + 1))));
      }
    } else {
      out.push(entry);
    }
  }
  return out;
}

const threads = expand(scenario.threads).map((thread) => ({
  ...thread,
  comments: expand(thread.comments),
}));

function pageOf(items, after) {
  const offset = after ? Number(after) : 0;
  const nodes = items.slice(offset, offset + pageSize);
  const next = offset + nodes.length;
  const hasNextPage = next < items.length;
  return {
    nodes,
    pageInfo: { hasNextPage, endCursor: hasNextPage ? String(next) : null },
  };
}

function pageIndex(after) {
  return (after ? Number(after) : 0) / pageSize + 1;
}

const state = { enabled: [], disabled: [], resolved: [], comments: [], failures: [] };

function pullRequestNode() {
  const pr = scenario.pullRequest || {};
  return {
    id: pr.id || 'PR_1',
    state: pr.state || 'OPEN',
    isDraft: Boolean(pr.isDraft),
    labels: { nodes: (pr.labels || []).map((name) => ({ name })) },
    autoMergeRequest: pr.autoMergeRequest || null,
  };
}

async function graphql(query, variables) {
  const text = query.replace(/\s+/g, ' ').trim();
  const args = variables || {};

  if (text.includes('reviewThreads')) {
    const requested = pageIndex(args.after);
    if (scenario.failThreadsPage && requested >= scenario.failThreadsPage) {
      throw new Error(`reviewThreads page ${requested} unavailable`);
    }
    const connection = pageOf(threads, args.after);
    return {
      repository: {
        pullRequest: {
          reviewThreads: {
            pageInfo: connection.pageInfo,
            nodes: connection.nodes.map((thread) => {
              const comments = pageOf(thread.comments, null);
              return {
                id: thread.id,
                isResolved: Boolean(thread.isResolved),
                isOutdated: Boolean(thread.isOutdated),
                path: thread.path || null,
                line: thread.line || null,
                comments: {
                  pageInfo: comments.pageInfo,
                  nodes: comments.nodes.map((author) => ({ author })),
                },
              };
            }),
          },
        },
      },
    };
  }

  if (text.includes('PullRequestReviewThread')) {
    const thread = threads.find((entry) => entry.id === args.threadId);
    if (!thread) return { node: null };
    const requested = pageIndex(args.after);
    const limit = (scenario.failCommentPage || {})[thread.id];
    if (typeof limit === 'number' && requested >= limit) {
      throw new Error(`comments for ${thread.id} page ${requested} unavailable`);
    }
    if ((scenario.missingCommentNode || []).includes(thread.id) && args.after) {
      return { node: null };
    }
    const comments = pageOf(thread.comments, args.after);
    return {
      node: {
        comments: {
          pageInfo: comments.pageInfo,
          nodes: comments.nodes.map((author) => ({ author })),
        },
      },
    };
  }

  if (text.includes('disablePullRequestAutoMerge')) {
    state.disabled.push(args.prId);
    return { disablePullRequestAutoMerge: { pullRequest: { autoMergeRequest: null } } };
  }

  if (text.includes('enablePullRequestAutoMerge')) {
    state.enabled.push(args.prId);
    return { enablePullRequestAutoMerge: { pullRequest: { autoMergeRequest: { enabledAt: 'now' } } } };
  }

  if (text.includes('resolveReviewThread')) {
    state.resolved.push(args.threadId);
    return { resolveReviewThread: { thread: { id: args.threadId } } };
  }

  if (text.includes('addComment')) {
    state.comments.push(args.body);
    return { addComment: { comment: { id: 'C_1' } } };
  }

  if (text.includes('pullRequest(number: $number)')) {
    return { repository: { pullRequest: pullRequestNode() } };
  }

  throw new Error(`unexpected GraphQL document: ${text}`);
}

const logs = [];
console.log = (...parts) => logs.push(parts.join(' '));
global.core = {
  setFailed: (message) => state.failures.push(String(message)),
  warning: (message) => logs.push(String(message)),
};
global.context = {
  repo: { owner: 'octo', repo: 'demo' },
  payload: { pull_request: { number: scenario.prNumber || 42 } },
};
global.github = { graphql };

async function main() {
  const script = fs.readFileSync(scriptPath, 'utf8');
  let failure = null;
  try {
    // eslint-disable-next-line no-eval
    await eval(`(async () => {\n${script}\n})()`);
  } catch (error) {
    failure = error.message;
  }
  const result = {
    enabled: state.enabled,
    disabled: state.disabled,
    resolved: state.resolved,
    comments: state.comments.length,
    failures: state.failures,
    logs,
    failure,
  };
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
}

main();
