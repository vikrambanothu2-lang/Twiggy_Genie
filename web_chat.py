import os
import sys
import time
import socket
import asyncio
import subprocess
import threading

import agent
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

_lock = threading.Lock()


def ensure_mcp_server(token, state):
    process = state.get("mcp_process")
    port = state.get("mcp_port")

    if process is not None and process.poll() is None and port:
        return f"http://127.0.0.1:{port}/mcp"

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    env = os.environ.copy()
    env["TWIGGY_TOKEN"] = token
    env["MCP_PORT"] = str(port)

    process = subprocess.Popen(
        [sys.executable, "mcp_web_server.py"],
        cwd=os.path.dirname(os.path.abspath(__file__)),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    for _ in range(40):
        if process.poll() is not None:
            raise RuntimeError("Website MCP server stopped unexpectedly.")

        try:
            test = socket.create_connection(("127.0.0.1", port), timeout=0.3)
            test.close()
            break
        except OSError:
            time.sleep(0.25)
    else:
        process.terminate()
        raise RuntimeError("Website MCP server did not start.")

    state["mcp_process"] = process
    state["mcp_port"] = port

    return f"http://127.0.0.1:{port}/mcp"


def _save_agent_state(state):
    state["pending_confirmation_id"] = agent.pending_confirmation_id
    state["last_order_id"] = agent.last_order_id
    state["latest_preview"] = agent.latest_preview
    state["last_menu_dishes"] = agent.last_menu_dishes
    state["last_restaurant"] = agent.last_restaurant


async def _process_turn(user_text, messages, mcp_url):
    async with streamable_http_client(mcp_url) as (
        read_stream, write_stream, _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            tool_response = await session.list_tools()
            tools = agent.convert_mcp_tools(tool_response.tools)
            available = {item["function"]["name"] for item in tools}

            if agent.pending_confirmation_id and agent.is_explicit_confirmation(user_text):
                result = await agent.safe_place_order(session)

                if result is None:
                    return "I cannot place the order because there is no valid preview.", messages

                raw = agent.get_tool_text(result)

                if getattr(result, "isError", False):
                    answer = "The backend could not place your order: " + agent.sanitize_tool_text(raw)
                elif agent.is_successful_order(raw, result):
                    data = agent.parse_json(raw)
                    order_id = agent.find_order_id(data)
                    answer = (
                        "Your order has been placed successfully!\n\n"
                        f"Order ID: {order_id}\n"
                        f"Status: {data.get('status', 'PLACED')}\n"
                        f"Total: Rs. {data.get('total', 'Not provided')}\n\n"
                        "You can ask me to track or cancel this order."
                    )
                else:
                    answer = "The backend did not confirm successful order placement.\n" + agent.sanitize_tool_text(raw)

                messages.extend([
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": answer}
                ])
                return answer, messages

            if agent.is_restaurant_search(user_text) and "search_restaurants" in available:
                args = {
                    "city": agent.detect_city_from_text(user_text),
                    "cuisine": agent.detect_cuisine_from_text(user_text) or ""
                }
                result, error = await agent.execute_tool(
                    session, "search_restaurants", args, user_text
                )
                answer = (
                    "Restaurant search failed.\n" + result
                    if error else
                    "Here are the latest restaurant search results:\n" + result
                )
                messages = [
                    {"role": "system", "content": agent.SYSTEM_PROMPT},
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": answer}
                ]
                return answer, messages

            if agent.is_tracking_request(user_text) and "track_order" in available:
                result, error = await agent.execute_tool(
                    session, "track_order", {}, user_text
                )
                answer = result
                messages.extend([
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": answer}
                ])
                return answer, messages

            if agent.is_cancellation_request(user_text) and "cancel_order" in available:
                result, error = await agent.execute_tool(
                    session, "cancel_order", {}, user_text
                )
                answer = result
                messages.extend([
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": answer}
                ])
                return answer, messages

            messages.append({"role": "user", "content": user_text})

            for _ in range(8):
                response = agent.client.chat.completions.create(
                    model=agent.MODEL,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    temperature=0.1
                )

                assistant = response.choices[0].message

                if not assistant.tool_calls:
                    answer = assistant.content or "I could not generate a response."
                    messages.append({"role": "assistant", "content": answer})
                    return answer, messages

                messages.append({
                    "role": "assistant",
                    "content": assistant.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments
                            }
                        }
                        for call in assistant.tool_calls
                    ]
                })

                menu_answer = None

                for call in assistant.tool_calls:
                    import json
                    try:
                        arguments = json.loads(call.function.arguments or "{}")
                    except Exception:
                        arguments = {}

                    result, error = await agent.execute_tool(
                        session, call.function.name, arguments, user_text
                    )

                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": result
                    })

                    if call.function.name == "get_menu" and not error:
                        menu_answer = agent.format_menu_response(result)
                        messages.append({
                            "role": "assistant",
                            "content": "The verified menu was displayed. Do not invent or repeat menu details."
                        })
                        break

                if menu_answer is not None:
                    return menu_answer, messages

            answer = "I reached the maximum tool-call limit. Please try a simpler request."
            messages.append({"role": "assistant", "content": answer})
            return answer, messages


def chat_turn(user_text, token, state):
    if not token:
        return "Please create your food profile before using AI chat."

    with _lock:
        agent.pending_confirmation_id = state.get("pending_confirmation_id")
        agent.last_order_id = state.get("last_order_id")
        agent.latest_preview = state.get("latest_preview")
        agent.last_menu_dishes = state.get("last_menu_dishes", [])
        agent.last_restaurant = state.get("last_restaurant")

        messages = state.get("agent_messages")
        if not messages:
            messages = [{"role": "system", "content": agent.SYSTEM_PROMPT}]

        try:
            mcp_url = ensure_mcp_server(token, state)
            answer, messages = asyncio.run(
                _process_turn(user_text, messages, mcp_url)
            )
            state["agent_messages"] = messages
            _save_agent_state(state)
            return answer

        except Exception as error:
            _save_agent_state(state)
            return f"AI connection error: {type(error).__name__}: {error}"
