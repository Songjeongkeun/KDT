# [102일차] Neo4j 연결과 Cypher로 그래프 데이터 다루기

사람의 이름과 나이를 저장하고, 사람 사이의 친구 관계를 연결한다. 이름이나 나이로 사람을 조회하는 것뿐 아니라 "김사과의 친구의 친구는 누구인가?"처럼 연결 경로를 조건으로 검색할 수 있다.

```text
(김사과) ── FRIEND_OF ──→ (반하나) ── FRIEND_OF ──→ (이메론)
(오렌지)                  (배애리)
```

아래 코드는 노트북의 쿼리와 저장된 결과를 중심으로 구성한다. 앞에서 생성한 데이터를 뒤에서 수정·조회하므로 실행 순서가 중요하다. 특히 `CREATE` 셀을 다시 실행하면 데이터가 중복될 수 있다.

## 1. 그래프 데이터베이스와 Neo4j

| 구분 | 역할 |
|---|---|
| Database: DB | 데이터를 저장한 모음 |
| DBMS | 데이터를 저장·조회·관리하는 소프트웨어 |
| 그래프 데이터베이스 | 노드와 관계를 중심으로 데이터를 저장하고 탐색 |
| Neo4j | LPG 방식의 그래프 데이터를 관리하는 DBMS |
| Cypher | Neo4j에서 그래프 패턴을 조회하고 변경하는 질의 언어 |

NetworkX는 Python 프로그램 안에서 그래프를 다루는 라이브러리다. 파일 저장은 가능하지만 그 자체가 지속적 저장, 동시 접근, 트랜잭션 등을 관리하는 DBMS는 아니다. Neo4j에 저장한 데이터는 Python 클라이언트의 메모리와 별도로 관리된다.

관계형 모델에서는 사람과 친구 연결을 다음처럼 나눌 수 있다.

```text
Person(id, name, age)
Friendship(person_id, friend_id)
```

그래프에서는 사람을 노드로, 친구 연결을 관계로 표현한다. 어느 모델이 모든 상황에서 더 빠르다는 뜻은 아니며, 여기서는 **연결을 질의하는 표현 방식의 차이**에 주목한다.

## 2. 사람과 친구 관계 모델링

노트북의 기본 구조는 다음과 같다.

| 항목 | 표현 |
|---|---|
| 사람 | `Person` 레이블의 노드 |
| 이름·나이 | 노드의 `name`, `age` 속성 |
| 친구 관계 | `FRIEND_OF` 유형의 관계 |
| 친구가 된 시점 | 관계의 `since` 속성 |
| 예제 데이터 구분 | `KGLab` 레이블 |

친구는 의미상 대칭적인 관계지만, Neo4j에 저장하는 관계에는 방향이 있다. 예제는 친구 한 쌍을 한 방향으로 저장하고, 조회할 때 방향을 생략해 양방향으로 찾는다.

```text
저장: 김사과 → 반하나
검색: 김사과 — 반하나

양방향 검색을 위해 반대 방향 관계까지 반드시 추가할 필요는 없다.
```

`KGLab`은 이 코드에서 붙인 사용자 정의 레이블이다. 별도의 데이터베이스나 보안 경계를 만드는 이름은 아니다.

## 3. Python에서 Neo4j 연결하기

### 환경 변수 읽기

실제 접속 정보는 코드에 직접 적지 않고 `.env`에서 가져온다. 다음은 값이 아닌 형식 예시다.

```dotenv
NEO4J_URI=neo4j+s://인스턴스주소.databases.neo4j.io
NEO4J_USERNAME=사용자이름
NEO4J_PASSWORD=비밀번호
NEO4J_DATABASE=데이터베이스이름
```

```python
import os
import certifi
from pathlib import Path
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv(Path.cwd() / ".env", override=True)

os.environ["SSL_CERT_FILE"] = certifi.where()

if "driver" in globals():
    driver.close()

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")
DB = os.getenv("NEO4J_DATABASE")
```

