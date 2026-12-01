"""AI-generated IELTS Academic Reading and Writing practice."""
import json
from groq import Groq


def _client(api_key):
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    return Groq(api_key=api_key, timeout=90.0, max_retries=1)


def _parse(content):
    result = json.loads((content or "").strip())
    if not isinstance(result, dict):
        raise ValueError("The AI returned an invalid response.")
    return result


def generate_reading_practice(api_key, model, difficulty="Intermediate", topic="Science and technology"):
    response = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "Create original IELTS Academic reading practice. Never reproduce copyrighted IELTS passages or official test questions. Return valid JSON only. Ensure answer key is fully supported by the passage."},
            {"role": "user", "content": f"""
Create a reading exercise for IELTS Academic.
Difficulty: {difficulty}. Topic: {topic}.
Write an informative passage of 450–600 words with a title and 5 paragraphs.
Create exactly 8 questions using a mix of:
- multiple choice (4 options)
- true_false_not_given (options exactly ["TRUE","FALSE","NOT GIVEN"])
- matching_heading (options are short paragraph headings)
- sentence_completion (options are four possible completions)
Return JSON:
{{"title":"...","topic":"...","passage":"...","questions":[
{{"type":"multiple_choice","question":"...","options":["...","...","...","..."],"correct_index":0,"explanation":"..."}}
]}}
Every question must have four options and a correct_index from 0 to 3.
For true_false_not_given, distinguish carefully between contradiction and information not stated.
The passage and questions must be original, academically styled and factually coherent.
"""},
        ],
        response_format={"type": "json_object"}, max_completion_tokens=5000,
        reasoning_effort="low",
    )
    data = _parse(response.choices[0].message.content)
    passage, questions = data.get("passage"), data.get("questions")
    if not isinstance(passage, str) or len(passage.split()) < 250:
        raise ValueError("The generated reading passage was incomplete. Please try again.")
    if not isinstance(questions, list) or len(questions) != 8:
        raise ValueError("The AI did not generate eight reading questions. Please try again.")
    for q in questions:
        if (not isinstance(q, dict) or not q.get("question")
                or not isinstance(q.get("options"), list) or len(q["options"]) != 4
                or q.get("correct_index") not in (0, 1, 2, 3) or not q.get("explanation")):
            raise ValueError("A reading question was incomplete. Please generate another exercise.")
    return {"title": str(data.get("title") or "Academic Reading"),
            "topic": str(data.get("topic") or topic), "passage": passage, "questions": questions}


def review_academic_writing(api_key, model, task_type, prompt, response_text, explanation_language="English"):
    task_label = "Task 1 report" if task_type == "task_1" else "Task 2 essay"
    completion = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a careful IELTS Academic Writing tutor. Assess the writing against the four official IELTS Writing assessment criteria as formative educational feedback, not as an official examiner. Do not invent task information or give a falsely precise score. Return valid JSON only."},
            {"role": "user", "content": f"""
Review this IELTS Academic Writing {task_label}.
Task prompt: {prompt}
Learner response ({len(response_text.split())} words):
{response_text}
Explanation language: {explanation_language}
Return JSON with these keys:
"task_achievement_or_response": a detailed paragraph evaluating task fulfilment and relevant key features/position/development;
"coherence_and_cohesion": paragraph about organisation, progression and linking;
"lexical_resource": paragraph about vocabulary range, precision and appropriacy;
"grammatical_range_and_accuracy": paragraph about sentence variety, grammar and punctuation;
"strengths": array of 2-4 specific strengths;
"priority_improvements": array of 3-5 actionable improvements;
"corrected_excerpt": correct a short representative excerpt without changing meaning;
"improved_sample": a model improvement of selected ideas, clearly labelled as a sample and not a replacement for the learner's own work;
"word_count": integer;
"word_count_guidance": note whether the response is below the usual minimum (150 for Task 1, 250 for Task 2);
"overall_guidance": concise next-step advice.
Do not output a numeric IELTS band or claim an official assessment.
Explain in Urdu if Urdu or Both is selected; preserve English examples.
"""},
        ],
        response_format={"type": "json_object"}, max_completion_tokens=3000,
        reasoning_effort="low",
    )
    result = _parse(completion.choices[0].message.content)
    required = ["task_achievement_or_response", "coherence_and_cohesion", "lexical_resource",
                "grammatical_range_and_accuracy", "strengths", "priority_improvements",
                "corrected_excerpt", "improved_sample", "word_count", "word_count_guidance",
                "overall_guidance"]
    if any(k not in result for k in required):
        raise ValueError("The writing feedback was incomplete. Please submit again.")
    return result
