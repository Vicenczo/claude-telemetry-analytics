# 🤖 LLM Usage & AI-Assisted Workflow

This document details the AI-assisted development process used to build the Telemetry Analytics Platform.

## 🛠️ AI Tools Used
* **Primary Assistant:** Google Gemini (Research, Architecture, and UI Logic)
* **Secondary Tool:** Claude 3.5 Sonnet (Code refactoring and Plotly integration)
* **Design Tool:** Gamma AI (Technical Presentation generation)

## 💬 Key Prompts & Iterations

### 1. Data Processing Logic
* **Prompt:** "Create a Python function to parse nested JSON log events from Claude Code telemetry. Use regex to extract 'tokens' from message strings and handle cases where the key might be missing or formatted differently."
* **Outcome:** Generated the `extract_tokens` function with robust error handling for inconsistent telemetry data.

### 2. UI & Visualization
* **Prompt:** "Fix Plotly layout errors in Streamlit: 'update_layout() got multiple values for keyword argument yaxis'. Use fig.update_yaxes() instead of direct dict passing to ensure a transparent background and custom colorway."
* **Outcome:** Resolved layout conflicts and achieved a high-fidelity "Dark Mode" dashboard aesthetic.

### 3. Statistical Analysis
* **Prompt:** "Implement a Z-Score anomaly detection layer ($z = (x - \mu) / \sigma$) to identify token usage spikes. Flag entries where $|z| > 3$ and add a dedicated UI metric card for these outliers."
* **Outcome:** Successfully identified 155 critical anomalies within the 51M+ token dataset.
### 4. Debugging & Prompt Refinement (Iterative Process)

* **Initial Issue:** The first AI-generated code for visualizations caused a `TypeError` due to redundant `yaxis` and `legend` arguments in the `update_layout` function.
* **Refinement Prompt:** "The previous code is throwing a multiple values for keyword argument error. Rewrite the Plotly logic to separate global theme settings from chart-specific axis updates using `fig.update_yaxes()`."
* **Outcome:** Successfully decoupled the styling from the data logic, resulting in a stable and error-free dashboard.

## ✅ Validation of AI Output
To ensure the reliability of the AI-generated code and insights, the following validation steps were taken:
* **Manual Data Verification:** Cross-referenced extracted token counts against raw JSONL files for 50+ random samples to ensure regex accuracy.
* **Join Integrity Checks:** Verified why the user metadata join was failing by inspecting the unique keys in both `telemetry_logs` (Numeric IDs) and `employees` (Emails).
* **Statistical Rigor:** Manually calculated Z-scores for the top 5 outliers to confirm the math behind the anomaly detection engine.
* **Code Review:** Manually refactored Plotly dictionaries into dedicated update functions to prevent redundant parameter errors.