# Breast Cancer Classification ML Pipeline

A Python machine learning pipeline for preparing data, training classification models, and evaluating machine learning algorithms on the Wisconsin Diagnostic Breast Cancer dataset.

## Overview

This project explores how machine learning can be used to classify breast tumour measurements as **benign (B)** or **malignant (M)**. It focuses on building a structured, reproducible pipeline that covers data preparation, feature selection, model training, and performance evaluation.

The project also explores unsupervised learning to investigate whether tumour measurements form meaningful clusters without using diagnosis labels during clustering.

> **Disclaimer:** This project is for educational purposes only. It is not a clinically validated diagnostic system and must not be used to make medical decisions.

## Web app

The repo also contains a server-rendered FastAPI web app: the research workspace front door that will later serve model predictions. People create an account with a username and email, and sign in with a single-use six-digit code sent by email. There are no passwords.

Live link: _not deployed yet_.

### Features

- Sign up, sign in with an emailed code, sign out
- Codes are random, stored only as a keyed hash, expire after `OTP_EXPIRE_MINUTES`, work once, and are burned after 5 wrong guesses
- Rate limits per IP and per email on sign-up, code requests and code guesses
- CSRF tokens on every form; auth JWT in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie
- Welcome and new-sign-in notification emails (failures never block the user)

### Tech stack

FastAPI, Jinja2 templates, Bootstrap 5 (CDN), SQLAlchemy 2 + PostgreSQL, Alembic, Pydantic v2 + pydantic-settings, python-jose, Resend for email, uv, Ruff, pytest.

### Setup

```bash
uv sync
cp .env.example .env                 # then fill in the values (see comments in the file)
uv run alembic upgrade head
uv run fastapi dev app/main.py       # http://localhost:8000
```

Generate `SECRET_KEY` and `SESSION_SECRET_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Codes are only delivered when `RESEND_API_KEY` is set and `EMAIL_ENABLED=True`.

There is no admin role yet, so there is no `scripts/create_admin.py`.

### Running tests

Tests need a PostgreSQL database named `<POSTGRES_DB>_test` (e.g. `breast_cancer_test`). The suite rebuilds its schema from the migrations on every run.

```bash
createdb breast_cancer_test
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

### Pages

| URL | Who can see it |
|---|---|
| `/` | Everyone: redirects to sign-up, or to the account page when signed in |
| `/auth/sign-up` | Everyone |
| `/auth/sign-in` | Everyone |
| `/auth/sign-in/code` | Someone who has just asked for a code |
| `/auth/sign-out` (POST) | Signed-in users |
| `/admin/account` | Signed-in users (others are redirected to sign in) |
| `/healthz` | Everyone (health check) |

### Deployment

- Build: the `Dockerfile` (`python:3.12-slim` + uv). Start: runs `alembic upgrade head`, then uvicorn with `--proxy-headers` so client IPs and `https://` links are right behind Render/Railway.
- Set every key in `.env.example`; leave `COOKIE_SECURE=True`. `DATABASE_URL` may be a `postgres://` URL.
- Rate limits are kept in memory, so run a single instance (or move them to Redis first).
- `compose.yaml` runs the app with a local Postgres for development.

Non-obvious decisions are recorded in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Objectives

- Build a structured Python pipeline for preparing data for machine learning.
- Separate input features from the target variable and exclude irrelevant identifiers.
- Apply appropriate preprocessing and feature scaling without data leakage.
- Train and compare multiple supervised machine learning algorithms.
- Explore unsupervised learning using clustering algorithms.
- Evaluate model performance using classification metrics and visualisations.
- Organise the implementation into reusable Python classes and methods.

## Dataset

**Dataset:** Wisconsin Diagnostic Breast Cancer (WDBC)

The dataset contains numerical measurements computed from digitised images of fine-needle aspirates of breast masses.

The target variable is `diagnosis`:

| Label | Meaning |
|---|---|
| `B` | Benign |
| `M` | Malignant |

The dataset also includes an identifier column and numerical features describing characteristics such as radius, texture, perimeter, area, smoothness, compactness, concavity, and symmetry.

