# [101일차] Knowledge Graph와 RDF·LPG 데이터 모델

"영상 분석 프로젝트에 필요한 기술을 모두 보유한 개발자는 누구인가?"라는 질문에 답하려면 프로젝트의 요구 기술과 개발자의 보유 기술을 함께 확인해야 한다. 문장별로 흩어진 정보를 개체와 관계로 연결하면, 필요한 조건을 그래프에서 찾아 비교할 수 있다.

## 1. 문서 검색만으로 근거가 부족해지는 경우

다음은 프로젝트와 개발자의 기술 정보를 담은 문서 조각이다.

```python
docs = {
    "c1": "영상 분석 프로젝트는 PyTorch 기술을 요구한다.",
    "c2": "김사과는 PyTorch 기술을 보유한다.",
    "c3": "반하나는 React 기술을 보유한다.",
    "c4": "웹 서비스 프로젝트는 React 기술을 요구한다.",
    "c5": "이메론은 Python 기술을 보유한다.",
    "c6": "영상 분석 프로젝트는 Python 기술을 요구한다.",
    "c7": "김사과는 Python 기술을 보유한다.",
    "c8": "오렌지는 PyTorch 기술을 보유한다.",
    "c9": "배애리는 React 기술을 보유한다.",
}

question = "영상 분석 프로젝트에 필요한 기술을 모두 보유한 개발자는 누구인가?"
```

주어진 데이터에서 답은 **김사과**다. 필요한 근거를 나누면 다음과 같다.

| 근거 | 문서 ID |
|---|---|
| 영상 분석 프로젝트는 PyTorch를 요구한다 | `c1` |
| 영상 분석 프로젝트는 Python을 요구한다 | `c6` |
| 김사과는 PyTorch를 보유한다 | `c2` |
| 김사과는 Python을 보유한다 | `c7` |

유사도 기반으로 문서 조각을 검색하는 RAG에서 `top-k=2`라면, 이 예제처럼 사실이 각각 다른 조각에 있을 때 네 근거를 한 번에 모두 전달할 수 없다. 검색된 두 조각만으로는 요구 기술이나 보유 기술 일부가 빠질 수 있다.

이는 모든 RAG가 같은 문제를 해결할 수 없다는 뜻은 아니다. 여기서는 **한 번의 검색에서 반환하는 조각 수가 제한된 경우**를 살펴본다. 모델이 답을 맞혔더라도 실제로 필요한 근거가 제공되었는지 확인해야 한다.

### Multi-hop: 여러 정보를 연결해 답 찾기

Multi-hop은 중간 연결을 따라 여러 정보를 결합하는 것을 뜻한다.

```text
영상 분석 프로젝트 → 요구 기술 확인
                              ↓
                    Python, PyTorch
                              ↓
                    개발자의 보유 기술 확인
                              ↓
                    두 기술을 모두 보유한 사람 선택
```

"Python을 가진 사람이 누구인가?"보다 "특정 프로젝트의 요구 기술을 모두 가진 사람이 누구인가?"가 더 많은 정보 연결을 필요로 한다.

## 2. Graph와 Knowledge Graph

그래프는 대상과 대상 사이의 연결을 표현하는 자료구조다. 지식 그래프는 그 연결에 의미를 부여해 사실을 표현한다.

| 용어 | 의미 | 예시 |
|---|---|---|
| Node: 노드 | 그래프에서 대상을 나타내는 정점 | 김사과, Python, 영상 분석 |
| Edge: 엣지 | 노드 사이의 연결 | 김사과 → Python |
| Entity: 개체 | 표현하려는 대상이나 개념 | 개발자, 기술, 프로젝트 |
| Relationship: 관계 | 연결이 가지는 의미 | 기술 보유, 기술 요구 |

단순히 김사과와 Python이 연결되어 있다는 것만으로는 공부하는지, 사용하는지, 가르치는지 알 수 없다.

