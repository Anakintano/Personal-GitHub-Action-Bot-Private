import logging
import os
from functools import lru_cache
from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).with_name("model.joblib")
CATEGORIES = ("dependency", "test", "lint/type", "build/compile", "config-secret", "infra-flaky")


LOG = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def load_model():
    try:
        return joblib.load(os.getenv("CLASSIFIER_MODEL_PATH") or MODEL_PATH)
    except FileNotFoundError:
        LOG.warning("Classifier artifact unavailable; continuing without classifier hints")
        return None


def predict(log: str) -> tuple[str, float] | None:
    model = load_model()
    if model is None:
        return None
    probabilities = model.predict_proba([log])[0]
    index = probabilities.argmax()
    return str(model.classes_[index]), float(probabilities[index])
