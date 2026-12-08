import pytest
from app.policy import evaluate, DATASETS

@pytest.mark.parametrize("classification,allowed,approval", [
    ("public", True, False),
    ("internal", True, False),
    ("restricted", True, True),
    ("confidential", False, False),
    (None, False, False),
])
def test_policy(classification, allowed, approval):
    policy = evaluate(classification)
    assert (policy.allowed, policy.requires_approval) == (allowed, approval)


def test_dataset_catalog():
    assert set(DATASETS) == {"open_sales", "internal_ops", "restricted_finance", "confidential_hr"}
