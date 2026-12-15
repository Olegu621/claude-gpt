import { spawn } from "node:child_process";
const [cwd, cmd, ...args] = process.argv.slice(2);
const worker = spawn(cmd, args, { cwd, stdio: "inherit", windowsHide: true });
worker.on("error", () => process.exit(1));
worker.on("exit", (code) => process.exit(code ?? 1));
