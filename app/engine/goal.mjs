// Use the original Pi Goal state machine. Only the presentation and persistence
// are specific to OpenCodex. Both the CLI controller and MCP use this module.
import fs from "node:fs";
import path from "node:path";
import { moduleURL } from "./pi.mjs";
const goal = await import(moduleURL("pi-codex-goal/src/state.ts"));
const file = process.argv[3];
function mutate({ op, objective, status, reason, budget, tokens, seconds }) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const lock = file + ".lock";
  let fd;
  for (let n = 0; n < 100; n++) {
    try {
      fd = fs.openSync(lock, "wx");
      break;
    } catch (e) {
      if (e.code !== "EEXIST") throw e;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
    }
  }
  if (fd === undefined) throw Error("Goal is busy");
  try {
    let g = fs.existsSync(file)
      ? JSON.parse(fs.readFileSync(file, "utf8"))
      : null;
    let r;
    if (op === "get") return { ok: true, goal: g };
    if (op === "clear") {
      fs.rmSync(file, { force: true });
      return { ok: true, goal: null };
    }
    if (op === "create") r = goal.createGoal(g, objective, budget ?? null, 1);
    else if (op === "replace")
      r = goal.createGoal(null, objective, budget ?? null, 1);
    else if (op === "status") r = goal.updateGoalStatus(g, status, reason);
    else if (op === "usage" && g) {
      const fresh = goal.applyUsage(
        { ...g, status: "active" },
        tokens,
        seconds,
      );
      if (g.status !== "active") fresh.goal.status = g.status;
      r = { ok: true, goal: fresh.goal };
    } else throw Error("Invalid operation");
    if (r.ok) {
      const tmp = file + "." + process.pid + ".new";
      fs.writeFileSync(tmp, JSON.stringify(r.goal));
      fs.renameSync(tmp, file);
    }
    return r;
  } finally {
    fs.closeSync(fd);
    fs.unlinkSync(lock);
  }
}
if (process.argv[2] === "control") {
  let input = "";
  for await (const chunk of process.stdin) input += chunk;
  process.stdout.write(JSON.stringify(mutate(JSON.parse(input))));
}
export default function (pi) {
  for (const [op, description, properties, required] of [
    ["get", "Read this conversation's objective, status and usage.", {}, []],
    [
      "create",
      "Create a persistent goal only on explicit request.",
      {
        objective: { type: "string" },
        token_budget: { type: "integer", minimum: 1 },
      },
      ["objective"],
    ],
    [
      "update",
      "After verifying the deliverables, mark a goal complete. For missing input use blocked with a reason. For named background work use waiting.",
      {
        status: { type: "string", enum: ["complete", "blocked", "waiting"] },
        reason: { type: "string" },
      },
      ["status"],
    ],
  ]) {
    pi.registerTool({
      name: op + "_goal",
      description,
      parameters: {
        type: "object",
        properties,
        required,
        additionalProperties: false,
      },
      execute: async (_, args) => {
        if (
          op === "update" &&
          !["complete", "blocked", "waiting"].includes(args.status)
        )
          throw Error("Invalid status");
        return mutate({
          op: op === "update" ? "status" : op,
          objective: args.objective,
          budget: args.token_budget,
          status: args.status,
          reason: args.reason,
        });
      },
    });
  }
}
