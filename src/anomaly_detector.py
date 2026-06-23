"""
anomaly_detector.py
Isolation Forest anomaly detection for batch parameter values.
Flags statistical outliers that pass rule-based checks but deviate from normal patterns.
"""

import sqlite3
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


@dataclass
class AnomalyFinding:
    record_id: str
    batch_id: str
    operator_id: str
    parameter_name: str
    value: float
    unit: str
    recorded_at: str
    anomaly_score: float
    severity: str = "major"
    source: str = "ML_ISOLATION_FOREST"
    description: str = ""
    how_to_fix: str = ""

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "batch_id": self.batch_id,
            "operator_id": self.operator_id,
            "parameter_name": self.parameter_name,
            "value": self.value,
            "unit": self.unit,
            "recorded_at": self.recorded_at,
            "anomaly_score": round(self.anomaly_score, 4),
            "severity": self.severity,
            "source": self.source,
            "description": self.description,
            "how_to_fix": self.how_to_fix,
        }


class AnomalyDetector:
    def __init__(self, config: dict, db_path: str):
        ml_cfg = config.get("anomaly_detection", {})
        self.enabled = ml_cfg.get("enabled", False)
        self.table = ml_cfg.get("table", "batch_parameters")
        self.group_by = ml_cfg.get("group_by", "parameter_name")
        self.contamination = ml_cfg.get("contamination", 0.05)
        self.n_estimators = ml_cfg.get("n_estimators", 100)
        self.random_state = ml_cfg.get("random_state", 42)
        self.severity = ml_cfg.get("output_severity", "major")
        self.db_path = db_path

    def _load_data(self) -> pd.DataFrame:
        conn = sqlite3.connect(self.db_path)
        try:
            df = pd.read_sql_query(
                f"SELECT record_id, batch_id, operator_id, parameter_name, value, unit, recorded_at "
                f"FROM {self.table} WHERE value IS NOT NULL",
                conn
            )
        finally:
            conn.close()
        return df

    def detect(self) -> list[AnomalyFinding]:
        if not self.enabled:
            return []

        df = self._load_data()
        if df.empty:
            return []

        findings: list[AnomalyFinding] = []

        for param_name, group in df.groupby(self.group_by):
            if len(group) < 10:
                # Too few samples for reliable anomaly detection
                continue

            X = group[["value"]].values

            model = IsolationForest(
                n_estimators=self.n_estimators,
                contamination=self.contamination,
                random_state=self.random_state,
            )
            labels = model.fit_predict(X)       # -1 = anomaly, 1 = normal
            scores = model.decision_function(X)  # lower = more anomalous

            anomaly_mask = labels == -1
            anomaly_indices = np.where(anomaly_mask)[0]

            for idx in anomaly_indices:
                row = group.iloc[idx]
                pname = row["parameter_name"]
                val   = float(row["value"])
                unit  = row["unit"]
                score = float(scores[idx])
                desc = (
                    f"This {pname} reading ({val} {unit}) is statistically unusual compared to all other "
                    f"{pname} measurements in the dataset. The Isolation Forest ML model flagged it as an "
                    f"outlier with anomaly score {score:.4f} — the more negative the score, the more "
                    f"anomalous the value. Note: this check catches deviations that pass rule-based limits "
                    f"but still look abnormal relative to the overall data distribution."
                )
                fix = (
                    f"1. Compare against the specification limit and historical trending data for {pname}. "
                    f"2. Verify the reading from the original instrument printout or raw data file. "
                    f"3. If within spec but unusual, add an explanatory comment in the batch record. "
                    f"4. If unexplained or outside trend, initiate a deviation report and root-cause "
                    f"investigation per your SOP."
                )
                findings.append(AnomalyFinding(
                    record_id=row["record_id"],
                    batch_id=row["batch_id"],
                    operator_id=row["operator_id"],
                    parameter_name=pname,
                    value=val,
                    unit=unit,
                    recorded_at=row["recorded_at"],
                    anomaly_score=score,
                    severity=self.severity,
                    description=desc,
                    how_to_fix=fix,
                ))

        findings.sort(key=lambda f: f.anomaly_score)
        return findings
