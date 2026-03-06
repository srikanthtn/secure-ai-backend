"""
metrics_adapter.py — thin bridge between security-service and
python-redteam/metrics_aggregator.py.
Placed inside security-service/ so it can be imported by main.py.
"""
import sys, os

# Add python-redteam to path
_redteam = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'python-redteam')
)
if _redteam not in sys.path:
    sys.path.insert(0, _redteam)

from metrics_aggregator import MetricsAggregator as _Agg

_agg = _Agg()

def compute_metrics_from_results(results: list) -> dict:
    return _agg.compute(results)
