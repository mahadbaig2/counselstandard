import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { existsSync } from "node:fs";

const databasePath = join(
  tmpdir(),
  `counsel-standard-ui-${process.pid}-${Date.now()}.db`,
);
const localPython = join(
  process.cwd(),
  ".venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const python = existsSync(localPython) ? `"${localPython}"` : "python";

export default defineConfig({
  testDir: "./tests/ui",
  fullyParallel: false,
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: "http://127.0.0.1:3100",
    browserName: "chromium",
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
    },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `${python} -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8100`,
      url: "http://127.0.0.1:8100/health",
      env: {
        PYTHON_DOTENV_DISABLED: "1",
        AGENT_CONTROL_ENABLED: "true",
        ENVIRONMENT: "test",
        ALLOW_TEST_AUTH: "true",
        SEED_FIXTURES: "true",
        DATABASE_URL: `sqlite+aiosqlite:///${databasePath}`,
        SECRET_KEY: "fictional_ui_test_secret_not_for_deployment",
        MCP_AUTH_TOKEN: "fictional_ui_test_token_not_for_deployment",
      },
      reuseExistingServer: false,
    },
    {
      command:
        "node node_modules/next/dist/bin/next dev --hostname 127.0.0.1 --port 3100",
      url: "http://127.0.0.1:3100",
      env: {
        API_BASE_URL: "http://127.0.0.1:8100",
        NEXT_DIST_DIR: ".next-ui-test",
        NEXT_PUBLIC_LEGACY_PILOT_ENABLED: "true",
      },
      reuseExistingServer: false,
    },
  ],
});
