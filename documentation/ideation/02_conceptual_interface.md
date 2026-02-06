I'll provide you with the **structure and components** you would need to implement in a framework like React, Vue, or Streamlit, along with notes on how each section connects to your underlying Python/Gemini API code.

## 💊 Pharmacy Counselling Simulator Interface Prototype

The interface is designed to be clean, professional, and focus the student entirely on the counseling task, minimizing distractions.

---

### 1. Header & Status Bar

This section provides crucial information needed for the timed, regulated environment.

| Component             | Content / Functionality                                                                                   | API Connection Note                                                                                                                                                |
| --------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Timer**             | **10:00** ➡️ **00:00**. Displays remaining time. Changes color (e.g., green yellow red) as time runs out. | **Front-End Logic:** Client-side timer starts when the session begins. When it hits zero, it triggers the `end_session_and_get_feedback()` function on the server. |
| **Regulation Status** | **Australian Pharmacy Practice Mode** (Locked)                                                            | **System Prompt:** Confirms the AI is operating under your specific guidelines.                                                                                    |
| **Session Control**   | **⏸ Pause Session** / **🛑 End Session**                                                                 | **Front-End Logic:** Allows the student to stop early, triggering the evaluation phase.                                                                            |

---

### 2. Patient Interaction Pane (The Role-Play)

This is the central focus, simulating the communication.

#### A. Patient Details (Top Corner)

- **Patient:** **[Generated Name]**
- **Condition:** **[e.g., Acute Cold Symptoms]**
- **Personality:** **[e.g., Impatient]**

#### B. The Chat/Transcript Area

This area displays the turn-by-turn text of the conversation.

- **[9:55 AM] Patient:** "Good morning, I'm hoping you can help me. I woke up with a pounding headache." (This is the output of the initial `start_session()` call.)
- **[9:56 AM] Pharmacist (You):** "Hello, I'm Alex. I understand that headaches can be quite distracting. Before I recommend anything, I just need to ask a few quick questions..."
- **[9:57 AM] Patient:** "Yes, yes, can we hurry it up a bit? I'm double-parked."

#### C. Input Method (Supporting Audio)

This area handles the student's communication, accommodating your audio requirement.

| Component                     | Functionality                                                          | API Connection Note                                                                                                                            |
| ----------------------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| **🎙 Record Button**          | **(Default)** Student clicks to start recording their verbal response. | **Speech-to-Text (STT):** Captures audio, converts it to text, and sends the text as the `user_message` to your `continue_session()` function. |
| **🔠 Text Input**             | Allows the student to type their response as an alternative.           | **Text-to-Text:** Sends text directly to your `continue_session()` function.                                                                   |
| **🔊 Patient Audio Playback** | A small speaker icon next to the Patient's text response.              | **Text-to-Speech (TTS):** The server's response text is converted to an audio file and played back in the browser.                             |

---

### 3. Evaluation & Documentation Pane (Post-Session)

This section automatically appears once the session ends (time runs out or student clicks "End Session").

#### A. Formative Feedback

This section displays the detailed output of your `end_session_and_get_feedback()` call, ensuring the structured format is clear.

---

### **FEEDBACK FOR ALEX (PHARMACIST-IN-TRAINING)** ---

- **Strengths:**
- **Empathy:** You effectively acknowledged the patient's impatience ("I understand that headaches can be quite distracting") which helped build rapport.
- **Dosing:** Your recommendation for Paracetamol was accurate according to Australian guidelines (500mg tablets, 2 every 4-6 hours).

- **Areas for Improvement:**
- **Allergy History:** You did not ask specifically about allergies until the 8-minute mark. This is a crucial early step in history taking (refer to Guideline 4c).
- **Warnings:** You failed to counsel on the maximum daily dose (max ), which is vital for patient safety.

- **Adherence to PBA Guidelines:** **Pass** / **Fail** (Based on AI's final assessment)

#### B. Documentation Practice

This is a **required text box** where the student must complete the final task.

- **Instructions:** Summarise the interaction as you would in a patient record, following Australian pharmacy documentation standards.
- **Input Box:** (Large Text Area)
- **Button:** **Submit Documentation for Evaluation** (Submits text back to the server for the final evaluation step.)

## 🛠 Prototyping Summary

By separating your complex logic into **System Instructions** (Server Side) and providing a **Controlled Interface** (Client Side), you successfully prevent students from seeing and copying the master prompt while ensuring they follow all your criteria. The audio components (STT/TTS) bridge the gap between text-based API calls and the real-world verbal exchange you require.

