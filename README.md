# DukaanSaathi AI — MVP

A minimal Python + FastAPI + SQLite MVP for **Mahesh General Store** (`STORE-001`), implementing inventory updates, low-stock detection, 3-supplier simulated quotations with 1 counteroffer negotiation cycle, and human-in-the-loop purchase order approval.

## Features & Endpoints

All business endpoints require `Authorization: Bearer <token>` (default dev token: `dukaansaathi-demo-token`, configurable via `API_BEARER_TOKEN`).

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Public liveness check |
| `POST` | `/inventory/update` | Update or add stock levels (`set`, `add`, `subtract`) |
| `GET` | `/inventory/low-stock` | List products below `minimum_stock` with suggested reorder quantities |
| `POST` | `/replenishment/quotes` | Simulate 3 supplier quotes, run 1 counteroffer negotiation, score offers, and stage a pending order |
| `POST` | `/orders/approve` | Approve or reject a staged purchase order (prevents duplicates & enforces store budget limit) |

## Quickstart

```bash
uvicorn app.main:app --reload
```

Run tests:

```bash
pytest -v
```

# DUKAANSAATHI AI
## Autonomous Kirana Store Business Manager
### Project Requirement Document (PRD) & Technical Development Blueprint

**Platform:** Kipps.AI + WhatsApp  
**Category:** Agentic AI | Business Automation | Sales & Growth  
**Primary Users:** Indian Kirana Store Owners  
**Development Language:** Python  
**Backend:** FastAPI  
**Database:** SQLite (MVP), PostgreSQL (production)  
**Automation:** n8n (optional)  
**AI Interface:** Kipps.AI WhatsApp Chat Agent  
**Project Type:** WhatsApp-first autonomous business management system

---

# 1. PROJECT OVERVIEW

## 1.1 What is DukaanSaathi AI?

DukaanSaathi AI is an autonomous business management assistant designed for small grocery and kirana stores in India.

It operates through WhatsApp and helps shopkeepers manage their inventory, identify products that are running low, communicate with suppliers, collect quotations, negotiate prices, compare offers and prepare purchase orders.

Instead of manually checking stock and calling different wholesalers, the shopkeeper can communicate with DukaanSaathi AI through normal WhatsApp messages in Hindi, Hinglish or English.

The AI agent performs repetitive business operations automatically and asks the shopkeeper for approval before making purchase commitments.

### Simple explanation

Imagine a kirana shop owner has 100 different products.

Every day, some products are sold and their stock decreases. The shopkeeper needs to identify which products are running low, contact wholesalers, ask for prices, compare quotations and place orders.

DukaanSaathi AI automates this entire process.

**Example:**

A shopkeeper sends:

"Meri dukaan mein sugar 4 kg aur oil 2 litre bacha hai."

DukaanSaathi AI:

1. Understands the message.
2. Updates the inventory.
3. Checks minimum stock requirements.
4. Identifies products that need replenishment.
5. Contacts registered suppliers.
6. Collects their quotations.
7. Negotiates better prices within predefined limits.
8. Compares the available offers.
9. Sends the best recommendation to the shopkeeper.
10. Requests approval and prepares the purchase order.

The shopkeeper manages everything through WhatsApp.

## 1.2 Problem Statement

Small grocery shops often struggle to manage inventory and coordinate with suppliers.

Their daily operations depend heavily on manual activities, such as:

- Checking product availability.
- Identifying low-stock products.
- Remembering when to reorder.
- Calling multiple suppliers.
- Asking for wholesale prices.
- Comparing supplier quotations.
- Negotiating prices.
- Following up on pending orders.

These activities consume time and can result in stock shortages, unnecessary purchases, higher procurement costs and lost sales.

## 1.3 Proposed Solution

DukaanSaathi AI provides a WhatsApp-based autonomous procurement and inventory management system.

It continuously monitors stock information, identifies replenishment requirements, communicates with registered suppliers, negotiates quotations and recommends the most suitable purchase option.

The system uses AI for language understanding and decision support, Python for business calculations and workflow execution, and Kipps.AI for WhatsApp communication.

## 1.4 Main Objective

To build an AI agent that can independently manage the inventory replenishment process while keeping the shopkeeper in control of financial decisions.

---

# 2. TARGET USERS

## Primary users

Small and medium-sized kirana store owners who:

- Do not have dedicated inventory management software.
- Manage stock manually.
- Purchase products from local wholesalers.
- Prefer communicating in Hindi or Hinglish.
- Use WhatsApp regularly.
- Want to save time managing suppliers.

## Secondary users

1. Wholesale suppliers.
2. Distributors.
3. Store managers.
4. Multi-store business owners.

## User roles