```text
김사과 ── HAS_SKILL ──→ Python

김사과: 개발자
Python: 기술
HAS_SKILL: 해당 기술을 보유함
```

관계의 방향도 중요하다. 이 예제의 `김사과 → Python`은 김사과가 Python을 보유한다는 의미다. 반대 방향을 같은 의미로 해석하지 않는다.

그래프를 만들었다고 문서가 자동으로 분석되거나 정답이 자동으로 증명되는 것은 아니다. 아래 코드는 사람이 사실을 목록으로 준비하고, Python으로 탐색·비교하는 예제다.

## 3. NetworkX로 작은 방향 그래프 만들기

```python
import networkx as nx

small = nx.DiGraph()

small.add_node("김사과", label="Developer")
small.add_node("Python", label="Skill")
small.add_edge("김사과", "Python", relation="HAS_SKILL")

print(list(small.nodes(data=True)))
print(list(small.edges(data=True)))
```

저장된 출력은 다음과 같다.

```text
[('김사과', {'label': 'Developer'}), ('Python', {'label': 'Skill'})]
[('김사과', 'Python', {'relation': 'HAS_SKILL'})]
```

| 코드 | 역할 |
|---|---|
| `nx.DiGraph()` | 방향이 있는 그래프 생성 |
| `add_node()` | 노드와 속성 추가 |
| `add_edge()` | 방향을 가진 연결과 속성 추가 |
| `nodes(data=True)` | 노드 식별자와 속성을 함께 조회 |
| `edges(data=True)` | 출발 노드, 도착 노드, 속성을 함께 조회 |

여기서 `label`과 `relation`은 예제에서 정한 **속성 이름**이다. `label="Developer"`를 붙였다고 NetworkX가 개발자라는 개념을 자동으로 이해하거나 검증하지는 않는다.

