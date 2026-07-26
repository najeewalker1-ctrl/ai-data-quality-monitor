import pandas as pd

from ai_data_quality_monitor.quality.pca import build_scatter_data, compute_anomaly_scores, reduce_to_3d


def test_reduce_to_3d_returns_one_triple_per_row():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [5, 4, 3, 2, 1], "c": [1, 1, 2, 2, 3]})
    coords = reduce_to_3d(df)
    assert len(coords) == 5
    assert all(len(point) == 3 for point in coords)


def test_reduce_to_3d_pads_with_zeros_when_fewer_than_3_numeric_columns():
    df = pd.DataFrame({"a": [1, 2, 3, 4]})
    coords = reduce_to_3d(df)
    assert len(coords) == 4
    for point in coords:
        assert len(point) == 3
        # Only one real numeric dimension -- the other two axes are padding.
        assert point[1] == 0.0
        assert point[2] == 0.0


def test_reduce_to_3d_handles_a_single_row_without_crashing():
    df = pd.DataFrame({"a": [1], "b": [2], "c": [3]})
    coords = reduce_to_3d(df)
    assert coords == [[0.0, 0.0, 0.0]]


def test_reduce_to_3d_handles_zero_rows_without_crashing():
    df = pd.DataFrame({"a": [], "b": []})
    assert reduce_to_3d(df) == []


def test_compute_anomaly_scores_gives_the_outlier_row_the_highest_score():
    df = pd.DataFrame({"value": [10, 11, 9, 10, 12, 9, 10, 11, 500]})
    scores = compute_anomaly_scores(df)
    assert len(scores) == 9
    assert scores[8] == max(scores)


def test_compute_anomaly_scores_gives_uniform_data_low_scores():
    df = pd.DataFrame({"value": [10, 10, 10, 10]})
    scores = compute_anomaly_scores(df)
    assert all(score == 0.0 for score in scores)


def test_build_scatter_data_combines_coords_and_scores_per_row():
    df = pd.DataFrame({"value": [10, 11, 9, 500]})
    scatter = build_scatter_data(df)
    assert len(scatter) == 4
    for i, point in enumerate(scatter):
        assert point["row_index"] == i
        assert "x" in point and "y" in point and "z" in point
        assert "anomaly_score" in point
    assert scatter[3]["anomaly_score"] == max(p["anomaly_score"] for p in scatter)
