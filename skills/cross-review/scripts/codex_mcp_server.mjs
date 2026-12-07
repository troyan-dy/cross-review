import { execFile } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

function loadSdk() {
  const candidates = [
    import.meta.url,
    new URL('../antigravity/package.json', import.meta.url),
    join(homedir(), '.codex', 'mcp', 'antigravity', 'package.json'),
  ];
  for (const candidate of candidates) {
    try {
      const path = candidate instanceof URL ? fileURLToPath(candidate) : candidate;
      if (!existsSync(path)) continue;
      const req = createRequire(candidate);
      const { McpServer } = req('@modelcontextprotocol/sdk/server/mcp.js');
      const { StdioServerTransport } = req('@modelcontextprotocol/sdk/server/stdio.js');
      const { z } = req('zod');
      return { McpServer, StdioServerTransport, z };
    } catch {
      continue;
    }
  }
  throw new Error('Could not locate @modelcontextprotocol/sdk and zod.');
}

const { McpServer, StdioServerTransport, z } = loadSdk();

function resolveCodexCommand() {
  const runtimeCli = process.env.CODEX_APP_RUNTIME_CLI_PATH;
  if (runtimeCli && existsSync(runtimeCli)) {
    return { command: runtimeCli, prefixArgs: [] };
  }
  if (process.platform === 'win32') {
    const codexJs = join(
      process.env.APPDATA || '',
      'npm',
      'node_modules',
      '@openai',
      'codex',
      'bin',
      'codex.js',
    );
    if (existsSync(codexJs)) {
      return { command: process.execPath, prefixArgs: [codexJs] };
    }
  }
  return { command: 'codex', prefixArgs: [] };
}

function parseJsonl(stdout) {
  let threadId = null;
  let lastMessage = '';
  let usage = null;
  for (const line of stdout.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith('{')) continue;
    let event;
    try {
      event = JSON.parse(trimmed);
    } catch {
      continue;
    }
    if (event.type === 'thread.started' && typeof event.thread_id === 'string') {
      threadId = event.thread_id;
    } else if (
      event.type === 'item.completed'
      && event.item?.type === 'agent_message'
      && typeof event.item.text === 'string'
    ) {
      lastMessage = event.item.text;
    } else if (event.type === 'turn.completed' && event.usage) {
      usage = event.usage;
    }
  }
  return { threadId, lastMessage, usage };
}

function execCodexProcess(command, args, workdir, prompt, timeoutMs, signal) {
  return new Promise((resolve, reject) => {
    const child = execFile(
      command,
      args,
      { cwd: workdir, signal, timeout: timeoutMs, maxBuffer: 16 * 1024 * 1024, windowsHide: true },
      (error, stdout, stderr) => {
        resolve({ error, stdout: stdout || '', stderr: stderr || '' });
      },
    );
    child.on('error', reject);
    child.stdin?.on('error', () => {});
    child.stdin?.end(prompt, 'utf8');
  });
}

function detectLimitWarning(text) {
  const tail = text.slice(-2048).toLowerCase();
  const markers = ['usage limit', 'rate limit', 'quota', '429', 'too many requests'];
  return markers.find(marker => tail.includes(marker)) || null;
}

