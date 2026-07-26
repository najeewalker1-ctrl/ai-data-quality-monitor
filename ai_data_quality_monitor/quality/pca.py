"""3D dimensionality reduction and per-row anomaly scoring for the scatter view.

Mirrors the edge-case handling used in the other two portfolio apps' PCA
helpers (0/1/2/3+ points, padding to exactly 3 dimensions) -- pure, no I/O.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA


def reduce_to_3d(df: pd.DataFrame) -> list[list[float]]:
    numeric = df.select_dtypes(include="number").fillna(0.0)
    n_rows = len(numeric)
    if n_rows == 0:
        return []
    if n_rows == 1:
        return [[0.0, 0.0, 0.0]]

    n_components = min(3, numeric.shape[1], n_rows - 1) if numeric.shape[1] > 0 else 0
    if n_components < 1:
        return [[0.0, 0.0, 0.0] for _ in range(n_rows)]

    reduced = PCA(n_components=n_components).fit_transform(numeric.to_numpy())
    padded = np.zeros((n_rows, 3))
    padded[:, :n_components] = reduced
    return padded.tolist()


def compute_anomaly_scores(df: pd.DataFrame) -> list[float]:
    """Per-row anomaly score: the largest absolute z-score across numeric columns.

    A single wildly-off column is enough to flag a row, rather than averaging
    it away against otherwise-normal columns.
    """
    numeric = df.select_dtypes(include="number")
    if numeric.shape[1] == 0 or len(numeric) == 0:
        return [0.0] * len(df)

    std = numeric.std(ddof=0)
    mean = numeric.mean()
    # A constant column has std=0 -- every value equals the mean, so its
    # z-score is defined as 0 rather than NaN/inf from a division by zero.
    z_scores = numeric.apply(lambda col: (col - mean[col.name]) / std[col.name] if std[col.name] > 0 else 0.0 * col)
    return z_scores.abs().max(axis=1).fillna(0.0).tolist()


def build_scatter_data(df: pd.DataFrame) -> list[dict[str, Any]]:
    coords = reduce_to_3d(df)
    scores = compute_anomaly_scores(df)
    return [
        {"row_index": i, "x": x, "y": y, "z": z, "anomaly_score": score}
        for i, ((x, y, z), score) in enumerate(zip(coords, scores))
    ]
