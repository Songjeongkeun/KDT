# [99일차] 음성 스트림과 큐를 이용한 회의 Supervisor

마이크 입력을 계속 받으면서 발화 구간이 완성될 때마다 분석할 수 있도록 녹음과 처리를 나눈다. 마이크는 짧은 음성 블록을 모으고, 말이 끊기거나 최대 길이에 도달하면 하나의 구간으로 묶어 큐에 넣는다. Supervisor는 큐에서 꺼낸 구간의 처리 상태를 보고 다음 담당자를 선택한다.

```text
마이크 입력
    ↓ 0.1초 단위 블록
MeetingMic: 음성 블록 누적
    ↓ 말이 끊기거나 최대 길이에 도달
Queue: 완성된 구간 보관
    ↓ capture
Supervisor
    → diarize: 발화 구간 정리
    → identify: 등록된 이름과 연결
    → asr: 텍스트 변환
    → report: 한 줄 출력
```

마이크 입력은 콜백으로 들어오지만, 구간을 나눈 즉시 분석이 끝나는 것은 아니다. 여기서 다루는 구조는 **구간 단위로 녹음과 후속 처리를 분리하는 방식**이다.

## 1. 녹음과 분석을 분리하는 이유

모델이 음성을 분석하는 동안 녹음을 멈추면 그사이의 말을 놓칠 수 있다. 입력 담당과 처리 담당 사이에 큐를 두면 완성된 구간을 보관하면서 다음 소리를 받을 수 있다.

| 구성요소 | 맡은 일 |
|---|---|
| 입력 스트림 | 마이크에서 음성 블록을 받음 |
| 버퍼 | 현재 발화 구간의 블록을 임시로 누적 |
| 큐 | 후속 처리를 기다리는 완성 구간을 보관 |
| 처리 노드 | 구간을 꺼내 화자 분석과 전사 수행 |
| Supervisor | 상태에 따라 다음 처리 노드를 선택 |

여기서 **버퍼**와 **큐**는 같은 역할이 아니다. 버퍼는 아직 완성되지 않은 구간을 모으고, 큐는 완성된 구간의 처리 순서를 관리한다. 또한 버퍼라는 말 자체가 반드시 복사 없는 메모리 접근을 뜻하지는 않는다. 아래 구현에서는 배열 복사와 연결이 실제로 발생한다.

```text
수집 중인 버퍼                 처리를 기다리는 큐
[블록 1][블록 2][블록 3]        [완성 구간 A][완성 구간 B]
        ↓ 구간 완성                    ↓ 먼저 들어온 A부터 처리
     하나의 배열로 연결
```

## 2. 구간을 나누는 설정값

```python
import queue
import threading
from datetime import datetime, timedelta
from typing import Literal, TypedDict

import numpy as np
import sounddevice as sd
import torch
from langgraph.graph import START, END, StateGraph
from langgraph.types import Command

SR = 16000
MIN_RMS = 0.008
PAUSE_SECONDS = 0.6
MAX_CHUNK = 12.0
MATCH_THRESHOLD = 0.60
```

| 설정 | 값 | 용도 |
|---|---|---|
| `SR` | 16,000Hz | 시간과 샘플 수 변환 |
| `MIN_RMS` | 0.008 | 발화로 간주할 음량의 기준 |
| `PAUSE_SECONDS` | 0.6초 | 연속으로 조용하면 구간을 마칠 기준 |
| `MAX_CHUNK` | 12초 | 발화가 계속될 때 구간을 나눌 기준 |
| `MATCH_THRESHOLD` | 0.60 | 등록된 화자 이름을 붙일 유사도 기준 |

블록 길이는 `0.1초`로 설정한다.

```text
블록 하나: 16,000 × 0.1 = 1,600개 샘플
무음 기준: 16,000 × 0.6 = 9,600개 샘플
최대 길이: 16,000 × 12 = 192,000개 샘플
```

