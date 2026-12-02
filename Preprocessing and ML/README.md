# Customer Churn Prediction — Retention Signal

An end-to-end customer churn prediction project built with Python and Scikit-learn, with an interactive Streamlit application for individual scoring, live monitoring, batch scoring, and model transparency.

The application is called **Retention Signal**. It uses the saved machine-learning pipeline to estimate a customer's churn risk and flags customers whose predicted churn probability meets or exceeds the selected threshold.

> **Live application:** Add the deployed Streamlit URL here.  
> **Repository:** Add the GitHub repository URL here.

## Application Preview

### Customer scoring

Adjust a customer's profile using the sidebar controls or choose one of the example customer profiles. The Customer tab displays the churn-risk score, whether the customer crosses the flag threshold, and the strongest signal shown by the application.

![Customer scoring screen](assets/customer-scoring.png)

### Live monitor

The Live monitor simulates customers arriving over time. It supports a file-based source or test customers with known outcomes, and displays running monitoring statistics such as customers seen, customers flagged, leavers caught, leavers missed, false alarms, and running Recall.

![Live monitor screen](assets/live-monitor.png)

### Batch scoring

Upload an Excel or CSV customer file to score multiple records. The interface also offers downloadable Excel and CSV templates and a demo option using unseen test customers.

![Batch scoring screen](assets/batch-scoring.png)

### Model transparency

The model overview explains the scoring flow from the customer record through numerical and categorical preprocessing, the CatBoost model, and the final risk score. It also summarizes the model-selection process and candidate-model comparison.

![Model overview screen](assets/model-overview.png)

## Application Features

- **Interactive customer scoring:** Change customer attributes and see the risk score and flag state update.
- **Example customer profiles:** Load preset scenarios such as a fresh fiber line, a settled two-year DSL customer, or a senior customer with a high bill.
- **Risk threshold display:** Show the active flag line and explain whether a score is above or below it.
- **Live monitor:** Process customers sequentially, with controls for starting/stopping the stream, changing speed, moving to the next customer, skipping ahead, and restarting.
- **Monitoring metrics:** Track flagged customers, leavers caught, leavers missed, false alarms, and running Recall when known outcomes are available.
- **Batch scoring:** Upload `.xlsx` or `.csv` files, download input templates, and review scored customer records.
- **Model transparency:** Explain the preprocessing and model stages, show model-selection context, and document the active model and threshold.

## Machine Learning Project

### Objective

Predict which telecom customers are likely to churn so that retention teams can prioritize customers who may need attention. Recall is an important project priority because failing to identify a customer who churns can mean a missed retention opportunity.

### Dataset and preparation

The project uses the Telco Customer Churn dataset. The notebook inspects data quality, converts `TotalCharges` to a numeric feature, and prepares the `Churn` target.

The notebook's saved artifact records the model's input feature names and target mapping:

```python
{"No": 0, "Yes": 1}
```

### Preprocessing

Preprocessing is included in the Scikit-learn pipeline to keep transformations fitted on training data within each cross-validation fold.

| Feature type | Pipeline steps |
|---|---|
| Numerical | Median imputation → `StandardScaler` |
| Categorical | Most-frequent imputation → `OneHotEncoder(handle_unknown="ignore")` |

A `ColumnTransformer` applies the appropriate pipeline to each feature group. The preprocessor is then combined with each estimator in a single `Pipeline`.

### Model development and selection

The notebook compares five candidate models:

- Logistic Regression
- Random Forest
- XGBoost
- LightGBM
- CatBoost

The initial model comparison uses 5-fold stratified cross-validation. Hyperparameter tuning uses `GridSearchCV` for Logistic Regression and `RandomizedSearchCV` for the tree-based and boosting models. The notebook evaluates candidates on a separate validation set and selects the classification threshold using validation data.

### Saved model from the documented notebook run

