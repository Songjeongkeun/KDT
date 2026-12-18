# [104일차] 온톨로지와 SPARQL, RDFS 추론

"김사과는 학생이다"라는 사실과 "모든 학생은 사람이다"라는 규칙이 있다면, 김사과가 사람이라는 결론을 얻을 수 있다. 온톨로지는 이처럼 개념과 관계의 의미를 명시적으로 정의해, 저장된 사실을 해석하고 새로운 결론을 도출하는 바탕이 된다.

RDF로 수료 기록을 만들고 SPARQL로 조회한 뒤, 학생과 사람의 클래스 관계를 선언해 추론 전후의 차이를 확인한다.

## 1. 온톨로지란?

온톨로지는 철학의 존재론에서 유래한 용어다. 지식 표현에서는 특정 분야의 **개념, 관계, 공리 등을 명시적으로 정의한 모델**을 뜻한다.

| 구성 | 이 예제의 의미 |
|---|---|
| 개념·클래스 | Person, Student, Course |
| 개체 | 김사과를 나타내는 ST01, 파이썬 과목을 나타내는 C01 |
| 관계·속성 | 수료 관계 completed, 이름 속성 name |
| 공리 | Student는 Person의 하위 클래스 |

지식 그래프가 구체적인 사실들을 연결한다면, 온톨로지는 그 사실에 쓰이는 개념과 관계의 의미를 정의한다. 둘은 서로 대체하는 것이 아니라 함께 사용할 수 있다.

```text
사실: ST01은 Student에 속한다.
공리: Student는 Person의 하위 클래스다.
결론: ST01은 Person에도 속한다.
```

클래스는 분류 기준이고, 개체는 그 분류에 속하는 구체적인 사례다. `Student`라는 클래스와 `ST01`이라는 학생 개체를 같은 대상으로 보면 안 된다.

## 2. RDF 관련 기술의 역할 구분

| 용어 | 역할 |
|---|---|
| RDF | 주어·술어·목적어로 지식을 표현하는 데이터 모델 |
| RDFLib | Python에서 RDF 그래프를 다루는 라이브러리 |
| RDFS | 클래스 계층 등 기본 의미를 표현하는 어휘 |
| OWL | 더 풍부한 논리적 공리를 표현하는 온톨로지 언어 |
| SPARQL | RDF 그래프를 질의하는 언어 |
| Turtle | RDF 데이터를 텍스트로 표현하는 문법 |
| SHACL | RDF 그래프가 정해진 조건을 만족하는지 검증하는 언어 |
| Protégé | 온톨로지를 설계하고 편집하는 도구 |

RDF는 DB 제품이 아니고, RDFLib는 온톨로지 언어가 아니다. Turtle로 데이터를 표현하는 것과 SPARQL로 데이터를 검색하는 것도 서로 다른 작업이다.

