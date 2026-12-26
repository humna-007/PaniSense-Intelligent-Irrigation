"""Local, same-origin PaniSense application. Run python src/app.py."""
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Lock

from flask import Flask, jsonify, request
import numpy as np
import pandas as pd
from werkzeug.exceptions import HTTPException

from config import (ALL_PORTS, BASE_DIR, DEPTH_PORTS, HORIZON_STEPS, INTERVAL_MINUTES,
                    LOOKBACK_STEPS, METRICS_DIR)
from forecast import (FLOW, MASTER, MODELS, RAIN, SETTINGS, STEP, dataset, origins,
                      predict, ready, train, window_at)

app = Flask(__name__, static_folder=str(BASE_DIR / "web"), static_url_path="/assets")
app.config.update(MAX_CONTENT_LENGTH=128 * 1024, TRUSTED_HOSTS=["localhost", "127.0.0.1"])
app.json.sort_keys = False
worker = ThreadPoolExecutor(max_workers=1)
lock = Lock()
jobs = {}


DRY_QUANTILE = 0.20


def dry_threshold(setting, port):
    """Experimental, data-derived limit: 20th percentile of training-period moisture."""
    frame = dataset()
    train = (frame.index <= pd.Timestamp(SETTINGS[setting][1]["train_end"])) & (frame.swc_block_id > 0)
    return float(frame.loc[train, port].quantile(DRY_QUANTILE))


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.errorhandler(HTTPException)
def bad_request(exc):
    return jsonify(error=exc.description), exc.code


@app.errorhandler(ValueError)
def bad_input(exc):
    return jsonify(error=str(exc)), 400


@app.errorhandler(Exception)
def unexpected(exc):
    app.logger.exception("Application error")
    return jsonify(error="Unable to complete this request. Check the server log."), 500


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M")


def number(value):
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def observations(frame):
    fields = [*ALL_PORTS, RAIN, FLOW, "air_temp_avg_15min", "Port1:SoilTemperature"]
    return {"time": [stamp(t) for t in frame.index],
            **{col: [number(v) for v in frame[col]] for col in fields if col in frame}}


@app.get("/api/overview")
def overview():
    response = dict(depths=DEPTH_PORTS, horizons=list(HORIZON_STEPS), models=MODELS,
                    steps=LOOKBACK_STEPS, interval=INTERVAL_MINUTES, settings=list(SETTINGS))
    if not MASTER.exists():
        return jsonify(**response, unavailable="Run python src/prepare_data.py to restore the field data.")
    dates = {s: [stamp(t) for t in origins(s)] for s in SETTINGS}
    setting = next((s for s in ("B", "A") if dates[s]), None)
    if not setting:
        return jsonify(**response, unavailable="No complete test windows. Check the master dataset.")
    cache = {s: {m: [p for p in ALL_PORTS if ready(m, s, p)] for m in MODELS} for s in SETTINGS}
    return jsonify(**response, dates=dates, ready=cache, setting=setting,
                   history=observations(window_at(setting, None)))


@app.get("/api/metrics")
def metrics():
    rows = []
    missing = []
    for name in ("baselines", "fnn", "lstm"):
        path = METRICS_DIR / f"{name}_results.csv"
        if not path.exists():
            missing.append(name)
            continue
        data = pd.read_csv(path)
        for row in data.itertuples():
            setting = next((s for s, (label, _) in SETTINGS.items() if label == row.setting), None)
            if setting and row.port in ALL_PORTS and row.model in MODELS and row.horizon in HORIZON_STEPS:
                rows.append(dict(setting=setting, port=row.port, horizon=row.horizon,
                                 model=row.model, split=row.split, n=number(row.n_samples),
                                 MAE=number(row.MAE), RMSE=number(row.RMSE), R2=number(row.R2)))
    return jsonify(rows=rows, missing=missing)


def csv_window(text, setting, port):
    required = [port, RAIN] + ([FLOW] if setting == "B" else [])
    try:
        frame = pd.read_csv(StringIO(text), index_col="timestamp")
        frame.index = pd.to_datetime(frame.index, errors="raise")
        frame = frame[required].astype(float)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError("Use a CSV with timestamp, " + ", ".join(required) + ".") from exc
    if (len(frame) != LOOKBACK_STEPS or not isinstance(frame.index, pd.DatetimeIndex)
            or frame.index.tz is not None or not (frame.index == frame.index.floor("15min")).all()
            or not (frame.index.to_series().diff().iloc[1:] == STEP).all()):
        raise ValueError(f"Provide exactly {LOOKBACK_STEPS} consecutive quarter-hour local readings.")
    if not np.isfinite(frame.values).all() or (frame < 0).any().any() or (frame[port] > 1).any():
        raise ValueError("Use finite, nonnegative readings and soil moisture fractions from 0 to 1.")
    frame["swc_block_id"] = 1
    return frame


def ensure_ready(key):
    """Return progress while one worker fits a requested combination exactly once."""
    if ready(*key):
        return None
    with lock:
        if key not in jobs:
            state = {"completed": 0}
            state["task"] = worker.submit(train, *key, lambda n: state.update(completed=n))
            jobs[key] = state
        job = jobs[key]
        task = job["task"]
        if task.done():
            del jobs[key]
            task.result()
            return None
        return jsonify(status="training" if task.running() else "queued",
                       completed=job["completed"], total=len(HORIZON_STEPS)), 202


@app.post("/api/forecast")
def forecast():
    body = request.get_json()
    if not isinstance(body, dict):
        raise ValueError("Expected a JSON object.")
    model, setting, port = (body.get(k) for k in ("model", "setting", "port"))
    if model not in MODELS or setting not in tuple(SETTINGS) or port not in ALL_PORTS:
        raise ValueError("Choose a supported model, setting and sensor port.")
    timestamp = body.get("time")
    if timestamp is not None and (not isinstance(timestamp, str) or len(timestamp) != 16):
        raise ValueError("Choose a field timestamp from the available dates.")
    if "csv" in body and not isinstance(body["csv"], str):
        raise ValueError("CSV content must be text.")
    custom = "csv" in body
    if not MASTER.exists() and (not custom or model != "Persistence"):
        return jsonify(error="Restore the training data with python src/prepare_data.py."), 503
    frame = csv_window(body["csv"], setting, port) if custom else window_at(setting, timestamp)
    pending = ensure_ready((model, setting, port))
    if pending:
        return pending

    values = predict(frame, model, setting, port)
    end = frame.index[-1]
    points = []
    for h, steps in HORIZON_STEPS.items():
        future = end + STEP * steps
        actual = None
        if not custom and future in dataset().index:
            row = dataset().loc[future]
            if row.swc_block_id == frame.swc_block_id.iloc[-1]:
                actual = number(row[port])
        if number(values[h]) is None:
            raise RuntimeError("Nonfinite prediction")
        points.append(dict(horizon=h, time=stamp(future), value=values[h], actual=actual))
    limit = dry_threshold(setting, port) if MASTER.exists() else None
    warning = None
    if limit is not None:
        low = [p["horizon"] for p in points if p["value"] < limit]
        now = float(frame[port].iloc[-1]) < limit
        warning = dict(risk=bool(low) or now, now=now, horizons=low)
    return jsonify(model=model, setting=setting, port=port, time=stamp(end), custom=custom,
                   history=observations(frame), points=points, recommendation=warning, threshold=limit)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
