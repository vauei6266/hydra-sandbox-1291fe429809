#!/usr/bin/env python3
"""
Invoke an AgentCore agent using HTTP/curl (via requests with AWS SigV4 signing).
This bypasses the agentcore CLI to work around the header passing bug (issue #314).
"""
import sys
import json
import boto3
import uuid
import os
from urllib.parse import quote

# ANSI color codes for terminal output
class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    
    # Foreground colors
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    GRAY = '\033[90m'

try:
    import requests
    from requests_aws4auth import AWS4Auth
except ImportError:
    print("Error: Missing dependencies. Install with:")
    print("  pip install requests requests-aws4auth")
    sys.exit(1)


def find_agent_by_name(session, agent_name):
    """Search for AgentCore agent runtime by name."""
    client = session.client('bedrock-agentcore-control')
    
    try:
        response = client.list_agent_runtimes()
        runtimes = response.get('agentRuntimes', response.get('agentRuntimeSummaries', []))
        
        for runtime in runtimes:
            if runtime.get('agentRuntimeName') == agent_name:
                runtime_id = runtime.get('agentRuntimeId')
                
                # Get runtime details to get the ARN
                details = client.get_agent_runtime(agentRuntimeId=runtime_id)
                arn = details.get('agentRuntimeArn', '')
                
                return runtime_id, arn
        
        return None, None
    except Exception as e:
        print(f"Error searching for agent: {e}")
        return None, None


def get_agentcore_endpoint(region):
    """Get the AgentCore runtime endpoint for a region."""
    return f"https://bedrock-agentcore.{region}.amazonaws.com"


def handle_streaming_response(response, raw_output=False):
    """Handle and display streaming SSE response."""
    all_lines = list(response.iter_lines())

    # Print raw output first if requested
    if raw_output:
        print(f"\n{Colors.GRAY}{Colors.BOLD}{'═' * 60}{Colors.RESET}")
        print(f"{Colors.GRAY}{Colors.BOLD}  RAW SSE DATA{Colors.RESET}")
        print(f"{Colors.GRAY}{Colors.BOLD}{'═' * 60}{Colors.RESET}")
        for line in all_lines:
            if line:
                print(f"{Colors.DIM}{Colors.GRAY}{line.decode('utf-8')}{Colors.RESET}")
        print(f"{Colors.GRAY}{Colors.BOLD}{'═' * 60}{Colors.RESET}\n")

    # Now print beautified output
    print(f"\n{Colors.BLUE}{Colors.BOLD}{'═' * 60}{Colors.RESET}")
    print(f"{Colors.BLUE}{Colors.BOLD}  AGENT RESPONSE{Colors.RESET}")
    print(f"{Colors.BLUE}{Colors.BOLD}{'═' * 60}{Colors.RESET}")

    # Accumulators for human-readable output
    current_message = ""
    tool_calls = {}  # toolCallId -> {name, args, result}

    for line in all_lines:
        if not line:
            continue

        decoded = line.decode('utf-8')

        if not decoded.startswith('data: '):
            continue

        try:
            event = json.loads(decoded[6:])  # Strip "data: " prefix
            event_type = event.get('type', '')

            if event_type == 'RUN_STARTED':
                thread_id = event.get('threadId', '')
                run_id = event.get('runId', '')
                print(f"\n{Colors.BLUE}🚀 Run started{Colors.RESET}")
                print(f"   {Colors.DIM}Thread: {thread_id}{Colors.RESET}")
                print(f"   {Colors.DIM}Run:    {run_id}{Colors.RESET}\n")

            elif event_type == 'TEXT_MESSAGE_START':
                role = event.get('role', 'assistant')
                print(f"\n{Colors.GREEN}{Colors.BOLD}💬 {role.upper()}{Colors.RESET}")
                print(f"{Colors.GREEN}{'─' * 40}{Colors.RESET}")

            elif event_type == 'TEXT_MESSAGE_CONTENT':
                delta = event.get('delta', '')
                current_message += delta
                print(f"{Colors.WHITE}{delta}{Colors.RESET}", end='', flush=True)

            elif event_type == 'TEXT_MESSAGE_END':
                print(f"\n{Colors.GREEN}{'─' * 40}{Colors.RESET}\n")
                current_message = ""

            elif event_type == 'TOOL_CALL_START':
                tool_id = event.get('toolCallId', '')
                tool_name = event.get('toolCallName', '')
                tool_calls[tool_id] = {'name': tool_name, 'args': '', 'result': None}
                print(f"\n{Colors.MAGENTA}{'─' * 40}{Colors.RESET}")
                print(f"{Colors.MAGENTA}{Colors.BOLD}🔧 TOOL: {tool_name}{Colors.RESET}")

            elif event_type == 'TOOL_CALL_ARGS':
                tool_id = event.get('toolCallId', '')
                delta = event.get('delta', '')
                if tool_id in tool_calls:
                    tool_calls[tool_id]['args'] += delta

            elif event_type == 'TOOL_CALL_END':
                tool_id = event.get('toolCallId', '')
                if tool_id in tool_calls:
                    args = tool_calls[tool_id]['args']
                    try:
                        parsed_args = json.loads(args)
                        # Indent multi-line JSON properly
                        formatted = json.dumps(parsed_args, indent=2)
                        indented = formatted.replace('\n', '\n         ')
                        print(f"   {Colors.CYAN}Args:{Colors.RESET} {Colors.DIM}{indented}{Colors.RESET}")
                    except json.JSONDecodeError:
                        print(f"   {Colors.CYAN}Args:{Colors.RESET} {Colors.DIM}{args}{Colors.RESET}")

            elif event_type == 'TOOL_CALL_RESULT':
                tool_id = event.get('toolCallId', '')
                content = event.get('content', '')
                try:
                    parsed_result = json.loads(content)
                    # Indent multi-line JSON properly
                    formatted = json.dumps(parsed_result, indent=2)
                    indented = formatted.replace('\n', '\n           ')
                    print(f"   {Colors.YELLOW}Result:{Colors.RESET} {Colors.DIM}{indented}{Colors.RESET}")
                except json.JSONDecodeError:
                    print(f"   {Colors.YELLOW}Result:{Colors.RESET} {Colors.DIM}{content[:200]}{'...' if len(content) > 200 else ''}{Colors.RESET}")
                print(f"{Colors.MAGENTA}{'─' * 40}{Colors.RESET}")

            elif event_type == 'RUN_FINISHED':
                print(f"\n{Colors.GREEN}{'═' * 60}{Colors.RESET}")
                print(f"{Colors.GREEN}{Colors.BOLD}  ✅ Run completed{Colors.RESET}")
                print(f"{Colors.GREEN}{'═' * 60}{Colors.RESET}")

            elif event_type == 'RUN_ERROR':
                error = event.get('error', 'Unknown error')
                print(f"\n{Colors.RED}{Colors.BOLD}❌ ERROR: {error}{Colors.RESET}")

        except json.JSONDecodeError:
            # Not JSON, print raw
            print(decoded)


