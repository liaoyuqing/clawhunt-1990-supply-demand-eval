import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture(scope="session")
def root_dir() -> str:
    return ROOT


@pytest.fixture(scope="session")
def dataset_path(root_dir) -> str:
    return os.path.join(root_dir, "datasets", "eval_cases.jsonl")


@pytest.fixture(scope="session")
def recordings_path(root_dir) -> str:
    return os.path.join(root_dir, "recordings", "recorded_responses.json")

