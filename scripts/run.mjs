import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL("../", import.meta.url));
const windows = process.platform === "win32";
const venv = join(root, ".venv", windows ? "Scripts/python.exe" : "bin/python");
const python = existsSync(venv) ? venv : "python";
const children = new Set();
let stopping = false;

function stop(code) {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (!child.pid) continue;
    if (windows) {
      spawnSync("taskkill", ["/pid", String(child.pid), "/t", "/f"], {
        stdio: "ignore",
        windowsHide: true,
      });
    } else {
      try {
        process.kill(-child.pid, "SIGTERM");
      } catch (error) {
        if (error.code !== "ESRCH") console.error(error.message);
      }
    }
  }
  process.exitCode = code;
}

function start(command, args) {
  const child = spawn(command, args, {
    cwd: root,
    stdio: "inherit",
    detached: !windows,
    windowsHide: true,
  });
  children.add(child);
  child.on("error", (error) => {
    console.error(`${command}: ${error.message}. Run npm run setup first.`);
    stop(1);
  });
  child.on("exit", (code, signal) => {
    children.delete(child);
    stop(code ?? (signal ? 1 : 0));
  });
}

process.on("SIGINT", () => stop(130));
process.on("SIGTERM", () => stop(143));

const mode = process.argv[2];
if (mode === "python") {
  start(python, process.argv.slice(3));
} else if (mode === "dev") {
  if (!existsSync(join(root, ".env"))) {
    console.error("Local environment is missing. Run npm run setup first.");
    process.exitCode = 1;
  } else {
    console.log("SAK OS: http://localhost:3000 | API: http://127.0.0.1:8000/docs");
    console.log("Press Ctrl+C to stop both servers.");
    start(python, ["-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload", "--reload-dir", "apps"]);
    start(process.execPath, [
      "--max-http-header-size=65536",
      join(root, "node_modules/next/dist/bin/next"),
      "dev",
      "--hostname",
      "127.0.0.1",
      "--port",
      "3000",
    ]);
  }
} else {
  console.error("Usage: node scripts/run.mjs dev | python <arguments>");
  process.exitCode = 1;
}