def invoke_agent(url, prompt, session_id, auth=None, custom_headers=None, raw_output=False):
    """Invoke an agent using HTTP request.
    
    Args:
        url: Full URL to invoke
        prompt: User prompt
        session_id: Session ID for conversation context
        auth: Optional AWS4Auth for signing (None for local dev)
        custom_headers: Optional dict of custom HTTP headers
        raw_output: If True, print raw SSE data alongside beautified output
    """
    # Build headers
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-Amzn-Bedrock-AgentCore-Runtime-Session-Id': session_id,
    }
    
    # Add custom headers (must have the required prefix)
    if custom_headers:
        for key, value in custom_headers.items():
            # Ensure headers have the required prefix
            if not key.startswith('X-Amzn-Bedrock-AgentCore-Runtime-Custom-') and key != 'Authorization':
                key = f'X-Amzn-Bedrock-AgentCore-Runtime-Custom-{key}'
            headers[key] = value
    
    # Build AG-UI payload format
    run_id = str(uuid.uuid4())[:8]
    message_id = str(uuid.uuid4())[:8]
    
    payload = json.dumps({
        "threadId": session_id,
        "runId": run_id,
        "messages": [
            {
                "id": message_id,
                "role": "user",
                "content": prompt
            }
        ],
        "state": {},
        "tools": [],
        "context": [],
        "forwardedProps": {}
    })
    
    print(f"URL: {url}")
    print(f"Payload: {payload}")
    print("")
    
    # Make the request
    response = requests.post(
        url,
        auth=auth,
        headers=headers,
        data=payload,
        stream=True
    )
    
    print(f"Status: {response.status_code}")
    print("")
    
    if response.status_code == 200:
        content_type = response.headers.get('Content-Type', '')
        if 'text/event-stream' in content_type:
            handle_streaming_response(response, raw_output)
        else:
            print("Response:")
            print(response.text)
        return 0
    else:
        print(f"Error: {response.status_code}")
        print(response.text)
        return 1


