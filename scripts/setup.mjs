import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const windows = process.platform === "win32";
const python = join(root, ".venv", windows ? "Scripts/python.exe" : "bin/python");

function run(command, args) {
  const result = spawnSync(command, args, { cwd: root, stdio: "inherit", windowsHide: true });
  if (result.error || result.status !== 0) {
    console.error(result.error?.message ?? `${command} exited with ${result.status}`);
    process.exit(result.status || 1);
  }
}

if (Number(process.versions.node.split(".")[0]) < 22) {
  throw new Error("SAK OS requires Node.js 22 or later.");
}
if (!process.env.npm_execpath) {
  throw new Error("Run this script with npm run setup.");
}

run(process.execPath, [process.env.npm_execpath, "ci"]);
if (!existsSync(python)) {
  run(windows ? "py" : "python3.12", windows ? ["-3.12", "-m", "venv", ".venv"] : ["-m", "venv", ".venv"]);
}
run(python, ["-m", "pip", "install", "-r", "requirements-dev.txt"]);
run(python, ["-m", "pip", "install", "-r", "requirements-ops.txt"]);
run(python, ["-m", "pip", "check"]);

const envFile = join(root, ".env");
if (!existsSync(envFile)) {
  const secret = () => randomBytes(32).toString("hex");
  writeFileSync(envFile, [
    "# Local fictional development only. Never commit this file.",
    "ENVIRONMENT=test",
    "ALLOW_TEST_AUTH=true",
    "HOST=127.0.0.1",
    "PORT=8000",
    "LOG_LEVEL=INFO",
    `SECRET_KEY=${secret()}`,
    `MCP_AUTH_TOKEN=${secret()}`,
    "DATABASE_URL=sqlite+aiosqlite:///./sak_os.db",
    "SEED_FIXTURES=true",
    "API_BASE_URL=http://127.0.0.1:8000",
    "# Canonical OAuth identifier; local protocol checks use the local bearer token.",
    "MCP_PUBLIC_URL=https://sakos-production.up.railway.app/mcp",
    "SUPABASE_URL=",
    "SUPABASE_PUBLISHABLE_KEY=",
    "SUPABASE_STAFF_MAPPING={}",
    "MCP_OAUTH_CLIENTS={}",
    "",
  ].join("\n"), { flag: "wx", mode: 0o600 });
  console.log("Created ignored .env with distinct random local credentials.");
} else {
  console.log("Preserved existing .env.");
}

run(process.execPath, [join(root, "node_modules/@playwright/test/cli.js"), "install", "chromium"]);
console.log("Setup complete. Start both servers with npm run dev:all.");
