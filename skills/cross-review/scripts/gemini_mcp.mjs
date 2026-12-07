import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { isAbsolute, join } from 'node:path';

function parseArgs(argv) {
  const positional = [];
  let conversationId;
  let timeoutSec;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--conversation') {
      conversationId = argv[++i];
      if (!conversationId) throw new Error('Missing value for --conversation');
    } else if (arg === '--timeout') {
      const raw = argv[++i];
      timeoutSec = Number(raw);
      if (!Number.isInteger(timeoutSec) || timeoutSec < 30 || timeoutSec > 600) {
        throw new Error(`Invalid --timeout value: ${raw}`);
      }
    } else if (arg.startsWith('--')) {
      throw new Error(`Unknown flag: ${arg}`);
    } else {
      positional.push(arg);
    }
  }
  const [command, model, brief] = positional;
  if (command !== 'list_models' && (!['ask', 'converse'].includes(command) || !model || !brief || positional.length > 3)) {
    throw new Error('Usage: gemini_mcp.mjs list_models | (ask|converse) <model-id> <brief-file> [--conversation <id>] [--timeout <sec>]');
  }
  return { command, model, brief, conversationId, timeoutSec };
}

function getAntigravityConfig() {
  const runtimeCli = process.env.CODEX_APP_RUNTIME_CLI_PATH;
  let command = runtimeCli || 'codex';
  let configArgs = ['mcp', 'get', 'antigravity', '--json'];
  if (!runtimeCli && process.platform === 'win32') {
    const codexJs = join(process.env.APPDATA || '', 'npm', 'node_modules', '@openai', 'codex', 'bin', 'codex.js');
    if (existsSync(codexJs)) {
      command = process.execPath;
      configArgs = [codexJs, ...configArgs];
    } else {
      command = process.env.ComSpec || 'cmd.exe';
      configArgs = ['/d', '/s', '/c', 'codex mcp get antigravity --json'];
    }
  }
  try {
    return JSON.parse(execFileSync(command, configArgs, { encoding: 'utf8', timeout: 10_000 }));
  } catch {
    const fallbackEntry = join(homedir(), '.codex', 'mcp', 'antigravity', 'server.mjs');
    if (existsSync(fallbackEntry)) {
      return {
        enabled: true,
        tool_timeout_sec: 300,
        transport: { type: 'stdio', command: process.execPath, args: [fallbackEntry], env: null, env_vars: [], cwd: null },
      };
    }
    throw new Error('The configured local antigravity Node MCP server is unavailable.');
  }
}

async function main() {
  const { command: action, model, brief, conversationId, timeoutSec } = parseArgs(process.argv.slice(2));
  const { enabled, transport, tool_timeout_sec: configuredTimeout } = getAntigravityConfig();
  const entry = transport?.args?.[0];
  if (!enabled || transport?.type !== 'stdio' || !entry || !isAbsolute(entry)) {
    throw new Error('The configured local antigravity Node MCP server is unavailable.');
  }

  const sdk = createRequire(entry);
  const { Client } = sdk('@modelcontextprotocol/sdk/client/index.js');
  const { StdioClientTransport } = sdk('@modelcontextprotocol/sdk/client/stdio.js');
  const client = new Client({ name: 'cross-review', version: '1.0.0' });
  const forwarded = Object.fromEntries(
    (transport.env_vars ?? []).filter(name => process.env[name] !== undefined)
      .map(name => [name, process.env[name]]),
  );
  const mcp = new StdioClientTransport({
    command: transport.command,
    args: transport.args,
    cwd: transport.cwd ?? undefined,
    env: { ...forwarded, ...transport.env },
  });
  try {
    await client.connect(mcp, { timeout: 10_000 });
    const promptText = action === 'list_models' ? '' : readFileSync(brief, 'utf8').replace(/^\uFEFF/, '');
    const effectiveTimeoutSec = timeoutSec ?? configuredTimeout ?? 300;
    let toolName = action;
    let args = {};
    if (action === 'ask') {
      args = { model, prompt: promptText };
      if (conversationId) args.conversation_id = conversationId;
      if (timeoutSec) args.timeout_sec = timeoutSec;
    } else if (action === 'converse') {
      toolName = conversationId ? 'reply' : 'converse';
      args = { model, prompt: promptText };
      if (conversationId) args.conversation_id = conversationId;
      if (timeoutSec) args.timeout_sec = timeoutSec;
    }
    const result = await client.callTool(
      { name: toolName, arguments: args },
      undefined,
      { timeout: effectiveTimeoutSec * 1000 },
    );
    const response = result.content.filter(item => item.type === 'text').map(item => item.text).join('\n');
    if (result.isError || !response.trim()) {
      throw new Error(response || 'Antigravity returned an empty result.');
    }
    if (action === 'converse') {
      const parsed = JSON.parse(response);
      process.stdout.write(JSON.stringify(parsed) + '\n');
    } else {
      process.stdout.write(response + '\n');
    }
  } finally {
    await client.close();
  }
}

main().catch(error => {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
});