def build_custom_headers():
    """Build custom headers from environment variables."""
    custom_headers = {}
    
    cloudinary_url = os.environ.get('CLOUDINARY_URL')
    if cloudinary_url:
        custom_headers['Cloudinary-Url'] = cloudinary_url
    
    cloud_name = os.environ.get('CLD_CLOUD_NAME')
    if cloud_name:
        custom_headers['Cloud-Name'] = cloud_name
    
    console_token = os.environ.get('CLD_CONSOLE_TOKEN')
    if console_token:
        custom_headers['Console-Token'] = console_token
    
    server_url = os.environ.get('CLD_SERVER_URL')
    if server_url:
        custom_headers['Server-Url'] = server_url
    
    extra_headers = os.environ.get('CUSTOM_HEADERS')
    if extra_headers:
        try:
            extra = json.loads(extra_headers)
            custom_headers.update(extra)
        except json.JSONDecodeError:
            print("Warning: CUSTOM_HEADERS is not valid JSON, ignoring")
    
    return custom_headers


def main():
    if len(sys.argv) < 3:
        print("Usage: python invoke_agentcore_curl.py <agent_name_or_dev> <prompt> [region_or_port] [profile]")
        print("")
        print("For local dev server:")
        print("  python agent/scripts/invoke_agentcore_curl.py dev 'Hello!' [port]")
        print("")
        print("For deployed agents:")
        print("  python agent/scripts/invoke_agentcore_curl.py sidekick_staging 'Hello!' [region] [profile]")
        print("")
        print("Environment variables:")
        print("  SESSION_ID          - Session ID for conversation context")
        print("  CLOUDINARY_URL      - Cloudinary URL to pass as custom header")
        print("  CLD_CONSOLE_TOKEN   - OAuth token for console authentication")
        print("  CLD_SERVER_URL      - Custom Cloudinary server URL")
        print("  CUSTOM_HEADERS      - JSON object of additional custom headers")
        print("  RAW                 - Show raw SSE data (1, true, or yes to enable)")
        sys.exit(1)
    
    target = sys.argv[1]
    prompt = sys.argv[2]
    
    # Common setup
    session_id = os.environ.get('SESSION_ID', str(uuid.uuid4()))
    custom_headers = build_custom_headers()
    raw_output = os.environ.get('RAW', '').lower() in ('1', 'true', 'yes')
    
    print(f"Session ID: {session_id}")
    if custom_headers:
        print(f"Custom headers: {list(custom_headers.keys())}")
    if raw_output:
        print("RAW output mode enabled")
    print("")
    
    # Handle local dev mode
    if target == "dev":
        port = sys.argv[3] if len(sys.argv) > 3 else "8080"
        url = f"http://localhost:{port}/invocations"
        print(f"Invoking local dev server on port {port}...")
        exit_code = invoke_agent(url, prompt, session_id, auth=None, custom_headers=custom_headers, raw_output=raw_output)
        sys.exit(exit_code)
    
    # Handle deployed agents - need AWS auth
    full_agent_name = target
    region = sys.argv[3] if len(sys.argv) > 3 else "us-east-1"
    profile = sys.argv[4] if len(sys.argv) > 4 else "production"
    
    session = boto3.Session(profile_name=profile, region_name=region)
    
    print(f"Searching for agent: {full_agent_name}")
    runtime_id, arn = find_agent_by_name(session, full_agent_name)
    
    if not runtime_id:
        print(f"Error: Agent '{full_agent_name}' not found")
        client = session.client('bedrock-agentcore-control')
        response = client.list_agent_runtimes()
        runtimes = response.get('agentRuntimes', response.get('agentRuntimeSummaries', []))
        available = [r.get('agentRuntimeName') for r in runtimes]
        print(f"Available agents: {', '.join(available)}")
        sys.exit(1)
    
    print(f"Found agent runtime ID: {runtime_id}")
    print(f"Agent ARN: {arn}")
    print("")
    
    # Build URL and auth
    credentials = session.get_credentials().get_frozen_credentials()
    auth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        region,
        'bedrock-agentcore',
        session_token=credentials.token
    )
    encoded_arn = quote(arn, safe='')
    url = f"{get_agentcore_endpoint(region)}/runtimes/{encoded_arn}/invocations"
    
    print("Invoking agent via HTTP...")
    exit_code = invoke_agent(url, prompt, session_id, auth=auth, custom_headers=custom_headers, raw_output=raw_output)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
