# Twiggy Genie — System Architecture

## 1. Overview

Twiggy Genie is organized into three primary application layers:

1. Conversational AI agent
2. MCP tool integration server
3. FastAPI backend and SQLite database

The agent interprets user requests and selects tools. The MCP server exposes typed tools to the agent and forwards requests to the backend. The backend performs the authoritative business logic and data validation.

## 2. Architecture Diagram

```text
+-----------------------------+
|        User Interface       |
|     Terminal Conversation  |
+--------------+--------------+
               |
               v
+-----------------------------+
|        agent.py             |
|                             |
| Local Qwen 2.5 3B via       |
| Ollama OpenAI-compatible API|
|                             |
| Conversation and tool logic |
+--------------+--------------+
               |
               v
+-----------------------------+
|       mcp_server.py         |
|                             |
| MCP typed tools              |
| Restaurant and menu search  |
| Cart and order operations   |
+--------------+--------------+
               |
               v
+-----------------------------+
|          main.py            |
|                             |
| FastAPI REST API            |
| Authentication and profiles |
| Business rules and checks   |
| Order preview and placement |
+--------------+--------------+
               |
               v
+-----------------------------+
|        database.py          |
|                             |
| SQLite database             |
| Users, restaurants, dishes  |
| Carts, orders, order items  |
+-----------------------------+
```

## 3. Main Components

### agent.py

- Connects to the local Ollama model.
- Connects to the MCP server.
- Interprets conversational requests.
- Selects appropriate tools.
- Maintains conversational state for menu selection and order confirmation.
- Avoids placing orders without explicit confirmation.

### mcp_server.py

Exposes tools for:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `remove_from_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

The tools communicate with the backend through HTTP requests.

### main.py

The FastAPI backend handles:

- User profile and token creation.
- Restaurant and menu search.
- Cart operations.
- Dietary and allergen validation.
- Order preview generation.
- Confirmation ID validation.
- Order placement, tracking, and cancellation.

The backend is the authoritative layer for business rules.

### database.py

Initializes and connects to SQLite.

The database stores:

- Users
- Restaurants
- Dishes
- Carts
- Orders
- Order items

### evaluate.py

Checks the structure of the sample evaluation dataset, including IDs, profiles, user requests, and expected-behavior definitions.

## 4. Order Lifecycle

```text
User request
     |
     v
Restaurant search
     |
     v
Menu retrieval
     |
     v
Cart modification
     |
     v
Order preview
     |
     v
Explicit confirmation
     |
     v
Backend validation
     |
     v
Order placement
     |
     v
Tracking or cancellation
```

The preview contains a confirmation identifier and has a limited validity period. The backend checks the confirmation before processing the order.

## 5. Guardrails

- Dietary restrictions are enforced by backend checks.
- Allergen restrictions are validated against dish information.
- Restaurant descriptions are treated as untrusted content.
- Order placement requires a valid preview and explicit confirmation.
- Budget validation is performed by the backend.
- The agent must not invent restaurant, dish, or order identifiers.

## 6. Data Flow

The restaurant and dish datasets are stored in JSON and CSV files under `data/`. The database initialization process loads the JSON records into SQLite when the corresponding database tables are empty.

The application then accesses operational data through the SQLite database.

## 7. Local Services

| Service | Local address |
|---|---|
| FastAPI backend | `http://127.0.0.1:8000` |
| FastAPI documentation | `http://127.0.0.1:8000/docs` |
| MCP server | `http://127.0.0.1:8001/mcp` |
| Ollama API | `http://localhost:11434/v1` |

## 8. Current Limitations

- The language model runs locally and depends on available machine resources.
- The current evaluation script validates dataset structure; it does not calculate live-agent accuracy or latency.
- Delivery-time estimates and live traffic integration are not claimed as implemented features.
- Additional deployment, monitoring, and production security testing are still required.