이 기준값들은 절대적인 정답이 아니다. `MIN_RMS`를 너무 높이면 작은 목소리를 무음으로 판단하고, 너무 낮추면 주변 소음도 발화로 볼 수 있다. RMS 기반 구간 분할은 학습된 VAD 모델과 구분해야 한다.

## 3. InputStream과 콜백

`sd.rec()`로 지정한 길이만 녹음하는 대신 `sd.InputStream()`으로 입력 스트림을 만들고, 블록이 준비될 때마다 콜백을 실행한다.

```python
self._stream = sd.InputStream(
    samplerate=SR,
    channels=1,
    dtype="float32",
    blocksize=int(SR * 0.1),
    callback=self._on_audio,
)
```

`callback=self._on_audio`는 메서드를 지금 호출하는 것이 아니라, 나중에 sounddevice가 호출하도록 **함수 참조를 전달**하는 코드다. `self._on_audio()`처럼 괄호를 붙이지 않는다.

콜백은 다음 인자를 받는다.

| 인자 | 의미 |
|---|---|
| `indata` | 이번 입력 블록의 음성 배열 |
| `frames` | 이번 블록에 들어온 오디오 프레임 수 |
| `time_info` | 입력 및 콜백 관련 시간 정보 |
| `status` | 오버플로 등 스트림 상태 |

이 인자들은 sounddevice가 전달한다. 모노에서는 프레임 하나에 샘플 하나가 있으므로, 1,600프레임 블록의 shape은 `(1600, 1)`이다.

```python
block = indata[:, 0].copy()
```

