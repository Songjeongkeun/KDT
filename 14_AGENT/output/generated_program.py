from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Real


class GradeBookError(Exception):
    """성적 관리 프로그램의 기본 예외."""


class InvalidStudentError(GradeBookError):
    """학생 정보가 유효하지 않을 때 발생하는 예외."""


class DuplicateStudentError(GradeBookError):
    """이미 등록된 학생을 다시 등록할 때 발생하는 예외."""


@dataclass(frozen=True)
class Student:
    """학생 한 명의 정보를 저장한다."""

    name: str
    score: float


@dataclass(frozen=True)
class GradeBook:
    """학생 목록을 저장하는 불변 성적부."""

    students: tuple[Student, ...] = ()


def _validate_grade_book(grade_book: GradeBook) -> None:
    """GradeBook 객체인지 검증한다."""
    if not isinstance(grade_book, GradeBook):
        raise TypeError("grade_book은 GradeBook 객체여야 합니다.")


def register_student(
    grade_book: GradeBook,
    name: str,
    score: float,
) -> GradeBook:
    """
    학생을 등록하고 새로운 GradeBook을 반환한다.

    이름은 앞뒤 공백을 제거한 뒤 저장하며, 동일한 이름은 등록할 수 없다.
    점수는 0점 이상 100점 이하의 유한한 숫자만 허용한다.
    """
    _validate_grade_book(grade_book)

    if not isinstance(name, str):
        raise InvalidStudentError("학생 이름은 문자열이어야 합니다.")

    normalized_name = name.strip()

    if not normalized_name:
        raise InvalidStudentError("학생 이름은 비어 있을 수 없습니다.")

    if isinstance(score, bool) or not isinstance(score, Real):
        raise InvalidStudentError("점수는 숫자여야 합니다.")

    numeric_score = float(score)

    if not math.isfinite(numeric_score):
        raise InvalidStudentError("점수는 유한한 숫자여야 합니다.")

    if not 0 <= numeric_score <= 100:
        raise InvalidStudentError(
            "점수는 0점 이상 100점 이하여야 합니다."
        )

    if any(
        student.name == normalized_name
        for student in grade_book.students
    ):
        raise DuplicateStudentError(
            f"'{normalized_name}' 학생은 이미 등록되어 있습니다."
        )

    new_student = Student(
        name=normalized_name,
        score=numeric_score,
    )

    return GradeBook(
        students=grade_book.students + (new_student,),
    )


def list_students(
    grade_book: GradeBook,
) -> tuple[Student, ...]:
    """전체 학생 목록을 반환한다. 학생이 없으면 빈 튜플을 반환한다."""
    _validate_grade_book(grade_book)
    return grade_book.students


def calculate_average_score(
    grade_book: GradeBook,
) -> float | None:
    """
    전체 학생의 평균 점수를 반환한다.

    학생이 없으면 None을 반환하며, 평균은 소수 둘째 자리까지 반올림한다.
    """
    students = list_students(grade_book)

    if not students:
        return None

    average = sum(student.score for student in students) / len(students)
    return round(average, 2)


def get_top_students(
    grade_book: GradeBook,
) -> tuple[Student, ...]:
    """
    최고 점수 학생을 모두 반환한다.

    학생이 없으면 빈 튜플을 반환한다.
    """
    students = list_students(grade_book)

    if not students:
        return ()

    highest_score = max(student.score for student in students)

    return tuple(
        student
        for student in students
        if student.score == highest_score
    )


def format_student_list(
    students: tuple[Student, ...],
) -> str:
    """
    학생 목록을 화면 표시용 문자열로 변환한다.

    학생이 없으면 안내 메시지를 반환한다.
    """
    if not students:
        return "등록된 학생이 없습니다."

    return "\n".join(
        f"{student.name}: {student.score:.2f}점"
        for student in students
    )


def format_average_score(
    average_score: float | None,
) -> str:
    """
    평균 점수를 화면 표시용 문자열로 변환한다.

    평균 점수가 None이면 안내 메시지를 반환한다.
    """
    if average_score is None:
        return "등록된 학생이 없습니다."

    return f"평균 점수: {average_score:.2f}점"


def format_top_students(
    students: tuple[Student, ...],
) -> str:
    """
    최고 점수 학생 목록을 화면 표시용 문자열로 변환한다.

    공동 최고 점수 학생은 모두 표시하며, 학생이 없으면 안내 메시지를
    반환한다.
    """
    if not students:
        return "등록된 학생이 없습니다."

    lines = ["최고 점수 학생:"]
    lines.extend(
        f"{student.name}: {student.score:.2f}점"
        for student in students
    )

    return "\n".join(lines)