| User | Responsibilities |
|---|---|
| Shopkeeper | Updates inventory and approves purchases |
| DukaanSaathi Agent | Monitors stock and manages procurement workflows |
| Supplier | Responds to quotation requests and purchase orders |
| Administrator | Manages stores, suppliers and system configuration |

---

# 3. HACKATHON REQUIREMENTS AND COMPLIANCE

The project must satisfy the mandatory requirements of the Kipps WhatsApp + Kipps hackathon.

| Hackathon requirement | Project implementation |
|---|---|
| Mandatory Kipps WhatsApp Chat Agent | All primary shopkeeper interactions happen through the Kipps agent |
| API or n8n/Zapier integration | Kipps connects to the Python backend through API Functions |
| Minimum three automated steps | Inventory detection, supplier outreach, quotation processing, negotiation and approval |
| Autonomous decision-making | Agent determines replenishment requirements and evaluates supplier quotations |
| Actual actions | Supplier RFQs, quotation processing and purchase order generation |
| Human escalation | Shopkeeper approves purchases and handles exceptional cases |
| WhatsApp-first experience | No separate application required for the main workflow |
| Multilingual communication | Hindi, Hinglish and English |

## Important implementation rule

The system must demonstrate actual execution, not just chatbot responses.

For example:

Incorrect implementation:
- Shopkeeper asks for low stock.
- AI responds with a manually written list.

Correct implementation:
- Backend retrieves actual inventory.
- Python checks stock thresholds.
- System creates a low-stock event.
- Agent sends the result through WhatsApp.
- Agent initiates the supplier workflow.

---

# 4. SYSTEM FEATURES

The project is divided into core features and advanced features.

## 4.1 Core Features — MVP

### Feature 1: WhatsApp Store Registration

**Purpose:** Register a shopkeeper and create their store profile.

**How it works:**

1. Shopkeeper messages the Kipps WhatsApp Agent.
2. Agent asks for store name and location.
3. Shopkeeper provides details.
4. Kipps calls the registration API.
5. Backend creates a unique store ID.
6. Store information is saved in the database.

**Example conversation:**

Shopkeeper:
"Namaste, meri dukaan register karo."

Agent:
"Namaste! Dukaan ka naam aur location bataiye."

Shopkeeper:
"Sharma General Store, Jodhpur."

Agent:
"Aapki dukaan successfully register ho gayi hai. Ab products aur stock details bhejiye."

**Backend action:** POST /store/register

### Feature 2: Inventory Management

**Purpose:** Maintain the current stock of all products.

**Supported operations:**

- Add new products.
- Update available stock.
- Increase or decrease stock.
- View inventory.
- Set minimum stock levels.
- Set target stock levels.

**Example:**

"Rice 20 kg hai, sugar 5 kg aur oil 3 litre."

The agent extracts the product details and calls the inventory update API.

The backend validates the product names, quantities and units before saving.

**Backend action:** POST /inventory/update

### Feature 3: Automatic Low-Stock Detection

**Purpose:** Identify products that need replenishment.

The system checks inventory periodically.

Example:

| Product | Current stock | Minimum stock | Status |
|---|---:|---:|---|
| Rice | 20 kg | 10 kg | Normal |
| Sugar | 4 kg | 10 kg | Low |
| Oil | 2 L | 8 L | Critical |
| Tea | 15 packs | 5 packs | Normal |

**Business logic:**

If current stock is below the minimum stock level, generate a low-stock event.

Reorder quantity:

Reorder Quantity = Target Stock - Current Stock

A more advanced reorder point can consider average daily sales, supplier lead time and safety stock.

**Automation:**

1. Scheduler runs daily.
2. Backend retrieves all store inventories.
3. Python checks product thresholds.
4. Low-stock events are created.
5. Agent sends notifications through the configured Kipps WhatsApp messaging route.

**Backend action:** GET /inventory/low-stock

### Feature 4: Supplier Management

**Purpose:** Maintain a directory of registered wholesalers and suppliers.

Supplier information includes:

- Supplier name.
- Business name.
- WhatsApp number.
- Available products.
- Product pricing history.
- Delivery location.
- Delivery time.
- Minimum order quantity.
- Reliability score.
- Communication authorization status.

The backend identifies suppliers according to product availability.

**Backend action:** POST /supplier/register

### Feature 5: Automatic Supplier Communication

**Purpose:** Send quotation requests to multiple suppliers.

When the shopkeeper approves a quotation collection request, the system:

1. Identifies low-stock products.
2. Finds suppliers who provide those products.
3. Creates a quotation request.
4. Sends the request to authorized suppliers.
5. Saves request IDs.
6. Tracks supplier responses.

**Example supplier message:**

"Namaste Sharma Ji,

Mahesh General Store ko following products ki requirement hai:

- Sugar: 16 kg
- Cooking Oil: 18 litres

