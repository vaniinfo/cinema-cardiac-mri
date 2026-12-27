"""T52/T54: one endpoint hierarchy across protocol, statistical plan, manuscript structure and code; the statistical plan
is hashed by the lock and the endpoint module is in the analysis-code closure. Reads tracked documents only."""

from pathlib import Path

import pytest

from cinepipe.benchmark_lock import LOCK_SCHEMA, REQUIRED, STATISTICAL_PLAN_FILE, dependency_closure
from cinepipe.endpoints import ENDPOINTS, TIERS, by_tier

ROOT = Path(__file__).resolve().parents[1]
DOCS = {"protocol": "docs/protocol_public_benchmark.md", "plan": STATISTICAL_PLAN_FILE,
        "manuscript": "docs/drafts/T56_manuscript_structure_DRAFT.md"}
# wording each document must contain for the primary and key secondary endpoints
PHRASES = {"primary": ["RV EF MAE", "RV", "ED", "ES"], "key_secondary": ["LV EF", "myocardial Dice"]}


def test_hierarchy_tiers_as_decided():
    assert by_tier("primary") == ["rv_ef_mae", "rv_dice_ed", "rv_dice_es"]
    assert set(by_tier("key_secondary")) == {"lv_ef_mae", "lv_dice_ed", "lv_dice_es", "myo_dice_ed", "myo_dice_es"}
    assert by_tier("conditional_secondary") == ["rv_reference_sensitivity"]
    assert set(by_tier("exploratory")) == {"preprocessing_sensitivity", "instability_qc"}
    assert all(v["tier"] in TIERS for v in ENDPOINTS.values())
    with pytest.raises(ValueError):
        by_tier("co_primary")


@pytest.mark.parametrize("doc", list(DOCS))
def test_documents_state_the_same_hierarchy(doc):
    text = (ROOT / DOCS[doc]).read_text(encoding="utf-8")
    for tier, phrases in PHRASES.items():
        for ph in phrases:
            assert ph in text, (doc, tier, ph)
    low = text.lower()
    assert "conditional secondary" in low and "exploratory" in low, doc
    assert "pending permission" in low or "permission" in low, doc


def test_statistical_plan_locked_and_endpoints_in_closure():
    assert LOCK_SCHEMA == 4 and "statistical_plan_sha256" in REQUIRED
    assert (ROOT / STATISTICAL_PLAN_FILE).is_file()
    closure = dependency_closure(ROOT)
    assert "src/cinepipe/endpoints.py" in closure and "src/cinepipe/paired_bootstrap.py" in closure
    assert not (ROOT / "configs" / "public_benchmark_lock.json").exists()
