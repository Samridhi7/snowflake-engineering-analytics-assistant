"""Small Snowflake integrations. Tests exercise response handling without credentials."""

import json
import re
import time

AGENT = "PIPELINE_AGENT_DEMO.DEMO.PIPELINE_ASSISTANT"
WAREHOUSE = "PIPELINE_AGENT_WH"
SCHEMA = "PIPELINE_AGENT_DEMO.DEMO"
MCP_PATH = "/api/v2/databases/PIPELINE_AGENT_DEMO/schemas/DEMO/mcp-servers/PIPELINE_MCP"


def read_rpc(lines):
    """Read the result of tools/call from an SSE response."""
    event = []
    for line in lines:
        if line.startswith("data:"):
            event.append(line[5:].lstrip())
        elif not line and event:
            message = json.loads("\n".join(event))
            if message.get("id") == 1:
                return message
            event.clear()
    if event:
        message = json.loads("\n".join(event))
        if message.get("id") == 1:
            return message
    raise ValueError("Snowflake closed the stream before returning the MCP result.")


def tool_payload(message):
    if message.get("error"):
        code = message["error"].get("code", "unknown")
        raise ValueError(f"MCP returned a JSON-RPC error ({code}).")
    result = message["result"]
    if result.get("isError"):
        raise ValueError("Snowflake returned an MCP tool error.")
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


def call_tool(account, token, name, arguments):
    import requests

    host = account.replace("_", "-").lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*", host):
        raise ValueError("Use the Snowflake account identifier without an https URL.")
    payload = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    try:
        with requests.post(
            f"https://{host}.snowflakecomputing.com{MCP_PATH}",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Snowflake-Authorization-Token-Type": "PROGRAMMATIC_ACCESS_TOKEN",
                "Accept": "application/json, text/event-stream",
            },
            json=payload, timeout=(10, 65), stream=True, allow_redirects=False,
        ) as response:
            if not response.ok or response.is_redirect:
                raise ValueError(f"Snowflake MCP returned HTTP {response.status_code}.")
            if "text/event-stream" in response.headers.get("Content-Type", ""):
                lines = (line.decode("utf-8") for line in response.iter_lines())
                message = read_rpc(lines)
            else:
                message = response.json()
    except requests.RequestException as exc:
        raise ValueError(f"MCP request failed ({type(exc).__name__}).") from exc
    return tool_payload(message)


def finish_run(result, call, timeout=90):
    if result.get("status") == "in_progress":
        handle = {"run_id": result["run_id"]}
        deadline = time.monotonic() + timeout
        while result.get("status") == "in_progress" and time.monotonic() < deadline:
            time.sleep(2)
            result = call("ASYNC_AGENT_RUN_STATUS", handle)
        if result.get("status") == "completed":
            result = call("AGENT_RUN_RESULT", handle)
    if result.get("status") not in (None, "completed"):
        raise ValueError(f"Agent run ended without an answer ({result['status']}).")
    return result


def ask_via_mcp(account, token, question):
    def call(name, arguments):
        return call_tool(account, token, name, arguments)

    return finish_run(call("ask_pipeline_agent", {"text": question}), call)


def ask_via_sql(cursor, question):
    payload = {"messages": [{"role": "user", "content": [{"type": "text", "text": question}]}],
               "stream": False}
    cursor.execute("SELECT SNOWFLAKE.CORTEX.DATA_AGENT_RUN(%s, %s)", (AGENT, json.dumps(payload)))
    return json.loads(cursor.fetchone()[0])


def answer_and_sources(result):
    blocks = [block for block in result.get("content", []) if block.get("type") == "text"]
    answer = "\n\n".join(block["text"] for block in blocks).strip()
    if not answer or result.get("warnings"):
        raise ValueError("The agent returned no usable answer or reported a tool warning.")
    sources = [
        item
        for block in blocks
        for item in block.get("annotations", [])
        if item.get("type") == "cortex_search_citation"
    ]
    return answer, sources


def returned_sql(result):
    statements = []
    for block in result.get("content", []):
        tool = block.get("tool_result", {})
        if tool.get("type") not in ("cortex_analyst_text_to_sql", "sql_exec", "system_execute_sql"):
            continue
        for item in tool.get("content", []):
            value = item.get("json")
            if isinstance(value, dict):
                statement = value.get("sql") or value.get("sql_statement") or value.get("query")
                if isinstance(statement, str) and statement not in statements:
                    statements.append(statement)
    return statements


def make_checklist(settings, excerpt):
    import snowflake.connector

    prompt = (
        "Turn this synthetic runbook excerpt into a short checklist. "
        "Use only instructions supported by the excerpt.\n\n" + excerpt
    )
    with snowflake.connector.connect(
        account=settings["account"], user=settings["user"], role=settings["role"],
        authenticator="PROGRAMMATIC_ACCESS_TOKEN", token=settings["pat"],
        warehouse=WAREHOUSE, login_timeout=15,
    ) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT AI_COMPLETE(%s, %s)", (settings["checklist_model"], prompt))
        return cursor.fetchone()[0]
