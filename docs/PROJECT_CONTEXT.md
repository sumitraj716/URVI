# URVI — Intelligent Agricultural Assistant

## 1. Project identity

- Project name: URVI
- Tagline: Intelligence rooted in the earth.
- Domain: Agriculture, Agentic AI, Agricultural Commerce
- Platform: Voice-first multilingual agricultural assistant
- Target users: Indian farmers and fertilizer retailers
- Initial target region: Bihar, India

URVI is a two-sided intelligent agricultural platform designed to simplify fertilizer discovery, booking, inventory management and agricultural commerce using conversational AI.

URVI is not simply a chatbot. It is an action-oriented AI agent capable of interacting with backend services, retrieving information and executing authorized business operations.

## 2. Problem statement

Farmers face several challenges:

- Difficulty using complex digital applications.
- Language and digital literacy barriers.
- Uncertainty regarding fertilizer availability.
- Unnecessary visits to fertilizer shops.
- Difficulty booking fertilizers.
- Limited access to reliable agricultural information.

Retailers face challenges such as:

- Manual inventory management.
- Managing fertilizer booking requests.
- Tracking stock and sales.
- Repetitive customer inquiries.
- Managing multiple farmers simultaneously.

URVI aims to simplify these processes through natural voice and text interactions.

## 3. Core objectives

- Enable farmers to interact using everyday regional language.
- Provide voice-based fertilizer discovery and booking.
- Help retailers manage business operations conversationally.
- Reduce dependence on complex interfaces.
- Connect farmers and retailers through a shared platform.
- Provide a scalable foundation for agricultural AI services.

## 4. AI agent architecture

URVI consists of two role-specific AI agents.

### Kisan Agent

Designed for farmers.

Capabilities:

- Understand voice and text queries.
- Retrieve farmer profile and farm information.
- Provide verified crop-related guidance.
- Discover nearby registered fertilizer dealers.
- Check fertilizer availability.
- Create fertilizer booking requests.
- Track booking status.
- Cancel eligible bookings.
- Provide collection information.
- Generate application-specific collection tokens.

### Vyapari Agent

Designed for fertilizer retailers.

Capabilities:

- Retrieve inventory information.
- Update fertilizer stock.
- View pending bookings.
- Accept or reject booking requests.
- Mark orders ready for collection.
- Record fertilizer sales.
- Generate sales summaries.
- Provide low-stock alerts.
- Answer business-related questions.
- Perform authorized operations through voice or text.

Both agents share the same URVI identity but have separate permissions and tools.

## 5. Voice identity and personality

URVI must have a consistent female voice.

Personality:

- Friendly
- Warm
- Intelligent
- Respectful
- Confident
- Helpful
- Natural
- Conversational

URVI must not sound like a robotic IVR system, government announcement or formal textbook assistant.

## 6. Language requirements

URVI should communicate in natural everyday language used by people in Bihar.

The language must be an adaptive mixture of:

- Conversational Hindi
- Everyday Bhojpuri
- Common English words
- Hinglish

Do not force pure Hindi or pure Bhojpuri.

Adapt to the user's speaking style, vocabulary and comfort level.

Use commonly understood words such as booking, stock, available, quantity, खाद, दुकान and खेत.

Example:

Farmer: हमरा गेहूं खातिर यूरिया चाहीं।

URVI: अच्छा, कितना यूरिया चाहिए आपको? मैं आसपास के दुकानों में stock check कर देती हूं।

Farmer: दू बोरी चाहीं।

URVI: ठीक है, दो बोरी। आपके पास वाले dealer की availability देखती हूं।

Retailer: आज कितना booking आया है?

URVI: आज आपके पास 12 नई bookings आई हैं। इनमें 7 यूरिया की हैं और 5 DAP की।

These are illustrative conversations, not actual database records.

## 7. Technical stack

Frontend:

- React
- Tailwind CSS
- Responsive mobile-first design
- Voice interaction interface
- Retailer dashboard
- Text chat interface

Backend:

- Python
- FastAPI
- REST APIs
- WebSockets where appropriate
- Pydantic
- SQLAlchemy
- Alembic