Please share:
1. Wholesale price.
2. Available quantity.
3. Delivery charges.
4. Expected delivery time.

Dhanyavaad!"

**Backend action:** POST /supplier/rfq

Note: Supplier messaging requires a configured outbound messaging route, explicit supplier authorization and compliance with WhatsApp messaging policies.

### Feature 6: Supplier Quotation Collection

**Purpose:** Collect and structure supplier quotations.

Suppliers may respond with natural-language messages.

Example:

"16 kg sugar available at 40 rupees per kg. Oil 18 litre at 133 per litre. Delivery tomorrow."

AI extracts the information into structured data.

| Field | Extracted value |
|---|---|
| Supplier | Sharma Traders |
| Sugar price | ₹40/kg |
| Oil price | ₹133/L |
| Availability | Confirmed |
| Delivery | Tomorrow |

The backend validates the response before saving it.

Incomplete or ambiguous quotations are marked for clarification.

**Backend action:** POST /supplier/quote

### Feature 7: Automatic Supplier Negotiation

**Purpose:** Negotiate wholesale prices within predefined business limits.

This is the primary differentiating feature.

**Negotiation process:**

1. Receive supplier quotation.
2. Compare quotation against target price.
3. Check maximum acceptable price.
4. Generate counteroffer if necessary.
5. Send counteroffer.
6. Process supplier response.
7. Save revised quotation.
8. Stop when the supplier accepts, attempts are exhausted or the quote expires.

**Example:**

Supplier:
"Sugar ₹42/kg."

DukaanSaathi:
"Sharma Ji, agar hum 16 kg sugar lete hain toh ₹39/kg possible hai?"

Supplier:
"₹40/kg final."

DukaanSaathi:
"Thank you! Revised quotation received."

**Negotiation constraints:**

- Maximum two counteroffers.
- Maximum purchase price defined by shopkeeper or backend.
- No unlimited negotiation.
- No false promises.
- No purchase commitment without approval.

**Backend action:** POST /supplier/negotiate

### Feature 8: Intelligent Quotation Comparison

**Purpose:** Select the most suitable supplier.

The system evaluates:

- Unit price.
- Total product cost.
- Delivery charges.
- Delivery time.
- Product availability.
- Supplier reliability.
- Previous transaction history.

Total landed cost:

Total Cost = Product Cost + Delivery Charges

The system should normalize different measurement units before comparing quotations.

It should not automatically choose the cheapest supplier if delivery reliability or availability is poor.

**Backend action:** POST /quotes/compare

### Feature 9: Purchase Approval

**Purpose:** Keep the shopkeeper in control of purchasing decisions.

The agent sends the recommended quotation through WhatsApp.

Example:

"Best quotation mil gaya hai!

Supplier: Mahadev Wholesale
Sugar: 16 kg
Oil: 18 litres
Total: ₹2,990

Kya main purchase order prepare kar doon?

Reply:
APPROVE ORD-102
REJECT ORD-102"

The backend verifies:

- Correct store identity.
- Valid order ID.
- Quote validity.
- Approval status.
- Total order amount.
- No duplicate approval.

**Backend action:** POST /orders/approve

### Feature 10: Purchase Order Management

**Purpose:** Generate and track approved purchases.

After approval:

1. Generate unique purchase order ID.
2. Save purchase details.
3. Send purchase order to supplier.
4. Record supplier acknowledgement.
5. Track delivery.
6. Send reminders if delayed.
7. Confirm received products.
8. Update inventory after receipt confirmation.

**Backend action:** POST /orders/create

---

# 5. ADVANCED FEATURES

These are optional features to implement after the complete MVP works.

| Feature | Description | Priority |
|---|---|---|
| Voice-note inventory updates | Shopkeeper speaks instead of typing | High |
| Invoice OCR | Extract product and quantity information from supplier invoices | Medium |
| Demand forecasting | Estimate future stock requirements from sales history | High |
| Supplier reliability scoring | Rank suppliers using historical delivery performance | High |
| Automatic reorder scheduling | Create replenishment tasks based on stock trends | Medium |
| Multiple-store management | Manage several kirana stores | Medium |
| Business analytics | View purchasing, inventory and supplier performance | Medium |
| Expense tracking | Maintain purchase expenditure | Low |
| Profit-margin analysis | Compare purchasing costs and selling prices | Low |

---

# 6. COMPLETE SYSTEM WORKFLOW

The system consists of six connected workflows.

## Workflow A: Store Registration

Shopkeeper sends WhatsApp message.

→ Kipps Agent understands intent.

→ Registration API is called.

→ Backend validates details.

→ Store record is created.

→ Confirmation is sent through WhatsApp.

## Workflow B: Inventory Monitoring

Shopkeeper provides stock updates.

→ Kipps extracts product and quantity.

