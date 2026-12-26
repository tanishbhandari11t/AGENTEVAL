import * as vscode from "vscode";
import { spawn } from "child_process";

let started = false;

function pythonLaunch(python: string, rest: string[]): { cmd: string; args: string[] } {
  if (python === "py") {
    return { cmd: "py", args: ["-3", ...rest] };
  }
  return { cmd: python, args: rest };
}

function runCapture(python: string, rest: string[], cwd?: string): Promise<{ code: number; out: string }> {
  const { cmd, args } = pythonLaunch(python, rest);
  return new Promise((resolve) => {
    const child = spawn(cmd, args, { cwd, shell: true });
    let out = "";
    child.stdout?.on("data", (chunk) => {
      out += String(chunk);
    });
    child.stderr?.on("data", (chunk) => {
      out += String(chunk);
    });
    child.on("close", (code) => resolve({ code: code ?? 1, out }));
    child.on("error", (err) => resolve({ code: 1, out: String(err) }));
  });
}

export async function engineReady(cwd?: string): Promise<boolean> {
  const python = vscode.workspace.getConfiguration("agenteval").get<string>("pythonPath") || "py";
  const result = await runCapture(python, ["-m", "agenteval", "version"], cwd);
  return result.code === 0 && result.out.toLowerCase().includes("agenteval");
}

function pipInstall(python: string, spec: string, cwd?: string): Promise<{ code: number; out: string }> {
  const quoted = spec.includes(" ") ? `"${spec}"` : spec;
  return runCapture(python, ["-m", "pip", "install", quoted], cwd);
}

export async function installEngine(): Promise<void> {
  const python = vscode.workspace.getConfiguration("agenteval").get<string>("pythonPath") || "py";
  const cwd = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  vscode.window.showInformationMessage("Installing the AGENTEVAL engine from PyPI…");
  const pypi = await pipInstall(python, "agenteval", cwd);
  if (pypi.code === 0 && (await engineReady(cwd))) {
    vscode.window.showInformationMessage("AGENTEVAL engine is ready.");
    return;
  }
  const git = await pipInstall(
    python,
    "agenteval @ git+https://github.com/tanishbhandari11t/AGENTEVAL.git",
    cwd
  );
  if (git.code === 0 && (await engineReady(cwd))) {
    vscode.window.showInformationMessage("AGENTEVAL engine is ready.");
    return;
  }
  vscode.window.showErrorMessage(
    `AGENTEVAL engine install failed. ${pypi.out || git.out}`.slice(0, 400)
  );
}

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

  if (!(await engineReady(cwd))) {
    const pick = await vscode.window.showWarningMessage(
      "AGENTEVAL Python engine is not installed.",
      "Install engine",
      "Cancel"
    );
    if (pick === "Install engine") {
      await installEngine();
    } else {
      return;
    }
  }

  const { cmd, args } = pythonLaunch(python, [
    "-m",
    "agenteval",
    "serve",
    "--host",
    "127.0.0.1",
    "--port",
    "8765",
  ]);

  const child = spawn(cmd, args, {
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
  await new Promise((r) => setTimeout(r, 800));
}
