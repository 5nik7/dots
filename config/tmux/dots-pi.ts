// A passive Pi extension. Send only session identity, lifecycle enums, Plan
// flags and active agent IDs. Never forward event objects or UI text.
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { realpathSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

type Flags = { enabled?: boolean; awaitingAction?: boolean; interactionMode?: string };
type Agent = { id?: string; status?: string };

function deliver(script: string, body: string): Promise<void> {
  return new Promise((resolve) => {
    const child = spawn("python3", ["-B", script, "pi"], {
      stdio: ["pipe", "ignore", "ignore"], timeout: 3000,
    });
    child.on("error", () => resolve());
    child.on("close", () => resolve());
    child.stdin.on("error", () => {});
    child.stdin.end(body);
  });
}

export default function dots(pi: ExtensionAPI) {
  if (!process.env.TMUX || !process.env.TMUX_PANE) return;
  const script = join(dirname(realpathSync(fileURLToPath(import.meta.url))), "harness_events.py");
  let session = "", turn = "", lastState = "";
  let busy = false, success = false, chooserSeen = false, readyAtStart = false;
  let prompt = "", leaf: string | null = null;
  let plan = false, ready = false;
  let agents = new Set<string>();
  let pending = Promise.resolve();
  let timer: ReturnType<typeof setInterval> | undefined;
  let settle: ReturnType<typeof setTimeout> | undefined;
  let removeReply: (() => void) | undefined;
  const unsubscribe: (() => void)[] = [];
  const questionnaires = new Set<string>();

  function flags(ctx: ExtensionContext) {
    // Inspect only the plugin's two booleans and interaction mode. Stop at
    // the last visited branch position and never traverse message bodies.
    const manager = ctx.sessionManager;
    const next = manager.getLeafId();
    let id = next;
    if (next === leaf) return;
    for (let i = 0; id && i < 4096; i++) {
      if (id === leaf) { leaf = next; return; }
      const entry = manager.getEntry(id);
      if (!entry) break;
      if (entry.type === "custom" && entry.customType === "plan-mode-state") {
        const state = entry.data as Flags | undefined;
        plan = state?.enabled === true;
        ready = plan && state?.awaitingAction === true && state.interactionMode !== "discussion";
        leaf = next;
        return;
      }
      id = entry.parentId;
    }
    leaf = next;
    plan = ready = false;
  }

  function publish(event: string) {
    if (!session) return;
    const values = [...agents].sort().slice(0, 256);
    const state = JSON.stringify([plan, values]);
    if (event === "update" && state === lastState) return;
    lastState = state;
    const body = JSON.stringify({ event, session_id: session, prompt_id: turn,
      mode: "tui", pid: process.pid, plan, agents: values });
    // A single ordered chain keeps fast dialogs and session changes ordered.
    pending = pending.then(() => deliver(script, body)).catch(() => {});
  }

  function resync() {
    removeReply?.();
    const requestId = randomUUID();
    const channel = "subagents:rpc:list:reply:" + requestId;
    removeReply = pi.events.on(channel, (result) => {
      removeReply?.();
      removeReply = undefined;
      const reply = result as { success?: boolean; data?: { agents?: Agent[] } };
      const list = reply?.data?.agents;
      if (!reply?.success || !Array.isArray(list)) return;
      agents = new Set(list.filter(a => a?.status === "running" && typeof a.id === "string").map(a => a.id!));
      publish("update");
    });
    pi.events.emit("subagents:rpc:list", { requestId });
  }

  pi.on("session_start", (_event, ctx) => {
    if (ctx.mode !== "tui") return;
    session = ctx.sessionManager.getSessionId();
    flags(ctx);
    publish("session");
    for (const name of ["started", "completed", "failed"]) {
      unsubscribe.push(pi.events.on("subagents:" + name, (raw) => {
        const agent = raw as Agent;
        if (typeof agent?.id !== "string") return;
        if (name === "started" && agent.status === "running") agents.add(agent.id);
        else agents.delete(agent.id);
        publish("update");
      }));
    }
    let ticks = 0;
    timer = setInterval(() => {
      flags(ctx);
      publish("update");
      if (ticks++ % 10 === 0) resync();
    }, 1000);
    timer.unref();
  });
  pi.on("session_tree", (_event, ctx) => {
    if (!session) return;
    leaf = null;
    plan = ready = false;
    flags(ctx);
    publish("update");
  });
  pi.on("agent_start", (_event, ctx) => {
    if (!session) return;
    clearTimeout(settle);
    success = false;
    if (busy) return; // Retry or automatic continuation.
    flags(ctx);
    turn = randomUUID();
    readyAtStart = ready;
    chooserSeen = false;
    busy = true;
    publish("start");
  });
  pi.on("tool_execution_start", event => {
    if (session && event.toolName === "plan_mode_question") questionnaires.add(event.toolCallId);
  });
  pi.on("tool_execution_end", event => { questionnaires.delete(event.toolCallId); });
  pi.on("agent_before_settle", event => { success = event.outcome === "completed"; });

  // The Plan plugin can run its settled handler before or after this one.
  // While the menu is open its own handler may be waiting for a response.
  pi.on("ui_prompt_start", (event, ctx) => {
    if (!session || !busy || prompt) return;
    flags(ctx);
    if (ctx.isIdle()) {
      if (!success || !ready || readyAtStart || chooserSeen || event.kind !== "custom") return;
      chooserSeen = true;
      prompt = "ready";
    } else {
      if (event.kind === "custom" && !questionnaires.size) return;
      prompt = event.kind === "confirm" ? "permission" : "question";
    }
    publish(prompt);
  });
  pi.on("ui_prompt_end", (_event, ctx) => {
    if (!session || !prompt) return;
    flags(ctx);
    publish(prompt === "ready" ? "dismissed" : "answered");
    prompt = "";
  });
  pi.on("agent_settled", (event, ctx) => {
    if (!session || !busy) return;
    flags(ctx);
    const cancelled = event.aborted || !success;
    const finish = () => {
      busy = false;
      questionnaires.clear();
      if (!chooserSeen) publish(cancelled ? "interrupted" : "complete");
    };
    if (!cancelled && ready && !readyAtStart && !chooserSeen) {
      settle = setTimeout(finish, 400);
      settle.unref();
    } else {
      finish();
    }
  });
  pi.on("session_shutdown", async () => {
    if (!session) return;
    clearInterval(timer);
    clearTimeout(settle);
    removeReply?.();
    for (const off of unsubscribe.splice(0)) off();
    publish("end");
    session = turn = prompt = lastState = "";
    busy = success = plan = ready = false;
    leaf = null;
    questionnaires.clear();
    agents.clear();
    await pending;
  });
}
