#!/usr/bin/env node
"use strict";

const { spawnSync } = require("node:child_process");
const { homedir } = require("node:os");
const { join } = require("node:path");

const installer = join(__dirname, "..", "install.py");
const python = process.platform === "win32"
  ? [[join(homedir(), ".cache", "codex-runtimes", "codex-primary-runtime",
           "dependencies", "python", "python.exe")], ["py", "-3"], ["python"], ["python3"]]
  : [["python3"], ["python"]];
const probe = "import sys; sys.exit(sys.version_info < (3, 11))";

for (const [command, ...args] of python) {
  args.push("-I", "-B");
  if (spawnSync(command, [...args, "-c", probe], { stdio: "ignore" }).status !== 0) continue;
  const result = spawnSync(command, [...args, installer, ...process.argv.slice(2)], { stdio: "inherit" });
  if (result.error) console.error(result.error.message);
  process.exit(result.status ?? 1);
}

console.error("GenStack installation requires Python 3.11 or newer. Install Python and retry.");
process.exit(1);
