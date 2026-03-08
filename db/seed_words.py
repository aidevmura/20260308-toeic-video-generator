"""
db/seed_words.py
TOEIC 単語の初期データを master.db に投入するスクリプト
重複チェックをかけながら投入する。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.setup_db import setup
from db.word_manager import add_words_from_list, get_stats

# ── 単語リスト ────────────────────────────────────────────────────────────────

TOEIC_400 = [
    "meeting", "schedule", "available", "deliver", "office",
    "purchase", "invoice", "customer", "receive", "package",
    "repair", "discount", "appointment", "confirm", "attend",
    "salary", "expensive", "apply", "budget", "report",
    "contact", "company", "employee", "manager", "project",
    "deadline", "presentation", "department", "training", "review",
]

TOEIC_500 = [
    "negotiate", "proposal", "implement", "evaluate", "accomplish",
    "demonstrate", "recommend", "supervise", "coordinate", "analyze",
    "collaborate", "distribute", "facilitate", "generate", "headquarters",
    "initiative", "logistics", "maintenance", "notification", "objective",
    "permanent", "qualification", "reasonable", "significant", "temporary",
    "approximately", "comprehensive", "consecutive", "contractual", "outstanding",
]

TOEIC_600 = [
    "acquisition", "arbitration", "benchmark", "compliance", "consolidation",
    "contingency", "deregulation", "disposition", "expenditure", "fluctuation",
    "governance", "incentive", "indispensable", "infrastructure", "jurisdiction",
    "liability", "mandatory", "merchandise", "negligence", "obligation",
    "outsourcing", "procurement", "proficiency", "regulatory", "remuneration",
    "restructuring", "streamline", "verification", "entrepreneurial", "bureaucracy",
]


def seed() -> None:
    # DB が未初期化の場合は作成する
    setup()

    print("\n[seed_words] 単語データを投入します...")

    total_added = 0
    for words, category, level in [
        (TOEIC_400, "toeic_400", 400),
        (TOEIC_500, "toeic_500", 500),
        (TOEIC_600, "toeic_600", 600),
    ]:
        added = add_words_from_list(words, category, level)
        total_added += added
        print(f"  {category}: {added} 件追加（重複スキップ済み）")

    stats = get_stats()
    print(f"\n[seed_words] [OK] Done. Added: {total_added} / Total: {stats['total']}")
    for cat, s in stats["by_category"].items():
        total_cat = sum(s.values())
        print(f"  {cat}: {total_cat} 件 {s}")


if __name__ == "__main__":
    seed()
