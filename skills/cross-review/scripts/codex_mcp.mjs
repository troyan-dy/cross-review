import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

function parseArgs(argv) {
  const positional = [];
  let timeoutSec;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--timeout') {
      const raw = argv[++i];
      timeoutSec = Number(raw);
      if (!Number.isInteger(timeoutSec) || timeoutSec < 30 || timeoutSec > 1800) {
        throw new Error(`Invalid --timeout value: ${raw}`);
      }
    } else if (arg.startsWith('--')) {
      throw new Error(`Unknown flag: ${arg}`);
    } else {
      positional.push(arg);
    }
  }
  const mode = positional[0];
  if (mode === 'start' && positional.length === 5) {
    return {
      mode,
      threadId: undefined,
      model: positional[1],
      effort: positional[2],
      workdir: positional[3],
      brief: positional[4],
      timeoutSec,
    };
  }
  if (mode === 'reply' && positional.length === 6) {
    return {
      mode,
      threadId: positional[1],
      model: positional[2],
      effort: positional[3],
      workdir: positional[4],
      brief: positional[5],
      timeoutSec,
    };
  }
  throw new Error(
    'Usage: codex_mcp.mjs start <model-id> <effort> <workdir> <brief-file> [--timeout <sec>] | '
    + 'reply <thread-id> <model-id> <effort> <workdir> <brief-file> [--timeout <sec>]',
  );
}

function loadSdkClient() {
  const candidates = [
    import.meta.url,
    join(homedir(), '.codex', 'mcp', 'antigravity', 'package.json'),
  ];
  for (const candidate of candidates) {
    try {
      if (typeof candidate === 'string' && !existsSync(candidate)) continue;
      const req = createRequire(candidate);
      const { Client } = req('@modelcontextprotocol/sdk/client/index.js');
      const { StdioClientTransport } = req('@modelcontextprotocol/sdk/client/stdio.js');
      return { Client, StdioClientTransport };
    } catch {
      continue;
    }
  }
  throw new Error('Could not locate @modelcontextprotocol/sdk.');
}

function resolveServerEntry() {
  const candidates = [
    process.env.CROSS_REVIEW_CODEX_MCP_SERVER,
    fileURLToPath(new URL('./codex_mcp_server.mjs', import.meta.url)),
    join(homedir(), '.codex', 'mcp', 'codex-dialogue', 'server.mjs'),
  ];
  for (const candidate of candidates) {
    if (candidate && existsSync(candidate)) {
      return candidate;
    }
  }
  throw new Error('Codex dialogue MCP server not found.');
}

async function main() {
  const { mode, threadId, model, effort, workdir, brief, timeoutSec } = parseArgs(process.argv.slice(2));
  const serverEntry = resolveServerEntry();
  const promptText = readFileSync(brief, 'utf8').replace(/^\uFEFF/, '');
  const { Client, StdioClientTransport } = loadSdkClient();
  const client = new Client({ name: 'cross-review-codex', version: '1.0.0' });
  const mcp = new StdioClientTransport({
    command: process.execPath,
    args: [serverEntry],
  });

  try {
    await client.connect(mcp, { timeout: 10_000 });
    const toolName = mode === 'reply' ? 'codex_reply' : 'codex_start';
    const args = {
      prompt: promptText,
      model,
      effort,
      cwd: workdir,
    };
    if (mode === 'reply') args.thread_id = threadId;
    if (timeoutSec) args.timeout_sec = timeoutSec;

    const effectiveTimeoutSec = timeoutSec ?? 360;
    const result = await client.callTool(
      { name: toolName, arguments: args },
      undefined,
      { timeout: (effectiveTimeoutSec + 30) * 1000 },
    );
    const response = result.content.filter(item => item.type === 'text').map(item => item.text).join('\n');
    if (result.isError || !response.trim()) {
      throw new Error(response || 'Codex dialogue MCP returned an empty result.');
    }
    const parsed = JSON.parse(response);
    process.stdout.write(JSON.stringify(parsed) + '\n');
  } finally {
    await client.close();
  }
}

main().catch(error => {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
});
