"""Exercise the real project, including any locally fitted artifacts."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app import app, stamp
from config import ALL_PORTS, HORIZON_STEPS
from forecast import (MASTER, MODELS, SETTINGS, STEP, dataset, origins, ready,
                      window_at, predict)
from features import build_tabular_samples


class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()

    def post(self, **params):
        payload = dict(model="Persistence", setting="A", port="Port1")
        payload.update(params)
        return self.client.post("/api/forecast", json=payload)

    def test_site_and_original_metrics(self):
        for path in ["/", "/assets/app.js", "/assets/grove.png", "/assets/styles.css"]:
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)
        rows = self.client.get("/api/metrics").json["rows"]
        self.assertEqual(len(rows), len(MODELS)*len(SETTINGS)*len(ALL_PORTS)*len(HORIZON_STEPS)*2)
        self.assertEqual({r["model"] for r in rows}, set(MODELS))

    def test_invalid_requests(self):
        for body in [dict(port="Port7"), dict(setting=[]), dict(model="untrained"),
                     dict(time="2021-07-01T00:00"), dict(csv=""), dict(csv=42)]:
            with self.subTest(body=body):
                response = self.post(**body)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json)
        self.assertEqual(self.post(csv="x"*132000).status_code, 413)

    @unittest.skipUnless(MASTER.exists(), "Run src/prepare_data.py")
    def test_field_windows_and_observations(self):
        meta = self.client.get("/api/overview").json
        for setting in SETTINGS:
            first = origins(setting)[0]
            for port in ALL_PORTS:
                with self.subTest(setting=setting, port=port):
                    r = self.post(port=port, setting=setting, time=stamp(first)).json
                    self.assertEqual(len(r["history"][port]), meta["steps"])
                    low = [p["horizon"] for p in r["points"] if p["value"] < r["threshold"]]
                    self.assertEqual(r["recommendation"]["horizons"], low)
                    self.assertEqual([p["horizon"] for p in r["points"]], list(HORIZON_STEPS))
                    for point in r["points"]:
                        end = first + STEP * HORIZON_STEPS[point["horizon"]]
                        self.assertEqual(point["time"], stamp(end))
                        self.assertAlmostEqual(point["value"], dataset().at[first, port])
                        self.assertAlmostEqual(point["actual"], dataset().at[end, port])
        self.assertTrue(all(p["actual"] is None for p in self.post().json["points"]))

    @unittest.skipUnless(MASTER.exists(), "Run src/prepare_data.py")
    def test_csv_and_gap_validation(self):
        frame = window_at("A", None)[["Port1", "rain_15min"]]
        response = self.post(csv=frame.to_csv())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["custom"])
        self.assertEqual(self.post(setting="B", csv=frame.to_csv()).status_code, 400)
        for bad in (frame.iloc[:-1], frame.iloc[::-1], frame.assign(Port1=2),
                    frame.assign(Port1=float("inf")), frame.assign(rain_15min=-1)):
            self.assertEqual(self.post(csv=bad.to_csv()).status_code, 400)

    @unittest.skipUnless(MASTER.exists(), "Run src/prepare_data.py")
    def test_inference_features_equal_experiment_features(self):
        for setting in SETTINGS:
            t = origins(setting)[0]
            window = window_at(setting, t)
            for steps in HORIZON_STEPS.values():
                experiment = build_tabular_samples(dataset(), "Port1", steps, setting == "B")
                inference = build_tabular_samples(window, "Port1", 0, setting == "B")
                for column in inference.columns.drop("target"):
                    self.assertAlmostEqual(inference.at[t, column], experiment.at[t, column])

    @unittest.skipUnless(MASTER.exists(), "Run src/prepare_data.py")
    def test_all_local_artifacts_and_csv_parity(self):
        count = 0
        for setting in SETTINGS:
            for model in MODELS:
                for port in ALL_PORTS:
                    if model == "Persistence" or not ready(model, setting, port):
                        continue
                    with self.subTest(model=model, setting=setting, port=port):
                        frame = window_at(setting, None)
                        values = predict(frame, model, setting, port)
                        params = dict(model=model, setting=setting, port=port)
                        archive = self.post(**params).json
                        imported = self.post(**params, csv=frame.to_csv()).json
                        for expected, observed in zip(archive["points"], imported["points"], strict=True):
                            value = values[expected["horizon"]]
                            self.assertTrue(math.isfinite(value))
                            self.assertAlmostEqual(value, expected["value"])
                            self.assertAlmostEqual(value, observed["value"])
                        count += len(values)
        if not count:
            self.skipTest("No trained models. Run src/forecast.py first.")
        print(f"Verified {count} saved horizon estimators.")


if __name__ == "__main__":
    unittest.main()
