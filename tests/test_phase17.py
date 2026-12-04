"""Offline tests for Phase 17 writing improvement planning and history."""
from src.phase17 import build_writing_progress


def test_progress_summarises_task_types_and_recurring_feedback():
    records = [
        {"task_type": "task_1", "word_count": 165, "created_at": "2026-12-01",
         "criterion_feedback": {"priority_improvements": [
             "Improve coherence between paragraphs.", "Use more precise vocabulary."
         ]}},
        {"task_type": "task_2", "word_count": 280, "created_at": "2026-12-02",
         "criterion_feedback": {"priority_improvements": [
             "Develop each idea with a relevant example.", "Check grammar and punctuation."
         ]}},
        {"task_type": "task_2", "word_count": 255, "created_at": "2026-12-03",
         "criterion_feedback": {"priority_improvements": [
             "Improve coherence with clearer paragraph links.", "Develop your supporting examples."
         ], "phase17_improvement_plan": {
             "focus_area": "Coherence", "practice_task": "Rewrite topic sentences."
         }}},
    ]

    result = build_writing_progress(records)
    assert result["submission_count"] == 3
    assert result["task_1_count"] == 1
    assert result["task_2_count"] == 2
    areas = {item["area"]: item["records"] for item in result["recurring_focus_areas"]}
    assert areas["Coherence and organisation"] == 2
    assert areas["Idea development and examples"] == 2
    assert result["latest_submissions"][0]["word_count"] == 255
    assert result["latest_improvement_plan"]["focus_area"] == "Coherence"


def test_progress_handles_empty_and_malformed_feedback_without_fake_scores():
    result = build_writing_progress([
        {"task_type": "task_2", "word_count": "invalid", "criterion_feedback": None},
        None,
        {"task_type": "task_1", "criterion_feedback": "not a dictionary"},
    ])
    assert result["submission_count"] == 2
    assert result["latest_submissions"][-1]["word_count"] == 0
    assert result["recurring_focus_areas"] == []
    assert "band" not in result
    assert "disclaimer" in result


def test_progress_limits_displayed_priorities_and_ignores_unrecognised_task_type():
    result = build_writing_progress([{
        "task_type": "unknown", "created_at": "2026-12-01",
        "criterion_feedback": {"priority_improvements": [
            "Grammar accuracy", "Sentence variety", "Vocabulary precision",
            "Coherence and cohesion", "Task response", "Extra item"
        ]},
    }])
    assert result["submission_count"] == 1
    assert result["task_1_count"] == 0
    assert result["task_2_count"] == 0
    assert len(result["latest_submissions"][0]["priority_improvements"]) == 5