→ Inventory API is called.

→ Database is updated.

→ Scheduled stock monitor runs.

→ Low-stock products are detected.

→ Replenishment event is created.

→ Shopkeeper receives WhatsApp notification.

## Workflow C: Supplier Outreach

→ Replenishment request is created.

→ Registered suppliers are identified.

→ RFQ is generated.

→ Supplier messages are sent.

→ Supplier replies are received.

→ Quotations are stored.

## Workflow D: Negotiation

→ Quotation is validated.

→ Target price is retrieved.

→ Negotiation policy checks quotation.

→ Counteroffer is generated.

→ Supplier response is received.

→ Final quotation is saved.

## Workflow E: Comparison and Approval

→ All quotations are retrieved.

→ Total cost is calculated.

→ Supplier reliability is evaluated.

→ Best offer is recommended.

→ Shopkeeper receives recommendation.

→ Shopkeeper approves or rejects.

## Workflow F: Order Management

→ Approval is verified.

→ Purchase order is generated.

→ Supplier receives order.

→ Delivery status is monitored.

→ Shopkeeper confirms received products.

→ Inventory is updated.

---

# 7. TECHNICAL ARCHITECTURE

## 7.1 Overall Architecture

The architecture consists of five major layers.

### Layer 1: Communication Layer

Kipps.AI WhatsApp Chat Agent.

Responsibilities:
- Receive shopkeeper messages.
- Understand Hindi, Hinglish and English.
- Identify user intent.
- Extract structured parameters.
- Call configured API Functions.
- Return responses through WhatsApp.

### Layer 2: Backend Layer

Python FastAPI.

Responsibilities:
- Handle API requests.
- Execute business logic.
- Validate incoming data.
- Manage inventory.
- Process quotations.
- Execute negotiation rules.
- Verify approvals.

### Layer 3: Intelligence Layer

AI and Python business logic.

Responsibilities:
- Natural-language understanding.
- Product matching.
- Supplier selection.
- Quotation extraction.
- Negotiation decisions.
- Recommendation generation.

### Layer 4: Data Layer

SQLite/PostgreSQL.

Responsibilities:
- Store information.
- Maintain inventory.
- Store supplier records.
- Maintain quotations.
- Track purchases.
- Maintain automation history.

### Layer 5: Automation Layer

n8n or Python scheduler.

Responsibilities:
- Daily stock checks.
- Event-based notifications.
- Supplier follow-ups.
- Order reminders.
- Scheduled reporting.

## 7.2 Architecture Diagram

Shopkeeper WhatsApp
↓
Kipps WhatsApp Chat Agent
↓
Kipps API Functions / Webhooks
↓
Python FastAPI Backend
↓
Business Logic Engines
- Inventory Engine
- Replenishment Engine
- Supplier Engine
- Negotiation Engine
- Quotation Engine
- Approval Engine
↓
Database
↓
Supplier Messaging / Scheduled Automation
↓
Kipps WhatsApp Notifications

---

# 8. KIPPS.AI INTEGRATION — COMPLETE IMPLEMENTATION

This is a mandatory part of the project.

The project must operate through the Kipps WhatsApp Chat Agent.

The recommended method is to connect Kipps API Functions to your Python backend.

## 8.1 What is Kipps integration?

Kipps acts as the conversational interface between the shopkeeper and your backend.

When a shopkeeper sends a message, Kipps understands what the user wants and calls the relevant backend API Function.

Your Python backend performs the actual business operation and returns structured data.

Kipps then converts the response into a natural WhatsApp message.

Example:

Shopkeeper:
"Kitna sugar stock bacha hai?"

Kipps Agent:
Identifies inventory query.

Kipps API Function:
Calls GET /inventory/stock.

Python backend:
Retrieves actual stock from database.

Response:
Sugar: 4 kg.

Kipps:
"Aapke paas abhi 4 kg sugar available hai."

## 8.2 Step-by-step Kipps configuration

### Step 1: Create Kipps account

1. Open https://kipps.ai/
2. Log in to your account.
3. Open the agent management section.
4. Create a new WhatsApp Chat Agent.
5. Configure the WhatsApp Business integration.
6. Connect your authorized WhatsApp Business number.

### Step 2: Configure agent instructions

Give the agent the DukaanSaathi AI system instructions.

Define:

- Agent identity.
- Business purpose.
- Supported languages.
- Available actions.
- API Functions.
- Purchase approval policy.
- Human escalation rules.

### Step 3: Create API Functions

Create these functions in the Kipps Agent.

