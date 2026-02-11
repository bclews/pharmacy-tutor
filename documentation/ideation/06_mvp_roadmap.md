> **Note:** This document is superseded by [`documentation/mvp_requirements.md`](../mvp_requirements.md) and [`documentation/implementation_plan.md`](../implementation_plan.md). It is retained as a historical record of early brainstorming. The tech stack, timeline, and deployment strategy described below were revised during the review and planning process.

Let's cut through the complexity and map out a clean, three-phase plan. We will focus on getting a secure, functional **Minimum Viable Product (MVP)** launched first to validate the concept and the market.

## 🗺️ Pharmacy Tutor MVP & Roadmap

The MVP focuses on proving the **core value proposition**: Does the AI provide accurate, personalized feedback on an Australian OTC counselling session?

### Phase 1: Minimum Viable Product (MVP)

**Goal:** Launch a simple, secure, text-based tool to a small group of students (10-20) to validate the core AI logic, pricing, and safety.

| Feature Category  | MUST-HAVE (MVP)                                                | Implementation Notes                                                                                                                                    |
| ----------------- | -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tech Stack**    | **Python (FastAPI/Flask) + Simple Web UI (Next.js/Htmx)**.     | Prioritize security (API key on the server) and speed of deployment.                                                                                    |
| **Core Scenario** | **Single OTC Condition (e.g., Headache)**.                     | Limit the scope to one common ailment where the expected medication is clear (Paracetamol/Ibuprofen). This simplifies your initial accuracy checks.     |
| **Interaction**   | **Text-Only Chat Interface.**                                  | **Crucial:** Defer the complexity of STT/TTS (audio). A reliable text interface proves the logic and is the fastest path to launch.                     |
| **AI Logic**      | **Master System Prompt (Text-Only).**                          | Integrate the full prompt (Sections 1-6) including the detailed **Evaluation Criteria** and **Documentation Practice**.                                 |
| **Accuracy**      | **Manual Golden Records (10-15)**.                             | Create a small set of "perfect" recorded interactions to use for manual **regression testing** when you change the prompt or the model. **No RAG yet.** |
| **Monetization**  | **Hidden.** Focus on **Free Trial** for the 10-20 early users. | Use the feedback from this group to set your pricing for Phase 2.                                                                                       |
| **Feedback Loop** | **"Flag Inaccurate Response" Button.**                         | Essential for gathering data to improve accuracy. Directly feeds into your Golden Records.                                                              |

---

### Phase 2: Commercial Readiness & Scaling

**Goal:** Implement the high-value features necessary to charge a recurring fee and approach universities for B2B contracts.

| Feature Category      | SHOULD-HAVE (Commercial)                                          | Implementation Notes                                                                                                                             |
| --------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Core Feature**      | **Full Audio Integration (STT/TTS).**                             | Integrate a fast STT/TTS API (like Deepgram/ElevenLabs) with your Next.js frontend to meet the key requirement of verbal practice.               |
| **Accuracy / Safety** | **Retrieval-Augmented Generation (RAG).**                         | **MUST-HAVE for revenue.** License or integrate non-proprietary Australian drug data into a Vector Database to ground the AI's clinical answers. |
| **Content Expansion** | **Three New Scenarios** (e.g., Cold/Flu, Allergies, Indigestion). | Use the Scenario Generation prompt (designed in Phase 1) to dynamically create infinite variations of these three templates.                     |
| **UX & Reporting**    | **User Profile & History.**                                       | Students can save/review their performance history and documentation notes.                                                                      |
| **Monetization**      | **D2C Subscription Portal.**                                      | Integrate Stripe/PayPal to handle monthly subscriptions for individual students.                                                                 |

---

### Phase 3: Market Leadership & Specialization

**Goal:** Expand into complex, high-margin areas that secure enterprise-level contracts and provide ongoing educational value.

| Feature Category      | COULD-HAVE (Specialization)            | Implementation Notes                                                                                                             |
| --------------------- | -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **Interprofessional** | **GP-to-Pharmacy Communication.**      | Implement the new system prompt and evaluation criteria for the clinical handover scenarios (as discussed).                      |
| **Advanced Clinical** | **Dispensing Consults & MedsCheck.**   | Requires the most complex RAG (to cross-reference 5+ drugs) and the highest level of accuracy control.                           |
| **B2B Feature**       | **Admin Dashboard for Tutors.**        | Create a secure portal for university faculty to track cohort performance, identify common errors, and download anonymized data. |
| **Content Creation**  | **Scenario Builder Tool.**             | Allow university staff to easily create and save their own custom scenarios by selecting difficulty and symptom templates.       |
| **Deployment**        | **Mobile App (React Native/Flutter).** | Build the cross-platform app for the best possible user experience and push notification functionality.                          |

This roadmap allows you to tackle the hardest problems (audio and RAG) only when you have a validated market need and revenue, minimizing your initial risk.

# Where to from here?