SHACL은 데이터 그래프를 조건에 따라 검증하는 데 사용한다. 이 노트북에는 소개와 설치 안내가 있지만 실제 검증 코드는 없다. 아래에서 실행하는 것은 SHACL 검증이 아니라 **RDFS 의미에 따른 추론**이다. [SHACL 표준](https://www.w3.org/TR/shacl/)

## 3. RDF 그래프에 수료 사실 저장하기

### 빈 그래프 생성

```python
from rdflib import Graph

g = Graph()
print(len(g))
```

```text
0
```

`Graph()`는 RDF 트리플을 담을 그래프를 만든다. `len(g)`는 노드 수가 아니라 저장된 트리플 수다.

### 수료 관계 추가

```python
from rdflib import URIRef, Literal

student = URIRef("https://example.org/edu/ST01")
completed = URIRef("https://example.org/edu/completed")
course = URIRef("https://example.org/edu/C01")

g.add((student, completed, course))
print(len(g))
```

```text
1
```

하나의 사실을 세 부분으로 나누어 저장했다.

| 위치 | 값 | 역할 |
|---|---|---|
| Subject | ST01 | 수료한 학생 |
| Predicate | completed | 수료했다는 관계 |
| Object | C01 | 수료한 과목 |

```text
ST01 ── completed ──→ C01

김사과가 파이썬 과목을 수료했다는 사실을 표현하려는 구조다.
실제 이름은 다음 단계에서 별도로 저장한다.
```

`URIRef`에 웹 주소 형태의 문자열을 사용하지만, 이 코드가 해당 주소에서 학생 정보를 다운로드하는 것은 아니다. 자원을 식별하는 값으로 사용한다.

## 4. 자원의 이름을 Literal로 연결하기

```python
g.add((
    student,
    URIRef("https://example.org/edu/name"),
    Literal("김사과"),
))
g.add((
    course,
    URIRef("https://example.org/edu/name"),
    Literal("파이썬"),
))

for s, p, o in g:
    print(s, p, o)
```

노트북에 저장된 출력은 다음과 같다.

```text
https://example.org/edu/C01 https://example.org/edu/name 파이썬
https://example.org/edu/ST01 https://example.org/edu/completed https://example.org/edu/C01
https://example.org/edu/ST01 https://example.org/edu/name 김사과
```

이제 트리플은 세 개다.

```text
ST01 ── completed ──→ C01
  │                    │
 name                 name
  ↓                    ↓
"김사과"              "파이썬"
```

ST01·C01은 자원 식별자이고, 김사과·파이썬은 그 자원의 이름 문자열이다. 같은 이름을 사용하더라도 식별자와 값의 역할은 구분한다.

그래프를 반복해서 읽을 때 트리플의 출력 순서는 달라질 수 있다. 표시 순서를 시간 순서나 의미상의 우선순위로 해석하지 않는다.

## 5. Namespace와 Turtle로 읽기 쉽게 표현하기

```python
from rdflib import Namespace

EX = Namespace("https://example.org/edu/")
g.bind("ex", EX)

print(EX.ST01)
print(g.serialize(format="turtle"))
```

```text
https://example.org/edu/ST01
```

이어지는 Turtle 출력은 다음과 같다.

```turtle
@prefix ex: <https://example.org/edu/> .

ex:ST01 ex:completed ex:C01 ;
    ex:name "김사과" .

ex:C01 ex:name "파이썬" .
```

| 문법 | 의미 |
|---|---|
| `@prefix ex:` | 공통 IRI 앞부분에 ex라는 접두사 지정 |
| `ex:ST01` | 전체 IRI를 줄여 쓴 이름 |
| `;` | 같은 주어의 다음 술어·목적어를 이어 씀 |
| `.` | 해당 구문 종료 |
| `"김사과"` | 문자열 리터럴 |
| `:` | 접두사와 뒤의 이름을 구분 |

콜론과 따옴표는 역할이 다르다. `ex:ST01`의 콜론은 접두사 표기의 일부이며, 문자열 값은 `"김사과"`처럼 따옴표로 표현한다.

`EX.ST01`과 앞에서 만든 `student`는 같은 IRI를 나타낸다. Namespace를 사용했다고 새로운 학생 자원이 추가되는 것은 아니다.

## 6. 공리와 추론

공리(Axiom)는 지식 체계 안에서 참이라고 전제하는 명제나 논리적 조건이다. 온톨로지에서는 개념 간 관계 등을 정의하고, 그 의미를 바탕으로 결론을 도출하는 데 사용한다.

노트북의 설명 예시를 나누면 다음과 같다.

| 구분 | 내용 |
|---|---|
| 공리 | 모든 개발자는 사람이다 |
| 사실 | 김사과는 개발자다 |
| 추론된 결론 | 김사과는 사람이다 |

실제 구현에서는 개발자 대신 학생을 사용한다.

```text
ST01 ── rdf:type ──→ Student
                        │
                 rdfs:subClassOf
                        ↓
                      Person

추론 결과
ST01 ── rdf:type ──→ Person
```

추론은 정해진 의미와 규칙에 따라 결론을 도출하는 작업이다. 이 예제는 LLM이 문장을 생성하거나, 이름만 보고 상식으로 분류하는 방식이 아니다.

## 7. SPARQL로 수료한 과목 조회하기

SPARQL에서는 찾을 패턴을 `WHERE`에 적고, 결과로 받을 변수를 `SELECT`에 적는다.

```python
q = """
PREFIX ex: <https://example.org/edu/>
SELECT ?course
WHERE {
    ex:ST01 ex:completed ?course .
}
"""

for row in g.query(q):
    print(row.course)
```

```text
https://example.org/edu/C01
```

| 구문 | 의미 |
|---|---|
| `PREFIX` | 쿼리 안에서 사용할 접두사 선언 |
| `SELECT ?course` | course 변수에 매칭된 값 반환 |
| `WHERE { ... }` | 찾을 트리플 패턴 |
| `?course` | 매칭 과정에서 값이 바인딩될 변수 |
| `g.query(q)` | RDF 그래프에 질의 실행 |

`ex:ST01`과 `ex:completed`를 고정하고, 그 목적어에 해당하는 자원을 찾는다. 결과는 과목 이름이 아니라 **과목 IRI**다. [RDFLib SPARQL 조회](https://rdflib.readthedocs.io/en/stable/intro_to_sparql/)

## 8. 연결을 따라 과목 이름 가져오기

과목의 이름을 얻으려면 수료 관계에서 찾은 과목을 다음 패턴의 주어로 다시 사용한다.

```python
def query(graph, body):
    for row in graph.query(
        "PREFIX ex: <https://example.org/edu/>\n" + body
    ):
        print(tuple(
            str(v) if v is not None else None
            for v in row
        ))

query(g, """
SELECT ?name
WHERE {
    ex:ST01 ex:completed ?course .
    ?course ex:name ?name .
}
""")
```

```text
('파이썬',)
```

두 패턴의 연결 지점은 같은 `?course` 변수다.

```text
ex:ST01 ── completed ──→ ?course ── name ──→ ?name
```

1. ST01이 수료한 과목을 `?course`에 바인딩한다.
2. 그 과목의 이름을 `?name`에 바인딩한다.
3. `SELECT ?name`으로 이름만 반환한다.

보조 함수는 결과를 출력하기 편하도록 각 값을 문자열로 바꿔 튜플로 출력한다. `('파이썬',)`의 쉼표는 요소가 하나인 Python 튜플의 표기다.

## 9. 클래스와 개체의 유형 선언하기

온톨로지 설계에서는 어떤 분류가 필요한지, 각 개체가 어디에 속하는지 정한다.

| 클래스 | 의미 | 현재 코드의 개체 |
|---|---|---|
| Person | 사람 | 추론 후 ST01이 포함됨 |
| Student | 학생 | ST01 |
| Course | 교육 과목 | C01 |

설명 메모에는 다른 학생이나 과목도 등장하지만, 여기서 실행한 코드에 직접 추가한 개체는 ST01과 C01이다.

```python
from rdflib.namespace import RDF, RDFS

g.add((EX.Person, RDF.type, RDFS.Class))
g.add((EX.Student, RDF.type, RDFS.Class))
g.add((EX.Course, RDF.type, RDFS.Class))

g.add((EX.Student, RDFS.subClassOf, EX.Person))

g.add((EX.ST01, RDF.type, EX.Student))
g.add((EX.C01, RDF.type, EX.Course))

print((EX.ST01, RDF.type, EX.Person) in g)
```

```text
False
```

### rdf:type과 rdfs:subClassOf

| 구문 | 의미 |
|---|---|
| `EX.Student rdf:type RDFS.Class` | Student가 클래스임을 선언 |
| `EX.Student rdfs:subClassOf EX.Person` | 모든 Student는 Person에 포함됨 |
| `EX.ST01 rdf:type EX.Student` | ST01이 Student 클래스의 개체임을 선언 |

하위 클래스 관계는 개체가 다른 개체에 속한다는 뜻이 아니라, **한 클래스에 속한 개체들이 다른 클래스에도 포함된다는 뜻**이다. [RDFS 클래스 계층](https://www.w3.org/TR/rdf-schema/#ch_subclassof)

이때 나오는 `False`는 "김사과는 사람이 아니다"라는 논리적 부정을 뜻하지 않는다. `in g`는 해당 트리플이 **현재 그래프에 실제로 들어 있는지** 검사한다. 클래스 관계에 따라 얻을 수 있는 결론을 자동으로 모두 추가하는 검사는 아니다.

## 10. RDFS 추론으로 결론 추가하기

`owlrl`의 `DeductiveClosure`를 사용해 RDFS 의미에 따른 결론을 그래프에 추가한다.

```python
from owlrl import DeductiveClosure, RDFS_Semantics

inferred = Graph()

for triple in g:
    inferred.add(triple)

DeductiveClosure(RDFS_Semantics).expand(inferred)

print((EX.ST01, RDF.type, EX.Person) in g)
print((EX.ST01, RDF.type, EX.Person) in inferred)
```

```text
False
True
```

| 코드 | 역할 |
|---|---|
| `inferred = Graph()` | 추론 결과를 보관할 별도 그래프 생성 |
| `for triple in g` | 원본 그래프의 트리플을 순회 |
| `inferred.add(triple)` | 원본 사실과 공리를 복사 |
| `RDFS_Semantics` | 적용할 RDFS 추론 의미 선택 |
| `expand(inferred)` | 추론으로 얻은 트리플을 해당 그래프에 추가 |

`expand()`는 전달한 그래프를 확장한다. 추론 결과 그래프를 반환받아 새 변수에 대입하는 방식이 아니라, 이미 만든 `inferred`를 변경하는 방식이다. [owlrl DeductiveClosure](https://owl-rl.readthedocs.io/en/latest/stubs/owlrl.DeductiveClosure.html)

원본 `g`는 그대로 두었으므로 직접 추가하지 않은 Person 유형 트리플이 없다. 복사한 `inferred`에는 다음 결론이 추가된다.

```text
ex:ST01 rdf:type ex:Person
```

추론기는 이 결론 하나만 추가하는 것으로 제한되지 않는다. RDFS 의미에 따라 다른 결론도 추가될 수 있다. 따라서 그래프의 전체 크기와 특정 결론의 존재 여부는 별도로 확인해야 한다.

## 11. 추론된 사람의 이름 조회하기

```python
query(inferred, """
SELECT ?name
WHERE {
    ?person a ex:Person .
    ?person ex:name ?name .
}
""")
```

```text
('김사과',)
```

`a`는 이 RDF 패턴에서 `rdf:type`을 줄여 쓴 표현이다.

```text
?person a ex:Person
    → Person에 속하는 개체 찾기

?person ex:name ?name
    → 그 개체의 이름 찾기
```

여기서는 **추론된 유형 관계**와 **원본에서 복사한 이름 관계**를 같은 개체로 연결해 결과를 얻는다.

```text
추론으로 추가: ST01 ── type ──→ Person
원래 있던 사실: ST01 ── name ──→ "김사과"
                                  ↓
                         이름 조회 결과: 김사과
```

보조 함수가 쿼리마다 `PREFIX ex:`를 붙이므로 `inferred` 그래프에 접두사를 다시 등록하지 않아도 이 질의에서 `ex:Person`을 해석할 수 있다. 접두사 설정과 트리플 복사는 서로 다른 작업이다.

## 12. 추론과 검증을 혼동하지 않기

| 구분 | 질문 | 이 자료에서의 범위 |
|---|---|---|
| 사실 조회 | ST01이 어떤 과목을 수료했는가? | SPARQL로 실행 |
| 클래스 추론 | Student인 ST01을 Person으로 볼 수 있는가? | RDFS 추론으로 실행 |
| 데이터 검증 | 데이터가 정해진 조건을 만족하는가? | SHACL 역할 소개만 있음 |
| 풍부한 논리 표현 | 더 복잡한 클래스·관계 공리를 어떻게 표현하는가? | OWL 역할 소개만 있음 |

원본에는 `OWL`, `XSD`, `OWLRL_Semantics`도 import되어 있지만, 실제 추론 호출에는 `RDFS_Semantics`가 사용된다. 라이브러리 이름이 owlrl이라고 해서 모든 OWL 공리를 처리한 예제라고 해석하면 안 된다.

또한 설계 메모에서 `completed`의 출발을 Student, 도착을 Course라고 정한 것과, 그 유형 규칙을 RDF 문장으로 선언한 것은 다르다. 현재 코드는 ST01과 C01의 유형을 직접 추가했으며, `completed`에 연결되었다는 이유만으로 두 유형을 추론하도록 속성 규칙을 선언하지는 않았다.

"어떤 과목에 의존하는가?"도 설계 질문에 등장하지만, 이 실행 범위에는 의존 관계를 저장하고 조회하는 구현이 없다. 목표 질문, 선언한 모델, 실제 실행 코드를 구분해서 읽어야 한다.

## 핵심 정리

- 온톨로지는 개념·관계·공리의 의미를 명시적으로 정의하는 모델이다.
- RDF로 사실을 저장하고, SPARQL로 패턴을 찾아 필요한 값을 조회한다.
- 클래스의 선언, 클래스 간 포함 관계, 개체의 유형 선언은 서로 다르다.
- `Student subClassOf Person`과 `ST01 type Student`로부터 `ST01 type Person`을 도출할 수 있다.
- 그래프의 트리플 존재 검사에서 나온 False를 논리적인 부정으로 해석하면 안 된다.
- RDFS 추론과 SHACL 검증, OWL 논리 표현은 역할과 실제 사용 범위를 구분해야 한다.

