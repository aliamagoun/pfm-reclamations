import pytest

from reclamations.time_saved import estimate, manual_reference, measured_times


def test_hypothesis_is_used_without_measures():
    ref = manual_reference(times=[])
    assert (ref["seconds"], ref["low"], ref["high"], ref["measured"]) == (360, 240, 540, False)


def test_measures_replace_the_hypothesis(tmp_path):
    path = tmp_path / "temps_manuel.csv"
    path.write_text("cas;secondes\nA;300\nB;420\nC;\nD;390\n", encoding="utf-8")
    ref = manual_reference(times=measured_times(path))
    assert (ref["seconds"], ref["low"], ref["high"], ref["n"], ref["measured"]) == (
        390, 300, 420, 3, True)


def test_estimate_from_review_median():
    result = estimate(20.0, manual_reference(times=[]))
    assert result["label"] == "estimation"
    assert (result["saved_s"], result["saved_low_s"], result["saved_high_s"]) == (340, 220, 520)
    assert result["saved_ratio"] == pytest.approx(0.944, abs=1e-3)
    assert estimate(None) is None
