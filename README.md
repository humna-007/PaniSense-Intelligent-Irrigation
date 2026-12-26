# PaniSense

PaniSense forecasts soil water content for six sensor ports at an olive grove in Gallipoli, Italy. The website runs locally with Flask, vanilla JavaScript, SVG charts and bundled fonts. The field archive is historical. The latest complete window ends on **28 February 2023 at 23:45**.

## Quick start (after installation below)

Double-click **Start-PaniSense.cmd** or run this in a PowerShell terminal.

```powershell
py -3.13 src/app.py
```

Open [PaniSense](http://127.0.0.1:5050/). Keep the terminal open. Stop the server with Ctrl+C. If the address is already in use, check whether the website is already running before starting a second copy. No Node.js, Streamlit, API key or separate frontend server is needed.

The web interface, fonts, images and inference work offline once installed and prepared.

### Demonstration

1. Open **Dashboard**. Switch the soil moisture chart from averages to a depth. Move the pointer, touch the chart, or focus the chart and press the arrow keys.
2. Open **Forecast**. Select **LSTM**, **B**, **30 cm**, **Port 1**, **Field archive**. Choose **1 October 2022**, **23:45**, and run. All four horizons have later readings for comparison. The last available date in February has no later observations.
3. Change to **60 cm**, **Port 2** and **FNN**. Run again. Use **Review irrigation** to inspect this run alongside rain and flow.
4. Open **Analytics** to compare the original recorded test or validation scores, filtered by input setting, port and metric. Lower MAE and RMSE are better. Higher R² is better.

**Dry-soil warning.** A warning is raised when the current or any forecast value falls below the 20th percentile of that sensor's training-period moisture. This is an experimental, data-derived limit, not an agronomic threshold, and the app does not recommend water volumes.

## Install from a fresh checkout

Use 64-bit Python 3.13. In VS Code, install the Python and Python Debugger extensions, open this directory, then choose Terminal → New Terminal. These PowerShell commands avoid activation policy issues.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe src/prepare_data.py
.\.venv\Scripts\python.exe src/forecast.py --models RandomForest FNN LSTM --ports Port1 Port2 --setting B
.\.venv\Scripts\python.exe src/app.py
```

Select **Python: Select Interpreter** in the VS Code command palette and choose `.venv\Scripts\python.exe`. The included launch configuration also supports F5. For notebook and plotting dependencies, install `requirements.txt` in the same environment. Use an isolated environment to avoid conflicts with unrelated packages.

The pre-fit command is optional and can take several minutes on CPU. Without it, choose **Run forecast** to fit an uncached model on demand. Persistence runs immediately. The dashboard uses Random Forest for Port 1 when cached and otherwise shows the explicitly labeled Persistence baseline. Other combinations train on first request. Training is serialized so that a second request can wait without starting a duplicate fit. Return to Forecast in the same tab to resume viewing progress.

### Restore the data

The GitHub download excluded raw data and the master CSV via `.gitignore`. Both reference archives match the published checksums in Bruni, Selicato, Vivaldi, Vurro and Berardi, [Time–Series Analysis and Learning Approaches for Soil Moisture Prediction in Precision Irrigation, v2](https://doi.org/10.5281/zenodo.20665025).

`src/prepare_data.py` reuses an existing master CSV. Otherwise it uses the raw workbooks, downloading [data.zip](https://zenodo.org/records/20665025/files/data.zip?download=1) if required, verifies the published MD5 `aca79c2afdaa23de91202fb6216e1c75`, extracts only the four required workbooks and calls the original builder. If the download stops, rerun the command or save the complete data.zip beside this README. Keep copies of any customized data before rebuilding.

| Files under `data/raw/dati/` | Use |
| --- | --- |
| `SoilWaterContent.xlsx` | Six moisture channels |
| `Porta1Completa.xlsx` | Port 1 temperature and saturation |
| `Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx` | Rain and air temperature |
| `TREND_Portata_Uliveto_date_convertito.xlsx` | Irrigation flow |

To rebuild deliberately from the workbooks, run `python src/build_dataset.py`. This rewrites `data/processed/master_15min.csv`. Restart the app after changing data, code or dependencies. The verified v2 build has 58,388 rows, 48,523 complete six-port records and 198 contiguous moisture blocks. The timestamps and first readings match the supplied reports.

## Forecast inputs and interpretation

- Each of the 96 readings covers a 15-minute interval. Ports 1, 3 and 5 are at 30 cm. Ports 2, 4 and 6 are at 60 cm. The dashboard averages three sensors per depth. A forecast is for one selected port.
- Setting A uses that port's water content and rain. Setting B adds irrigation flow. Temperature is displayed as context. The original preprocessing, gap rules, split boundaries and training hyperparameters still apply.
- In **Field archive**, only complete windows after validation are offered. Later observations are looked up separately within the same contiguous block. Missing measurements are shown as unavailable. The chart uses equally spaced categories for the four individual horizons. Lines connect those estimates for readability.
- Choose **Download input CSV** for a real example, then **Import CSV** to evaluate your own window. Include a header with `timestamp`, the selected port such as `Port1`, `rain_15min`, and for B, `irrigation_flow_ls`. Other columns are ignored. Use exactly 96 consecutive local quarter-hour timestamps such as `2022-10-01T00:00`, moisture fractions from 0 to 1, nonnegative rain totals in mm per interval, and nonnegative flow in L/s. Keep files under 120 kB. Imported readings stay in memory and never replace the training data. Use the same sensor scale and units as the training study.
- The API returns fractions. The website multiplies by 100 and reports changes in percentage points. Predictions are displayed without clipping. Original MAE and RMSE are in fractional units.

## Integration and source changes

| File | Role |
| --- | --- |
| New `web/` | HTML shell, CSS, page logic in app.js, reusable UI and charts, SVG logo, grove illustration, Inter and Plus Jakarta Sans with licenses |
| New `src/app.py` | Loopback Flask server, input validation, historical window selection, JSON responses and training queue |
| New `src/forecast.py` | Adapter for the original model runners, feature extraction, local model caching and inference |
| New `src/prepare_data.py` | Checksum-verified data restoration |
| New `tests/test_app.py` | Site, validation, feature parity, metrics and inference tests |
| New `requirements-web.txt`, `Start-PaniSense.cmd`, `.vscode/launch.json` | Tested runtime versions and launch helpers |
| Updated `src/baselines.py`, `src/train_fnn.py`, `src/train_lstm.py` | Optional port selection and callback to capture each fitted estimator or LSTM state and scaler. Original direct experiment entry points still evaluate all ports. |
| Updated `src/features.py` | Shared Persistence identity function, also called by the baseline evaluation |
| Updated `requirements.txt`, `.gitignore`, `README.md` | Include the runtime, exclude local data/models and describe setup |

The original tabular and LSTM sample builders are called with zero target offset only when extracting features from a completed input window. The target is discarded. Models are trained on the configured 4, 24, 96 and 192 step offsets (1, 6, 24 and 48 hours). The scaler is fitted only on training inputs. FNN selection uses validation RMSE. Persistence repeats the most recent measurement.

The local cache in `outputs/models/` is keyed by data, source and package versions. Load only trusted, locally generated joblib files. Each combination stores all four horizons. Local fitting runs one port at a time, so the seeded LSTM initialization sequence can differ from an all-port run. Some FNN candidates reached the original 200-iteration limit. The archived scores describe the original experiments and do not certify the local weights.

### API

The browser uses same-origin Fetch calls. This is a local demonstration server, bound to 127.0.0.1 with debug mode off.

| Endpoint | Contract |
| --- | --- |
| GET `/api/overview` | Depths, ports, models, horizons, cache availability, selectable timestamps and latest history |
| GET `/api/metrics` | Original metric rows for each model, split, setting, port and horizon |
| POST `/api/forecast` | JSON model, setting, port and optional time or CSV text. Returns history, forecast points, optional later observations and null decision fields. HTTP 202 indicates training. Poll with the same body. |

```powershell
$body = @{model="LSTM"; setting="B"; port="Port1"; time="2022-10-01T23:45"} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5050/api/forecast -ContentType application/json -Body $body
```

Run the suite from the project root with the same Python interpreter as the server.

```powershell
python -m unittest discover -s tests -v
```

Data-dependent tests skip when the master file is absent. The cache test checks all locally available estimators against both input paths. Run the pre-fit command first on a fresh checkout. NumPy 2.5 can produce deprecation warnings from joblib during reload.

## Results

Persistence has a lower mean test MAE than Random Forest, FNN and LSTM at all four horizons in both settings (`outputs/metrics/`). The learned models do not yet improve on this baseline.

`python src/experiments.py` writes `experiments_results.csv` (Setting B samples):

* **Input ablation:** for Random Forest, adding rainfall and irrigation lowers MAE at 1 h and 6 h, but not clearly at 24 h or 48 h. For the FNN, extra inputs generally increased test error.
* **Unseen sensor:** a Random Forest trained on the other two sensors at the same depth has errors of similar size to same-sensor training.

The validation period (Aug–Sep 2022) is in the irrigation season and the test period (Oct 2022–Feb 2023) is outside it.

## Limitations

The LSTM soil-only ablation, walk-forward evaluation and per-irrigation-event error analysis were not carried out. Results come from one field and may not generalise.

## Authors

Humna Shaukat (F24607074) and Sarah Obaid (F23607030), National University of Technology.