첫 채널을 골라 `(1600,)`으로 만들고 복사한다. 콜백이 끝난 뒤에도 이번 데이터를 보관하려는 목적이다. [sounddevice 스트림 문서](https://python-sounddevice.readthedocs.io/en/0.5.3/api/streams.html)

`InputStream`을 생성하는 것만으로 녹음이 시작되지는 않는다. 입력을 받으려면 스트림의 `start()`가 실행되어야 한다.

## 4. Lock과 Queue

### 공유 상태를 보호하는 Lock

```python
self._lock = threading.Lock()
```

콜백은 버퍼에 블록을 추가하고, `start()`는 같은 버퍼를 초기화한다. 이런 공유 데이터의 접근을 겹치지 않게 하려고 락을 둔다.

```python
with self._lock:
    self._parts.append(block)
    self._samples += len(block)
```

`with` 블록에 진입하면 락을 얻고, 빠져나오면 해제한다. 모든 분석을 병렬로 실행하는 장치가 아니라 **보호된 구간의 동시 접근을 막는 장치**다. [Python Lock 문서](https://docs.python.org/3/library/threading.html#lock-objects)

### 완성된 구간을 넘기는 Queue

```python
self._ready = queue.Queue()
```

`queue.Queue`는 여러 스레드 사이에서 데이터를 주고받을 수 있는 FIFO 큐다.

```python
self._ready.put((audio, started))
audio, started = self._ready.get()
```

- `put()`: 완성된 음성 배열과 시작 시각을 넣는다.
- `get()`: 먼저 들어온 항목을 꺼낸다. 비어 있으면 기본적으로 기다린다.
- `get_nowait()`: 기다리지 않고 꺼낸다. 비어 있으면 `queue.Empty`가 발생한다.

큐 자체에도 동기화가 있으므로 `_ready`의 접근을 위해 별도의 락을 또 잡는 것은 아니다. `_lock`은 `_parts` 등 다른 공유 상태를 보호한다. [Python queue 문서](https://docs.python.org/3/library/queue.html)

```text
마이크 콜백: 구간 A 완료 → put(A)
마이크 콜백: 구간 B 완료 → put(B)

처리 담당: get() → A
처리 담당: get() → B
처리 담당: get() → 다음 구간이 들어올 때까지 대기
```

## 5. MeetingMic 클래스

아래는 음성 입력을 담당하는 클래스다. 원본 구조를 유지하되, `_reset()`에서 마지막 0.3초를 남기는 슬라이싱을 **샘플 기준**으로 바로잡았다. 원본 노트북은 변경하지 않는다.

```python
class MeetingMic:
    def __init__(self):
        self._parts = []
        self._samples = 0
        self._silent_samples = 0
        self._heard = False

        self._lock = threading.Lock()
        self._ready = queue.Queue()
        self._stream = sd.InputStream(
            samplerate=SR,
            channels=1,
            dtype="float32",
            blocksize=int(SR * 0.1),
            callback=self._on_audio,
        )

    def _reset(self, keep_tail=False):
        if keep_tail and self._parts:
            # 블록 목록이 아니라 연결한 배열에서 마지막 0.3초를 고른다.
            tail = np.concatenate(self._parts)[-int(0.3 * SR):]
            self._parts = [tail] if len(tail) else []
            self._samples = int(len(tail))
        else:
            self._parts = []
            self._samples = 0

        self._silent_samples = 0
        self._heard = False

    def _on_audio(self, indata, frames, time_info, status):
        block = indata[:, 0].copy()
        rms = float(np.sqrt(np.mean(block.astype(np.float64) ** 2)))

        with self._lock:
            self._parts.append(block)
            self._samples += len(block)

            if rms < MIN_RMS:
                self._silent_samples += len(block)
            else:
                self._silent_samples = 0
                self._heard = True

            dur = self._samples / SR

            if not self._heard:
                if dur >= 2.0:
                    self._reset(keep_tail=True)
                return

            cut_for_pause = (
                dur >= 1.0
                and self._silent_samples / SR >= PAUSE_SECONDS
            )
            cut_for_len = dur >= MAX_CHUNK

            if not (cut_for_pause or cut_for_len):
                return

            audio = np.concatenate(self._parts)
            started = datetime.now() - timedelta(
                seconds=len(audio) / SR,
            )

            if cut_for_pause and not cut_for_len:
                keep = max(
                    int(0.3 * SR),
                    len(audio) - self._silent_samples + int(0.5 * SR),
                )
                audio = audio[:keep]

            self._reset()
            item = (audio, started)

        self._ready.put(item)

    def start(self):
        with self._lock:
            self._reset()

        while True:
            try:
                self._ready.get_nowait()
            except queue.Empty:
                break

        if not self._stream.active:
            self._stream.start()

    def stop(self):
        if self._stream.active:
            self._stream.stop()

    def close(self):
        self.stop()
        self._stream.close()

    def take(self):
        return self._ready.get()
```

| 필드 | 저장하는 값 |
|---|---|
| `_parts` | 누적한 음성 블록의 목록 |
| `_samples` | 현재 버퍼의 전체 샘플 수 |
| `_silent_samples` | 마지막에 연속으로 이어진 조용한 샘플 수 |
| `_heard` | 현재 구간에서 기준 이상 음량을 한 번이라도 감지했는지 |
| `_lock` | 버퍼 상태에 대한 동시 접근을 제어하는 락 |
| `_ready` | 완성된 구간을 넣는 큐 |
| `_stream` | 마이크 입력 스트림 |

`_heard=True`는 말소리라는 모델 판정을 뜻하지 않는다. **블록의 RMS가 기준 이상이었다**는 의미다. 큰 잡음도 이 값을 참으로 만들 수 있다.

## 6. 음성 구간을 완성하는 두 조건

### 말이 끊겼을 때

```python
cut_for_pause = (
    dur >= 1.0
    and self._silent_samples / SR >= PAUSE_SECONDS
)
```

전체 버퍼 길이가 최소 1초이고, 마지막의 연속 무음이 0.6초 이상이면 구간을 완성한다. 이미 발화로 간주한 블록이 있다는 조건도 앞부분의 `_heard` 검사로 확인한다.

```text
0.0초                        2.0초       2.6초
[발화로 판단한 블록들........][조용한 블록 6개]
                                            ↓
                                  구간 완성 후 큐에 넣음
```

여기서 `_silent_samples`는 조용한 블록의 수가 아니라 **그 블록들의 샘플 수 합계**다. 무음 여부는 RMS로 먼저 판단하고, `len(block)`은 무음의 길이를 누적하는 데 사용한다.

중간에 기준 이상 블록이 다시 들어오면 다음처럼 연속 무음 길이를 0으로 되돌린다.

```python
self._silent_samples = 0
self._heard = True
```

### 발화가 길게 이어질 때

```python
cut_for_len = dur >= MAX_CHUNK
```

발화가 끊기지 않아도 버퍼가 약 12초에 도달하면 넘긴다. 문장의 끝을 이해해서 자르는 것이 아니므로, 말하는 도중에 구간이 나뉠 수 있다. 구간 완료 판단도 블록이 들어오는 시점에 이루어진다.

순수 무음만 이어지는 경우는 앞의 `_heard` 분기에서 반환하므로, 12초짜리 무음 구간을 계속 큐에 넣는 구조는 아니다.

## 7. 끝 무음을 일부만 제거하는 이유

```python
if cut_for_pause and not cut_for_len:
    keep = max(
        int(0.3 * SR),
        len(audio) - self._silent_samples + int(0.5 * SR),
    )
    audio = audio[:keep]
```

말이 끊겨서 완료한 구간은 마지막의 무음을 줄인다. 다만 RMS가 낮은 마지막 음절을 함께 잘라낼 수 있어 0.5초의 여유를 둔다.

예를 들어 전체 버퍼가 2.6초이고 끝의 연속 무음이 0.6초라면 다음과 같다.

```text
전체 길이                    2.6초 = 41,600개 샘플
마지막 연속 무음             0.6초 =  9,600개 샘플
남길 길이             2.6 - 0.6 + 0.5 = 2.5초

기존: [발화 약 2초][끝 무음 0.6초]
결과: [발화 약 2초][여유 구간 0.5초]
```

`max(int(0.3 * SR), ...)`는 최소한 0.3초 분량을 남기는 하한이다. 별도의 음성 모델로 문장 끝을 검출하는 기능은 아니다.

`started`는 잘라내기 전 전체 버퍼 길이로 계산한다. 끝부분만 줄이므로 이 계산이 구간 시작 위치를 이동시키지는 않는다.

## 8. 오래 이어지는 무음과 _reset()

발화가 감지되지 않은 채 2초 이상 모이면 버퍼를 줄이고 마지막 0.3초만 남기려는 구조다.

원본에는 다음처럼 적혀 있다.

```python
tail = np.concatenate(self._parts[-int(0.3 * SR):])
```

하지만 `self._parts`는 샘플 배열이 아니라 **블록들의 리스트**다. 따라서 위 코드는 마지막 4,800개 샘플이 아니라 마지막 4,800개 **블록**을 선택한다. 0.1초 블록 20개를 모았다면 20개가 전부 남아, 의도한 0.3초 초기화가 되지 않는다.

문서의 클래스 예제는 다음처럼 연결한 배열에 슬라이싱을 적용한다.

```python
tail = np.concatenate(self._parts)[-int(0.3 * SR):]
```

```text
버퍼: 0.1초 블록 20개 = 2초 = 32,000개 샘플

원본 슬라이싱: 마지막 4,800개 블록 선택 → 20개 전부 유지
샘플 슬라이싱: 연결 후 마지막 4,800개 선택 → 0.3초 유지
```

남겨둔 부분은 다음 구간의 앞부분 여유가 될 수 있다. 다만 이 코드는 순수 무음 구간을 일정 길이마다 줄이는 방식이지, 항상 정확히 최근 0.3초만 보관하는 일반적인 순환 버퍼는 아니다.

## 9. 시작, 중지, 자원 해제

| 메서드 | 동작 |
|---|---|
| `start()` | 현재 누적 상태와 대기 큐를 비우고 입력 시작 |
| `stop()` | 활성화된 입력을 중지 |
| `close()` | 입력을 중지한 뒤 스트림 자원 해제 |
| `take()` | 큐에서 다음 완성 구간을 꺼냄 |

```python
if "meeting_mic" in globals():
    meeting_mic.close()

meeting_mic = MeetingMic()
```

노트북에서 같은 셀을 다시 실행할 때 이전 스트림을 닫고 새 객체를 만드는 코드다. 생성자와 기존 객체 정리 코드일 뿐, 이것만으로 입력을 시작하거나 그래프를 실행하지는 않는다.

`close()`를 "객체를 메모리에서 즉시 삭제한다"라고 이해하면 안 된다. 스트림 자원을 해제하는 것이며, `meeting_mic`라는 변수나 Python 객체의 수명과는 구분한다.

또한 현재 `stop()`에는 미완성 버퍼를 큐에 넘기는 로직이 없다. 종료 직전 아직 구간 완료 조건에 도달하지 않은 발화는 후속 처리되지 않을 수 있다.

## 10. 임베딩을 입력받는 match_speaker()

새 코드의 이름 매칭 함수는 음성 배열이 아니라 **이미 계산한 벡터**를 입력받는다.

```python
def match_speaker(vector):
    if not registered:
        raise ValueError("등록된 참석자가 없습니다.")

    scores = {
        name: float(np.dot(reference, vector))
        for name, reference in registered.items()
    }
    best = max(scores, key=scores.get)

    if scores[best] < MATCH_THRESHOLD:
        return "미등록"

    return best
```

호출 전에 `embedding_of(audio)`로 정규화한 벡터를 구하는 구조다. `reference`와 `vector`가 모두 정규화되어 있다는 전제가 있어야 내적을 코사인 유사도로 비교할 수 있다.

`record_voice()`에도 `prompt=True`가 추가되어, `prompt=False`로 호출하면 녹음 안내를 생략할 수 있다. 녹음 길이, 채널, 반환 배열의 구조는 그대로다.

새 등록 코드에 저장된 출력은 다음과 같다.

```text
등록 완료: 김사과 (RMS=0.0108)
등록 완료: 오렌지 (RMS=0.0100)
```

이는 등록 함수의 출력이다. 스트리밍 회의록 생성이 성공한 결과와는 다르다.

## 11. 한 구간의 진행 상태: MeetingState

```python
class MeetingState(TypedDict, total=False):
    audio: np.ndarray
    started: datetime
    rms: float
    silent: bool
    turns: list
    names: dict
    turn_index: int
    asr_index: int
    text: str
    line: str
```

| 필드 | 의미 |
|---|---|
| `audio` | 큐에서 꺼낸 음성 구간 |
| `started` | 해당 구간의 시작 시각 |
| `rms` | 구간 전체의 음량 |
| `silent` | 구간 RMS가 기준 미만인지 |
| `turns` | 화자별 발화 구간 목록 |
| `names` | 임시 화자 라벨과 이름의 매핑 |
| `turn_index` | 다음으로 처리할 발화 번호 |
| `asr_index` | 전사가 끝난 발화 번호 |
| `text` | 현재 발화의 전사 텍스트 |
| `line` | 출력할 회의록 한 줄 |

`total=False`이므로 시작 시 모든 필드가 존재할 필요는 없다. 이 예제에서는 필드의 존재 여부가 처리 완료를 나타내기도 한다.

`"turns" not in state`와 `not state["turns"]`는 다르다. 전자는 아직 분리를 하지 않은 상태, 후자는 분리를 했지만 결과가 빈 상태일 수 있다.

## 12. Supervisor가 처리 순서를 고르기

Supervisor 자체는 음성을 분석하지 않는다. 상태를 확인하고 다음 노드 이름을 반환한다. 이 코드는 LLM에게 다음 담당자를 물어보는 방식이 아니라 **조건문으로 경로를 정하는 방식**이다.

아래는 원본의 `truns`, `Commnad` 오타만 바로잡은 예제다.

```python
def supervisor(state: MeetingState) -> Command[
    Literal["capture", "diarize", "identify", "asr", "report", "__end__"]
]:
    if "audio" not in state:
        return Command(goto="capture")

    if state.get("silent"):
        return Command(goto=END)

    if "turns" not in state:
        return Command(goto="diarize")

    turns = state["turns"]
    if not turns:
        return Command(goto=END)

    if "names" not in state:
        return Command(goto="identify")

    idx = state.get("turn_index", 0)
    if idx >= len(turns):
        return Command(goto=END)

    if state.get("asr_index") != idx:
        return Command(goto="asr")

    return Command(goto="report")
```

| 확인한 상태 | 다음 실행 |
|---|---|
| `audio` 없음 | `capture` |
| `silent=True` | 종료 |
| `turns` 없음 | `diarize` |
| `turns=[]` | 종료 |
| `names` 없음 | `identify` |
| 모든 발화 처리 완료 | 종료 |
| 현재 발화가 아직 전사되지 않음 | `asr` |
| 현재 발화 전사 완료 | `report` |

`asr_index`가 필요한 이유는 같은 발화를 계속 전사하는 것을 막기 위해서다. 예를 들어 `turn_index=1`, `asr_index=0`이면 두 번째 발화를 전사해야 한다. 전사 후 두 값이 같아지면 출력으로 넘어간다.

단, 전사 번호를 갱신하고 출력 후 `turn_index`를 증가시키는 담당 노드는 아직 정의되어 있지 않다. 위 설명은 현재 분기 조건이 요구하는 동작이며, 구현된 실행 결과가 아니다.

`Command(update=..., goto=...)`는 상태 갱신과 다음 노드 지정을 함께 표현한다. 반환 타입의 `Literal`에 노드 이름을 적는 것만으로 그 노드가 생성되지는 않는다. [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api#command)

## 13. capture: 큐에서 구간 가져오기

```python
def capture(state: MeetingState) -> Command[Literal["supervisor"]]:
    audio, started = meeting_mic.take()
    rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))

    return Command(
        update={
            "audio": audio,
            "started": started,
            "rms": rms,
            "silent": rms < MIN_RMS,
        },
        goto="supervisor",
    )
```

`take()`는 새로 녹음하라는 명령이 아니다. 이미 입력 콜백이 완성해서 넣어둔 구간을 꺼낸다. 큐가 비어 있으면 여기서 기다린다.

콜백의 RMS는 0.1초 블록별 기준이고, `capture()`의 RMS는 **완성된 구간 전체**의 기준이다. 무음이 많이 섞이면 한때 기준 이상 소리가 있었던 구간도 전체 RMS는 낮아질 수 있다.

상태에 `audio`를 넣으면 Supervisor가 `capture`를 다시 선택하지 않고 그다음 검사로 진행할 수 있다.

## 14. diarize: 발화 목록 정리하기

다음 예제는 원본의 `yield_lael=True`를 `yield_label=True`로 바로잡았다. `diarization`은 새 코드에서 불러온 화자 분리 파이프라인 객체다.

```python
def diarize(state: MeetingState) -> Command[Literal["supervisor"]]:
    audio = np.asarray(state["audio"], dtype=np.float32)
    waveform = torch.from_numpy(audio).unsqueeze(0)

    output = diarization({
        "waveform": waveform,
        "sample_rate": SR,
    })

    annotation = output.exclusive_speaker_diarization
    tracks = list(annotation.itertracks(yield_label=True))

    if not tracks:
        tracks = list(
            output.speaker_diarization.itertracks(yield_label=True)
        )

    turns = []

    for turn, _, speaker in tracks:
        if turn.end - turn.start < 0.3:
            continue

        label = str(speaker)

        if (
            turns
            and turns[-1]["label"] == label
            and turn.start - turns[-1]["end"] <= 0.4
        ):
            turns[-1]["end"] = float(turn.end)
            continue

        turns.append({
            "start": float(turn.start),
            "end": float(turn.end),
            "label": label,
        })

    if not turns and len(audio) < 2 * SR:
        turns = [{
            "start": 0.0,
            "end": len(audio) / SR,
            "label": "SPEAKER_00",
        }]

    return Command(
        update={"turns": turns, "turn_index": 0},
        goto="supervisor",
    )
```

### itertracks(yield_label=True)

`itertracks()`는 기본적으로 구간과 트랙 식별자를 반환한다. `yield_label=True`를 지정하면 화자 라벨까지 포함한다.

```text
(segment, track, speaker_label)
```

`for turn, _, speaker in tracks`에서 `_`는 이 코드에서 트랙 값을 사용하지 않는다는 표시다. 트랙 식별자와 화자 라벨은 같은 개념이 아니다.

### Exclusive가 비었을 때 일반 결과 사용

일반 결과로 대체하는 조건은 **Exclusive의 원래 tracks가 비었는지**다. 이후 0.3초 미만 구간을 제거해서 `turns`가 비었을 때 일반 결과를 다시 시도하는 구조는 아니다.

### 너무 짧은 구간 제외

```python
if turn.end - turn.start < 0.3:
    continue
```

0.3초 미만은 목록에서 제외한다. 짧은 구간이 지나치게 잘게 나뉘는 것을 줄이지만, 짧은 대답을 버릴 가능성도 있다.

### 같은 화자의 가까운 구간 병합

다음은 조건을 설명하기 위한 가상 입력이다.

```text
입력
0.0~1.2초  SPEAKER_00
1.5~2.4초  SPEAKER_00
2.8~3.5초  SPEAKER_01

처리
같은 라벨이며 간격이 0.3초 → 첫 두 구간 병합

결과
0.0~2.4초  SPEAKER_00
2.8~3.5초  SPEAKER_01
```

항상 직전 `turns[-1]`과 비교한다. 중간에 다른 화자 구간이 있으면 멀리 떨어진 같은 화자를 한 번에 합치지 않는다. 또 병합 결과에는 두 구간 사이의 짧은 공백도 포함된다.

일반 결과로 대체된 경우에는 겹침과 시간 정렬 형태를 추가로 살펴봐야 한다. 이 단순한 병합은 복잡한 겹침을 모두 해결하는 알고리즘이 아니다.

### 짧은 입력에 대한 대체 구간

`turns`가 없고 입력이 2초 미만이면 전체를 `SPEAKER_00`으로 설정한다. 이는 후속 처리를 위한 **대체 라벨**이며 모델이 한 명의 화자를 확실하게 검출했다는 뜻은 아니다. 입력이 2초 이상이면서 결과가 없으면 빈 목록을 반환한다.

## 15. 오타가 실행 흐름에 미치는 영향

| 원본 표기 | 사용할 표기 | 영향 |
|---|---|---|
| `"truns" not in state` | `"turns" not in state` | 분리 결과를 넣어도 다시 분리 노드로 갈 수 있음 |
| `Commnad(goto=END)` | `Command(goto=END)` | 해당 분기에 도달하면 `NameError` |
| `yield_lael=True` | `yield_label=True` | 화자 분리 노드에서 잘못된 키워드 인자 오류 |
| `_parts[-int(0.3 * SR):]` | 연결한 배열의 마지막 샘플 선택 | 블록 수와 샘플 수 혼동으로 무음 버퍼가 의도대로 줄지 않음 |

특히 `truns`는 단순히 보기 불편한 철자 문제가 아니다. `diarize()`가 `turns`를 반환해도 Supervisor는 계속 존재하지 않는 `truns`를 확인한다.

```text
diarize → turns 저장 → supervisor
   ↑                       ↓
   └──── truns가 없다고 판단 ┘
```

다른 오류를 해결하고 이 그래프를 연결했을 때 반복 원인이 될 수 있다. 이 경우 실행 제한을 늘리는 것보다 상태 키를 일치시키는 것이 먼저다.

## 16. 현재 구현 범위와 남아 있는 부분

| 구성요소 | 현재 노트북에서 확인되는 범위 |
|---|---|
| 마이크 스트림 | `MeetingMic` 클래스와 객체 생성 |
| 큐 전달 | 콜백의 `put()`, `take()`의 `get()` |
| 참가자 등록 | 등록 함수와 일부 실행 출력 |
| 이름 매칭 도우미 | `match_speaker(vector)` 정의 |
| 상태와 분기 | `MeetingState`, `supervisor()` 정의 |
| 입력·분리 노드 | `capture()`, `diarize()` 정의 |
| `identify` 노드 | 역할 설명만 있으며 함수 정의는 없음 |
| `asr` 노드 | 역할 설명만 있으며 함수 정의는 없음 |
| `report` 노드 | 역할 설명만 있으며 함수 정의는 없음 |
| 그래프 연결·컴파일 | 해당 회의 Supervisor의 빌더 코드는 없음 |
| 연속 처리 실행 | 마이크 시작 및 구간별 그래프 호출 루프는 없음 |

상태 정의와 함수 정의는 전체 시스템이 실행되었다는 증거가 아니다. 저장된 출력에서는 참가자 등록을 확인할 수 있지만, 새 Supervisor로 만들어진 최종 회의록 결과는 확인할 수 없다.

또한 Supervisor는 현재 구간의 처리가 끝나면 `END`로 보낸다. 새 큐 항목을 계속 처리하려면 **다음 구간을 새 상태로 실행하는 바깥쪽 반복 구조** 등이 필요하다. 이미 처리한 `audio`, `turns`, `names`가 남은 상태를 그대로 재사용하면 처음부터 다음 입력을 받는다고 보장할 수 없다.

## 17. 연속 입력 구조에서 주의할 점

| 상황 | 확인할 내용 |
|---|---|
| 입력 속도보다 모델 처리가 느림 | 제한 없는 큐에 대기 구간이 쌓여 지연과 메모리 사용 증가 |
| 큐가 비어 있음 | `take()`가 기다리므로, 소비자가 입력 시작 전에 실행되면 대기 |
| 입력을 중지함 | 중지만으로 대기 중인 `get()`을 깨우지는 않음 |
| 종료 직전 짧은 발화 | 미완성 버퍼를 넘기는 종료 처리가 없음 |
| 콜백 처리 시간이 길어짐 | 입력 블록 유실이나 오버플로 위험 |
| 입력 상태 이상 | 콜백에 `status`가 전달되지만 현재 코드는 이를 처리하지 않음 |
| 시작 시각 계산 | 현재 시각에서 버퍼 길이를 뺀 추정치로, 장치 시간 정보를 활용하지 않음 |
| 락 범위 | 콜백의 배열 연결과 초기화 중에도 락을 보유 |

sounddevice 콜백에서는 시간 안에 처리를 마치는 것이 중요하다. 원본처럼 버퍼를 연결하고 락과 큐를 사용하는 형태는 원리를 이해하기 위한 구현으로 보고, 무손실·저지연 동작이 보장된다고 해석하지 않는다. 무거운 모델 추론을 콜백 안에서 직접 호출하지 않는 역할 분리가 특히 중요하다. [sounddevice 콜백 주의사항](https://python-sounddevice.readthedocs.io/en/0.5.3/api/streams.html)

## 핵심 정리

- 입력 스트림은 블록을 공급하고, 버퍼는 발화를 모으며, 큐는 완성된 구간을 순서대로 전달한다.
- 연속 무음 0.6초 또는 최대 길이 12초를 구간 완료 기준으로 사용한다.
- `Lock`은 공유 버퍼를 보호하고, `Queue`는 입력 담당과 처리 담당을 연결한다.
- Supervisor는 상태의 존재 여부와 발화 인덱스를 확인해 다음 작업을 선택한다.
- 화자 구간은 짧은 조각을 제외하고, 같은 화자의 가까운 구간을 병합해 정리한다.
- 현재 자료에는 입력·분리 노드까지 구현되어 있다. 전체 회의록 시스템의 완성 여부와 정의된 코드의 범위는 구분해야 한다.

