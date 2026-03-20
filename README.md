# ⬡ Telemetry.Analytics Platform

High-performance dashboard for monitoring Claude Code event streams, token consumption, and developer activity.

## 🚀 Core Features
- **Live Telemetry Dashboard:** Built with Streamlit and Plotly for sub-second data visualization.
- **Deep Token Extraction:** Advanced regex parsing of nested JSON log events to quantify API usage.
- **Join Diagnostic Engine:** Real-time monitoring of schema consistency between telemetry IDs and employee databases.
- **Statistical Anomaly Detection:** Outlier identification using Z-Score analysis to flag unusual usage spikes.

## 🛡️ Statistical Anomaly Detection
To prevent API credit exhaustion and identify runaway processes, the platform implements a statistical layer:
- **Algorithm:** Z-Score Method.
- **Formula:** $$z = \frac{x - \mu}{\sigma}$$
- **Threshold:** Any log entry with $|z| > 3$ is flagged as a "Critical Anomaly". 
- **Result:** **155 anomalies** detected in the current dataset, providing immediate insights into high-cost events.

## 🏗️ Production Scaling (Roadmap)
For enterprise-level deployment, the architecture is designed to evolve:
1. **Streaming Ingestion:** Replacing batch JSONL processing with **Apache Kafka** for real-time telemetry.
2. **Analytical Storage:** Transitioning from SQLite to **ClickHouse** or **BigQuery** for high-concurrency OLAP queries.
3. **ML-Based Detection:** Implementation of **Isolation Forests** for multi-dimensional anomaly detection.

## 🛠️ Tech Stack
- **Frontend:** Streamlit (Custom Dark Theme)
- **Data Engine:** Pandas, NumPy
- **Visuals:** Plotly Express
- **Database:** SQLite3