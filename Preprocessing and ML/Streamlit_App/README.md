# Streamlit app: Retention signal

This folder is the Streamlit app of the Churn Radar project. It scores telecom customers with the trained churn model and shows the result in a Streamlit app, a live Excel sheet and a batch tool. It uses the public IBM Telco customer churn data: 7,043 customers and 19 customer fields.

Live app: add the Streamlit link here after deploying.

The notebook that trains the model is in `Preprocessing and ML/notebooks/` of this repository. The model files in this folder are a copy of the trained pipeline, so the app runs on its own.

## Results

Measured on 1,409 customers the model never trained on, with the flag line at 0.44.

| Metric | Value | In plain words |
|---|---|---|
| Recall | 0.845 | Of every 100 customers who left, 84 were flagged |
| Precision | 0.488 | About half of the flagged customers really left |
| F1 | 0.619 | Balance of the two |
| Accuracy | 0.724 | A model that flags nobody scores 73% |
| ROC-AUC | 0.848 | How well scores separate leavers from stayers |
| PR-AUC | 0.668 | Same, stricter when leavers are the minority |

Counts: 316 leavers caught, 58 missed, 331 false alarms, 704 correct stays. The project put recall first on purpose, so false alarms are the price of catching most leavers.

## How the model was built

The steps are in the notebook in `Preprocessing and ML/notebooks/`.

1. Split the data once: 60% train, 10% validation, 10% for feature importance, 20% kept untouched for the final test.
2. Set a bar to beat with a model that predicts nobody leaves.
3. Tune five candidates (Logistic Regression, Random Forest, XGBoost, LightGBM, CatBoost) with 5-fold cross-validation.
4. Compare them on the validation set and pick the best recall. CatBoost won.
5. Choose the flag line on validation data: the highest precision that keeps recall at 80% or more. That gave 0.44.
6. Refit on the 80% of data that is not the test set, then score the test set once.

## Run the app

From this folder:

```
pip install -r requirements.txt
streamlit run app.py
```

The app looks for the customer CSV in `data/` or next to `app.py`. Without it the app still scores customers, but the live monitor, the model lab and the galaxy switch off.

## What is in the app

- **Customer:** build a customer in the sidebar and watch the risk signal move. See why the score is high, what would lower it, and where the customer sits among real customers.
- **Live monitor:** customers from a new Excel or CSV file arrive one by one with the model's prediction. A second source replays customers with known outcomes to check the model.
- **Model lab:** ROC and precision-recall curves, a flag line slider, a value calculator with editable assumptions, and what the model learned.
- **Batch scoring:** score an Excel or CSV file, get a warning when an edit moves a customer to likely to leave, or watch a file live on this computer.
- **About the model:** how a customer becomes a score, how the model was picked, and its limits.

## Live Excel sheet

`excel_live/churn_live.xlsx` scores each row inside Excel and colours it red (likely to leave) or green (likely to stay).

1. Double-click `excel_live/start_scoring_server.bat` and leave the window open.
2. Open `churn_live.xlsx` and click Enable Editing.
3. Change a customer, or type a new one in the next empty row.

It needs Excel for Windows because it uses the WEBSERVICE function.

## Tests

```
python tests/run_all.py
```

The tests run the whole app without a browser. They check that the score in the app equals a direct call to the model, that the live monitor reproduces the notebook's test results, how Excel and CSV files with mistakes are handled, and that a customer who changes state after an edit triggers the warning. Give it a few minutes.

## Folder layout

```
app.py, core.py, changes.py, ui_*.py   the Streamlit app
churn_model.pkl                        trained pipeline (preprocessing and CatBoost)
churn_model_metadata.json              flag line, features, test metrics
data/                                  the customer data
excel_live/                            live Excel sheet and its scoring server
tests/                                 automated tests
```

## Things to keep in mind

- The score is a risk score from 0 to 1, not a probability. The model weights leavers more during training, so use the score to rank customers.
- The data is one public sample of 7,043 customers. It shows what happened in this data, not what a given operator should expect.
- The what-if levers re-score a customer with one field changed. That shows what customers like this tend to do, not that the change would keep them.
- The test set was used once. Model choice and the flag line were decided on validation data.

## Deploy on Streamlit Community Cloud

In share.streamlit.io choose this repository, set the main file path to `Streamlit_App/app.py`, and pick Python 3.12 in the advanced settings. The requirements file next to the main file is used. Deploying needs admin permission on the repository, so the repository owner has to do it.

## Data

IBM Telco customer churn sample data, as used in the notebook.
