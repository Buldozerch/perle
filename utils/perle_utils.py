from datetime import datetime
from typing import Optional, Dict, Any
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
