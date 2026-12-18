# [97일차] LangGraph 멀티 에이전트와 핸드오프

학습 진단과 문제 출제는 같은 작업이 아니다. 진단 담당자가 가장 낮은 점수와 보완할 내용을 정리하면, 출제 담당자는 그 결과를 받아 문제를 만든다. LangGraph에서는 이런 역할 분담을 상태와 실행 경로로 표현할 수 있다.

## 1. Node, Agent, Handoff

| 용어 | 뜻 | 예제 |
|---|---|---|
| Node | 그래프에서 실행되는 작업 단위 | 분류, 요약, 파일 저장 |
| Agent | 역할을 맡아 판단하거나 작업을 수행하는 구성요소 | 조사 결과를 읽고 답을 작성하는 LLM 담당자 |
| Handoff | 다음 담당자에게 실행을 넘기는 동작 | 진단 담당자가 출제 노드를 지정 |

노드 하나가 곧 에이전트 하나라는 뜻은 아니다. 파일 저장처럼 모델이 필요 없는 노드도 있고, 한 팀이 여러 노드로 이루어진 하위 그래프일 수도 있다. 아래 예제에서 역할별 담당자가 같은 `llm` 객체를 사용하더라도 프롬프트와 입력이 다르면 서로 다른 역할을 맡을 수 있다.

| 구조 | 다음 작업을 정하는 위치 | 예제 |
|---|---|---|
| Network | 현재 작업자가 다음 작업자를 직접 지정 | 조사 → 차트, 진단 → 출제 |
| Supervisor | 작업자가 중앙 감독자로 돌아가고, 감독자가 다음 작업을 지정 | 검색 → 추천 → 저장 |
| Hierarchical | 상위 감독자가 팀을 호출하고, 팀은 자체 그래프를 실행 | 조사팀과 작성팀, 기획팀과 개발팀 |
| Custom | 문제에 맞게 여러 구조를 조합 | 예를 들어 일부 작업만 감독자를 거치도록 구성 |

노트북의 Network 예제는 **한 방향으로 넘기는 단순한 핸드오프**다. 모든 작업자가 서로 호출하는 구조나 병렬 처리는 구현하지 않는다.

## 2. 키워드로 담당자 분기하기

질문에 `파이썬`, `코드`, `python`, `for문` 중 하나라도 들어 있으면 코딩 담당자로 보낸다. 그렇지 않으면 글쓰기 담당자가 맡는다. 이 분류에는 LLM 호출이 없다.

```python
from typing import TypedDict

from langgraph.graph import START, END, StateGraph


class HandoffState(TypedDict, total=False):
    request: str
    department: str
    answer: str


def triage(state: HandoffState):
    text = state["request"].lower()
    keywords = ("파이썬", "코드", "python", "for문")
    dept = "coding" if any(k in text for k in keywords) else "writing"
    return {"department": dept}


def route_handoff(state: HandoffState):
    return state["department"]


def coding(state: HandoffState):
    return {"answer": f"[코딩 담당] {state['request']} > 예제: for x in [1, 2, 3]: print(x)"}


def writing(state: HandoffState):
    return {"answer": f"[글쓰기 담당] {state['request']} > 도입/본문/마무리로 구성하세요"}


builder = StateGraph(HandoffState)
builder.add_node("triage", triage)
builder.add_node("coding", coding)
builder.add_node("writing", writing)
builder.add_edge(START, "triage")
builder.add_conditional_edges(
    "triage", route_handoff, {"coding": "coding", "writing": "writing"}
)
builder.add_edge("coding", END)
builder.add_edge("writing", END)
handoff_graph = builder.compile()
```

노트북에 저장된 결과에서 담당자만 뽑으면 다음과 같다.

| 요청 | department |
|---|---|
| 파이썬 for문 설명해줘 | `coding` |
| 감사 인사말을 작성해줘 | `writing` |

