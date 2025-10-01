#!/usr/bin/env python3
"""
AWS Docs + Diagram Agent (Python)
- Connects to two MCP servers (AWS docs + AWS diagram)
- Uses an LLM on Amazon Bedrock (Claude 3.5 Haiku by default)
- Runs a single prompt and prints results

Prereqs:
  1) Python 3.9+
  2) `uv` CLI available on PATH (for `uvx` runner)
  3) AWS creds that can invoke Bedrock (bedrock:InvokeModel*) in your region
  4) Install the two MCP servers via uvx:
       uvx install awslabs.aws-documentation-mcp-server
       uvx install awslabs.aws-diagram-mcp-server
"""
import os
import json
import boto3
from dotenv import load_dotenv
from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.models import BedrockModel
from strands.tools.mcp import MCPClient

load_dotenv()  # Load environment variables from .env file
print("Loaded environment variables from .env file")
print("AWS_REGION:", os.getenv("AWS_REGION"))
print("BEDROCK_MODEL_ID:", os.getenv("BEDROCK_MODEL_ID"))
print("MODEL_TEMPERATURE:", os.getenv("MODEL_TEMPERATURE"))
print("SYSTEM_PROMPT:", os.getenv("SYSTEM_PROMPT"))
print("USER_PROMPT:", os.getenv("USER_PROMPT"))

def list_available_bedrock_models(region="us-east-1"):
    """List all available Bedrock models in the specified region."""
    try:
        bedrock_client = boto3.client('bedrock', region_name=region)
        
        print(f"\n=== Available Bedrock Models in {region} ===")
        
        # List foundation models
        response = bedrock_client.list_foundation_models()
        
        # Group by provider and collect model IDs
        models_by_provider = {}
        cross_region_models = []
        
        for model in response['modelSummaries']:
            provider = model['providerName']
            model_id = model['modelId']
            
            # Check if this is a cross-region inference model
            if 'cross-region' in model_id or model_id.startswith('us.') or model_id.startswith('eu.'):
                cross_region_models.append(model_id)
            else:
                if provider not in models_by_provider:
                    models_by_provider[provider] = []
                models_by_provider[provider].append(model_id)
        
        # Print cross-region models first (these usually work with on-demand)
        if cross_region_models:
            print(f"\nCross-Region/Inference Profile Models (Recommended):")
            for model_id in sorted(cross_region_models):
                print(f"  • {model_id}")
        
        # Print organized by provider
        for provider, model_ids in models_by_provider.items():
            print(f"\n{provider}:")
            for model_id in sorted(model_ids):
                print(f"  • {model_id}")
        
        print("\n" + "=" * 50)
        return models_by_provider, cross_region_models
        
    except Exception as e:
        print(f"❌ Error listing Bedrock models: {e}")
        print(f"Make sure you have AWS credentials configured and Bedrock access in {region}")
        return None, None


def create_mcp_clients():
    # Create MCP clients for AWS docs + diagram generation
    aws_docs_client = MCPClient(
        lambda: stdio_client(
            StdioServerParameters(
                command="uvx",
                args=["awslabs.aws-documentation-mcp-server@latest"],
            )
        )
    )
    aws_diag_client = MCPClient(
        lambda: stdio_client(
            StdioServerParameters(
                command="uvx",
                args=["awslabs.aws-diagram-mcp-server@latest"],
            )
        )
    )
    return aws_docs_client, aws_diag_client


def main():
    # Configure AWS region FIRST, before any other operations
    aws_region = os.getenv("AWS_REGION", "us-east-1")
    os.environ['AWS_DEFAULT_REGION'] = aws_region
    os.environ['AWS_REGION'] = aws_region
    
    system_prompt = os.getenv("SYSTEM_PROMPT", """You are an expert AWS Solutions Architect.
You can read AWS documentation and generate clear, correct architecture diagrams.
When you create a diagram, include the absolute path to the generated output file.
""")
    user_prompt = os.getenv(
        "USER_PROMPT",
        "Fetch the key documentation for AWS Lambda and produce a diagram for a static website on S3 fronted by CloudFront with Lambda@Edge for header manipulation.",
    )
    
        # List available Bedrock models
    print("Checking available Bedrock models...")
    available_models, cross_region_models = list_available_bedrock_models(aws_region)
    
    if available_models is None:
        print("⚠️  Cannot proceed without access to Bedrock models")
        return

    # Create MCP clients
    aws_docs_client, aws_diag_client = create_mcp_clients()

    # Configure the Bedrock model - try to use a compatible model
    model_id = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-3-5-haiku-20241022-v1:0")
    
    # If the model has issues, suggest alternatives
    if cross_region_models:
        # Look for claude models in cross-region list
        claude_models = [m for m in cross_region_models if 'claude' in m.lower()]
        if claude_models and 'cross-region' not in model_id:
            print(f"\n💡 Suggestion: Model {model_id} may require inference profile.")
            print(f"Consider using one of these cross-region models instead:")
            for cm in claude_models[:3]:  # Show first 3
                print(f"   • {cm}")
            print(f"\nProceeding with {model_id}...")
    
    temperature = float(os.getenv("MODEL_TEMPERATURE", "0.3"))
    
    print(f"\nUsing model: {model_id} in region: {aws_region}")
    
    bedrock_model = BedrockModel(model_id=model_id, temperature=temperature)

    # Start MCP clients and get tools within the context manager
    with aws_diag_client, aws_docs_client:
        print("Starting MCP clients and getting tools...")
        
        # Get tools from both clients
        all_tools = aws_diag_client.list_tools_sync() + aws_docs_client.list_tools_sync()
        print(f"Found {len(all_tools)} tools total")
        
        # Create the agent with tools and model
        agent = Agent(tools=all_tools, model=bedrock_model, system_prompt=system_prompt)
        
        print("Running agent...\n")
        response = agent(user_prompt)

    # The Agent returns a model-specific object; we try to print nicely.
    try:
        # Some models return a dict-like, others a plain string.
        if isinstance(response, (dict, list)):
            print(json.dumps(response, indent=2))
        else:
            print(str(response))
    except Exception as e:
        print("Response (raw):", response)
        print("Pretty-print error:", e)


if __name__ == "__main__":
    main()
