from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timezone

from app.database import get_db
from app.models.models import Exam, Question, StudentAnswer, Result, User, ExamSession
from app.schemas.schemas import (
    ExamSubmit, ResultOut, ExamResultDetail, AnswerOut,
    ExamAnalytics, AdminResultDetail, AnswerOutDetailed
)
from app.services.auth_service import get_current_user, require_admin, require_student

router = APIRouter(prefix="/results", tags=["Results & Submissions"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enrich_result(result: Result, db: Session) -> dict:
    """Add student_username and exam_title to a Result object."""
    student = db.query(User).filter(User.id == result.student_id).first()
    exam = db.query(Exam).filter(Exam.id == result.exam_id).first()
    d = {c.name: getattr(result, c.name) for c in result.__table__.columns}
    d["student_username"] = student.username if student else None
    d["exam_title"] = exam.title if exam else None
    return d


# ─── Student: Start Exam ──────────────────────────────────────────────────────

@router.post("/start/{exam_id}", status_code=status.HTTP_200_OK)
def start_exam(exam_id: int, db: Session = Depends(get_db), current_user=Depends(require_student)):
    """Student calls this when they open the exam — records start time for server-side timer."""
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.is_active == True).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found or not active")

    if db.query(Result).filter(Result.student_id == current_user.id, Result.exam_id == exam_id).first():
        raise HTTPException(status_code=400, detail="You already submitted this exam")

    existing_session = db.query(ExamSession).filter(
        ExamSession.student_id == current_user.id,
        ExamSession.exam_id == exam_id
    ).first()

    if existing_session:
        started = existing_session.started_at
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        elapsed = (_utcnow() - started).total_seconds()
        remaining = max(0, exam.duration_minutes * 60 - int(elapsed))
        return {"started_at": existing_session.started_at, "remaining_seconds": remaining}

    session = ExamSession(student_id=current_user.id, exam_id=exam_id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"started_at": session.started_at, "remaining_seconds": exam.duration_minutes * 60}


# ─── Student: Submit Exam ─────────────────────────────────────────────────────

@router.post("/submit/{exam_id}", response_model=ExamResultDetail)
def submit_exam(exam_id: int, submission: ExamSubmit, db: Session = Depends(get_db), current_user=Depends(require_student)):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.is_active == True).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found or not active")

    if db.query(Result).filter(Result.student_id == current_user.id, Result.exam_id == exam_id).first():
        raise HTTPException(status_code=400, detail="You already submitted this exam")

    session = db.query(ExamSession).filter(
        ExamSession.student_id == current_user.id,
        ExamSession.exam_id == exam_id
    ).first()

    if not session:
        raise HTTPException(
            status_code=400,
            detail="You must start the exam first via POST /results/start/{exam_id}"
        )

    started = session.started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)

    elapsed_seconds = (_utcnow() - started).total_seconds()
    allowed_seconds = exam.duration_minutes * 60 + 30
    if elapsed_seconds > allowed_seconds:
        raise HTTPException(
            status_code=400,
            detail=f"Time is up. Exam duration was {exam.duration_minutes} minutes."
        )

    questions = {q.id: q for q in db.query(Question).filter(Question.exam_id == exam_id).all()}
    if not questions:
        raise HTTPException(status_code=400, detail="Exam has no questions")

    score = 0.0
    total_marks = sum(q.marks for q in questions.values())
    saved_answers = []

    for ans in submission.answers:
        question = questions.get(ans.question_id)
        if not question:
            raise HTTPException(status_code=422, detail=f"Question {ans.question_id} not in this exam")
        if ans.selected_answer.upper() not in ("A", "B", "C", "D"):
            raise HTTPException(status_code=422, detail="Answer must be A, B, C, or D")

        is_correct = ans.selected_answer.upper() == question.correct_answer
        if is_correct:
            score += question.marks

        student_answer = StudentAnswer(
            student_id=current_user.id,
            exam_id=exam_id,
            question_id=ans.question_id,
            selected_answer=ans.selected_answer.upper(),
            is_correct=is_correct,
        )
        db.add(student_answer)
        saved_answers.append(student_answer)

    percentage = (score / total_marks * 100) if total_marks > 0 else 0
    result = Result(
        student_id=current_user.id,
        exam_id=exam_id,
        score=score,
        total_marks=total_marks,
        percentage=percentage,
        passed=percentage >= 50,
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    for a in saved_answers:
        db.refresh(a)

    return {"result": result, "answers": saved_answers}


# ─── Student: View Own Results ────────────────────────────────────────────────

@router.get("/my", response_model=List[ResultOut])
def my_results(db: Session = Depends(get_db), current_user=Depends(require_student)):
    return db.query(Result).filter(Result.student_id == current_user.id).all()


@router.get("/my/{exam_id}", response_model=ExamResultDetail)
def my_exam_result(exam_id: int, db: Session = Depends(get_db), current_user=Depends(require_student)):
    result = db.query(Result).filter(Result.student_id == current_user.id, Result.exam_id == exam_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="No result found for this exam")
    answers = db.query(StudentAnswer).filter(
        StudentAnswer.student_id == current_user.id,
        StudentAnswer.exam_id == exam_id
    ).all()
    return {"result": result, "answers": answers}


# ─── Admin: View All Results (enriched with username + exam title) ────────────

@router.get("/all", response_model=List[ResultOut])
def all_results(db: Session = Depends(get_db), admin=Depends(require_admin)):
    results = db.query(Result).all()
    return [_enrich_result(r, db) for r in results]


@router.get("/exam/{exam_id}", response_model=List[ResultOut])
def exam_results(exam_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    results = db.query(Result).filter(Result.exam_id == exam_id).all()
    return [_enrich_result(r, db) for r in results]


# ─── Admin: Full detail — one student's answers for one exam ──────────────────

@router.get("/detail/{result_id}", response_model=AdminResultDetail)
def result_detail(result_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """Admin: see a student's full answers with question text and correct answers."""
    result = db.query(Result).filter(Result.id == result_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")

    answers = db.query(StudentAnswer).filter(
        StudentAnswer.student_id == result.student_id,
        StudentAnswer.exam_id == result.exam_id
    ).all()

    questions = {q.id: q for q in db.query(Question).filter(Question.exam_id == result.exam_id).all()}

    detailed_answers = []
    for a in answers:
        q = questions.get(a.question_id)
        detailed_answers.append(AnswerOutDetailed(
            id=a.id,
            question_id=a.question_id,
            selected_answer=a.selected_answer,
            is_correct=a.is_correct,
            question_text=q.text if q else None,
            correct_answer=q.correct_answer if q else None,
        ))

    return {"result": _enrich_result(result, db), "answers": detailed_answers}


# ─── Admin: Analytics ────────────────────────────────────────────────────────

@router.get("/analytics/{exam_id}", response_model=ExamAnalytics)
def exam_analytics(exam_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    results = db.query(Result).filter(Result.exam_id == exam_id).all()
    if not results:
        return ExamAnalytics(
            exam_id=exam_id, exam_title=exam.title,
            total_submissions=0, average_score=0, average_percentage=0,
            pass_rate=0, highest_score=0, lowest_score=0
        )

    scores = [r.score for r in results]
    percentages = [r.percentage for r in results]
    passed_count = sum(1 for r in results if r.passed)

    return ExamAnalytics(
        exam_id=exam_id,
        exam_title=exam.title,
        total_submissions=len(results),
        average_score=round(sum(scores) / len(scores), 2),
        average_percentage=round(sum(percentages) / len(percentages), 2),
        pass_rate=round(passed_count / len(results) * 100, 2),
        highest_score=max(scores),
        lowest_score=min(scores),
    )