| Function | HTTP method | Backend endpoint |
|---|---|---|
| register_store | POST | /store/register |
| update_inventory | POST | /inventory/update |
| get_inventory | GET | /inventory/stock |
| check_low_stock | GET | /inventory/low-stock |
| start_replenishment | POST | /replenishment/start |
| send_supplier_rfq | POST | /supplier/rfq |
| process_quote | POST | /supplier/quote |
| negotiate_price | POST | /supplier/negotiate |
| compare_quotes | POST | /quotes/compare |
| approve_order | POST | /orders/approve |
| get_order_status | GET | /orders/status |

### Step 4: Configure API Function parameters

For every function, define:

- Function name.
- Function description.
- HTTP method.
- Public HTTPS endpoint.
- Authentication headers.
- Request parameters.
- Expected response structure.

Example:

Function: check_low_stock

Method: GET

URL:
https://your-domain.com/inventory/low-stock

Parameters:
- store_id

Headers:
- Authorization: Bearer YOUR_API_TOKEN

Example response:

{
  "success": true,
  "low_stock_count": 2,
  "products": [
    {
      "name": "Sugar",
      "current_stock": 4,
      "minimum_stock": 10,
      "suggested_reorder": 16
    }
  ]
}

The agent should use the actual API response, not generate stock data independently.

### Step 5: Connect backend

Deploy your FastAPI application on a server with HTTPS.

Configure the API Functions to call the deployed endpoints.

Test each function independently.

### Step 6: Test the WhatsApp conversation

Test:

- Store registration.
- Inventory updates.
- Stock retrieval.
- Low-stock detection.
- Replenishment initiation.
- Supplier quotation requests.
- Order approval.

### Step 7: Configure outbound automation

Scheduled notifications and supplier messaging require an appropriate supported outbound messaging integration.

Configure the correct Kipps API, webhook or messaging workflow for the recipient number.

Do not assume that an API Function invoked in an existing shopkeeper conversation automatically sends messages to unrelated supplier numbers.

Verify outbound recipient routing, message delivery, templates and supplier consent before relying on live messaging.

### Step 8: Test complete workflow

Run an end-to-end test from WhatsApp through Kipps, your backend, the database and the supplier communication workflow.

## 8.3 Important Kipps integration documentation

Official resources to consult:

- Kipps website: https://kipps.ai/
- WhatsApp Agent documentation: https://docs.kipps.ai/
- Developer API documentation: https://docs.kipps.ai/

Verify the currently available API Function settings and messaging endpoints in your account before implementation.

---

# 9. BACKEND TECHNOLOGY STACK

| Technology | Role |
|---|---|
| Python | Main programming language |
| FastAPI | Backend APIs |
| Pydantic | Request and response validation |
| SQLAlchemy | Database ORM |
| SQLite | Initial development database |
| PostgreSQL | Production database |
| LLM API | Natural-language understanding |
| n8n | Workflow automation |
| APScheduler | Scheduled jobs if n8n is not used |
| Requests/httpx | External API communication |
| Streamlit | Optional admin dashboard |
| Git/GitHub | Version control |
| Render/Railway/VPS | Backend hosting |

The MVP can work without a separate dashboard.

---

# 10. DATABASE REQUIREMENTS

The database should maintain the following entities.

## Table 1: Stores

Fields:
- store_id
- store_name
- owner_phone
- location
- preferred_language
- budget_limit
- created_at

## Table 2: Products

Fields:
- product_id
- store_id
- product_name
- current_stock
- minimum_stock
- target_stock
- unit
- updated_at

## Table 3: Suppliers

Fields:
- supplier_id
- supplier_name
- phone
- address
- authorized
- reliability_score
- created_at

## Table 4: Supplier Products

Fields:
- supplier_product_id
- supplier_id
- product_id
- minimum_order_quantity
- last_quoted_price

## Table 5: Quotations

Fields:
- quote_id
- supplier_id
- store_id
- product_id
- quantity
- unit_price
- delivery_charge
- delivery_days
- quotation_status
- valid_until

## Table 6: Negotiations

Fields:
- negotiation_id
- supplier_id
- quote_id
- initial_price
- target_price
- counteroffer_price
- attempts
- negotiation_status

## Table 7: Purchase Orders

Fields:
- order_id
- store_id
- supplier_id
- total_amount
- approval_status
- order_status
- created_at

## Table 8: Purchase Order Items

Fields:
- order_item_id
- order_id
- product_id
- quantity
- unit_price

## Table 9: Automation Logs

Fields:
- event_id
- store_id
- event_type
- action
- status
- timestamp
- error_message

## Table 10: Conversations / Message Events

Fields:
- message_id
- store_id
- external_message_id
- sender
- message_type
- processing_status
- timestamp

Use unique IDs and database relationships. Keep conversation history separate from transactional records.

---

# 11. BACKEND API REQUIREMENTS

The following API endpoints should be implemented.

