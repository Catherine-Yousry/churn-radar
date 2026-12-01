# Retention signal

A live churn app for the Telco churn project. It scores customers with the tuned CatBoost model and shows how the model was built and how well it works.

## Run it

```
pip install -r requirements.txt
streamlit run app.py
```

Copy `Telco_Customer_Churn_Preprocessed.csv` (exported by the notebook) into this folder. Without it the app still scores customers, but the live monitor, the model lab and the galaxy switch off.

## What is where

| File | What it does |
|---|---|
| `app.py` | Page setup, card styling, the sidebar controls, and the five tabs |
| `core.py` | Loads the model and data, scores, SHAP, metrics, palette |
| `ui_customer.py` | Customer controls (sidebar) and the Customer tab: live signal, flag line, why, what could change it, galaxy |
| `ui_live.py` | Live monitor: customers from a new Excel or CSV file arrive one by one with the model's prediction only. A second source replays known-outcome test customers to check the model |
| `ui_lab.py` | Model lab: curves, flag line and value explorer, what the model learned |
| `ui_batch.py` | Batch scoring: score an Excel or CSV file, get a warning when an edit moves a customer to likely to leave, or watch a file live |
| `score_server.py` | Local scoring server that the Excel sheet calls |
| `changes.py` | Reads Excel/CSV and compares two versions of a customer file |
| `ui_about.py` | How a customer becomes a score, how the model was picked, limits |

Colours: change `INK, TEAL, AMBER, ALARM` at the top of `core.py`. Theme: `.streamlit/config.toml`.

## Live Excel sheet

`churn_live.xlsx` scores customers right inside Excel. Each row gets a churn score and a state in the last columns, coloured red (likely to leave) or green (likely to stay). Edit any cell or type a new customer in the next empty row and the row updates by itself.

1. Double-click `start_scoring_server.bat` and leave the window open. It runs `score_server.py`, which loads the model and answers Excel on this computer only.
2. Open `churn_live.xlsx` and click Enable Editing if Excel asks.
3. Change a customer, or add one in the first empty row (rows 2 to 501 are ready).

It needs Excel for Windows (it uses the WEBSERVICE function). Excel for Mac and Excel on the web cannot do this.

## Share it

**Option 1: a link anyone can open (Streamlit Community Cloud)**

1. Put every file of this folder in a GitHub repo, including `Telco_Customer_Churn_Preprocessed.csv` and the hidden `.streamlit` folder. `app.py` must sit at the root of the repo.
2. Go to share.streamlit.io, sign in with GitHub, click Create app, then "Yup, I have an app".
3. Pick the repo, the branch and `app.py`. Under Advanced settings choose Python 3.12, then Deploy.
4. The first start takes a few minutes. You get a `https://<name>.streamlit.app` link to send.

Apps with no visitors for 12 hours go to sleep. Open the link a few minutes before a demo to wake it.
A public repo makes the model file and the CSV public too.

**Option 2: teammates run it on their own computer**

```
git clone <your-repo-url>
cd <repo-folder>
pip install -r requirements.txt
streamlit run app.py
```
