# AWS Docs + Diagram Agent (Python)

## 1) Install prerequisites
- Python 3.9+
- AWS account with Bedrock access in your chosen region (e.g., us-east-1)
- Permissions: `bedrock:InvokeModel*` for the model you use
- Install the `uv` CLI (for `uvx`):
  - macOS/Linux (with pipx): `pipx install uv`
  - Or see: https://docs.astral.sh/uv/

## 2) Install Python deps
```bash
pip install -r requirements.txt
```

## 3) Install MCP servers (once)
```bash
uvx install awslabs.aws-documentation-mcp-server
uvx install awslabs.aws-diagram-mcp-server
```

## 4) Configure environment
Copy `.env.example` to `.env` (or export variables in your shell) and set:
- `BEDROCK_MODEL_ID` (default: Claude 3.5 Haiku)
- `AWS_REGION` and credentials (or set `AWS_PROFILE`)
- Optionally tweak `SYSTEM_PROMPT` and `USER_PROMPT`

## 5) Run
```bash
python aws_agent.py
```
You should see the agent call the docs tool and the diagram tool, then print a response.
If a diagram is generated, the tool will output the absolute path to the diagram file.

## Notes
- Make sure `uvx` is on your PATH.
- If your Bedrock region doesn't offer the selected model, pick another model ID.
- For least hallucinations, keep temperature around 0.2–0.4.
```

