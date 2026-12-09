# 프로제트 목적

학생 이름과 점수를 등록하고, 등록된 학생 정보를 바탕으로 다음 기능을 제공하는 성적 관리 프로그램을 설계한다.

- 학생 등록
- 전체 학생 목록 조회
- 전체 학생 평균 점수 계산
- 최고 점수 학생 조회
- 입력 대기나 `input()` 없이 호출 가능한 함수형 API 제공

구현 기준은 다음과 같다.

- 점수 범위: `0점 이상 100점 이하`
- 동일한 이름의 학생: 등록 거부
- 최고 점수가 같은 학생: 모두 조회
- 함수는 화면에 직접 출력하지 않고 결과를 반환
- 데이터 변경 함수는 기존 객체를 수정하지 않고 새로운 객체를 반환

# 필수 기능 목록

1. **학생 등록**
   - 이름과 점수를 검증한다.
   - 유효한 학생 정보를 저장한 새로운 성적부를 반환한다.

2. **전체 학생 목록 조회**
   - 등록된 모든 학생 정보를 반환한다.
   - 학생이 없으면 빈 튜플을 반환한다.

3. **평균 점수 계산**
   - 모든 학생의 점수 평균을 계산한다.
   - 학생이 없으면 `None`을 반환한다.

4. **최고 점수 학생 조회**
   - 최고 점수를 받은 학생을 모두 반환한다.
   - 학생이 없으면 빈 튜플을 반환한다.

# 자료구조

## `Student`

학생 한 명의 정보를 저장한다.

```python
@dataclass(frozen=True)
class Student:
    name: str
    score: float
```

- `name`: 학생 이름
- `score`: 학생 점수
- `frozen=True`: 등록된 학생 정보를 변경할 수 없도록 설정

## `GradeBook`

학생 목록을 저장하는 성적부이다.

```python
@dataclass(frozen=True)
class GradeBook:
    students: tuple[Student, ...] = ()
```

- 학생 정보는 튜플로 저장한다.
- 등록 시 기존 `GradeBook`을 수정하지 않고 새로운 `GradeBook`을 반환한다.
- 함수형 API에 적합하도록 불변 구조로 설계한다.

## 예외 자료구조

```python
class GradeBookError(Exception):
    """성적 관리 프로그램의 기본 예외"""


class InvalidStudentError(GradeBookError):
    """학생 정보가 유효하지 않을 때 발생"""


class DuplicateStudentError(GradeBookError):
    """이미 등록된 학생 이름을 다시 등록할 때 발생"""
```

# 함수 목록과 함수별 역할

## 1. `register_student`

```python
def register_student(
    grade_book: GradeBook,
    name: str,
    score: float,
) -> GradeBook:
```

학생을 등록한다.

- 이름 앞뒤 공백을 제거한다.
- 이름이 비어 있으면 예외를 발생시킨다.
- 점수가 숫자가 아니거나 `0~100` 범위를 벗어나면 예외를 발생시킨다.
- 동일한 이름이 이미 있으면 예외를 발생시킨다.
- 등록 성공 시 새로운 `GradeBook`을 반환한다.

## 2. `list_students`

```python
def list_students(
    grade_book: GradeBook,
) -> tuple[Student, ...]:
```

전체 학생 목록을 반환한다.

- 학생이 없으면 빈 튜플을 반환한다.
- 반환된 자료를 통해 호출자가 직접 출력 형식을 결정할 수 있다.

## 3. `calculate_average_score`

```python
def calculate_average_score(
    grade_book: GradeBook,
) -> float | None:
```

전체 학생의 평균 점수를 반환한다.

- 학생이 없으면 `None`을 반환한다.
- 평균은 소수 둘째 자리까지 반올림한다.

## 4. `get_top_students`

```python
def get_top_students(
    grade_book: GradeBook,
) -> tuple[Student, ...]:
```

최고 점수 학생을 반환한다.

- 최고 점수가 같은 학생이 여러 명이면 모두 반환한다.
- 학생이 없으면 빈 튜플을 반환한다.

## 5. `format_student_list`

```python
def format_student_list(
    students: tuple[Student, ...],
) -> str:
```

학생 목록을 화면 표시용 문자열로 변환한다.

- 실제 출력은 수행하지 않는다.
- 학생이 없으면 `"등록된 학생이 없습니다."`를 반환한다.

## 6. `format_average_score`

```python
def format_average_score(
    average_score: float | None,
) -> str:
```

평균 점수를 화면 표시용 문자열로 변환한다.

- 평균 점수가 `None`이면 `"등록된 학생이 없습니다."`를 반환한다.

## 7. `format_top_students`

```python
def format_top_students(
    students: tuple[Student, ...],
) -> str:
```

