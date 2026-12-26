# Open VSX — namespace `tanishbhandari24`

Official Open VSX id:

**`tanishbhandari24.agenteval`**

```json
"publisher": "tanishbhandari24",
"name": "agenteval",
"displayName": "AGENTEVAL"
```

## Publish

```powershell
cd C:\Users\tanis\Desktop\PROJECTS\AgentEval\extension
npx @vscode/vsce package
$env:OVSX_PAT = "YOUR_TOKEN"
npx ovsx create-namespace tanishbhandari24   # skip if already exists
npx ovsx publish .\agenteval-0.5.0.vsix -p $env:OVSX_PAT
```

Listing: https://open-vsx.org/extension/tanishbhandari24/agenteval

## Optional: verified badge

Claim namespace ownership via:
https://github.com/EclipseFdn/open-vsx.org/issues/new?template=claim-namespace-ownership.yml