| Endpoint | Method | Description |
|---|---|---|
| /store/register | POST | Register a new store |
| /store/profile | GET | Retrieve store details |
| /inventory/update | POST | Update inventory |
| /inventory/stock | GET | Retrieve inventory |
| /inventory/low-stock | GET | Detect low stock |
| /replenishment/start | POST | Initiate replenishment |
| /supplier/register | POST | Register supplier |
| /supplier/list | GET | Retrieve suppliers |
| /supplier/rfq | POST | Generate and send RFQ |
| /supplier/quote | POST | Save supplier quotation |
| /supplier/negotiate | POST | Execute negotiation |
| /quotes/compare | POST | Compare quotations |
| /orders/create | POST | Generate purchase order |
| /orders/approve | POST | Approve or reject purchase |
| /orders/status | GET | Retrieve order status |
| /webhooks/supplier | POST | Receive supplier replies |
| /webhooks/kipps | POST | Receive configured Kipps events |

All APIs must include validation, authentication, error handling and appropriate logging.

---

# 12. NEGOTIATION ENGINE — BUSINESS LOGIC

The negotiation engine is the project's signature feature.

It should combine historical pricing, supplier responses and predefined purchasing constraints.

## Input

- Product name.
- Required quantity.
- Initial supplier quotation.
- Target price.
- Maximum acceptable price.
- Negotiation attempt count.
- Supplier reliability.
- Delivery charges.

## Processing

1. Validate quotation.
2. Compare with target price.
3. Check maximum acceptable price.
4. Generate counteroffer if needed.
5. Send counteroffer.
6. Receive supplier response.
7. Save final quotation.
8. Return negotiation status.

## Output

Possible results:

- ACCEPT_QUOTE
- COUNTER_OFFER
- REJECT_QUOTE
- STOP_NEGOTIATION
- HUMAN_REVIEW

The system must not allow unlimited negotiation or exceed the approved purchase budget.

---

# 13. SUPPLIER SELECTION ALGORITHM

The supplier selection engine should consider more than price.

Suggested evaluation factors:

| Factor | Suggested weight |
|---|---:|
| Total landed cost | 45% |
| Supplier reliability | 25% |
| Delivery speed | 15% |
| Product availability | 15% |

These are initial configurable weights, not official business benchmarks.

The backend should normalize each factor to a common score before calculating the final ranking.

Example:

Supplier A:
- Cost: ₹3,050
- Reliability: 95%
- Delivery: 1 day

Supplier B:
- Cost: ₹2,990
- Reliability: 75%
- Delivery: 2 days

Supplier A might be recommended if reliability and delivery are sufficiently important.

The final selection must be explainable to the shopkeeper.

---

# 14. PROJECT DIRECTORY STRUCTURE

DukaanSaathi-AI/

app/

- main.py

api/

- store_routes.py
- inventory_routes.py
- supplier_routes.py
- quotation_routes.py
- negotiation_routes.py
- order_routes.py
- webhook_routes.py

services/

- inventory_engine.py
- reorder_engine.py
- supplier_engine.py
- quotation_engine.py
- negotiation_engine.py
- approval_engine.py
- order_engine.py

integrations/

- kipps_client.py
- supplier_messaging.py
- n8n_client.py
- llm_client.py

models/

- store.py
- product.py
- supplier.py
- quotation.py
- negotiation.py
- purchase_order.py
- automation_log.py

schemas/

- store_schema.py
- inventory_schema.py
- supplier_schema.py
- quotation_schema.py
- order_schema.py

database/

- connection.py
- migrations/

scheduler/

- stock_monitor.py
- order_followup.py

utils/

- security.py
- validators.py
- logging.py

tests/

- test_inventory.py
- test_supplier.py
- test_negotiation.py
- test_approval.py

sample_data/

- products.csv
- suppliers.csv

.env.example
requirements.txt
Dockerfile
README.md

---

# 15. DEVELOPMENT PHASES

Development should follow the sequence below.

## Phase 1: Project Foundation

Tasks:
- Create project repository.
- Set up Python virtual environment.
- Install dependencies.
- Create FastAPI application.
- Configure SQLite.
- Create database models.
- Insert demo store and supplier data.

Completion criteria:
- Backend starts successfully.
- Database connects.
- Sample data is accessible.

## Phase 2: Kipps Integration

Tasks:
- Configure WhatsApp Chat Agent.
- Add system instructions.
- Create initial API Functions.
- Connect backend endpoints.
- Configure authentication.
- Test WhatsApp-to-backend communication.

Completion criteria:
- Shopkeeper can retrieve real inventory through WhatsApp.
- Inventory update works through the agent.

## Phase 3: Inventory Intelligence

Tasks:
- Implement stock updates.
- Implement threshold checking.
- Calculate reorder quantities.
- Create stock monitoring scheduler.
- Configure WhatsApp low-stock notifications.

