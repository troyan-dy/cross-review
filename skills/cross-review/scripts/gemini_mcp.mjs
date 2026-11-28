import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { isAbsolute } from 'node:path';

async function main() {
  const [tool, model, brief] = process.argv.slice(2);
  if (tool !== 'list_models' && (tool !== 'ask' || !model || !brief)) {
    throw new Error('Usage: gemini_mcp.mjs list_models | ask <model-id> <brief-file>');
  }
  const codex = process.env.CODEX_APP_RUNTIME_CLI_PATH;
  const windowsShim = !codex && process.platform === 'win32';
  const command = windowsShim ? process.env.ComSpec || 'cmd.exe' : codex || 'codex';
  const configArgs = windowsShim
    ? ['/d', '/s', '/c', 'codex mcp get antigravity --json']
    : ['mcp', 'get', 'antigravity', '--json'];
  const { enabled, transport, tool_timeout_sec: timeout } = JSON.parse(execFileSync(
    command, configArgs, { encoding: 'utf8', timeout: 10_000 },
  ));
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
    const args = tool === 'ask' ? { model, prompt: readFileSync(brief, 'utf8').replace(/^\uFEFF/, '') } : {};
    const result = await client.callTool({ name: tool, arguments: args }, undefined, { timeout: (timeout ?? 110) * 1000 });
    const response = result.content.filter(item => item.type === 'text').map(item => item.text).join('\n');
    if (result.isError || !response.trim()) {
      throw new Error(response || 'Antigravity returned an empty result.');
    }
    process.stdout.write(response + '\n');
  } finally {
    await client.close();
  }
}

main().catch(error => {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
});