This is the most exciting point! You have a highly validated, multi-faceted concept. **"Where to from here"** moves from technical design to market execution and business strategy.

Here is a focused, 4-week action plan to move from concept to a launched MVP, followed by critical next steps for commercialization.

## 🚀 4-Week Action Plan: Launching the MVP

The goal is to complete Phase 1: a secure, text-only MVP to gather feedback and confirm market viability.

### Week 1: Foundation & Security

| Focus                       | Deliverable                                                                                    | Action Items                                                                                                                                                         |
| --------------------------- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tech Stack Finalization** | **Decision:** Python (FastAPI) + Next.js (Frontend) _(Recommended)_ OR Go (FastAPI) + Next.js. | Review your own skills: **Go for robustness, Python for speed of AI logic.** Choose one and stick to it.                                                             |
| **Core API & Security**     | **Secure Chat Endpoint.**                                                                      | Set up the FastAPI backend. Implement the `PharmacyTutor` class. **Crucially: Hardcode the Master System Prompt** on the server. Test your first API call to Gemini. |
| **Initial Scenario**        | **1-2 Scenario Templates.**                                                                    | Write the initial Scenario Generation prompt for a single condition (e.g., Headache) and the specific parameters (age, personality, conflicting symptom).            |
| **Legal/IP Review**         | **IP Protection Plan.**                                                                        | Draft a basic **Terms of Service** and **Privacy Policy** (required even for free beta). Confirm ownership of the code and prompt IP.                                |

### Week 2: Build the Core User Interface (UI)

| Focus                  | Deliverable                | Action Items                                                                                                                                                                      |
| ---------------------- | -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Frontend Setup**     | **Static Chat Interface.** | Build the Next.js frontend with: a **Chat Window**, a **Text Input Box**, and a **10:00 Timer** (just a visual countdown for now).                                                |
| **MVP Logic**          | **State Management.**      | Connect the frontend input to your FastAPI backend. Display the initial patient greeting. Ensure the full conversation history is managed correctly by the backend `chat` object. |
| **Feedback Mechanism** | **Feedback Form.**         | Implement the **Evaluation Panel** that appears after the session ends (triggered by a hidden command like `/end`). Display the structured feedback from the AI.                  |
| **Golden Records**     | **10 Golden Records.**     | Manually run 10 sessions and record the inputs/outputs. This will be your safety and regression test suite.                                                                       |

### Week 3: Accuracy, Testing & Deployment

| Focus               | Deliverable              | Action Items                                                                                                                                                                                |
| ------------------- | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Accuracy Check**  | **Regression Testing.**  | Run the 10 Golden Records through the system to confirm the model is consistently producing safe, accurate recommendations and correct feedback. Tweak the system prompt based on failures. |
| **Deployment**      | **MVP Hosted Live.**     | Deploy the FastAPI backend (on a service like Render or Railway) and the Next.js frontend (on Vercel or Netlify). Get a temporary domain name.                                              |
| **User Onboarding** | **Simple Landing Page.** | Create a single page explaining: 1) What the app is; 2) What it's testing; 3) The link to the app.                                                                                          |

### Week 4: Beta Launch & Validation

| Focus                   | Deliverable                             | Action Items                                                                                                                                                   |
| ----------------------- | --------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **User Recruitment**    | **Beta Group (20-30 students/tutors).** | Approach tutors you know or post in pharmacy student social groups (with permission). Offer 1 month of free access in exchange for detailed feedback.          |
| **Data Collection**     | **Feedback Sheet.**                     | Distribute a survey focusing on: **Clinical Accuracy**, **Patient Realism**, and **Usability**. Crucially, ask: **"Would you pay for this? If so, how much?"** |
| **Analyze and Iterate** | **Actionable Backlog.**                 | Analyze the feedback. Prioritize bugs and feature requests. This data will validate your pricing and define your Phase 2 roadmap.                              |

---

## 🌟 Strategic Next Steps for Commercialization

After the MVP launch, your focus shifts from building to selling.

1. **Solve the RAG Problem (The Safety Requirement):** You need to secure the clinical data.

- **Action:** Contact the Copyright Agency (Australia) and publishers like Wiley, PSA (Pharmaceutical Society of Australia), or Therapeutic Guidelines to discuss licensing options for AI/RAG use. _Note: This is a cost centre, but it makes the product salable._

2. **Focus on B2B Sales:** The Australian Medical Education market is large and growing ( billion AUD in 2024), and there's a strong push toward digital health and simulation.

- **Action:** Leverage your early data to create a compelling pitch deck: "We reduced clinical error rate in our beta group by X%." Target the **Heads of Pharmacy/Medical Simulation** at Australian universities.

3. **Implement Audio (The Premium Feature):** The **Web App + Audio** is the Phase 2 feature that justifies the **$14.99/month Premium Tier**.

- **Action:** Integrate the STT/TTS APIs and launch the premium audio tier based on the positive feedback from your beta testers.