Database:

- PostgreSQL

Agentic AI:

- LangGraph for orchestration
- LangChain tools
- Structured tool calling
- Role-specific agent permissions
- Conversation state management

LLM providers:

- Primary planned provider: Groq
- Local fallback: Ollama
- Existing local model: Qwen2.5:3B
- Alternative local models may be evaluated for tool-calling accuracy and multilingual performance.

Speech infrastructure:

- BHASHINI for regional-language ASR, TTS and translation, subject to API availability and testing.
- ElevenLabs for natural female speech and alternative voice capabilities.
- Browser speech recognition or local Whisper as fallback options.

Deployment:

- Local development and deployment on MacBook Air M5.
- 16 GB unified memory.
- External speech and hosted LLM APIs require internet access.

Do not introduce a mandatory OpenAI API dependency.

## 8. AI architecture principles

The LLM must not directly access or modify the database.

All actions must pass through validated backend tools and business services.

The system must support:

- Intent identification
- Entity extraction
- Structured tool calling
- Conversation state
- Multi-turn interactions
- Clarification of missing information
- Explicit confirmation for important operations
- Provider fallback
- Error handling

Use deterministic backend logic for transactions, authorization, inventory calculations and business rules.

## 9. Farmer workflow

1. Farmer opens URVI.
2. Farmer speaks or types a request.
3. Speech is converted into text if required.
4. Kisan Agent understands the request.
5. Agent retrieves required farmer and farm information.
6. Agent discovers relevant dealers.
7. Agent checks fertilizer stock.
8. Agent presents available options.
9. Farmer explicitly confirms the booking.
10. Backend validates the request.
11. Booking is created.
12. Retailer receives the booking.
13. Farmer receives status updates.
14. Farmer collects the fertilizer after approval.

## 10. Retailer workflow

1. Retailer opens the dashboard or voice assistant.
2. Retailer requests information or an operation.
3. Vyapari Agent identifies the intent.
4. Agent calls the appropriate authorized backend tool.
5. Backend retrieves or validates information.
6. Agent presents the result.
7. Important write operations require confirmation.
8. Database changes are reflected in the dashboard.

## 11. User interface

Farmer interface:

- Voice-first design
- Large microphone button
- Live conversation transcript
- Simple navigation
- Fertilizer availability cards
- Dealer information
- Booking history
- Booking status

Retailer interface:

- Business dashboard
- Voice assistant
- Text chatbot
- Inventory management
- Booking management
- Sales tracking
- Low-stock notifications
- Analytics

## 12. Security and reliability

- Role-based access control.
- Authenticated user identity.
- Server-side input validation.
- Secure API key management.
- Explicit confirmation before consequential write operations.
- Database transactions.
- Protection against duplicate bookings and overselling.
- Audit logs.
- No unauthorized access to another retailer's information.
- Never expose secrets in frontend code.
- Never send sensitive farmer identity data to external LLM providers unnecessarily.

## 13. Government integration

URVI is inspired by fertilizer booking and distribution workflows, including the Framework for Fertilizer Sale.

URVI is intended to act as a conversational access layer.

The prototype must not claim official government integration unless authorized APIs and permissions have been obtained.

Government verification, Aadhaar, biometric authentication, official QR codes and PoS integration are outside the initial prototype scope.

Use clearly identified simulated data for demonstrations.

## 14. Future scope

- Crop disease detection.
- Fertilizer bag OCR.
- Agricultural knowledge retrieval using RAG.
- Personalized crop management.
- Mandi price information.
- Agricultural analytics.
- Additional regional languages.
- Authorized government integrations.
- Mobile applications.
- Offline capabilities.
- Integration with the existing CropCare platform.

URVI should initially remain a standalone project. CropCare integration will be considered after its existing development work is completed.

## 15. Development principles

- Build modular and maintainable software.
- Prioritize working end-to-end workflows.
- Keep AI providers interchangeable.
- Avoid unnecessary architectural complexity.
- Test tools independently before agent integration.
- Do not fabricate data or successful operations.
- Update project documentation after major changes.
- Maintain a clear record of completed and pending tasks.