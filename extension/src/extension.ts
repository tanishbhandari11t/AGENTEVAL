import * as vscode from "vscode";
import { AgentEvalApi } from "./api";
import { SidebarProvider } from "./sidebar";
import { ensureServer, installEngine } from "./server";

let api: AgentEvalApi;

export async function activate(context: vscode.ExtensionContext) {
  const config = vscode.workspace.getConfiguration("agenteval");
  api = new AgentEvalApi(config.get<string>("apiUrl") || "http://127.0.0.1:8765");

  if (config.get<boolean>("autoServe") !== false) {
    await ensureServer(context);
  }

  const sidebar = new SidebarProvider(context.extensionUri, api);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("agenteval.sidebar", sidebar)
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.discover", async () => {
      const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
      const result = await api.discover(root);
      const picks = result.agents.map((a) => ({
        label: a.name,
        description: `${a.adapter} · ${a.entrypoint}`,
        agent: a,
      }));
      if (!picks.length) {
        vscode.window.showWarningMessage("AGENTEVAL: no agents detected.");
        return;
      }
      const chosen = await vscode.window.showQuickPick(picks, {
        title: "Connect an agent",
      });
      if (chosen) {
        sidebar.setAgent(chosen.agent);
        vscode.window.showInformationMessage(
          `AGENTEVAL connected: ${chosen.agent.entrypoint}`
        );
      }
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.run", async () => {
      await sidebar.runEvaluation();
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.compare", async () => {
      const runs = await api.listRuns();
      if (runs.runs.length < 2) {
        vscode.window.showWarningMessage("Need at least two runs to compare.");
        return;
      }
      const labels = runs.runs.map((r) => ({
        label: r.run_id,
        description: `${r.agent_name} · ${((r.success_rate || 0) * 100).toFixed(1)}%`,
      }));
      const baseline = await vscode.window.showQuickPick(labels, {
        title: "Baseline run",
      });
      const candidate = await vscode.window.showQuickPick(labels, {
        title: "Candidate run",
      });
      if (!baseline || !candidate) return;
      const report = await api.compare(baseline.label, candidate.label);
      const doc = await vscode.workspace.openTextDocument({
        language: "json",
        content: JSON.stringify(report, null, 2),
      });
      await vscode.window.showTextDocument(doc, { preview: true });
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.autopsy", async () => {
      const runs = await api.listRuns();
      const pick = await vscode.window.showQuickPick(
        runs.runs.map((r) => ({
          label: r.run_id,
          description: r.agent_name,
        })),
        { title: "Autopsy which run?" }
      );
      if (!pick) return;
      const report = await api.autopsy(pick.label);
      const doc = await vscode.workspace.openTextDocument({
        language: "json",
        content: JSON.stringify(report, null, 2),
      });
      await vscode.window.showTextDocument(doc, { preview: true });
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.init", async () => {
      const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
      await api.init(root);
      vscode.window.showInformationMessage("Wrote .agenteval/config.yaml");
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.serve", async () => {
      await ensureServer(context, true);
      vscode.window.showInformationMessage("AGENTEVAL API started.");
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.installEngine", async () => {
      await installEngine();
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.newDataset", async () => {
      const name = await vscode.window.showInputBox({
        title: "Custom dataset name",
        placeHolder: "my-agent-tasks",
      });
      if (!name) return;
      const created = await api.createDataset(name);
      vscode.window.showInformationMessage(`Created dataset ${created.name}`);
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("agenteval.evaluateCurrent", async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) return;
      const file = editor.document.uri.fsPath;
      const relative = vscode.workspace.asRelativePath(file).replace(/\\/g, "/");
      const module = relative.replace(/\.py$/, "").replace(/\//g, ".");
      const text = editor.document.getText();
      const match =
        text.match(/\nagent\s*=/) || text.match(/class\s+(\w+Agent)\b/);
      const attr = text.includes("\nagent =") || text.includes("agent=")
        ? "agent"
        : match && match[1]
          ? match[1]
          : "agent";
      sidebar.setAgent({
        name: attr,
        adapter: "python",
        entrypoint: `${module}:${attr}`,
        framework: "python",
        path: relative,
        confidence: 0.8,
        tools_hint: 0,
        reason: "current editor file",
      });
      await sidebar.runEvaluation();
    })
  );
}

export function deactivate() {}