`DiGraph`는 노드·엣지에 속성을 저장할 수 있지만 같은 방향의 노드 쌍 사이에 여러 개의 독립된 엣지를 저장하는 구조는 아니다. 이 예제에서는 출발·도착 쌍마다 관계 하나를 저장한다. [NetworkX DiGraph](https://networkx.org/documentation/stable/reference/classes/digraph.html)

## 4. 문장별 사실을 그래프로 옮기기

각 사실을 다음 순서의 튜플로 정리한다.

```text
(출발 개체, 출발 유형, 관계, 도착 개체, 도착 유형, 원문 ID)
```

```python
facts = [
    ("영상 분석", "Project", "REQUIRES", "PyTorch", "Skill", "c1"),
    ("김사과", "Developer", "HAS_SKILL", "PyTorch", "Skill", "c2"),
    ("반하나", "Developer", "HAS_SKILL", "React", "Skill", "c3"),
    ("웹 서비스", "Project", "REQUIRES", "React", "Skill", "c4"),
    ("이메론", "Developer", "HAS_SKILL", "Python", "Skill", "c5"),
    ("영상 분석", "Project", "REQUIRES", "Python", "Skill", "c6"),
    ("김사과", "Developer", "HAS_SKILL", "Python", "Skill", "c7"),
    ("오렌지", "Developer", "HAS_SKILL", "PyTorch", "Skill", "c8"),
    ("배애리", "Developer", "HAS_SKILL", "React", "Skill", "c9"),
]

G = nx.DiGraph()

for s, st, r, o, ot, cid in facts:
    G.add_node(s, label=st)
    G.add_node(o, label=ot)
    G.add_edge(s, o, relation=r, source=cid)
```

관계를 두 종류로 나눈다.

| 관계 | 출발 → 도착 | 뜻 |
|---|---|---|
| `REQUIRES` | Project → Skill | 프로젝트가 기술을 요구함 |
| `HAS_SKILL` | Developer → Skill | 개발자가 기술을 보유함 |

`source=cid`에는 원문 ID를 넣는다. 예를 들어 김사과와 Python 사이의 관계는 `c7`에서 가져온 사실임을 확인할 수 있다.

```text
김사과 → Python
relation: HAS_SKILL
source: c7
```

위 코드는 `docs` 문장을 자동으로 파싱하지 않는다. `facts`에 준비해 둔 내용을 그래프에 넣는다. 또한 원문 ID를 저장하는 것과, 원문의 내용이 정확한지 검증하는 것은 별개의 작업이다.

## 5. 지식 그래프 시각화

### 한글 글꼴 선택

원본에는 Mac용 `AppleGothic` 설정과, 설치된 글꼴을 찾아 선택하는 코드가 있다. 아래는 실제 그리기 함수에서 사용하는 후보 선택 부분이다.

```python
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

plt.rcParams["axes.unicode_minus"] = False

available = {f.name for f in fm.fontManager.ttflist}
font = next(
    (
        f
        for f in (
            "Malgun Gothic",
            "AppleGothic",
            "Noto Sans CJK KR",
            "NanumGothic",
        )
        if f in available
    ),
    "DejaVu Sans",
)
```

후보 중 설치된 첫 글꼴을 선택한다. 예를 들어 맑은 고딕이 없고 AppleGothic이 있으면 AppleGothic을 사용한다. 모두 없을 때 선택하는 DejaVu Sans가 한글을 제대로 표시한다는 보장은 없다.

### 그래프 그리기

```python
def draw_graph(graph):
    plt.figure(figsize=(13, 7))
    pos = nx.spring_layout(graph, seed=12, k=1.2)

    colors = {
        "Developer": "#a8c8ff",
        "Project": "#ffd49b",
        "Skill": "#a6dfce",
        "Document": "#e8c6ff",
        "Chunk": "#eeeeee",
    }

    nx.draw(
        graph,
        pos,
        with_labels=True,
        font_family=font,
        node_size=2300,
        node_color=[
            colors.get(graph.nodes[x].get("label"), "#eeeeee")
            for x in graph
        ],
        arrows=True,
    )
    nx.draw_networkx_edge_labels(
        graph,
        pos,
        edge_labels=nx.get_edge_attributes(graph, "relation"),
        font_size=8,
    )
    plt.show()

draw_graph(G)
```

| 설정 | 의미 |
|---|---|
| `spring_layout()` | 연결 관계를 바탕으로 화면의 노드 위치 계산 |
| `seed=12` | 배치에 사용하는 난수의 시작 조건 고정 |
| `k=1.2` | 배치에서 노드 사이의 선호 간격 조절 |
| `node_color` | 노드 유형에 따라 색상 지정 |
| `arrows=True` | 연결 방향을 화살표로 표시 |
| `edge_labels` | 엣지의 `relation` 값을 글자로 표시 |

색상표에는 Document와 Chunk도 있지만, 현재 `facts`로 만든 그래프에는 개발자·프로젝트·기술 노드만 있다.

### 노트북에 저장된 실제 이미지

![개발자·프로젝트·기술 사이의 관계를 표현한 그래프](images/day101_knowledge_graph/01_project_skills.png)

파란색은 개발자, 주황색은 프로젝트, 초록색은 기술이다. 영상 분석과 김사과가 Python·PyTorch에 각각 연결되어 있는 모습을 확인할 수 있다.

그림의 왼쪽·오른쪽 위치나 선의 길이가 기술 수준이나 중요도를 뜻하지는 않는다. 이 예제에서는 관계와 방향이 정보이고, 배치는 시각화를 위한 것이다.

## 6. 필요한 기술을 모두 가진 개발자 찾기

```python
required = set(G.successors("영상 분석"))
print("필요 기술:", sorted(required))

for name, attrs in G.nodes(data=True):
    if attrs["label"] == "Developer":
        skills = set(G.successors(name))
        print(name, sorted(skills), required.issubset(skills))
```

저장된 결과는 다음과 같다.

```text
필요 기술: ['PyTorch', 'Python']
김사과 ['PyTorch', 'Python'] True
반하나 ['React'] False
이메론 ['Python'] False
오렌지 ['PyTorch'] False
배애리 ['React'] False
```

### successors(): 나가는 엣지의 도착 노드

`G.successors("영상 분석")`는 영상 분석에서 출발하는 엣지가 향하는 노드들을 반환한다. 이 예제에서는 PyTorch와 Python이다. [NetworkX successors](https://networkx.org/documentation/stable/reference/classes/generated/networkx.DiGraph.successors.html)

개발자에도 같은 연산을 적용해 보유 기술 집합을 만든다.

```text
required = {Python, PyTorch}

김사과 skills = {Python, PyTorch}
이메론 skills = {Python}
오렌지 skills = {PyTorch}
```

### issubset(): 요구 조건을 전부 만족하는지

`required.issubset(skills)`는 요구 기술이 모두 보유 기술에 포함되는지 검사한다.

| 개발자 | Python 보유 | PyTorch 보유 | 전체 요구 기술 충족 |
|---|---|---|---|
| 김사과 | O | O | True |
| 이메론 | O | X | False |
| 오렌지 | X | O | False |
| 반하나 | X | X | False |
| 배애리 | X | X | False |

따라서 주어진 사실에서 조건을 충족하는 개발자는 김사과다. 모델의 자유로운 답변이 아니라 **저장된 연결과 집합 연산으로 계산한 결과**다.

이 코드는 프로젝트에서 나가는 연결은 요구 기술이고, 개발자에서 나가는 연결은 보유 기술이라는 데이터 구성을 전제로 한다. `successors()` 자체가 `REQUIRES`나 `HAS_SKILL`을 검사하지는 않는다. 다른 관계를 같은 그래프에 추가한다면 관계와 노드 유형을 구분해서 탐색해야 한다.

## 7. RDF: 사실을 트리플로 표현하기

RDF는 Resource Description Framework의 약자로, 자원에 관한 사실을 표현하는 W3C 표준 데이터 모델이다. 기본 단위는 주어·술어·목적어로 구성된 트리플이다.

| 구성 | 의미 | 예시 |
|---|---|---|
| Subject: 주어 | 설명할 대상 | 김사과 |
| Predicate: 술어 | 관계 또는 속성 | 공부한다 |
| Object: 목적어 | 관계의 대상 또는 값 | Python |

```text
(김사과, 공부한다, Python)
```

RDF의 기본 그래프는 이런 트리플들의 집합으로 표현한다. 단순한 세 문자열 튜플과 달리, 실제 RDF에서는 식별자와 값의 종류를 구분한다. [RDF 1.1 개념과 트리플](https://www.w3.org/TR/rdf11-concepts/#section-triples)

### Python 튜플로 트리플 형태 익히기

```python
triples = [
    ("김사과", "공부한다", "Python"),
    ("반하나", "공부한다", "Python"),
]

for subject, predicate, obj in triples:
    if predicate == "공부한다" and obj == "Python":
        print(subject)
```

```text
김사과
반하나
```

"Python을 공부하는 사람"이라는 조건에 맞는 주어를 찾는다. 이 예제는 트리플 구조를 설명하는 Python 반복문이며, RDFLib 그래프를 질의하는 코드는 아니다.

## 8. IRI와 URIRef: 대상을 식별하기

이름 문자열만 사용하면 동명이인을 구분하기 어렵다. IRI는 사람·기술·관계 등을 식별하는 데 사용한다. IRI는 Internationalized Resource Identifier의 약자다.

```text
https://korea.org/person/01
https://korea.org/person/02
```

두 문자열은 서로 다른 식별자다. 다만 서로 다른 IRI가 현실의 서로 다른 사람을 가리킨다고 자동으로 증명되는 것은 아니다. 식별자를 어떻게 부여했는지에 달려 있다.

RDFLib에서는 `URIRef`로 IRI를 표현한다.

```python
from rdflib import Graph, URIRef

rdf = Graph()

apple = URIRef("https://korea.org/person/01")
studies = URIRef("https://korea.org/relation/studies")
python = URIRef("https://korea.org/skill/python")

rdf.add((apple, studies, python))
print(len(rdf))
```

```text
1
```

`len(rdf)`는 여기서 저장된 **트리플 수**다. 노드가 하나라는 뜻이 아니다. `apple`이라는 변수명도 자원의 이름이 아니라 Python 코드에서 사용하는 참조 이름이다.

`URIRef()`를 만들거나 `rdf.add()`를 호출하는 것만으로 해당 웹 주소에 접속하지 않는다. 이 주소들은 여기서 대상을 식별하는 값으로 사용한다. [RDFLib 트리플 생성](https://rdflib.readthedocs.io/en/stable/intro_to_creating_rdf/)

## 9. Literal: 이름과 나이 같은 값 표현하기

사람이나 기술을 다른 개체와 연결할 때는 자원 식별자를 사용하고, 이름과 나이 같은 값은 Literal로 표현할 수 있다.

```python
from rdflib import Literal

name = URIRef("https://korea.org/relation/name")
age = URIRef("https://korea.org/relation/age")

rdf.add((apple, name, Literal("김사과")))
rdf.add((apple, age, Literal("20")))

print(list(rdf.objects(apple, name)))
print(list(rdf.objects(apple, age)))
```

```text
[rdflib.term.Literal('김사과')]
[rdflib.term.Literal('20')]
```

`objects(subject, predicate)`는 지정한 주어와 술어에 해당하는 목적어들을 찾는다.

```text
person/01 ── name ──→ "김사과"
person/01 ── age  ──→ "20"
```

여기서 `Literal("20")`은 따옴표가 있으므로 문자열 값이다. 나이처럼 보인다는 이유만으로 자동으로 정수로 취급하지 않는다. 숫자를 표현하려는 경우의 `Literal(20)`과 구분해서 읽어야 한다.

`URIRef("https://korea.org/skill/python")`은 기술 자원을 식별하고, `Literal("Python")`은 문자열 값을 표현한다. 겉으로 비슷해 보여도 RDF에서의 역할이 다르다.

## 10. Namespace로 공통 IRI 묶기

```python
from rdflib import Namespace, RDF

EX = Namespace("https://korea.org/relation/")
PERSON = Namespace("https://korea.org/person/")

rdf.bind("ex", EX)
rdf.bind("person", PERSON)

rdf.add((PERSON["01"], RDF.type, EX.Developer))
```

| 코드 | 만들어지는 식별자 또는 역할 |
|---|---|
| `PERSON["01"]` | `https://korea.org/person/01` |
| `EX.Developer` | `https://korea.org/relation/Developer` |
| `EX.name` | `https://korea.org/relation/name` |
| `rdf.bind("ex", EX)` | 직렬화할 때 사용할 접두사 연결 |
| `RDF.type` | 자원의 유형을 나타내는 표준 관계 |

`PERSON["01"]`은 앞에서 만든 `apple`과 같은 IRI다. 따라서 유형을 추가해도 별개의 사람이 생성되는 것이 아니라 같은 자원에 사실이 추가된다.

`Namespace`는 공통 앞부분을 조합하기 편하게 하고, `bind()`는 출력에서 짧은 접두사를 사용하도록 연결한다. 접두사를 붙였다고 원래 식별자가 다른 값으로 바뀌지는 않는다. [RDFLib 네임스페이스와 바인딩](https://rdflib.readthedocs.io/en/stable/namespaces_and_bindings/)

예제에서는 원본과 같이 `relation/` 네임스페이스 아래에 `Developer` 유형도 둔다. 이름이 relation이라고 해서 술어만 만들 수 있도록 강제되는 것은 아니다.

## 11. Turtle로 직렬화하고 파일에 저장하기

```python
print(rdf.serialize(format="turtle"))
rdf.serialize(destination="practice.ttl", format="turtle")
```

직렬화는 메모리의 그래프를 저장하거나 전달할 수 있는 형식으로 표현하는 과정이다. Turtle은 RDF를 텍스트로 적는 문법이며, RDF 자체와 동일한 개념은 아니다.

노트북의 출력은 다음과 같다.

```turtle
@prefix ex: <https://korea.org/relation/> .
@prefix person: <https://korea.org/person/> .

person:01 a ex:Developer ;
    ex:age "20" ;
    ex:name "김사과" ;
    ex:studies <https://korea.org/skill/python> .
```

| 문법 | 의미 |
|---|---|
| `@prefix` | 긴 IRI에 짧은 접두사 지정 |
| `person:01` | `https://korea.org/person/01` |
| `a` | 술어 위치에서 `rdf:type`의 축약형 |
| `;` | 같은 주어의 다음 술어·목적어 이어 쓰기 |
| `.` | 해당 구문 종료 |
| `"20"` | 문자열 리터럴 |
| `<https://...>` | 전체 IRI 표현 |

이 시점의 그래프에는 공부 관계·이름·나이·유형의 네 트리플이 있다. Turtle에서 한 주어 아래로 묶어 적었다고 하나의 트리플이 되는 것은 아니다.

`destination`이 없는 호출은 텍스트를 반환하고, 있는 호출은 `practice.ttl` 파일로 저장한다. 상대 경로이므로 노트북 파일의 위치가 아니라 **실행 중인 작업 디렉터리**를 기준으로 저장된다.

트리플의 출력 순서나 접두사 표현은 환경에 따라 달라질 수 있다. 그래프가 같은지는 텍스트의 줄 순서가 아니라 담긴 사실로 비교해야 한다.

## 12. Blank Node: 별도의 IRI 없이 연결하기

Blank Node는 값이 비어 있다는 뜻이 아니다. 공개할 식별자를 별도로 붙이지 않고, 그래프 안에서 다른 사실과 연결할 대상을 표현하는 데 쓴다.

```python
from rdflib import BNode

address = BNode()

rdf.add((apple, EX.address, address))
rdf.add((address, EX.city, Literal("서울")))

print(rdf.serialize(format="turtle"))
```

```turtle
@prefix ex: <https://korea.org/relation/> .
@prefix person: <https://korea.org/person/> .

person:01 a ex:Developer ;
    ex:address [ ex:city "서울" ] ;
    ex:age "20" ;
    ex:name "김사과" ;
    ex:studies <https://korea.org/skill/python> .
```

관계를 펼쳐서 보면 다음과 같다.

```text
김사과의 자원 ── address ──→ 빈 노드 ── city ──→ "서울"
```

주소라는 중간 대상을 만들고, 그 대상의 도시 값을 서울로 연결한다. `BNode()`의 식별값은 일반적으로 실행마다 달라질 수 있으므로 고정된 사람 ID처럼 사용하지 않는다.

위 출력의 `[ ex:city "서울" ]`는 빈 노드와 그 속성을 Turtle에서 묶어 표현한 것이다. 주소와 도시의 두 트리플이 추가되어 이 시점의 전체 트리플 수는 6개다.

### RDF 기본 트리플에서 사용할 수 있는 항목

이 예제에서 다루는 RDF 1.1 기본 트리플 기준이다.

| 위치 | 사용할 수 있는 항목 |
|---|---|
| 주어 | IRI 또는 Blank Node |
| 술어 | IRI |
| 목적어 | IRI, Blank Node 또는 Literal |

이름 문자열 같은 Literal을 주어로 사용하는 구조가 아니라, 사람을 식별하는 자원을 주어로 삼고 이름을 목적어의 값으로 연결한다. [RDF 1.1 트리플 구성](https://www.w3.org/TR/rdf11-concepts/#section-triples)

앞에서 저장한 `practice.ttl`은 빈 노드를 추가하기 **전**의 그래프다. 이후 `print()`로 새 그래프를 출력했다고 이전 파일이 자동으로 갱신되는 것은 아니다.

## 13. LPG: 노드와 관계에 속성 붙이기

LPG는 Labeled Property Graph의 약자로, 노드와 관계에 속성을 붙여 정보를 표현하는 그래프 데이터 모델이다.

| 구성 | 예시 |
|---|---|
| 노드 | 김사과, Python |
| 노드의 종류 | Developer, Skill |
| 관계의 종류 | HAS_SKILL |
| 노드 속성 | age=20 |
| 관계 속성 | since=2025 |

```python
lpg = nx.DiGraph()

lpg.add_node("김사과", label="Developer", age=20)
lpg.add_node("Python", label="Skill")
lpg.add_edge(
    "김사과",
    "Python",
    relation="HAS_SKILL",
    since=2025,
)

print(lpg.nodes["김사과"])
print(lpg.edges["김사과", "Python"])
```

```text
{'label': 'Developer', 'age': 20}
{'relation': 'HAS_SKILL', 'since': 2025}
```

```text
김사과                         Python
label: Developer               label: Skill
age: 20

김사과 ── HAS_SKILL ──→ Python
           since: 2025
```

`age`는 사람 노드의 속성이고, `since`는 "김사과가 Python을 보유한다"는 관계의 부가 정보다. 두 속성이 어디에 속하는지 구분한다.

여기서는 NetworkX의 속성 딕셔너리로 LPG의 표현 방식을 연습한다. `label`이나 `relation`이라는 속성명이 고정된 별도 LPG 문법인 것은 아니다.

## 14. RDF와 LPG 비교

| 관점 | RDF 예제 | LPG 예제 |
|---|---|---|
| 사실의 기본 표현 | 주어·술어·목적어 트리플 | 노드·관계와 각각의 속성 |
| 사람 구분 | `URIRef`로 IRI 사용 | NetworkX 노드 식별자로 이름 사용 |
| 이름과 나이 | 별도 술어와 Literal로 연결 | 노드 속성에 저장 |
| 유형 표현 | `RDF.type` 관계 | 예제의 `label` 속성 |
| 관계 부가 정보 | 기본 트리플에서는 추가 구조를 설계 | 엣지 속성으로 `since=2025` 추가 |
| 코드에서 사용하는 도구 | RDFLib `Graph` | NetworkX `DiGraph` |
| 텍스트 표현 | Turtle로 직렬화 | 속성 딕셔너리 출력 |

두 모델을 "RDF에는 속성이 없고 LPG에만 있다"라고 구분하면 부정확하다. RDF에서는 이름·나이도 술어와 목적어로 표현하고, LPG에서는 노드나 관계의 속성 딕셔너리로 표현한다. 차이는 정보를 **어떤 구조로 담는지**에 있다.

또한 두 예제는 별도로 만든 그래프다. RDF와 LPG 사이를 자동 변환하는 코드는 포함되어 있지 않다.

## 핵심 정리

- 여러 문장에 흩어진 근거가 필요한 질문에서는 검색 결과의 수뿐 아니라 정보 사이의 연결을 확인해야 한다.
- 지식 그래프는 개체와 의미 있는 관계를 표현하며, 예제는 관계 탐색과 집합 연산으로 기술 조건을 비교한다.
- RDF는 트리플로 사실을 표현하고, IRI·Literal·Blank Node의 역할을 구분한다.
- Namespace는 식별자 작성을 줄이고, Turtle은 그래프를 텍스트로 표현한다.
- LPG는 노드와 관계에 속성을 붙이며, 노드 속성과 관계 속성을 나누어 읽는다.

