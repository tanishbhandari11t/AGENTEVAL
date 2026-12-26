export interface DiscoveredAgent {
  name: string;
  adapter: string;
  entrypoint: string;
  framework: string;
  path: string;
  confidence: number;
  tools_hint: number;
  reason: string;
}

export class AgentEvalApi {
  constructor(private baseUrl: string) {}

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
    });
    const data = (await res.json()) as any;
    if (!res.ok) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return data as T;
  }

  health() {
    return this.request<{ ok: boolean }>("/health");
  }

  discover(root?: string) {
    const q = root ? `?root=${encodeURIComponent(root)}` : "";
    return this.request<{ agents: DiscoveredAgent[]; config_found: boolean }>(
      `/discover${q}`
    );
  }

  listRuns() {
    return this.request<{
      runs: Array<{
        run_id: string;
        agent_name: string;
        dataset: string;
        success_rate?: number;
      }>;
    }>("/runs");
  }

  getRun(runId: string) {
    return this.request<Record<string, unknown>>(`/runs/${runId}`);
  }

  autopsy(runId: string) {
    return this.request<Record<string, unknown>>(`/autopsy/${runId}`);
  }

  compare(baseline: string, candidate: string) {
    return this.request<Record<string, unknown>>("/compare", {
      method: "POST",
      body: JSON.stringify({ baseline, candidate }),
    });
  }

  init(root?: string) {
    return this.request<Record<string, unknown>>("/init", {
      method: "POST",
      body: JSON.stringify({ root }),
    });
  }

  run(body: {
    agent?: string;
    adapter?: string;
    dataset?: string;
    trials?: number;
    inject?: string;
    robustness?: string;
  }) {
    return this.request<Record<string, unknown>>("/run", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  listDatasets() {
    return this.request<{ datasets: Array<{ name: string; source: string; tasks?: number }> }>(
      "/datasets"
    );
  }

  createDataset(name: string) {
    return this.request<{ path: string; name: string }>("/datasets", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  }
}
