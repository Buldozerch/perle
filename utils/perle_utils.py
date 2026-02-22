from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel


class TaskMeta(BaseModel):
    id: str
    project_id: str
    type: str
    name: str
    description: str
    content: str
    answers: Dict[str, Any]
    answer_type: str
    points: int
    display_order: int
    is_qa: bool
    is_required: bool
    is_wait: bool
    created_at: datetime
    updated_at: datetime


class Task(BaseModel):
    user_id: str
    task_id: str
    project_id: str
    answer: dict[str, Any] | None = None
    answered_at: Optional[datetime]
    number_of_answers: int
    is_joined: bool
    status: str
    is_correct: bool
    media_url: Optional[str]
    id: str
    can_not_answer_type: Optional[str]
    created_at: datetime
    updated_at: datetime
    citation: Optional[str]
    task: TaskMeta


class BaseSolver:
    async def solve(self, task: Task) -> Optional[Dict[str, str]]:
        # if task.status != "none":
        #     return None

        if not task.task.answers.get("subtask"):
            return None

        subtask = task.task.answers["subtask"][0]
        subtask_id = subtask.get("id")
        available_answers = subtask.get("answers", [])

        predicted = await self._solve_by_project(task)

        if predicted and predicted in available_answers:
            return {subtask_id: predicted}

        return None

    async def _solve_by_project(self, task: Task) -> Optional[str]:
        """
        Внутри просто логика по project_id
        """

        # Medical specialty project
        if task.project_id == "146dc52a-4894-4073-b2be-6bdaf113a3cc":
            return await self._solve_medical(task)

        return None

    async def _solve_medical(self, task: Task) -> Optional[str]:
        text = task.task.content.lower()

        subtask = task.task.answers["subtask"][0]
        options = subtask.get("answers", [])
        scores = {opt: 0 for opt in options}

        def add(option, value):
            if option in scores:
                scores[option] += value

        def contains(*words):
            return any(w in text for w in words)

        # 👶 Pediatrics
        if contains("year-old", "toddler", "child", "infant"):
            add("Pediatrics", 3)

        # 🫁 Pulmonology
        if contains("pneumonia", "lung", "crackles", "cough"):
            add("Pulmonology", 2)

        # 🧠 Neurology
        if contains("seizure", "epileptiform", "neurologic"):
            add("Neurology", 3)

        # ❤️ Cardiology
        if contains("atrial", "fibrillation", "palpitation", "ecg"):
            add("Cardiology", 3)

        # 🦴 Orthopedics
        if contains("acl", "lachman", "knee", "rupture"):
            add("Orthopedics", 3)
            add("Sports Medicine", 2)

        # 👁 Ophthalmology
        if contains("vision", "amsler", "macular", "fundoscopic"):
            add("Ophthalmology", 3)

        # 🤰 OB/GYN
        if contains("prenatal", "pregnancy", "fetal", "antenatal", "weeks"):
            add("Obstetrics & Gynecology", 3)

        # 🦠 Infectious Disease
        if contains("infection", "antibiotic"):
            add("Infectious Disease", 1)

        # 🩺 Endocrinology
        if contains("thyroid", "glucose", "hba1c", "diabetes", "polyuria", "polydipsia"):
            add("Endocrinology", 3)

        if not scores:
            return None

        best = max(scores, key=scores.get)

        if scores[best] > 0:
            return best

        # fallback для взрослых
        if "year-old" not in text and "Internal Medicine" in scores:
            return "Internal Medicine"

        return None

    # async def _solve_medical(self, task: Task) -> Optional[str]:
    #     text = task.task.content.lower()
    #
    #     if "seizure" in text or "epileptiform" in text:
    #         return "Neurology"
    #
    #     if "bipolar" in text or "depressed mood" in text:
    #         return "Psychiatry"
    #
    #     if "acl" in text or "lachman" in text:
    #         return "Orthopedics"
    #
    #     if "lung mass" in text or "non-small cell" in text:
    #         return "Oncology"
    #
    #     if "obstructive pattern" in text or "smoking history" in text:
    #         return "Pulmonology"
    #
    #     if "hearing loss" in text or "audiometry" in text:
    #         return "ENT"
    #
    #     if "otitis" in text or "toddler" in text:
    #         return "Pediatrics"
    #
    #     return None