`invoke()`는 실행이 끝난 상태를 반환한다. 반면 `stream_mode="updates"`로 보면 어느 노드가 어떤 값을 반환했는지 단계별로 확인할 수 있다. 이 옵션은 답변을 글자 단위로 출력하는 것이 아니다. [LangGraph 스트리밍](https://docs.langchain.com/oss/python/langgraph/streaming)

```python
for update in handoff_graph.stream(
    {"request": "파이썬 리스트 예제"}, stream_mode="updates"
):
    print(update)
```

```text
{'triage': {'department': 'coding'}}
{'coding': {'answer': '[코딩 담당] 파이썬 리스트 예제 > 예제: for x in [1, 2, 3]: print(x)'}}
```

## 3. Command로 상태 갱신과 이동을 한 번에 처리하기

다음 코드에서는 `triage()`가 담당자를 상태에 남기는 동시에 이동할 노드를 지정한다.

```python
from typing import Literal
from langgraph.types import Command


def triage(state: HandoffState) -> Command[Literal["coding", "writing"]]:
    text = state["request"].lower()
    keywords = ("파이썬", "코드", "python", "for문")
    dept = "coding" if any(k in text for k in keywords) else "writing"
    return Command(update={"department": dept}, goto=dept)
```

`update`는 상태에 쓸 값이고, `goto`는 다음 노드 이름이다. `Literal`은 가능한 이동 지점을 명시해 그래프 시각화에도 사용된다. 이 버전의 빌더에는 `triage`에서 나가는 `add_conditional_edges()`가 없다. 같은 이동을 두 곳에서 지정할 필요가 없기 때문이다. [LangGraph Command 문서](https://docs.langchain.com/oss/python/langgraph/graph-api#command)

![Command로 담당자를 선택하는 그래프](images/day97_multi_agent/01_handoff.png)

노트북에서는 이 버전의 `coding()`과 `writing()`을 역할별 `llm.invoke()`로 바꾼다. 코딩 담당자는 반복문과 예제를 설명하고, 글쓰기 담당자는 감사 인사말을 작성했다. **답변 작성에만 모델을 사용하고, 담당자 선택은 여전히 키워드 규칙으로 처리**한다.

## 4. Network: 조사 결과를 차트로, 학습 진단을 문제로

### 웹 조사 → 막대그래프

1. `search_web()`이 Tavily 결과에서 제목·주소·본문 일부를 최대 5건 가져온다.
2. `researcher()`는 `with_structured_output(ResearchData)`를 사용해 `label`과 `value`를 가진 데이터 목록과 요약을 받는다.
3. 수치가 있으면 다음 작업인 `chart`에 넘긴다. 차트 노드는 `label`을 가로축, `value`를 막대 높이로 사용하고 `multi_agent_outputs/research_chart.png`에 저장한다.

```python
class ChartData(TypedDict):
    label: str
    value: float


class ResearchData(BaseModel):
    data: list[ChartData] = Field(description="출처에서 확인된 수치만")
    summary: str
```

수치가 없으면 종료하는 분기에는 `Command(updata=...)`라는 오타가 있다. 아래처럼 `update`로 써야 검색 결과와 오류를 상태에 남기며 종료할 수 있다. 원본 노트북은 수정하지 않았다.

```python
# researcher()에서 수치가 없을 때 반환할 값
no_data = Command(
    update={"sources": sources, "error": "검증 가능한 수치가 없습니다."},
    goto=END,
)
```

![노트북에 저장된 막대그래프 출력](images/day97_multi_agent/02_research_chart.png)

그림은 한국의 연도별 실질 GDP 성장률을 요청했을 때 저장된 실행 출력이다. 구조화 출력은 값의 **형태**를 정해 줄 뿐, 숫자가 정확하거나 단위가 일치한다는 보장은 없다. 이 코드에는 항목별 출처나 단위를 검증하는 단계가 없으므로 차트를 검증된 통계로 해석하면 안 된다. 저장된 실행에는 한글 글꼴 경고도 남아 있다.

### 최저 점수 확인 → 진단 → 문제 출제

점수를 검사하고 최저 과목을 고르는 일은 Python에서 처리한다. 모델은 그 결과를 바탕으로 진단문과 문제를 작성한다. 아래는 빈 점수 목록도 막는 `StudyState` 예제의 핵심이다.

```python
def diagnosis_node(state: StudyState) -> Command[Literal["quiz"]]:
    scores = state["scores"]
    if not scores or any(not 0 <= v <= 100 for v in scores.values()):
        raise ValueError("영역별 점수를 0 ~ 100 사이로 입력하세요.")

    weak = min(scores, key=scores.get)
    explanation = ask(
        "점수의 의미를 과장하지 말고 3문장으로 분석하세요.",
        f"영역별 점수: {scores}, 최저 영역: {weak}",
    )
    return Command(
        update={"weakness": weak, "diagnosis": explanation},
        goto="quiz",
    )
```

`quiz_node()`는 `weakness`와 `diagnosis`를 함께 읽어 객관식 문제 3개와 정답·해설을 요청하고, `quiz`를 저장한 뒤 종료한다.

| 입력 | 선택된 취약 영역 | 저장된 출력 예시 |
|---|---|---|
| 파이썬 기초문법 90점, 데이터 분석 75점, 딥러닝 60점 | 딥러닝 | ReLU의 동작, 이미지 값의 전처리, 이진 분류 출력층 관련 문항 |

`min(scores, key=scores.get)`은 가장 작은 **점수의 과목명**을 반환한다. 이 예제에서 객관식 문제 수와 해설 형식은 프롬프트로 요청한 것이며, 코드가 문항 수나 정답을 검증하지는 않는다.

## 5. Supervisor: 모델의 제안과 실제 실행 순서

여행 예제에서는 검색, 추천, 저장 노드가 작업을 마칠 때마다 `supervisor`로 돌아온다. 감독자는 `research`, `recommendation`, `saved_path`가 있는지 확인한다.

```python
def supervisor(state: TripState) -> Command[
    Literal["search_agent", "recommend_agent", "save_agent", "__end__"]
]:
    completed = {
        "search_agent": bool(state.get("research")),
        "recommend_agent": bool(state.get("recommendation")),
        "save_agent": bool(state.get("saved_path")),
    }
    if all(completed.values()):
        return Command(goto=END)

    decision = router_llm.invoke([
        ("system", "검색, 추천, 저장 순서로 다음 작업을 선택하세요."),
        ("human", json.dumps({
            "request": state["request"], "completed": completed,
        }, ensure_ascii=False)),
    ])
    expected = next(k for k, done in completed.items() if not done)
    return Command(update={"next_step": decision.next_step}, goto=expected)
```

`next_step`에 남는 값은 모델 제안이고, **실제로 방문하는 노드는 `goto=expected`가 정한다.** 예를 들어 모델이 `FINISH`를 제안해도 검색 결과가 없다면 `search_agent`가 먼저 실행된다. 실제 경로를 확인할 때는 `next_step`만 보지 말고 노드 실행 기록을 확인해야 한다.

![중앙 감독자를 거치는 여행 그래프](images/day97_multi_agent/03_supervisor.png)

노트북에는 제주 자연경관 중심의 여행지 3곳과 일정 초안이 출력되어 있다. 저장 노드는 추천문에 검색 링크를 붙여 `multi_agent_outputs/trip_recommendataion.md`에 쓴다. 파일명은 원본 표기다. 같은 경로에서 다시 저장하면 이전 파일을 덮어쓴다.

## 6. Hierarchical: 하위 그래프를 하나의 팀으로 호출하기

상위 그래프가 각 세부 작업을 직접 실행하는 대신 조사팀과 작성팀에 일을 맡긴다. 각 팀은 독립적인 상태와 노드를 가진 하위 그래프다.

| 팀 | 팀 내부 순서 | 상위 그래프로 돌려주는 내용 |
|---|---|---|
| 조사팀 | 출처 검색 → 핵심 내용 요약 | `sources`, `notes` |
| 작성팀 | 목차 작성 → 보고서 작성 | `outline`, `report`, 저장 경로 |

```python
def run_research(state: TopState) -> Command[Literal["top_supervisor"]]:
    out = research_team.invoke(
        {"topic": state["topic"]}, config={"recursion_limit": 10}
    )
    return Command(
        update={"notes": out["notes"], "sources": out["sources"]},
        goto="top_supervisor",
    )
```

상위 상태 전체를 넘기지 않고 조사팀에 필요한 `topic`만 전달한다. 작성팀은 `topic`과 `notes`를 받아 개요와 보고서를 만든다. 작성팀을 호출한 상위 노드에서 검색 주소를 붙여 `multi_agent_outputs/agent_report.md`에 저장한다.

노트북의 `top_supervisor()`는 모델에 `TeamChoice`를 요청하지만, 받은 `choice`를 이동에 사용하지 않는다. 조사 노트가 없으면 `research_team`, 있으면 `writing_team`으로 가고, 보고서가 생기면 종료한다. **팀 선택은 상태에 들어 있는 결과물로 결정**된다.

## 7. 계층형 개발팀: 기획, 구현, 검토

학생 성적 관리 프로그램을 예제로 사용한다. 기획팀은 요구사항을 분석하고 설계서를 작성한다. 개발팀은 설계서를 받아 코드를 만들고 검토 결과를 상위 감독자에게 돌려준다.

![기획팀과 개발팀을 관리하는 상위 그래프](images/day97_multi_agent/04_project.png)

### 작성·검토 결과를 상태에 남기기

| 상태 | 다음 실행 |
|---|---|
| 설계서 없음 | 기획팀 실행 |
| 코드 없음 또는 검토 실패 후 시도 한도 미만 | 개발팀에서 작성 또는 수정 |
| 코드가 있고 검토 통과 | 종료 |
| 세 번째 작성도 검토 실패 | 피드백을 포함한 오류를 남기고 종료 |

`write_code()`는 설계서, 기존 코드, 검토 의견을 모델에 함께 전달한다. 코드를 새로 만들면 `review_passed`를 `None`으로 되돌리고 `attempts`를 1 올린다. `None`은 미검토, `False`는 검토 실패, `True`는 통과다.

```python
prompt_input = json.dumps({
    "report": state["report"],
    "previous_code": state.get("code", ""),
    "review_feedback": state.get("review_feedback", []),
}, ensure_ascii=False)
```

`review_code()`는 먼저 `compile(state["code"], "program.py", "exec")`로 문법을 검사한다. **여기서 `"exec"`는 컴파일 모드 이름이며 생성된 프로그램을 실행하는 것이 아니다.** 문법을 통과하면 모델이 필수 기능·함수 분리·예외 처리·가독성을 각각 판단한다. 이 판정 역시 실제 동작 테스트를 대체하지 않는다.

### 재작업을 결정하는 곳

개발팀은 한 차례 검토를 마치면 통과 여부와 피드백을 상위 그래프에 반환한다. 실패했을 때 개발팀을 다시 호출하는 것은 **상위 감독자**다. 상위 그래프가 기존 코드·피드백·작성 횟수를 다시 넘기므로 수정에 필요한 정보가 이어진다.

```python
def project_top_supervisor(state: ProjectManagement) -> Command[
    Literal["planning_agent", "development_agent", "__end__"]
]:
    if not state.get("planning"):
        return Command(
            update={"next_step": "planning_agent"}, goto="planning_agent"
        )

    if state.get("development") and state.get("review_passed") is True:
        return Command(update={"next_step": "FINISH"}, goto=END)

    if state.get("review_passed") is False and state.get("attempts", 0) >= 3:
        feedback = " / ".join(state.get("review_feedback", []))
        return Command(
            update={
                "next_step": "FINISH",
                "error": f"3회 작성 후 검토에 실패했습니다. {feedback}",
            },
            goto=END,
        )

    return Command(
        update={"next_step": "development_agent"}, goto="development_agent"
    )
```

`3회`에는 최초 작성도 포함된다. 한편 `recursion_limit`은 그래프 실행 스텝을 제한하는 설정이지, 코드 작성 횟수를 세는 변수가 아니다.

노트북의 마지막 출력에는 학생 등록, 목록 조회, 평균 계산, 최고 점수 학생 조회를 위한 설계서와 Python 코드가 남아 있다. 이 셀은 결과를 출력하며, 생성한 프로그램을 실행하거나 파일에 저장하지 않는다. 소스에 남은 `planning_router`도 기획팀의 실제 분기에 사용되지 않는다.

## 핵심 정리

- 직접 넘기는 구조에서는 작업 노드가, 중앙 감독형에서는 감독자가 다음 담당자를 지정한다.
- `Command(update=..., goto=...)`를 읽을 때는 무엇을 저장하는지와 어디로 이동하는지를 나눠서 본다.
- 하위 그래프는 팀 내부 절차를 묶는 데 쓰고, 상위 그래프에는 다음 작업에 필요한 결과만 돌려준다.
- 모델의 구조화된 응답, 문법 검사, 실제 결과 검증은 서로 다른 단계다.
