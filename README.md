# Churn Radar: Telecom Customer Churn Prediction & Retention System

An end-to-end data engineering, business intelligence, machine learning, and application suite built to analyze telecom customer attrition across **7,043 records** (26.54% churn rate; $139,131 lost monthly revenue) and identify high-risk subscribers before cancellation.

---

## Live Deployment & Executable Links
* **Interactive Dashboards (Power BI, Tableau, Looker Studio & Python):** [View Data Visualizations Folder & Live Links](Data%20Visualizations/)
* **Deployed Web App (Streamlit):** [View Streamlit App Folder & Live Link](Preprocessing%20and%20ML/)
* **Desktop Executable (C# Windows Forms):** [Desktop Executable.cs](Desktop%20Executable.cs) *(Compile via Visual Studio / .NET SDK to generate the `.exe` binary)*
* **Technical Documentation & User Manual:** [View Docs Folder](Docs/)

---

## System Requirements
* **Operating System:** Windows 10 / 11 (64-bit)
* **Python Environment:** Python 3.9+ (`pandas`, `numpy`, `matplotlib`, `seaborn`, `scikit-learn`, `catboost`, `joblib`, `streamlit`)
* **Database Server:** Microsoft SQL Server 2019+ & SQL Server Management Studio (SSMS)
* **.NET Runtime (Desktop App):** .NET Framework 4.7.2+ / .NET 6.0+ Desktop Runtime
* **BI Tools (Optional for local `.pbix` editing):** Microsoft Power BI Desktop

---

## Installation Steps

1. **Clone the Repository**
   ```bash
   git clone https://github.com/Catherine-Yousry/churn-radar.git
   cd churn-radar
   ```

2. **Install Python Dependencies**
   ```bash
   pip install pandas numpy matplotlib seaborn scikit-learn catboost joblib streamlit
   ```

3. **Restore / Initialize the SQL Server Database**
   * Open **SQL Server Management Studio (SSMS)** and connect to your local instance (`localhost` or `.\SQLEXPRESS`).
   * Create a database named `churnradarb` (`CREATE DATABASE churnradarb;`).
   * Import the preprocessed Telco dataset from `data/raw/` into a staging table, then execute [`SQLQuerychurnradar.sql`](SQLQuerychurnradar.sql) to build the normalized **3NF schema** (`customer`, `dependents`, `services`, `billing`), analytical views, and stored procedures (see [`Churn_Radar_ERD1.jpg`](Churn_Radar_ERD1.jpg) and [`Churn Radar Schema SSMS`](Churn%20Radar%20Schema%20SSMS)).

---

## Configuration Instructions

* **Streamlit Model Artifacts:** Ensure `Churn Radar Streamlit App.py`, `churn_model.pkl`, and `churn_model_metadata.json` reside in the same working directory so the application loads the serialized CatBoost pipeline (`0.44` decision threshold) without path errors.
* **C# Desktop App Database Connection:** Open [`Desktop Executable.cs`](Desktop%20Executable.cs) in your Visual Studio Windows Forms project and update the SQL connection string `Data Source` to match your local SQL Server instance:
  ```csharp
  Server=YOUR_SERVER_NAME;Database=churnradarb;Integrated Security=True;TrustServerCertificate=True;
  ```
* **Power BI Local Refresh (Optional):** Open the `.pbix` report inside [`Data Visualizations/`](Data%20Visualizations/) → **Transform data → Data source settings** and point the data source to your local dataset or SQL Server view.

---

## Execution Guide

### 1. Run the Streamlit Web App (Cloud or Local)
* **Cloud Deployment:** Access the deployed Streamlit link listed inside [`Preprocessing and ML/`](Preprocessing%20and%20ML/) (or [`Data Visualizations/`](Data%20Visualizations/)).
* **Local Execution:** Navigate to the folder containing the Streamlit script and model artifacts, then run:
  ```bash
  streamlit run "Churn Radar Streamlit App.py"
  ```
  Open `http://localhost:8501` in your browser, input subscriber details across the 19 predictive features, and click **Predict** to view churn probability (`>= 0.44` flagged) and recommended retention actions.

### 2. Run the C# Windows Forms Desktop Application
* Open [`Desktop Executable.cs`](Desktop%20Executable.cs) in a Visual Studio Windows Forms project, build in **Release** mode to produce the `.exe` executable, and press **F5** (or run the compiled `.exe` directly).
* Search subscribers by `customerID`, insert new records, update contract or churn status via stored procedures, or delete obsolete records.

### 3. Reproduce EDA & Model Training
* Run the notebooks inside [`EDA/`](EDA/) and [`Preprocessing and ML/`](Preprocessing%20and%20ML/) sequentially in Jupyter Notebook or VS Code to reproduce exploratory findings (peak churn among Month-to-month + Fiber optic + Electronic check customers) and CatBoost evaluation metrics (84.5% test recall, 0.85 ROC-AUC).

---

## Repository Structure
```text
├── data/raw/                     # Raw & preprocessed Telco customer datasets (7,043 rows)
├── EDA/                          # Exploratory data analysis & statistical notebooks
├── Preprocessing and ML/         # Feature engineering, CatBoost training, model artifacts & Streamlit app
├── Data Visualizations/          # Power BI, Tableau, Looker Studio & Python visual exports + live links
├── Docs/                         # Technical Documentation, User Manual & project reports
├── SQLQuerychurnradar.sql        # 3NF SQL Server DDL, views & stored procedures
├── Churn_Radar_ERD1.jpg          # Entity-Relationship Diagram (ERD)
├── Churn Radar Schema SSMS       # SQL Server Management Studio database diagram
└── Desktop Executable.cs         # C# Windows Forms CRUD application source code
```