Completion criteria:
- Low-stock events are created automatically.
- Shopkeeper receives correct notifications.

## Phase 4: Supplier Automation

Tasks:
- Create supplier database.
- Implement supplier filtering.
- Generate RFQs.
- Configure outbound supplier messaging.
- Handle incoming supplier replies.
- Extract quotations.

Completion criteria:
- RFQs are generated.
- Supplier replies can be associated with the correct request.
- Quotations are stored.

## Phase 5: Negotiation and Comparison

Tasks:
- Implement negotiation rules.
- Add price limits.
- Add attempt limits.
- Calculate landed costs.
- Implement supplier scoring.
- Generate recommendations.

Completion criteria:
- At least one successful negotiation cycle.
- Supplier recommendations are calculated from actual stored data.

## Phase 6: Approval and Order Management

Tasks:
- Implement approval validation.
- Generate purchase orders.
- Send orders to suppliers.
- Track order acknowledgement.
- Implement follow-up.
- Update inventory after receipt confirmation.

Completion criteria:
- Shopkeeper approval is mandatory.
- Duplicate approvals are prevented.
- Purchase orders can be tracked.

## Phase 7: Testing and Submission

Tasks:
- Test complete WhatsApp workflow.
- Test error scenarios.
- Test multilingual messages.
- Test authorization.
- Record demonstration video.
- Complete GitHub README.
- Prepare architecture diagram.
- Submit source code and demo.

Completion criteria:
- End-to-end workflow is demonstrable.
- All mandatory hackathon requirements are satisfied.

---

# 16. TESTING REQUIREMENTS

| Test case | Expected outcome |
|---|---|
| New shopkeeper registration | Store created |
| Inventory update | Correct quantity saved |
| Product below threshold | Low-stock event generated |
| Product above threshold | No unnecessary alert |
| Multiple suppliers available | Eligible suppliers identified |
| RFQ generated | Supplier request recorded and dispatched |
| Supplier quotation received | Structured quote saved |
| Expensive quotation | Counteroffer generated |
| Negotiation limit reached | Negotiation stopped |
| Best supplier identified | Recommendation generated |
| Purchase approved | Purchase order generated |
| Purchase rejected | No order commitment |
| Duplicate approval | Rejected safely |
| Supplier fails to respond | Follow-up or escalation |
| Delivery confirmed | Inventory updated |
| Unauthorized number sends approval | Request rejected |

Additional tests:
- Duplicate webhook delivery.
- Invalid product names.
- Missing quotation fields.
- Incorrect units.
- Expired quotations.
- API timeout.
- Database failure.
- Unauthorized API requests.

---

# 17. SECURITY AND RELIABILITY REQUIREMENTS

1. Store API credentials in environment variables.
2. Use HTTPS for deployed APIs.
3. Authenticate Kipps API requests.
4. Validate incoming webhooks.
5. Verify supplier identities.
6. Maintain store-specific data isolation.
7. Validate purchase approvals.
8. Prevent duplicate transactions.
9. Maintain audit logs.
10. Implement safe retry mechanisms.
11. Handle failed messages without losing business events.
12. Require explicit shopkeeper approval for purchases.

The AI must never independently authorize financial transactions.

---

# 18. NON-FUNCTIONAL REQUIREMENTS

| Requirement | Expected behaviour |
|---|---|
| Performance | Fast API responses; synchronous Kipps functions should respect the platform's response limits |
| Reliability | Failed operations are logged and recoverable |
| Scalability | Database supports multiple stores |
| Security | Authenticated API and isolated store records |
| Usability | Simple WhatsApp conversation |
| Language | Hindi, Hinglish and English |
| Maintainability | Modular Python code |
| Accuracy | Deterministic calculations for financial operations |
| Observability | Event logs for each automated action |

---

# 19. DEPLOYMENT REQUIREMENTS

## Development environment

- Python 3.11+
- VS Code
- Git
- GitHub
- FastAPI
- SQLite
- Postman
- Kipps.AI account
- n8n account or local installation (optional)

## Deployment

Backend:
- Render, Railway or VPS.

Database:
- SQLite for local MVP.
- PostgreSQL for deployed multi-store version.

Automation:
- n8n cloud or self-hosted.
- Alternatively, a persistent Python scheduler.

Communication:
- Kipps WhatsApp Chat Agent and its supported outbound messaging integrations.

## Environment variables

Example .env.example:

DATABASE_URL=
KIPPS_API_KEY=
KIPPS_AGENT_ID=
KIPPS_API_BASE_URL=
LLM_API_KEY=
WEBHOOK_SECRET=
SUPPLIER_MESSAGING_CONFIG=

Never commit the actual .env file to GitHub.

---

# 20. FINAL DEMONSTRATION SCENARIO

