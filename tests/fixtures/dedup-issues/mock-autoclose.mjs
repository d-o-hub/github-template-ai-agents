#!/usr/bin/env node
// In-memory GitHub REST mock for the `dedup-issues.yml` auto-close step.
//
// Usage: node mock-autoclose.mjs <extracted-script.js> <scenario.json>
//
// The scenario describes issue state, reactions, comments, label events and
// failure injection; the harness runs the workflow's github-script body against
// that state and prints the closures, comments and logs it produced as JSON.
import { readFileSync } from 'node:fs';

const [scriptPath, scenarioPath] = process.argv.slice(2);
const scenario = JSON.parse(readFileSync(scenarioPath, 'utf8'));

if (scenario.now) {
  const fixed = new Date(scenario.now).getTime();
  Date.now = () => fixed;
}

function expand(list) {
  const out = [];
  for (const entry of list ?? []) {
    if (entry && typeof entry.repeat === 'number') {
      for (let i = 0; i < entry.repeat; i += 1) out.push(structuredClone(entry.item));
    } else {
      out.push(entry);
    }
  }
  return out;
}

function expandMap(source) {
  return Object.fromEntries(
    Object.entries(source ?? {}).map(([key, list]) => [key, expand(list)]),
  );
}

const state = {
  issues: expand(scenario.issues),
  reactions: expandMap(scenario.reactions),
  comments: expandMap(scenario.comments),
  events: expandMap(scenario.events),
  noticeReactions: expandMap(scenario.noticeReactions),
  closed: [],
  posted: [],
};

function pageOf(items, args) {
  const perPage = args?.per_page ?? 100;
  const page = args?.page ?? 1;
  return items.slice((page - 1) * perPage, page * perPage);
}

function maybeFail(name, args) {
  const threshold = scenario.failOnPage?.[name];
  const page = args?.page ?? 1;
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
    return (issue.labels ?? []).some((label) => labelName(label) === args.labels);
  });
}

function issueFor(args) {
  const issue = state.issues.find((entry) => entry.number === args.issue_number);
  const override = scenario.getOverrides?.[args.issue_number];
  return { ...issue, ...override };
}

const logs = [];
console.log = (...parts) => logs.push(parts.join(' '));

globalThis.context = { repo: { owner: 'octo', repo: 'demo' } };
globalThis.github = {
  rest: {
    issues: {
      listForRepo: async (args) => {
        maybeFail('listForRepo', args);
        return { data: pageOf(issuesForRepo(args), args) };
      },
      listComments: async (args) => {
        maybeFail('listComments', args);
        return { data: pageOf(state.comments[args.issue_number] ?? [], args) };
      },
      listEvents: async (args) => {
        maybeFail('listEvents', args);
        return { data: pageOf(state.events[args.issue_number] ?? [], args) };
      },
      get: async (args) => ({ data: issueFor(args) }),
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
        return { data: pageOf(state.reactions[args.issue_number] ?? [], args) };
      },
      listForIssueComment: async (args) => {
        maybeFail('listForIssueComment', args);
        return { data: pageOf(state.noticeReactions[args.comment_id] ?? [], args) };
      },
    },
  },
};

const script = readFileSync(scriptPath, 'utf8');
let failure = null;
try {
  // The executed text is a workflow script from this repository, not user input.
  await eval(`(async () => {\n${script}\n})()`); // NOSONAR
} catch (error) {
  failure = error.message;
}

const result = {
  closed: state.closed.map((entry) => entry.issue_number),
  posted: state.posted.map((entry) => entry.issue_number),
  logs,
  failure,
};
process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
