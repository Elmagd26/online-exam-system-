from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime


# ─── User Schemas ────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserPromote(BaseModel):
    role: str  # "admin" or "student"

class UserLogin(BaseModel):
    username: str
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    username: str


# ─── Exam Schemas ─────────────────────────────────────────────────────────────

class ExamCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    duration_minutes: int = 60

class ExamUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    duration_minutes: Optional[int] = None
    is_active: Optional[bool] = None

class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: Optional[str]
    duration_minutes: int
    is_active: bool
    created_at: datetime
    created_by: Optional[int]


# ─── Question Schemas ─────────────────────────────────────────────────────────

class QuestionCreate(BaseModel):
    text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_answer: str
    marks: float = 1.0

class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    exam_id: int
    text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    marks: float

class QuestionOutWithAnswer(QuestionOut):
    correct_answer: str


# ─── Answer Schemas ───────────────────────────────────────────────────────────

class AnswerSubmit(BaseModel):
    question_id: int
    selected_answer: str

class ExamSubmit(BaseModel):
    answers: List[AnswerSubmit]

class AnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    selected_answer: str
    is_correct: bool

class AnswerOutDetailed(BaseModel):
    """Answer with question text — used in admin detail view."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    selected_answer: str
    is_correct: bool
    question_text: Optional[str] = None
    correct_answer: Optional[str] = None


# ─── Result Schemas ───────────────────────────────────────────────────────────

class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    exam_id: int
    score: float
    total_marks: float
    percentage: float
    passed: bool
    submitted_at: datetime
    # enriched fields — populated manually in admin routes
    student_username: Optional[str] = None
    exam_title: Optional[str] = None

class ExamResultDetail(BaseModel):
    result: ResultOut
    answers: List[AnswerOut]

class AdminResultDetail(BaseModel):
    """Full detail view for admin: result + answers with question text."""
    result: ResultOut
    answers: List[AnswerOutDetailed]


# ─── Analytics Schemas ────────────────────────────────────────────────────────

class ExamAnalytics(BaseModel):
    exam_id: int
    exam_title: str
    total_submissions: int
    average_score: float
    average_percentage: float
    pass_rate: float
    highest_score: float
    lowest_score: float