async function runCodex({ prompt, model, effort, cwd, threadId, timeoutSec, signal }) {
  const workdir = cwd || process.cwd();
  if (!existsSync(workdir) || !statSync(workdir).isDirectory()) {
    throw new Error(`Working directory does not exist: ${workdir}`);
  }
  const timeoutMs = Math.min(Math.max(Math.round(timeoutSec ?? 300), 30), 1800) * 1000;
  const { command, prefixArgs } = resolveCodexCommand();
  const configFlags = process.env.CROSS_REVIEW_CODEX_USER_CONFIG === '1' ? [] : ['--ignore-user-config'];
  const modelFlags = model ? ['-m', model] : [];
  const effortFlags = effort ? ['-c', `model_reasoning_effort="${effort}"`] : [];
  const execArgs = threadId
    ? [
      'exec', ...configFlags, 'resume', threadId,
      '-c', 'sandbox_mode="read-only"', '--skip-git-repo-check', '--json',
      ...modelFlags, ...effortFlags, '-',
    ]
    : [
      'exec', ...configFlags, '--sandbox', 'read-only',
      '--skip-git-repo-check', '--json', '-C', workdir,
      ...modelFlags, ...effortFlags, '-',
    ];

  const { error, stdout, stderr } = await execCodexProcess(
    command,
    [...prefixArgs, ...execArgs],
    workdir,
    prompt,
    timeoutMs,
    signal,
  );
  const parsed = parseJsonl(stdout);
  const resolvedThreadId = parsed.threadId || threadId || null;
  const response = parsed.lastMessage;

  if (error || !response.trim()) {
    const combined = `${stdout}\n${stderr}`;
    const limitMarker = detectLimitWarning(combined);
    const limitHint = limitMarker ? ` (limit marker: ${limitMarker})` : '';
    const detail = stderr.trim().slice(-1200) || stdout.trim().slice(-1200);
    const reason = error?.killed ? 'timeout' : (error?.code ?? error?.name ?? 'empty response');
    throw new Error(`Codex failed (${reason})${limitHint}: ${detail || 'no output'}`);
  }

  return {
    thread_id: resolvedThreadId,
    model: model ?? null,
    effort: effort ?? null,
    resumed: Boolean(threadId),
    response,
    usage: parsed.usage,
  };
}

const modelSchema = z.string().regex(/^[a-zA-Z0-9][a-zA-Z0-9.-]*$/).max(100).optional()
  .describe('Optional Codex model ID (e.g. gpt-6.2-astra)');
const effortSchema = z.enum(['low', 'medium', 'high', 'xhigh', 'max', 'ultra']).optional()
  .describe('Reasoning effort');
const cwdSchema = z.string().min(1).optional()
  .describe('Repository working directory');
const timeoutSchema = z.number().int().min(30).max(1800).optional()
  .describe('Turn timeout in seconds (30-1800)');

const server = new McpServer({ name: 'codex-dialogue', version: '1.0.0' }, {
  instructions: 'Stateful read-only Codex MCP server for multi-turn dialogues. Start with codex_start to get thread_id, then continue with codex_reply.',
});

server.registerTool('codex_start', {
  description: 'Start a new read-only stateful Codex session. Returns JSON with thread_id and response.',
  inputSchema: {
    prompt: z.string().min(1).max(200_000).describe('Initial prompt for Codex'),
    model: modelSchema,
    effort: effortSchema,
    cwd: cwdSchema,
    timeout_sec: timeoutSchema,
  },
}, async ({ prompt, model, effort, cwd, timeout_sec: timeoutSec }, { signal }) => {
  const res = await runCodex({ prompt, model, effort, cwd, timeoutSec, signal });
  return { content: [{ type: 'text', text: JSON.stringify(res) }] };
});

server.registerTool('codex_reply', {
  description: 'Continue an existing read-only stateful Codex session by thread_id. Returns JSON with thread_id and response.',
  inputSchema: {
    thread_id: z.string().min(1).max(128).describe('Existing Codex thread_id to resume'),
    prompt: z.string().min(1).max(200_000).describe('Follow-up prompt for Codex'),
    model: modelSchema,
    effort: effortSchema,
    cwd: cwdSchema,
    timeout_sec: timeoutSchema,
  },
}, async ({ thread_id: threadId, prompt, model, effort, cwd, timeout_sec: timeoutSec }, { signal }) => {
  const res = await runCodex({ prompt, model, effort, cwd, threadId, timeoutSec, signal });
  return { content: [{ type: 'text', text: JSON.stringify(res) }] };
});

await server.connect(new StdioServerTransport());