최고 점수 학생 정보를 화면 표시용 문자열로 변환한다.

- 학생이 없으면 `"등록된 학생이 없습니다."`를 반환한다.
- 공동 1위 학생을 모두 표시한다.

# 프로그램 흐름

```text
1. 빈 GradeBook 생성
2. register_student()를 호출하여 학생 등록
3. 반환된 새로운 GradeBook을 다음 호출에 사용
4. list_students()로 전체 학생 조회
5. calculate_average_score()로 평균 계산
6. get_top_students()로 최고 점수 학생 조회
7. 필요할 경우 format_*() 함수로 출력용 문자열 생성
```

예시 흐름:

```python
grade_book = GradeBook()

grade_book = register_student(grade_book, "김민수", 85)
grade_book = register_student(grade_book, "이서연", 95)
grade_book = register_student(grade_book, "박지훈", 95)

students = list_students(grade_book)
average = calculate_average_score(grade_book)
top_students = get_top_students(grade_book)

print(format_student_list(students))
print(format_average_score(average))
print(format_top_students(top_students))
```

예상 결과:

```text
김민수: 85.00점
이서연: 95.00점
박지훈: 95.00점

평균 점수: 91.67점

최고 점수 학생:
이서연: 95.00점
박지훈: 95.00점
```

# 예외 처리 요구사항

- 학생 이름이 문자열이 아니면 `InvalidStudentError`를 발생시킨다.
- 학생 이름이 빈 문자열이거나 공백만 있으면 `InvalidStudentError`를 발생시킨다.
- 점수가 숫자가 아니면 `InvalidStudentError`를 발생시킨다.
- 점수가 `0점 미만` 또는 `100점 초과`이면 `InvalidStudentError`를 발생시킨다.
- 점수가 `NaN` 또는 무한대이면 `InvalidStudentError`를 발생시킨다.
- 동일한 학생 이름이 이미 등록되어 있으면 `DuplicateStudentError`를 발생시킨다.
- 등록된 학생이 없는 상태에서 평균을 계산하면 `None`을 반환한다.
- 등록된 학생이 없는 상태에서 최고 점수를 조회하면 빈 튜플을 반환한다.
- 모든 함수는 사용자 입력을 직접 받지 않으며, `input()`을 사용하지 않는다.

# 구현 코드

```python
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
    """학생 한 명의 정보."""

    name: str
    score: float


@dataclass(frozen=True)
class GradeBook:
    """학생 목록을 보관하는 불변 성적부."""

    students: tuple[Student, ...] = ()


def register_student(
    grade_book: GradeBook,
    name: str,
    score: float,
) -> GradeBook:
    """
    학생을 등록하고 새로운 GradeBook을 반환한다.

    Parameters
    ----------
    grade_book:
        현재 성적부
    name:
        학생 이름
    score:
        학생 점수. 0 이상 100 이하

    Raises
    ------
    InvalidStudentError
        이름 또는 점수가 유효하지 않을 때
    DuplicateStudentError
        동일한 이름의 학생이 이미 등록되어 있을 때
    """
    if not isinstance(grade_book, GradeBook):
        raise TypeError("grade_book은 GradeBook 객체여야 합니다.")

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
        raise InvalidStudentError("점수는 0점 이상 100점 이하여야 합니다.")

    if any(student.name == normalized_name for student in grade_book.students):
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
    """
    전체 학생 목록을 반환한다.

    학생이 없으면 빈 튜플을 반환한다.
    """
    if not isinstance(grade_book, GradeBook):
        raise TypeError("grade_book은 GradeBook 객체여야 합니다.")

    return grade_book.students


def calculate_average_score(
    grade_book: GradeBook,
) -> float | None:
    """
    전체 학생의 평균 점수를 반환한다.

    학생이 없으면 None을 반환한다.
    """
    students = list_students(grade_book)

    if not students:
        return None

    total_score = sum(student.score for student in students)
    average = total_score / len(students)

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
    """
    if average_score is None:
        return "등록된 학생이 없습니다."

    return f"평균 점수: {average_score:.2f}점"


def format_top_students(
    students: tuple[Student, ...],
) -> str:
    """
    최고 점수 학생 목록을 화면 표시용 문자열로 변환한다.
    """
    if not students:
        return "등록된 학생이 없습니다."

    lines = ["최고 점수 학생:"]

    lines.extend(
        f"{student.name}: {student.score:.2f}점"
        for student in students
    )

    return "\n".join(lines)
```

이 설계는 콘솔 메뉴나 `input()`에 의존하지 않으므로, 웹 API·GUI·테스트 코드·다른 Python 프로그램에서 동일한 함수를 직접 호출할 수 있다.