The identifier is excluded from the model features because it does not represent a meaningful tumour measurement.

## Machine Learning Algorithms

### Supervised Learning

The pipeline implements the following classification algorithms:

- **Logistic Regression** — a baseline classification model.
- **Decision Tree** — learns decision rules from feature values.
- **Random Forest** — combines multiple decision trees.
- **Support Vector Machine (SVM)** — learns a decision boundary between classes.

### Unsupervised Learning

The pipeline also explores:

- **K-Means Clustering** — groups observations based on feature similarity.
- **Agglomerative Clustering** — builds a hierarchical grouping of observations.

Clustering is evaluated separately from supervised classification. Cluster IDs are arbitrary and do not automatically correspond to benign or malignant diagnoses.

## Pipeline Design

The project is organised into stages to make the data-processing workflow easier to understand, test, and maintain.

1. **Data Loading:** Load the CSV dataset into a pandas DataFrame.
2. **Data Inspection:** Examine the dataset structure, data types, missing values, duplicate records, and target distribution.
3. **Data Cleaning:** Remove irrelevant columns and handle any identified data-quality issues.
4. **Feature and Target Separation:** Exclude the identifier and separate the numerical input features (`X`) from the diagnosis target (`y`).
5. **Data Splitting:** Create training and testing sets for supervised model evaluation.
6. **Preprocessing:** Scale features where appropriate, fitting preprocessing steps on the training data only.
7. **Model Training:** Train the selected supervised algorithms and perform clustering using feature data without diagnosis labels.
8. **Evaluation:** Compare classification results using appropriate metrics and visualisations.

## Evaluation Metrics

Supervised models are evaluated using:

- Accuracy
- Precision
- Recall
- F1-score
- Confusion matrices

Recall for the malignant class is particularly important to examine because a false negative means a malignant case was classified as benign.

Clustering results are analysed separately, using suitable clustering evaluation methods where appropriate. Any comparison against known diagnoses is treated as an external evaluation rather than part of the clustering training process.

## Technologies Used

- **Python** — core programming language
- **pandas** — data manipulation and preparation
- **NumPy** — numerical operations
- **scikit-learn** — preprocessing, model training, and evaluation
- **Matplotlib** — charts and visualisations
- **Jupyter Notebook** — interactive development and experimentation

## Getting Started

### Prerequisites

- Python 3.10 or later
- pip
- Jupyter Notebook or JupyterLab

### Installation

Clone the repository:

```bash
git clone https://github.com/YOUR-USERNAME/breast-cancer-ml-pipeline.git
cd breast-cancer-ml-pipeline
```

Replace `YOUR-USERNAME` with your GitHub username.

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the virtual environment.

**macOS or Linux:**

```bash
source .venv/bin/activate
```

**Windows:**

```powershell
.venv\Scripts\activate
```

Install the required libraries:

```bash
pip install pandas numpy scikit-learn matplotlib jupyter
```

### Run the Project

Launch Jupyter Notebook:

```bash
jupyter notebook
```

Open the project notebook and execute the cells in order.

Ensure the dataset is placed in the location expected by the notebook.

## Results

Model performance should be reported here after running the complete pipeline.

Include a comparison table with the measured accuracy, precision, recall, and F1-score for each supervised classifier. Add confusion matrices and relevant charts to help explain the results.

Do not assume that the model with the highest accuracy is automatically the best model. Consider the balance between false positives and false negatives, particularly for malignant cases.

## Limitations and Future Improvements

Potential future improvements include:

- Hyperparameter tuning and cross-validation.
- More detailed error analysis and feature-importance analysis.
- A reproducible dependency file such as `requirements.txt`.
- Automated tests for data preparation and model evaluation.
- A FastAPI endpoint to serve predictions from a trained model.
- A simple interface to demonstrate model predictions.
- Model versioning and monitoring.

## Author

**Abdulazeez Akande**

Software Engineering graduate developing practical skills in backend engineering, machine learning, and applied AI.

This project forms part of my ongoing development in Python, machine learning, and AI engineering.