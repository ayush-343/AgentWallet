/** Ready-to-paste ways to connect an agent. Both need a key from the Agent keys screen. */
export const MCP_CONFIG = `{
  "mcpServers": {
    "agentwallet": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/path/to/AgentWallet/services/api",
        "python", "-m", "app.mcp.server"
      ],
      "env": {
        "AGENTWALLET_API_URL": "http://localhost:8000",
        "AGENTWALLET_API_KEY": "YOUR_AGENT_KEY"
      }
    }
  }
}`;

export const PYTHON_AGENT = `import httpx

agent = httpx.Client(
    base_url="http://localhost:8000/api/v1",
    headers={"Authorization": "Bearer YOUR_AGENT_KEY"},
)
policy = agent.get("/policies/active").json()
run = agent.post("/agent/runs", json={
    "policy_id": policy["id"],
    "request": "Buy EC2 compute for tonight's build",
}).json()

if run["proposal_id"] is None:
    print("Nothing was proposed")
else:
    print(run["decision"], run["item_name"], run["amount_paise"] / 100)
    for reason in run["explanations"]:
        print("-", reason)`;
