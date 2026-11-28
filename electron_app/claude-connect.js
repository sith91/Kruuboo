// One-click "Connect to Claude" for Kruboo's Settings.
//
// Adds Kruboo's MCP connector to Claude Desktop's config file
// (claude_desktop_config.json), so non-technical users never edit JSON by hand.
// Claude Desktop reads the file when it starts, so the user restarts Claude once.

const fs = require('fs');
const os = require('os');
const path = require('path');

const SERVER_NAME = 'kruboo';
const DOWNLOAD_URL = 'https://claude.ai/download';

function claudeDir(platform = process.platform, env = process.env, home = os.homedir()) {
  if (platform === 'darwin') return path.join(home, 'Library', 'Application Support', 'Claude');
  if (platform === 'win32') return path.join(env.APPDATA || path.join(home, 'AppData', 'Roaming'), 'Claude');
  return path.join(env.XDG_CONFIG_HOME || path.join(home, '.config'), 'Claude');
}

function configPath(opts = {}) {
  return path.join(claudeDir(opts.platform, opts.env, opts.home), 'claude_desktop_config.json');
}

// Claude Desktop creates its folder on first launch; on macOS/Windows also look for the app itself.
function isClaudeInstalled(opts = {}) {
  const platform = opts.platform || process.platform;
  const env = opts.env || process.env;
  const candidates = [claudeDir(platform, env, opts.home || os.homedir())];
  if (platform === 'darwin') candidates.push('/Applications/Claude.app', path.join(opts.home || os.homedir(), 'Applications', 'Claude.app'));
  if (platform === 'win32' && env.LOCALAPPDATA) candidates.push(path.join(env.LOCALAPPDATA, 'AnthropicClaude'));
  return candidates.some((p) => fs.existsSync(p));
}

// The command Claude Desktop should run to start the connector.
function connectorEntry({ isPackaged, resourcesPath, appDir, platform = process.platform }) {
  if (isPackaged) {
    const exe = platform === 'win32' ? 'kruboo_mcp.exe' : 'kruboo_mcp';
    return { command: path.join(resourcesPath, 'kruboo_mcp', exe) };
  }
  // Running from source: needs Python with `pip install -r python_backend/requirements_mcp.txt`.
  return {
    command: platform === 'win32' ? 'python' : 'python3',
    args: [path.join(appDir, '..', 'python_backend', 'mcp_server.py')],
  };
}

function readConfig(file) {
  if (!fs.existsSync(file)) return {};
  const text = fs.readFileSync(file, 'utf8');
  if (!text.trim()) return {};
  const data = JSON.parse(text); // throws on a damaged file: never overwrite what we can't read
  if (typeof data !== 'object' || data === null || Array.isArray(data)) throw new Error('not a JSON object');
  return data;
}

function writeConfig(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const backup = file + '.before-kruboo.bak';
  if (fs.existsSync(file) && !fs.existsSync(backup)) fs.copyFileSync(file, backup);
  const tmp = file + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2) + '\n');
  fs.renameSync(tmp, file);
}

function sameEntry(a, b) {
  return !!a && a.command === b.command && JSON.stringify(a.args || []) === JSON.stringify(b.args || []);
}

// Returns { state, message } where state is one of:
// not_installed | connected | not_connected | outdated | unreadable
function getStatus(entryOpts, opts = {}) {
  const file = configPath(opts);
  if (!isClaudeInstalled(opts) && !fs.existsSync(file)) {
    return { state: 'not_installed', message: 'Claude Desktop isn\'t installed on this computer yet.', downloadUrl: DOWNLOAD_URL };
  }
  let config;
  try {
    config = readConfig(file);
  } catch (e) {
    return { state: 'unreadable', message: 'Claude\'s settings file couldn\'t be read, so Kruboo left it untouched.' };
  }
  const current = config.mcpServers && config.mcpServers[SERVER_NAME];
  if (!current) return { state: 'not_connected', message: 'Not connected yet.' };
  if (!sameEntry(current, connectorEntry(entryOpts))) {
    return { state: 'outdated', message: 'Connected to an older copy of Kruboo. Click Connect to update it.' };
  }
  return { state: 'connected', message: 'Connected. Claude can now talk through Kruboo.' };
}

function connect(entryOpts, opts = {}) {
  const status = getStatus(entryOpts, opts);
  if (status.state === 'not_installed' || status.state === 'unreadable') return { ok: false, ...status };
  const file = configPath(opts);
  const config = readConfig(file);
  config.mcpServers = { ...(config.mcpServers || {}), [SERVER_NAME]: connectorEntry(entryOpts) };
  writeConfig(file, config);
  return { ok: true, state: 'connected', message: 'Connected! Quit Claude completely and open it again to finish.' };
}

function disconnect(opts = {}) {
  const file = configPath(opts);
  let config;
  try {
    config = readConfig(file);
  } catch (e) {
    return { ok: false, state: 'unreadable', message: 'Claude\'s settings file couldn\'t be read, so Kruboo left it untouched.' };
  }
  if (config.mcpServers && config.mcpServers[SERVER_NAME]) {
    delete config.mcpServers[SERVER_NAME];
    writeConfig(file, config);
  }
  return { ok: true, state: 'not_connected', message: 'Disconnected. Restart Claude to finish.' };
}

module.exports = { configPath, isClaudeInstalled, connectorEntry, getStatus, connect, disconnect, DOWNLOAD_URL, SERVER_NAME };
