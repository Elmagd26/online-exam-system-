from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from typing import List

from app.database import get_db
from app.models.models import Exam, Question, StudentAnswer, Result
from app.schemas.schemas import ExamCreate, ExamUpdate, ExamOut, QuestionCreate, QuestionOut, QuestionOutWithAnswer
from app.services.auth_service import require_admin, get_current_user
from app.cache import (
    cache_get, cache_set, cache_delete, cache_delete_pattern,
    key_exams_list, key_exam_detail, key_exam_questions, TTL_EXAMS_LIST, TTL_EXAM_DETAIL
)
from app.logger import logger

router = APIRouter(prefix="/exams", tags=["Exams"])


# ─── Admin: Manage Exams ──────────────────────────────────────────────────────

@router.post("/", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
def create_exam(data: ExamCreate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = Exam(**data.model_dump(), created_by=admin.id)
    db.add(exam)
    db.commit()
    db.refresh(exam)
    # Invalidate exam list cache
    cache_delete(key_exams_list())
    logger.info(f"CRUD | Exam created: id={exam.id} title='{exam.title}' by admin={admin.username}")
    return exam


@router.put("/{exam_id}", response_model=ExamOut)
def update_exam(exam_id: int, data: ExamUpdate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(exam, field, value)
    db.commit()
    db.refresh(exam)
    # Invalidate related caches
    cache_delete(key_exams_list(), key_exam_detail(exam_id), key_exam_questions(exam_id))
    logger.info(f"CRUD | Exam updated: id={exam_id} by admin={admin.username}")
    return exam


@router.delete("/{exam_id}", status_code=status.HTTP_200_OK)
def delete_exam(exam_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    questions_count = db.query(Question).filter(Question.exam_id == exam_id).count()
    results_count = db.query(Result).filter(Result.exam_id == exam_id).count()
    try:
        db.delete(exam)
        db.commit()
        # Invalidate all exam-related caches
        cache_delete(key_exams_list(), key_exam_detail(exam_id), key_exam_questions(exam_id))
        logger.info(f"CRUD | Exam deleted: id={exam_id} title='{exam.title}' by admin={admin.username}")
        return {"message": f"Exam '{exam.title}' deleted successfully", "deleted_questions": questions_count, "deleted_results": results_count}
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Cannot delete exam '{exam.title}': {str(e.orig)}")
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# ─── Admin: Manage Questions ──────────────────────────────────────────────────

@router.post("/{exam_id}/questions", response_model=QuestionOutWithAnswer, status_code=status.HTTP_201_CREATED)
def add_question(exam_id: int, data: QuestionCreate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    if data.correct_answer.upper() not in ("A", "B", "C", "D"):
        raise HTTPException(status_code=422, detail="correct_answer must be A, B, C, or D")
    question = Question(exam_id=exam_id, **data.model_dump())
    question.correct_answer = question.correct_answer.upper()
    db.add(question)
    db.commit()
    db.refresh(question)
    cache_delete(key_exam_questions(exam_id))
    logger.info(f"CRUD | Question added to exam id={exam_id} by admin={admin.username}")
    return question


@router.delete("/{exam_id}/questions/{question_id}", status_code=status.HTTP_200_OK)
def delete_question(exam_id: int, question_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    question = db.query(Question).filter(Question.id == question_id, Question.exam_id == exam_id).first()
    if not question:
        raise HTTPException(status_code=404, detail=f"Question with ID {question_id} not found in exam '{exam.title}'")
    answers_count = db.query(StudentAnswer).filter(StudentAnswer.question_id == question_id).count()
    try:
        db.delete(question)
        db.commit()
        cache_delete(key_exam_questions(exam_id))
        logger.info(f"CRUD | Question id={question_id} deleted from exam id={exam_id} by admin={admin.username}")
        return {"message": f"Question deleted successfully from exam '{exam.title}'", "deleted_student_answers": answers_count}
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Cannot delete question: {str(e.orig)}")
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# ─── Shared: View Exams (CACHED) ──────────────────────────────────────────────

@router.get("/", response_model=List[ExamOut])
def list_exams(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.role == "admin":
        cached = cache_get(key_exams_list())
        if cached is not None:
            return cached
        exams = db.query(Exam).all()
        result = [ExamOut.model_validate(e).model_dump() for e in exams]
        cache_set(key_exams_list(), result, TTL_EXAMS_LIST)
        return exams
    # Students see only active exams — not cached (too dynamic per user)
    return db.query(Exam).filter(Exam.is_active == True).all()


@router.get("/{exam_id}", response_model=ExamOut)
def get_exam(exam_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    cached = cache_get(key_exam_detail(exam_id))
    if cached is not None:
        return cached
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    cache_set(key_exam_detail(exam_id), ExamOut.model_validate(exam).model_dump(), TTL_EXAM_DETAIL)
    return exam


@router.get("/{exam_id}/questions/full", response_model=List[QuestionOutWithAnswer])
def get_exam_questions_with_answers(exam_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """Admin only — returns questions WITH correct answers."""
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    return db.query(Question).filter(Question.exam_id == exam_id).all()


@router.get("/{exam_id}/questions", response_model=List[QuestionOut])
def get_exam_questions(exam_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Returns questions WITHOUT correct answers (for students)."""
    cached = cache_get(key_exam_questions(exam_id))
    if cached is not None:
        return cached
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail=f"Exam with ID {exam_id} not found")
    questions = db.query(Question).filter(Question.exam_id == exam_id).all()
    result = [QuestionOut.model_validate(q).model_dump() for q in questions]
    cache_set(key_exam_questions(exam_id), result, TTL_EXAM_DETAIL)
    return questions
