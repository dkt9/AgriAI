import json
from pathlib import Path

from app.services.evaluation_service import EvalCase, evaluate_retrieval_cases


EVAL_CORPUS_EN = (
    "# Tomato Nitrogen Deficiency\n\n"
    "Uniform yellowing (chlorosis) starting on the older lower leaves indicates nitrogen deficiency.\n\n"
    "# Tomato Early Blight\n\n"
    "Alternaria solani causes brown lesions with concentric rings on lower leaves.\n"
).encode("utf-8")

EVAL_CORPUS_AR = (
    "# اصفرار أوراق الطماطم\n\n"
    "يبدأ الاصفرار الناتج عن نقص النيتروجين في الأوراق السفلية المسنة من نبات الطماطم.\n\n"
    "# ري القمح\n\n"
    "يحتاج محصول القمح إلى الري الكافي في مرحلتي التفريع والإزهار لتفادي إجهاد الجفاف.\n"
).encode("utf-8")


def test_agricultural_retrieval_evaluation_dataset(isolated_env):
    client, SessionLocal, _ = isolated_env

    client.post(
        "/api/documents?sync=true",
        files={"file": ("en_ref.md", EVAL_CORPUS_EN, "text/markdown")},
        data={"title": "Tomato Guide EN", "verified_source": "true", "language": "en"},
    )
    client.post(
        "/api/documents?sync=true",
        files={"file": ("ar_ref.md", EVAL_CORPUS_AR, "text/markdown")},
        data={"title": "دليل الطماطم والقمح", "verified_source": "true", "language": "ar"},
    )

    eval_path = Path(__file__).resolve().parents[1] / "eval" / "agricultural_eval.json"
    raw_cases = json.loads(eval_path.read_text(encoding="utf-8"))
    cases = [EvalCase(**item) for item in raw_cases]

    with SessionLocal() as db:
        metrics = evaluate_retrieval_cases(db, cases, top_k=3)

    assert metrics["total_cases"] == 6
    assert metrics["post_rerank_recall_at_k"] == 1.0
    assert metrics["post_rerank_mrr"] >= 0.75
    assert metrics["insufficient_evidence_accuracy"] is not None