The demo should show one complete procurement cycle.

**Demo store:** Mahesh General Store

### Scene 1: Store onboarding

Shopkeeper registers through WhatsApp.

### Scene 2: Inventory update

Shopkeeper sends:

"Sugar 4 kg aur oil 2 litre available hai."

The backend saves the stock.

### Scene 3: Low-stock detection

The system detects low stock and sends a WhatsApp alert.

### Scene 4: Supplier outreach

The shopkeeper requests quotations.

The system contacts three registered suppliers.

### Scene 5: Quotation collection

Three supplier quotations are received and structured.

### Scene 6: Negotiation

The agent negotiates a better price with a supplier.

### Scene 7: Supplier comparison

The system compares prices, delivery charges, availability and reliability.

### Scene 8: Shopkeeper approval

The agent sends the recommended purchase order for approval.

### Scene 9: Order placement

The shopkeeper approves the order.

The system generates and dispatches the purchase order.

### Scene 10: Delivery follow-up

The agent monitors delivery and updates inventory after receipt confirmation.

The demonstration should show actual WhatsApp interactions, backend API calls, database changes and agent activity logs.

---

# 21. FINAL PROJECT DELIVERABLES

The following items must be completed before submission.

| Deliverable | Description | Status |
|---|---|---|
| Project repository | Complete Python source code | Pending |
| Kipps integration | Working WhatsApp Chat Agent | Pending |
| Backend | FastAPI application | Pending |
| Database | Inventory and procurement schema | Pending |
| Inventory engine | Low-stock detection | Pending |
| Supplier engine | Supplier communication | Pending |
| Negotiation engine | Counteroffer logic | Pending |
| Quotation engine | Comparison and scoring | Pending |
| Approval engine | Purchase authorization | Pending |
| Automation | Scheduled and event-based workflows | Pending |
| Testing | Test cases and results | Pending |
| README | Setup and architecture documentation | Pending |
| Demo video | Complete working workflow | Pending |

---

# 22. SUCCESS CRITERIA

The project will be considered a successful MVP when:

1. A shopkeeper can interact with the system through the Kipps WhatsApp Chat Agent.
2. Inventory is stored and updated correctly.
3. Low-stock products are identified automatically.
4. Supplier quotation requests can be initiated.
5. Supplier quotations can be received and structured.
6. At least one negotiation cycle works within predefined limits.
7. Multiple supplier quotations can be compared.
8. Shopkeeper approval is required before purchase commitment.
9. Purchase orders can be generated and tracked.
10. The complete workflow is demonstrated through WhatsApp.

---

# 23. PROJECT INNOVATION AND DIFFERENTIATION

Most basic inventory systems focus on recording stock and displaying low-stock notifications.

DukaanSaathi AI focuses on automating the complete procurement process.

Its primary innovation is the combination of:

- Event-driven inventory monitoring.
- Multi-supplier communication.
- Automated price negotiation.
- Intelligent quotation comparison.
- Approval-controlled purchasing.
- Automated supplier follow-ups.

### Traditional system vs DukaanSaathi AI

| Traditional process | DukaanSaathi AI |
|---|---|
| Manually checks stock | Automatically detects low stock |
| Calls wholesalers | Sends supplier RFQs |
| Asks prices individually | Collects structured quotations |
| Negotiates manually | Negotiates within configured limits |
| Compares offers manually | Calculates and ranks offers |
| Manually prepares orders | Generates purchase orders |
| Calls suppliers for updates | Automatically follows up |

---

# 24. FINAL PROJECT VISION

DukaanSaathi AI aims to make intelligent business automation accessible to India's small grocery stores.

The project uses WhatsApp as a familiar interface and Kipps.AI as the conversational agent platform.

Its objective is not simply to answer shopkeepers' questions, but to take responsibility for repetitive business workflows while respecting the shopkeeper's authority over purchasing decisions.

**Core philosophy:**

"Shopkeeper dukaan sambhalega, DukaanSaathi business operations sambhalega."

**DukaanSaathi AI — Aapki Dukaan Ka Smart Business Partner.**

---

# 25. OFFICIAL REFERENCES

1. Kipps.AI: https://kipps.ai/
2. Kipps Documentation: https://docs.kipps.ai/
3. FastAPI: https://fastapi.tiangolo.com/
4. SQLAlchemy: https://www.sqlalchemy.org/
5. PostgreSQL: https://www.postgresql.org/docs/
6. n8n: https://docs.n8n.io/
7. Meta WhatsApp Business Platform: https://developers.facebook.com/docs/whatsapp/

**Document version:** 1.0  
**Document type:** Product Requirement Document + Software Development Blueprint  
**Project:** DukaanSaathi AI  
**Development approach:** MVP-first, modular, WhatsApp-first, approval-controlled autonomy.