| 코드 | 의미 |
|---|---|
| `Path.cwd()` | 현재 작업 디렉터리 |
| `load_dotenv(..., override=True)` | 파일 값을 읽고 같은 이름의 기존 환경 변수도 덮어씀 |
| `certifi.where()` | CA 인증서 묶음의 경로 |
| `SSL_CERT_FILE` | 인증서 경로를 환경 변수에 지정 |
| `driver.close()` | 이전에 만든 드라이버 자원 정리 |
| `os.getenv()` | 환경 변수에서 설정값 읽기 |

원본의 비밀번호 출력 코드는 문서에 넣지 않는다. `.env`뿐 아니라 노트북의 저장된 출력에도 비밀번호를 남기지 않아야 한다. 인증서 경로 설정을 모든 연결 오류의 해결책으로 보거나, 연결을 위해 인증서 검증을 끄는 방식으로 이해해서도 안 된다.

### 연결 확인

```python
driver = GraphDatabase.driver(
    URI,
    auth=(USERNAME, PASSWORD),
)
driver.verify_connectivity()

print("AuraDB 연결 성공!")
```

노트북에 저장된 출력이다.

```text
AuraDB 연결 성공!
```

드라이버 생성은 접속에 필요한 정보를 준비하는 단계다. `verify_connectivity()`로 실제 연결 가능 여부를 확인한다. 노트북에서 셀을 다시 실행할 때 기존 드라이버를 닫는 것과, 원격 DB의 데이터를 지우는 것은 다른 작업이다. [Neo4j Python 연결 문서](https://neo4j.com/docs/python-manual/current/connect/)

## 4. 쿼리 실행을 묶는 run() 함수

```python
def run(query, params=None):
    records, summary, keys = driver.execute_query(
        query,
        parameters_=params or {},
        database_=DB,
    )
    return [record.data() for record in records]
```

| 반환값 | 의미 |
|---|---|
| `records` | 쿼리가 반환한 행 |
| `summary` | 실행 요약과 변경 정보 등 |
| `keys` | 반환 열 이름 |
| `record.data()` | 행 데이터를 Python 딕셔너리로 변환 |

이 함수는 세 반환값 중 `records`만 가공해 반환한다. 따라서 생성·삭제 건수 등 요약 정보는 이 함수의 결과에 포함되지 않는다.

```python
run("RETURN 1 AS Connected")
```

```text
[{'Connected': 1}]
```

`AS`는 결과 열의 별칭이다. 뒤의 예제에서도 `RETURN`으로 선택한 항목이 Python 딕셔너리의 키가 된다.

**`[]`가 반환되었다고 항상 실패한 것은 아니다.** `RETURN`이 없는 쓰기 쿼리는 작업이 성공해도 반환 행이 없을 수 있다. 반대로 조회 쿼리의 `[]`는 일치하는 결과가 없다는 뜻이다.

동적인 값은 문자열을 이어 붙이지 않고 `parameters_`로 전달한다. 이후 예제의 `$name`, `$id`, `$rows`가 그 자리표시자다. [Neo4j 쿼리와 매개변수](https://neo4j.com/docs/python-manual/current/query-simple/)

## 5. CREATE: 사람 노드 생성하기

```python
run("""
    CREATE (p:KGLab:Person {name:'김사과', age:20})
    RETURN p
""")
```

```text
[{'p': {'name': '김사과', 'age': 20}}]
```

노드 패턴을 나누어 읽으면 다음과 같다.

| 표현 | 의미 |
|---|---|
| `()` | 노드 |
| `p` | 현재 쿼리에서 참조할 변수 |
| `:KGLab:Person` | 노드에 붙이는 두 레이블 |
| `{name:'김사과', age:20}` | 속성 맵 |
| `RETURN p` | 생성한 노드 반환 |

`p`는 이후 Python 셀에서도 유지되는 전역 변수가 아니다. 해당 쿼리 안에서 노드를 참조하는 변수다. 또한 레이블은 상속 계층이 아니라 분류 표식이므로, 여러 레이블을 붙였다고 자동으로 클래스 상속이 생기지는 않는다.

`CREATE`를 다시 실행하면 기존 노드가 같은 이름인지 확인하지 않고 새 노드를 만든다. [Cypher CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/)

## 6. MATCH와 RETURN: 노드 조회하기

```python
run("""
    MATCH (p:KGLab:Person)
    RETURN p.name AS name, p.age AS age
""")
```

김사과만 생성된 시점의 저장된 결과다.

```text
[{'name': '김사과', 'age': 20}]
```

`MATCH`는 패턴에 맞는 노드를 찾고, `RETURN`은 필요한 결과를 선택한다. `p` 전체 대신 속성만 선택하면 결과의 형태가 명확해진다.

반하나와 이메론도 생성한다.

```python
run("""
    CREATE
        (a:KGLab:Person {name:'반하나', age:25}),
        (b:KGLab:Person {name:'이메론', age:30})
    RETURN a, b
""")
```

```text
[{'a': {'name': '반하나', 'age': 25},
  'b': {'name': '이메론', 'age': 30}}]
```

앞의 조회 쿼리를 이 셀 뒤에서 다시 실행하면 대상 데이터가 늘었으므로 결과도 달라질 수 있다. `ORDER BY`가 없는 결과의 순서는 고정된 것으로 보지 않는다.

## 7. WHERE와 ORDER BY: 조건 검색과 정렬

```python
run("""
    MATCH (p:KGLab:Person)
    WHERE p.age >= 25
    RETURN p.name AS name, p.age AS age
    ORDER BY age DESC
""")
```

```text
[{'name': '이메론', 'age': 30},
 {'name': '반하나', 'age': 25}]
```

처리 의미는 사람 검색 → 25세 이상 조건 → 이름·나이 선택 → 나이 내림차순 정렬이다.

| 구문 | 역할 |
|---|---|
| `WHERE` | 조건 지정 |
| `ORDER BY` | 결과 정렬 |
| `DESC` | 내림차순 |
| `LIMIT` | 반환할 행 수 제한 |

`LIMIT`도 노트북에 설명되어 있지만, 위 쿼리에는 적용하지 않았다. 나이 조건이나 정렬 때문에 원본 노드의 나이가 바뀌는 것은 아니다.

## 8. SET과 REMOVE: 속성 변경하기

### SET으로 수정과 추가

```python
run("""
    MATCH (p:KGLab:Person {name:'김사과'})
    SET p.age=22, p.city='서울'
    RETURN p
""")
```

```text
[{'p': {'city': '서울', 'name': '김사과', 'age': 22}}]
```

기존 `age`는 변경하고, 없던 `city`는 추가한다. `MATCH`가 여러 노드를 찾으면 모두 수정할 수 있으므로 이름이 유일한지 확인해야 한다.

### REMOVE로 속성 제거

```python
run("""
    MATCH (p:KGLab:Person {name:'김사과'})
    REMOVE p.city
    SET p.age=23
    RETURN p
""")
```

```text
[{'p': {'name': '김사과', 'age': 23}}]
```

`REMOVE p.city`는 김사과 노드를 삭제하는 것이 아니라 도시 속성만 제거한다. 이후 없는 속성을 조회하면 `null`이 된다.

이 실행 순서를 따르면 김사과의 나이는 20 → 22 → 23으로 변한다. 이전 셀의 출력은 과거 실행 기록이며 DB의 현재 상태를 자동으로 다시 보여주는 것이 아니다.

## 9. 친구 관계 만들기

### 김사과에서 반하나로 연결

```python
run("""
    MATCH
        (a:KGLab:Person {name:'김사과'}),
        (b:KGLab:Person {name:'반하나'})
    CREATE (a)-[r:FRIEND_OF {since:2024}]->(b)
    RETURN a, r, b
""")
```

| 부분 | 의미 |
|---|---|
| `a`, `b` | 앞에서 찾은 두 노드 |
| `[]` | 관계 패턴 |
| `r` | 관계를 참조할 변수 |
| `:FRIEND_OF` | 관계 유형 |
| `{since:2024}` | 관계의 속성 |
| `->` | 저장 방향 |

`since`는 사람의 속성이 아니라 두 사람 사이의 관계 속성이다.

두 노드 중 하나라도 `MATCH`되지 않으면 이 쿼리가 관계를 만들 입력 행이 없다. 반대로 이름이 중복되어 여러 쌍이 매칭되면 예상보다 많은 관계를 만들 수 있다.

### 반하나와 이메론 연결

```python
run("""
    MATCH
        (a:KGLab:Person {name:'반하나'}),
        (b:KGLab:Person {name:'이메론'})
    CREATE (a)-[:FRIEND_OF]->(b)
    RETURN a, b
""")
```

```text
기대하는 연결
김사과 ── FRIEND_OF ──→ 반하나 ── FRIEND_OF ──→ 이메론
```

관계 생성에 `CREATE`를 사용했으므로 같은 셀을 반복 실행하면 같은 노드 사이에도 관계가 추가될 수 있다. 두 번째 관계에는 `since`를 지정하지 않았다.

## 10. 방향과 친구의 친구 검색

| 패턴 | 탐색 방향 |
|---|---|
| `(a)-[r]->(b)` | a에서 b로 나가는 관계 |
| `(a)<-[r]-(b)` | b에서 a로 들어오는 관계 |
| `(a)-[r]-(b)` | 저장 방향을 구분하지 않음 |

친구의 친구는 관계 두 개를 연속으로 따라가는 패턴으로 표현한다.

```python
run("""
    MATCH
        (a:KGLab:Person {name:'김사과'})
        -[:FRIEND_OF*2]-
        (b:KGLab:Person)
    WHERE a <> b
    RETURN DISTINCT b.name AS friend
""")
```

- `*2`: 관계를 정확히 두 개 거치는 경로다.
- 화살표 생략: 두 관계 모두 저장 방향과 무관하게 탐색한다.
- `a <> b`: 출발 노드 자신을 제외한다.
- `DISTINCT b.name`: 같은 이름의 결과 값을 중복 제거한다.

위 두 친구 연결이 존재하는 단순한 데이터라면 이메론을 찾는 것이 기대된다. **그러나 이 셀에 실제로 저장된 결과는 `[]`다.** 당시의 DB 상태가 예제의 연결 구조와 일치했다고 단정할 수 없다.

`*2`는 "두 단계 이하"나 "최단 거리 2"가 아니다. 다른 경로로 직접 친구인 사람도 두 관계를 거치는 경로가 있으면 결과에 포함될 수 있다. `DISTINCT b.name`도 사람 ID가 아니라 이름으로 중복을 없앤다는 점에 유의한다. [Cypher 가변 길이 경로](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-paths/)

## 11. DELETE: 임시 노드 삭제하기

```python
run("""
    CREATE (p:KGLab:Temp {name:'배애리'})
    RETURN p
""")

run("""
    MATCH (p:KGLab:Temp {name:'배애리'})
    DELETE p
""")

run("""
    MATCH (p:KGLab:Temp)
    RETURN count(p) AS Total
""")
```

마지막 확인 쿼리의 저장된 결과다.

```text
[{'Total': 0}]
```

삭제하는 대상은 `KGLab:Temp`다. 나중에 생성하는 `KGLab:Person`의 배애리와는 다른 노드다.

`DELETE`로 노드를 지우려면 연결된 관계가 없어야 한다. `DETACH DELETE`는 연결된 관계도 함께 제거하므로 삭제 범위를 특히 주의해야 한다. [Cypher DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/)

## 12. 중복 데이터와 고유 식별자

이름만으로는 같은 사람을 두 번 넣은 것인지, 동명이인 두 명인지 구분하기 어렵다.

노트북은 중복 상황을 확인하려고 같은 ID를 가진 노드를 두 개 만든다.

```python
run("""
    CREATE
        (:KGLab:DuplicateDemo {id:'T01', name:'김사과'}),
        (:KGLab:DuplicateDemo {id:'T01', name:'김사과'})
""")

run("""
    MATCH (n:KGLab:DuplicateDemo)
    RETURN n.id AS id, count(n) AS total
""")
```

```text
[{'id': 'T01', 'total': 2}]
```

`id`라는 속성명을 사용했을 뿐, 아직 유일성 규칙을 설정한 것은 아니다. 집계하지 않은 반환 항목인 `n.id`를 기준으로 묶어 개수가 계산된다.

## 13. 유일성 제약조건 만들기

### 먼저 중복 예제 정리

```python
from neo4j.exceptions import Neo4jError

run("""
    MATCH (n:KGLab:DuplicateDemo)
    DELETE n
""")

try:
    run("""
        CREATE CONSTRAINT kglab_demo_id IF NOT EXISTS
        FOR (n:DuplicateDemo)
        REQUIRE n.id IS UNIQUE
    """)
except Neo4jError as e:
    print(e.code, e.message)
```

위 삭제 쿼리는 중복 확인용 `DuplicateDemo` 노드를 지운다. 연결이 없다는 예제 전제에서 사용하며, 일반적인 전체 데이터 정리 명령으로 실행하면 안 된다.

| 구문 | 의미 |
|---|---|
| `kglab_demo_id` | 제약조건 이름 |
| `IF NOT EXISTS` | 해당 제약조건이 이미 있으면 중복 생성 방지 |
| `FOR (n:DuplicateDemo)` | 적용할 노드 레이블 |
| `REQUIRE n.id IS UNIQUE` | 해당 레이블 안에서 존재하는 id 값의 중복 금지 |

이미 중복된 데이터가 남아 있으면 제약조건을 만들 수 없다. 또한 적용 대상은 `KGLab`과의 교집합이 아니라 **DuplicateDemo 레이블을 가진 모든 노드**다.

이 유일성 제약조건은 id의 존재 자체를 강제하지 않는다. id가 없는 노드까지 자동으로 오류로 만드는 규칙과는 다르다. [Neo4j 제약조건](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)

### 중복 ID 입력 시도

```python
run("""
    CREATE (:KGLab:DuplicateDemo {id:'T01', name:'김사과'})
""")

try:
    run("""
        CREATE (:KGLab:DuplicateDemo {id:'T01', name:'반하나'})
    """)
except Neo4jError as e:
    print("예상된 중복 오류:", e.code)
```

```text
예상된 중복 오류: Neo.ClientError.Schema.ConstraintValidationFailed
```

이름이 달라도 같은 id이므로 두 번째 생성이 거절된다. 이름의 유일성과 ID의 유일성을 혼동하지 않는다.

## 14. MERGE: 찾고, 없으면 만들기

```python
run("""
    MERGE (n:DuplicateDemo {id:'T01'})
    SET n:KGLab, n.name='김사과'
    RETURN n
""")
```

```text
[{'n': {'name': '김사과', 'id': 'T01'}}]
```

`MERGE`는 지정한 **전체 패턴**과 일치하는 대상을 찾고, 없으면 생성한다. 이 예제는 `DuplicateDemo`와 `id`로 찾고, `SET`으로 `KGLab` 레이블과 이름을 설정한다.

| 구문 | 예제에서의 용도 |
|---|---|
| `CREATE` | 새 노드를 명시적으로 생성 |
| `MATCH` | 기존 패턴을 찾음 |
| `MERGE` | 패턴을 찾고 없으면 생성 |
| `SET` | 찾거나 생성한 대상의 속성·레이블 변경 |

`MERGE`가 어떤 속성이든 알아서 기본키로 판단하는 것은 아니다. 바뀔 수 있는 이름이나 나이까지 패턴에 넣으면 일부 속성이 다른 기존 노드와 매칭되지 않을 수 있다. 식별할 값과 변경할 값을 나누는 것이 중요하다.

또한 `MERGE`만으로 모든 동시 입력에서 노드의 유일성이 보장되는 것은 아니다. 노드 ID 중복 방지는 유일성 제약조건과 함께 설계한다. [Cypher MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)

## 15. 파라미터로 ID 설정하기

```python
for id_, name in [
    ("P01", "김사과"),
    ("P02", "반하나"),
    ("P03", "이메론"),
]:
    run(
        "MATCH (p:KGLab:Person {name:$name}) SET p.id=$id",
        {"name": name, "id": id_},
    )

run("""
    CREATE CONSTRAINT kglab_Id IF NOT EXISTS
    FOR (n:KGLab)
    REQUIRE n.id IS UNIQUE
""")
```

쿼리의 `$name`, `$id`는 Python 변수명이 아니라 Cypher 매개변수 자리다. `run()`의 두 번째 인자로 전달한 딕셔너리가 실제 값을 공급한다.

| 이름 | 설정하는 ID |
|---|---|
| 김사과 | P01 |
| 반하나 | P02 |
| 이메론 | P03 |

이름으로 찾는 단계에서 동명이인이 여러 명이면 같은 id를 여러 노드에 설정할 수 있다. 제약조건은 그렇게 생긴 중복을 자동으로 합치지 않으며, 생성 또는 변경 시 충돌을 검출한다.

두 번째 제약조건은 `Person`이 아니라 `KGLab` 전체에 적용된다. 따라서 `DuplicateDemo` 등 KGLab 레이블을 공유하는 노드들도 같은 id 공간을 사용한다.

## 16. UNWIND: 리스트를 행으로 펼치기

여러 사람을 Python 리스트로 전달하고, 각 항목에 같은 저장 작업을 적용한다.

```python
people = [
    {"id": "P04", "name": "오렌지", "age": 30},
    {"id": "P05", "name": "배애리", "age": 27},
]

run("""
    UNWIND $rows AS row
    MERGE (p:KGLab:Person {id:row.id})
    SET p.name=row.name, p.age=row.age
    RETURN p.name AS name
""", {"rows": people})
```

저장된 출력이다.

```text
[{'name': '오렌지'}, {'name': '배애리'}]
```

```text
Python 리스트
    ↓ UNWIND
row 1: {id: P04, name: 오렌지, age: 30}
row 2: {id: P05, name: 배애리, age: 27}
    ↓ 각 행에 MERGE와 SET 적용
ID로 찾거나 생성한 뒤 이름·나이 설정
```

`MERGE`의 기준은 id이고, 갱신할 이름·나이는 `SET`으로 분리한다. 동일 ID를 다시 보내면 해당 패턴과 매칭한 노드의 값을 설정한다.

`UNWIND`의 행 순서 자체는 보장되지 않는다. 표시 순서까지 고정하려면 정렬 조건이 필요하다. [Cypher UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/)

위 나이는 실제 코드의 값이다. 앞의 요구사항 메모에는 다른 나이가 적혀 있으므로 두 내용을 섞어 하나의 실행 결과로 해석하지 않는다.

## 17. OPTIONAL MATCH: 친구가 없는 사람도 포함하기

친구 연결까지 일반 `MATCH`로 찾으면 관계가 없는 사람은 결과에서 제외된다. `OPTIONAL MATCH`는 연결이 없어도 앞에서 찾은 사람의 행을 유지하고, 없는 연결 대상에는 `null`을 넣는다.

```python
run("""
    MATCH (p:KGLab:Person)
    OPTIONAL MATCH (p)-[:FRIEND_OF]-(f:KGLab:Person)
    RETURN p.name AS name, count(DISTINCT f) AS friends
    ORDER BY friends DESC
""")
```

| 구문 | 의미 |
|---|---|
| 첫 번째 `MATCH` | 사람 전체 조회 |
| `OPTIONAL MATCH` | 친구 연결이 있으면 함께 찾음 |
| `count(DISTINCT f)` | 서로 다른 친구 노드 수 계산 |
| `ORDER BY friends DESC` | 친구 수 내림차순 |

`count(f)`는 `null`을 세지 않으므로 친구가 없으면 0이다. `DISTINCT f`는 같은 친구로 가는 관계가 여러 개 있어도 친구 노드를 한 번만 세도록 한다. `count(*)`처럼 결과 행 자체를 세는 것과 다르다. [Cypher OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/)

### 단순 연결 구조에서 기대하는 결과

다섯 사람이 한 번씩 저장되어 있고, 김사과—반하나—이메론의 두 친구 연결만 있다면 다음을 기대할 수 있다. 같은 친구 수끼리의 순서는 별도로 지정하지 않았다.

| 사람 | 서로 다른 친구 수 |
|---|---:|
| 반하나 | 2 |
| 김사과 | 1 |
| 이메론 | 1 |
| 오렌지 | 0 |
| 배애리 | 0 |

### 노트북에 실제로 저장된 결과

```text
[{'name': '오렌지', 'friends': 0},
 {'name': '배애리', 'friends': 0}]
```

현재 저장된 출력에는 두 사람만 있다. 따라서 이 기록을 위 다섯 사람의 단순 연결 구조를 그대로 조회한 결과라고 볼 수는 없다. 실행 시점의 데이터, 셀 실행 순서, 앞선 데이터 변경 등을 확인해야 한다.

노트북 끝의 일반 `MATCH`와 `OPTIONAL MATCH` 설명용 표에는 별도의 친구 연결들이 나온다. 이는 친구가 없는 행을 유지하는 원리를 설명하는 예시이며, 위 코드의 두 관계만으로 그 모든 행이 만들어지는 것은 아니다.

## 18. 쿼리와 결과를 읽는 기준

| 확인할 항목 | 이유 |
|---|---|
| 현재 DB에 어떤 데이터가 있는가 | 셀의 과거 출력과 현재 상태가 다를 수 있음 |
| 같은 `CREATE`를 반복했는가 | 노드·관계가 늘어날 수 있음 |
| 레이블 범위가 무엇인가 | `Person`, `KGLab:Person`, `DuplicateDemo`는 대상이 다름 |
| id가 존재하고 유일한가 | 속성명만으로 식별 규칙이 생기지 않음 |
| 반환 행이 없는 이유가 무엇인가 | 쓰기 쿼리의 빈 반환과 조회 결과 없음은 다름 |
| 정렬 조건이 있는가 | 반환 순서를 임의로 고정해서 해석하지 않기 위함 |

이 문서의 결과는 노트북에 저장된 출력과 명시한 조건에 따른 예상 결과를 구분해 적었다. 실제 원격 DB에 쿼리를 다시 실행하거나 데이터를 변경하지 않았다.

## 핵심 정리

- Neo4j는 노드·관계를 저장하고, Cypher는 그 연결 패턴을 조회·변경한다.
- `CREATE`는 생성, `MATCH`는 조회, `SET`·`REMOVE`는 속성 변경, `DELETE`는 삭제에 사용한다.
- 관계의 저장 방향과 친구라는 의미상의 대칭성은 별개다.
- 중복 방지는 고유 식별자·유일성 제약조건·`MERGE`의 역할을 나누어 설계한다.
- `UNWIND`는 리스트를 행으로 펼치고, `OPTIONAL MATCH`는 연결이 없는 대상도 결과에 남긴다.
- 쿼리의 의미, 설명용 데이터, 실제 저장된 실행 결과가 일치하는지 확인해야 한다.

