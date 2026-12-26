import * as vscode from "vscode";
import { AgentEvalApi, DiscoveredAgent } from "./api";

export class SidebarProvider implements vscode.WebviewViewProvider {
  private view?: vscode.WebviewView;
  private agent?: DiscoveredAgent;
  private lastRun?: Record<string, unknown>;

  constructor(
    private readonly extensionUri: vscode.Uri,
    private readonly api: AgentEvalApi
  ) {}

  setAgent(agent: DiscoveredAgent) {
    this.agent = agent;
    this.postState();
  }

  resolveWebviewView(
    webviewView: vscode.WebviewView,
    _context: vscode.WebviewViewResolveContext,
    _token: vscode.CancellationToken
  ) {
    this.view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [this.extensionUri],
    };
    webviewView.webview.html = this.html();
    webviewView.webview.onDidReceiveMessage(async (msg) => {
      try {
        if (msg.type === "discover") {
          await vscode.commands.executeCommand("agenteval.discover");
        }
        if (msg.type === "run") {
          await this.runEvaluation();
        }
        if (msg.type === "init") {
          await vscode.commands.executeCommand("agenteval.init");
        }
        if (msg.type === "autopsy" && this.lastRun?.run_id) {
          const report = await this.api.autopsy(String(this.lastRun.run_id));
          const doc = await vscode.workspace.openTextDocument({
            language: "json",
            content: JSON.stringify(report, null, 2),
          });
          await vscode.window.showTextDocument(doc, { preview: true });
        }
        if (msg.type === "openRun" && this.lastRun) {
          const doc = await vscode.workspace.openTextDocument({
            language: "json",
            content: JSON.stringify(this.lastRun, null, 2),
          });
          await vscode.window.showTextDocument(doc, { preview: true });
        }
      } catch (err) {
        vscode.window.showErrorMessage(
          `AGENTEVAL: ${err instanceof Error ? err.message : String(err)}`
        );
      }
    });
    this.postState();
  }

  async runEvaluation() {
    await vscode.window.withProgress(
      {
        location: vscode.ProgressLocation.Notification,
        title: "AGENTEVAL running evaluation…",
        cancellable: false,
      },
      async () => {
        let datasetNames = ["agenteval-100", "sample", "tool_use", "rag", "coding"];
        try {
          const listed = await this.api.listDatasets();
          const names = listed.datasets.map((item) => item.name).filter(Boolean);
          if (names.length) datasetNames = names;
        } catch {
          /* keep builtins if the API is not up yet */
        }
        const dataset =
          (await vscode.window.showQuickPick(datasetNames, { title: "Dataset" })) ||
          "agenteval-100";
        const mode =
          (await vscode.window.showQuickPick(
            [
              { label: "Normal", inject: "", robustness: "" },
              { label: "Fault injection (tool error)", inject: "error", robustness: "" },
              { label: "Robustness (paraphrase + noise)", inject: "", robustness: "paraphrase,noise" },
            ],
            { title: "Evaluation mode" }
          )) || { label: "Normal", inject: "", robustness: "" };
        const body: {
          agent?: string;
          adapter?: string;
          dataset?: string;
          trials?: number;
          inject?: string;
          robustness?: string;
        } = {
          dataset,
          trials: 1,
        };
        if (mode.inject) body.inject = mode.inject;
        if (mode.robustness) body.robustness = mode.robustness;
        if (this.agent) {
          body.agent = this.agent.entrypoint;
          body.adapter = this.agent.adapter;
        }
        this.lastRun = await this.api.run(body);
        this.postState();
        vscode.window.showInformationMessage(
          `AGENTEVAL done: ${(((this.lastRun.metrics as any)?.success_rate || 0) * 100).toFixed(1)}% success`
        );
      }
    );
  }

  private postState() {
    const metrics = (this.lastRun?.metrics || {}) as Record<string, number>;
    this.view?.webview.postMessage({
      type: "state",
      agent: this.agent || null,
      runId: this.lastRun?.run_id || null,
      metrics: {
        success: metrics.success_rate,
        tool: metrics.tool_accuracy,
        trajectory: metrics.trajectory,
        groundedness: metrics.groundedness,
        latency: metrics.avg_latency_s,
        cost: metrics.avg_cost,
        failures: metrics.failures,
      },
      patterns: metrics.failure_patterns || {},
    });
  }

  private html(): string {
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  body {
    font-family: var(--vscode-font-family);
    color: var(--vscode-foreground);
    padding: 12px;
    margin: 0;
  }
  h1 { font-size: 13px; letter-spacing: 0.08em; margin: 0 0 12px; }
  .card {
    border: 1px solid var(--vscode-widget-border, #333);
    padding: 10px;
    margin-bottom: 12px;
  }
  .muted { opacity: 0.7; font-size: 12px; }
  button {
    width: 100%;
    margin: 4px 0;
    padding: 8px;
    background: var(--vscode-button-background);
    color: var(--vscode-button-foreground);
    border: none;
    cursor: pointer;
  }
  button.secondary {
    background: transparent;
    border: 1px solid var(--vscode-button-background);
    color: var(--vscode-foreground);
  }
  .row { display: flex; justify-content: space-between; font-size: 12px; margin: 4px 0; }
  .metric { font-weight: 600; }
</style>
</head>
<body>
  <h1>AGENTEVAL</h1>
  <div class="card">
    <div class="muted">AGENT</div>
    <div id="agent">No agent connected</div>
  </div>
  <div class="card">
    <div class="muted">BENCHMARK</div>
    <div>AgentEval-100 / custom / inject</div>
  </div>
  <button id="discover">Connect Agent</button>
  <button id="run">Run Evaluation</button>
  <button class="secondary" id="init">Init Config</button>
  <div class="card" id="results" style="display:none">
    <div class="muted">LAST RUN <span id="runId"></span></div>
    <div class="row"><span>Success</span><span class="metric" id="mSuccess">—</span></div>
    <div class="row"><span>Tool Accuracy</span><span class="metric" id="mTool">—</span></div>
    <div class="row"><span>Trajectory</span><span class="metric" id="mTraj">—</span></div>
    <div class="row"><span>Groundedness</span><span class="metric" id="mGround">—</span></div>
    <div class="row"><span>Avg Latency</span><span class="metric" id="mLat">—</span></div>
    <div class="row"><span>Cost</span><span class="metric" id="mCost">—</span></div>
    <button class="secondary" id="open">Open Full Results</button>
    <button class="secondary" id="autopsy">Failure Autopsy</button>
  </div>
<script>
  const vscode = acquireVsCodeApi();
  const $ = (id) => document.getElementById(id);
  $('discover').onclick = () => vscode.postMessage({ type: 'discover' });
  $('run').onclick = () => vscode.postMessage({ type: 'run' });
  $('init').onclick = () => vscode.postMessage({ type: 'init' });
  $('open').onclick = () => vscode.postMessage({ type: 'openRun' });
  $('autopsy').onclick = () => vscode.postMessage({ type: 'autopsy' });
  window.addEventListener('message', (event) => {
    const msg = event.data;
    if (msg.type !== 'state') return;
    if (msg.agent) {
      $('agent').textContent = msg.agent.name + ' · ' + msg.agent.entrypoint;
    }
    if (msg.runId) {
      $('results').style.display = 'block';
      $('runId').textContent = msg.runId;
      const pct = (v) => v == null ? '—' : (v * 100).toFixed(1) + '%';
      $('mSuccess').textContent = pct(msg.metrics.success);
      $('mTool').textContent = pct(msg.metrics.tool);
      $('mTraj').textContent = pct(msg.metrics.trajectory);
      $('mGround').textContent = pct(msg.metrics.groundedness);
      $('mLat').textContent = msg.metrics.latency == null ? '—' : msg.metrics.latency.toFixed(2) + 's';
      $('mCost').textContent = msg.metrics.cost == null ? '—' : '$' + msg.metrics.cost.toFixed(4);
    }
  });
</script>
</body>
</html>`;
  }
}
