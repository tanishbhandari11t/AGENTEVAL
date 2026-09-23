import * as vscode from "vscode";
import { spawn } from "child_process";

let started = false;

export async function ensureServer(
  context: vscode.ExtensionContext,
  force = false
): Promise<void> {
  if (started && !force) {
    return;
  }
  const config = vscode.workspace.getConfiguration("agenteval");
  const python = config.get<string>("pythonPath") || "py";
  const cwd = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  const args =
    python === "py"
      ? ["-3", "-m", "agenteval", "serve", "--host", "127.0.0.1", "--port", "8765"]
      : ["-m", "agenteval", "serve", "--host", "127.0.0.1", "--port", "8765"];

  const child = spawn(python, args, {
    cwd,
    shell: true,
    detached: false,
  });
  context.subscriptions.push({
    dispose: () => {
      try {
        child.kill();
      } catch {
        /* ignore */
      }
    },
  });
  started = true;
  // brief wait for bind
  await new Promise((r) => setTimeout(r, 800));
}
