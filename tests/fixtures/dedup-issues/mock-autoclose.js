#!/usr/bin/env node
// In-memory GitHub REST mock for the `dedup-issues.yml` auto-close step.
//
// Usage: node mock-autoclose.js <extracted-script.js> <scenario.json>
//
// The scenario describes issue state, reactions, comments, label events and
// failure injection; the harness runs the workflow's github-script body against
// that state and prints the closures, comments and logs it produced as JSON.
const fs = require('fs');

const [scriptPath, scenarioPath] = process.argv.slice(2);
const scenario = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'));

if (scenario.now) {
  const fixed = new Date(scenario.now).getTime();
  Date.now = () => fixed;
}

function expand(list) {
  const out = [];
  for (const entry of list || []) {
    if (entry && typeof entry.repeat === 'number') {
      for (let i = 0; i < entry.repeat; i += 1) out.push(entry.item);
    } else {
      out.push(entry);
    }
  }
  return out;
}

const state = {
  issues: expand(scenario.issues),
  reactions: Object.fromEntries(
    Object.entries(scenario.reactions || {}).map(([k, v]) => [k, expand(v)]),
  ),
  comments: Object.fromEntries(
    Object.entries(scenario.comments || {}).map(([k, v]) => [k, expand(v)]),
  ),
  events: Object.fromEntries(
    Object.entries(scenario.events || {}).map(([k, v]) => [k, expand(v)]),
  ),
  noticeReactions: Object.fromEntries(
    Object.entries(scenario.noticeReactions || {}).map(([k, v]) => [k, expand(v)]),
  ),
  closed: [],
  posted: [],
};

function pageOf(items, args) {
  const perPage = (args && args.per_page) || 100;
  const page = (args && args.page) || 1;
  return items.slice((page - 1) * perPage, page * perPage);
}

function maybeFail(name, args) {
  const threshold = (scenario.failOnPage || {})[name];
  const page = (args && args.page) || 1;
  if (typeof threshold === 'number' && page >= threshold) {
    throw new Error(`${name} pagination failed on page ${page}`);
  }
}

function labelName(label) {
  return typeof label === 'string' ? label : label.name;
}

function issuesForRepo(args) {
  return state.issues.filter((issue) => {
    if (!args.labels) return true;
    return (issue.labels || []).some((label) => labelName(label) === args.labels);
  });
}

const logs = [];
console.log = (...parts) => logs.push(parts.join(' '));

global.context = { repo: { owner: 'octo', repo: 'demo' } };
global.github = {
  rest: {
    issues: {
      listForRepo: async (args) => {
        maybeFail('listForRepo', args);
        return { data: pageOf(issuesForRepo(args), args) };
      },
      listComments: async (args) => {
        maybeFail('listComments', args);
        return { data: pageOf(state.comments[args.issue_number] || [], args) };
      },
      listEvents: async (args) => {
        maybeFail('listEvents', args);
        return { data: pageOf(state.events[args.issue_number] || [], args) };
      },
      get: async (args) => {
        const issue = state.issues.find((i) => i.number === args.issue_number);
        const override = (scenario.getOverrides || {})[args.issue_number];
        return { data: Object.assign({}, issue, override) };
      },
      createComment: async (args) => {
        state.posted.push(args);
        return { data: {} };
      },
      update: async (args) => {
        state.closed.push(args);
        return { data: {} };
      },
    },
    reactions: {
      listForIssue: async (args) => {
        maybeFail('listForIssue', args);
        return { data: pageOf(state.reactions[args.issue_number] || [], args) };
      },
      listForIssueComment: async (args) => {
        maybeFail('listForIssueComment', args);
        return { data: pageOf(state.noticeReactions[args.comment_id] || [], args) };
      },
    },
  },
};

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
    closed: state.closed.map((c) => c.issue_number),
    posted: state.posted.map((c) => c.issue_number),
    logs,
    failure,
  };
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
}

main();
