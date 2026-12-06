import { defineConfig } from "@playwright/test";

const python = process.env.PATTERN_PYTHON || "python";
const home = ".e2e-home";
const port = 8790;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: `${python} -c "import shutil; shutil.rmtree('.e2e-home', ignore_errors=True)" && ${python} -m pattern --home ${home} init --demo && ${python} -m pattern --home ${home} serve --port ${port} --no-open --no-worker`,
    url: `http://127.0.0.1:${port}/api/ready`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