| Item | Result |
|---|---|
| Selected model | Tuned CatBoost |
| Selected threshold | 0.44 |
| Threshold selection rule | Maximize Precision subject to Recall ≥ 0.80 |
| Main project priority | Recall |

### Final test-set performance

The notebook reports the following results on the untouched test set at threshold `0.44`:

| Metric | Result |
|---|---:|
| Accuracy | 72% |
| Precision | 48.8% |
| Recall | 84.5% |
| F1-score | 0.62 |
| ROC-AUC | 0.85 |
| PR-AUC | 0.67 |

At this threshold, the model identified 316 of 374 customers who churned. It missed 58 churners and incorrectly flagged 331 customers who stayed. This is the trade-off associated with prioritizing churn detection: relatively high Recall alongside a lower Precision.

## How the Application Scores a Customer

1. The app collects customer attributes using the expected input feature names.
2. The saved preprocessing pipeline handles missing values, scales numerical features, and encodes categorical features.
3. The fitted CatBoost model produces a churn probability.
4. The app compares the probability with the threshold stored in the model artifact.
5. A customer is flagged when:

   ```python
   churn_probability >= threshold
   ```

The threshold is stored with the model artifact; the app should not maintain a separate hard-coded threshold that could become inconsistent with the saved model.

## Run Locally

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd YOUR_PROJECT_FOLDER
```

Replace the placeholders with the actual repository URL and folder name.

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Check the required files

Make sure the repository contains the Streamlit entry point and the model artifact files expected by the application, including:

- `app.py`
- `churn_model.pkl`
- `churn_model_metadata.json`
- `requirements.txt`

The notebook and source dataset can also be included for reproducibility.

### 4. Start Streamlit

```bash
streamlit run app.py
```

Open the local URL printed in the terminal (typically `http://localhost:8501`).

## Model Artifact

The notebook exports a Joblib artifact containing a dictionary with the fitted pipeline and supporting information. It is **not just a bare estimator**.

Example loading and prediction:

```python
import joblib

artifact = joblib.load("churn_model.pkl")

model = artifact["model"]
threshold = artifact["threshold"]
feature_names = artifact["features"]

probabilities = model.predict_proba(customer_data[feature_names])[:, 1]
predictions = (probabilities >= threshold).astype(int)
```

The fitted preprocessing steps are already part of `model`. Do not fit a new scaler or encoder in the Streamlit app.

The notebook also exports `churn_model_metadata.json`, which contains information such as the model name, threshold, feature groups, target mapping, and final test metrics. Keep the `.pkl` and `.json` files from the same completed notebook run.

## Project Structure

```text
customer-churn/
│
├── app.py
├── Customer_Churn_ML_Preprocessing_final.ipynb
├── Telco-Customer-Churn.csv
├── churn_model.pkl
├── churn_model_metadata.json
├── requirements.txt
├── README.md
└── assets/
    ├── customer-scoring.png
    ├── live-monitor.png
    ├── batch-scoring.png
    └── model-overview.png
```

Adjust the names in this tree if your actual repository uses different filenames.

## Important Notes

- The test set must remain separate from model training, model selection, and threshold selection.
- The notebook retains the missing `TotalCharges` values for investigation; the numerical imputer handles missing values during model fitting.
- The saved preprocessing pipeline should be reused as-is for inference.
- Monitoring statistics shown in the Live monitor depend on the selected customer source and the records processed in that session; they are not the model's fixed test-set metrics.
- Feature importance describes how the fitted model relies on features in the selected evaluation setup. It does not establish causation.
- A churn-risk score is a model estimate, not a guarantee that a customer will leave.

## Technologies

- Python, pandas, NumPy
- Scikit-learn
- CatBoost, XGBoost, LightGBM
- Joblib
- Streamlit
- Matplotlib

## Possible Future Improvements

- Add authentication and role-based access for retention teams.
- Store scoring history for longitudinal monitoring.
- Connect the app to a live customer database or CRM.
- Monitor data drift and model performance as new outcomes become available.
