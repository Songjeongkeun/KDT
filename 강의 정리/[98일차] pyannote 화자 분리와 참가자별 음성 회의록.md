# [98일차] pyannote 화자 분리와 참가자별 음성 회의록

회의 녹음을 글자로 바꾸는 것과 누가 말했는지 알아내는 것은 다른 작업이다. 음성 인식은 발화 내용을 텍스트로 바꾸고, 화자 분리는 발화 구간에 화자 라벨을 붙인다. 여기에 참가자의 목소리를 미리 등록하면 `SPEAKER_00` 같은 라벨을 이름과 연결할 수 있다.

```text
회의 음성
    → 화자 분리: 언제 누가 말했는가?
    → 등록 음성과 비교: 해당 화자는 누구인가?
    → 음성 인식: 무엇이라고 말했는가?
    → [시각] 이름: 발화 내용
```

## 1. ASR, VAD, 화자 분리, 화자 식별

| 구분 | 확인하는 내용 | 결과 예시 |
|---|---|---|
| ASR: 음성 인식 | 어떤 말을 했는가? | "오늘 회의를 시작하겠습니다." |
| VAD: 음성 활동 탐지 | 사람이 말하는 구간인가? | 2.0~4.5초에 음성 존재 |
| 화자 분리: Speaker Diarization | 언제 어떤 화자가 말했는가? | 2.0~4.5초, `SPEAKER_00` |
| 화자 식별: Speaker Identification | 등록된 사람 중 누구인가? | `SPEAKER_00` → 김사과 |

화자 분리만으로 실명을 알아내지는 못한다. `SPEAKER_00`은 한 녹음 안에서 같은 사람이라고 판단한 구간에 붙인 **임시 라벨**이다. 다른 녹음의 `SPEAKER_00`이 같은 사람이라는 보장도 없다.

다음은 개념 설명을 위한 예시다.

```text
시간          발화 내용                         화자 라벨
0.0~2.4초     안녕하세요. 회의를 시작하겠습니다.   SPEAKER_00
2.8~5.0초     네, 자료를 준비했습니다.            SPEAKER_01
5.8~7.2초     첫 번째 안건부터 보겠습니다.         SPEAKER_00

분리 결과: 첫 번째 발화와 세 번째 발화는 같은 화자로 추정된다.
이름 연결: 등록된 목소리와 비교하는 별도 단계가 필요하다.
```

화자 식별 결과는 음성의 유사도에 따른 추정이다. 이를 곧바로 본인 인증이나 접근 권한을 결정하는 수단으로 사용해서는 안 된다.

## 2. 목소리를 숫자로 표현하는 화자 임베딩

사람마다 발성, 음색, 발음 습관 등이 다르다. 화자 임베딩 모델은 음성에서 화자 구별에 유용한 특징을 추출해 고정 길이의 숫자 벡터로 표현한다.

```text
김사과의 등록 음성 → 임베딩 모델 → 기준 벡터 A
회의 중 특정 발화 → 임베딩 모델 → 비교 벡터 B

벡터 A와 B의 유사도 비교 → 같은 사람인지 추정
```

단순히 목소리가 높거나 낮다는 기준 하나로 구별하지 않는다. 같은 사람이 속삭이거나 큰 소리로 말할 수도 있고, 서로 다른 사람이 비슷한 음색을 가질 수도 있기 때문이다.

화자 분리의 개념적인 처리 순서는 다음과 같다.

1. 오디오를 읽어 샘플 배열로 만든다.
2. 음성 활동과 발화 경계, 겹쳐 말하는 구간을 분석한다.
3. 발화 구간에서 화자 임베딩을 추출한다.
4. 비슷한 특징을 가진 구간을 군집화한다.
5. 시간축에 화자 라벨을 배치한다.

이는 처리 원리를 이해하기 위한 설명이며, 파이프라인 내부가 단순한 함수 다섯 개로만 구현되어 있다는 뜻은 아니다.

## 3. 사용하는 라이브러리와 모델

| 구성요소 | 역할 |
|---|---|
| `soundfile` | 음성 파일 읽기와 쓰기 |
| `librosa` | 샘플링 레이트 변환 |
| `numpy` | 음성 배열, RMS, 벡터 연산 |
| `torch` | 텐서 변환, 장치 선택, 추론 모드 |
| `python-dotenv` | `.env`에서 환경 변수 읽기 |
| `pyannote.audio.Pipeline` | 화자 분리 파이프라인 실행 |
| `pyannote.audio.Model`, `Inference` | 등록 음성과 회의 음성의 임베딩 추출 |
| `sounddevice` | 마이크 녹음 |
| `qwen_asr` | Qwen3-ASR 모델 로딩 |
| `whisper` | 최종 회의록 함수에서 구간별 음성 인식 |
| `datetime`, `timedelta` | 녹음 시작 시각과 발화 시간을 연결 |

`librosa`는 Python 표준 라이브러리가 아니라 별도 설치하는 외부 라이브러리다. `os`, `random`, `pathlib`, `datetime`은 표준 라이브러리에 해당한다.

노트북에 등장하는 모델은 다음과 같이 구분한다.

| 모델 | 사용 목적 | 코드에서의 사용 |
|---|---|---|
| `pyannote/speaker-diarization-community-1` | 발화 시간과 화자 라벨 추정 | 파일 분석과 회의 녹음 분석 |
| `pyannote/embedding` | 목소리 특징 벡터 추출 | 화자 등록과 식별 |
| `Qwen/Qwen3-ASR-0.6B` | 음성 인식 | 로딩 코드까지만 존재 |
| Whisper `base` | 음성 인식 | `meeting_log()`에서 실제 호출 |

**최종 함수는 Qwen3-ASR가 아니라 Whisper를 사용한다.** Qwen 모델을 불러왔다는 사실과 실제 전사에 사용했다는 사실은 구분해야 한다.

## 4. 음성 파일을 16kHz 모노로 준비하기

### 파일 읽기

```python
import os
import random
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
import torch
from dotenv import load_dotenv
from pyannote.audio import Pipeline

AUDIO_PATH = Path("meeting.wav")
PREPARED_PATH = Path("meeting_16k_mono.wav")
TARGET_SR = 16000

wave, original_sr = sf.read(AUDIO_PATH, dtype="float32")
print("원본 샘플링 레이트:", original_sr, "원본 shape:", wave.shape)
print(PREPARED_PATH)
```

노트북에 저장된 출력은 다음과 같다.

```text
원본 샘플링 레이트: 16000 원본 shape: (480000,)
meeting_16k_mono.wav
```

`16000Hz`는 1초에 16,000개의 샘플을 가진다는 의미다. 위 파일의 길이는 다음처럼 계산한다.

```text
480,000개 ÷ 16,000개/초 = 30초
```

| 형태 | shape 예시 | 의미 |
|---|---|---|
| 모노 | `(480000,)` | 샘플 축만 존재 |
| 스테레오 | `(480000, 2)` | 각 시점에 채널 두 개 존재 |

### 채널 변환과 리샘플링

```python
if wave.ndim == 2:
    # 각 시점의 채널 값을 평균 내 모노로 만든다.
    wave = wave.mean(axis=1)

if original_sr != TARGET_SR:
    # 실제 샘플 배열을 새 샘플링 레이트에 맞게 변환한다.
    wave = librosa.resample(
        wave,
        orig_sr=original_sr,
        target_sr=TARGET_SR,
    )

sf.write(PREPARED_PATH, wave, TARGET_SR)
print(f"변환 완료: {PREPARED_PATH} / {len(wave) / TARGET_SR:.2f}초")
```

```text
변환 완료: meeting_16k_mono.wav / 30.00초
```

파일의 샘플링 레이트 숫자만 바꾸는 것과 리샘플링은 다르다. 리샘플링은 재생 시간과 음높이를 유지하면서 샘플 배열을 새 간격에 맞게 계산한다. 위 입력은 이미 16kHz 모노이므로 두 변환 조건을 모두 건너뛰고 파일을 저장한다.

Community-1은 16kHz 모노를 기준으로 동작하며 파일 로딩 시 다른 형식의 채널·샘플링 레이트를 자동 변환할 수도 있다. 여기서는 이후 임베딩과 전사에도 같은 배열을 사용하기 위해 직접 전처리한다. [Community-1 모델 설명](https://huggingface.co/pyannote/speaker-diarization-community-1)

## 5. 토큰과 실행 장치 설정하기

### Hugging Face 토큰

Community-1과 임베딩 모델은 모델 페이지에서 사용 조건을 확인하고 동의한 뒤, 접근 권한이 있는 Hugging Face 토큰을 사용한다. [Community-1 접근 안내](https://huggingface.co/pyannote/speaker-diarization-community-1), [임베딩 모델 접근 안내](https://huggingface.co/pyannote/embedding)

```dotenv
HF_TOKEN=발급받은_토큰
```

```python
load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")
if not HF_TOKEN:
    raise ValueError("HF_TOKEN ERROR!")
```

토큰 값은 출력하지 않는다. `.env`를 공개 저장소에 올리지 않는 것뿐 아니라, 노트북에 저장된 출력에도 토큰이 남지 않도록 주의해야 한다. 공개했거나 외부에 공유한 토큰은 폐기하고 재발급한다.

### 시드와 장치 선택

```python
SEED = 2026
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

if torch.cuda.is_available():
    DEVICE = torch.device("cuda")
elif torch.backends.mps.is_available():
    DEVICE = torch.device("mps")
elif torch.xpu.is_available():
    DEVICE = torch.device("xpu")
else:
    DEVICE = torch.device("cpu")

print(DEVICE)
```

저장된 출력은 `mps`다. 이 분기는 현재 환경에서 사용 가능한 장치 중 CUDA → MPS → XPU → CPU 순서로 선택한다. 장치 선택이 성공해도 모든 모델과 연산이 해당 장치에서 지원된다는 뜻은 아니다.

시드는 난수 발생의 시작 조건을 맞추는 설정이다. 운영체제, 장치, 라이브러리 버전까지 달라도 결과가 완전히 같아지는 것을 보장하지는 않는다.

## 6. 화자 분리 파이프라인 실행하기

```python
pipeline = Pipeline.from_pretrained(
    "pyannote/speaker-diarization-community-1",
    token=HF_TOKEN,
)
pipeline.to(DEVICE)

wave, sr = sf.read(PREPARED_PATH, dtype="float32")

waveform = torch.from_numpy(wave)
waveform = waveform.unsqueeze(0)

audio = {
    "waveform": waveform,
    "sample_rate": sr,
}

output = pipeline(audio)
```

메모리에 읽어 놓은 파형과 샘플링 레이트를 딕셔너리로 전달하는 방식이다. [Community-1 메모리 입력 예제](https://huggingface.co/pyannote/speaker-diarization-community-1#processing-from-memory)

```text
NumPy 배열       (480000,)
    ↓ torch.from_numpy()
PyTorch 텐서     (480000,)
    ↓ unsqueeze(0)
모노 입력 텐서   (1, 480000)
                   ↑       ↑
                  채널    샘플
```

여기서 첫 번째 축은 배치가 아니라 **채널 축**이다. `sample_rate`에는 이 파형을 실제로 해석할 샘플링 레이트를 전달한다.

### 시간과 화자 출력

```python
for segment, speaker in output.speaker_diarization:
    print(f"{segment.start:6.2f} ~ {segment.end:6.2f} | {speaker}")
```

저장된 출력 중 일부다.

```text
  6.73 ~   6.75 | SPEAKER_00
  6.75 ~   7.03 | SPEAKER_01
  7.03 ~   7.19 | SPEAKER_00
  7.59 ~   7.61 | SPEAKER_00
  7.61 ~   8.32 | SPEAKER_01
  8.32 ~   9.92 | SPEAKER_00
  9.92 ~  10.98 | SPEAKER_01
 10.46 ~  14.75 | SPEAKER_00
```

`segment.start`와 `segment.end`의 단위는 녹음 시작으로부터의 초다. `:6.2f`는 소수점 둘째 자리까지, 전체 폭을 최소 6칸으로 맞추는 출력 형식이다.

표시된 구간은 모델의 예측이며, 정답 라벨이 아니다. 특히 매우 짧은 구간이나 잦은 화자 전환은 원음을 들어보며 확인해야 한다.

## 7. 일반 화자 분리와 Exclusive 화자 분리

| 구분 | 일반 화자 분리 | Exclusive 화자 분리 |
|---|---|---|
| 속성 | `speaker_diarization` | `exclusive_speaker_diarization` |
| 같은 시간의 화자 수 | 여러 화자의 겹침을 표현할 수 있다 | 최대 한 명을 배정한다 |
| 주로 확인할 내용 | 동시 발화를 포함한 시간 관계 | 전사 구간에 붙일 화자 |
| 주의점 | 전사 구간과 연결할 때 겹침을 처리해야 한다 | 동시 발화 정보가 단순화된다 |

Exclusive 결과는 전사 타임스탬프와 화자 정보를 연결하기 쉽게 제공하는 별도 결과다. **목소리를 각각의 음원으로 분리하거나, 겹친 음성을 깨끗하게 복원하는 기능은 아니다.** [Exclusive 화자 분리](https://huggingface.co/pyannote/speaker-diarization-community-1#exclusive-speaker-diarization)

### 실제 저장 결과에서 겹침 확인하기

```python
def to_rows(annotation):
    return [
        {
            "start": segment.start,
            "end": segment.end,
            "speaker": speaker,
        }
        for segment, speaker in annotation
    ]

regular_rows = to_rows(output.speaker_diarization)
exclusive_rows = to_rows(output.exclusive_speaker_diarization)

print("일반 분리:", regular_rows[:10])
print("Exclusive:", exclusive_rows[:10])
```

저장된 원시 값을 소수점 셋째 자리로 반올림하면 다음과 같다.

| 화자 | 일반 분리의 시간 구간 | Exclusive의 시간 구간 |
|---|---|---|
| `SPEAKER_01` | 9.920~10.983초 | 9.920~10.544초 |
| `SPEAKER_00` | 10.460~14.746초 | 10.544~14.678초 |
| `SPEAKER_01` | 14.307~17.885초 | 14.678~17.885초 |

일반 결과에서 첫 번째와 두 번째 행은 약 10.460~10.983초에 겹친다. Exclusive 결과에서는 그 구간을 한 명씩 배정하도록 경계를 정리한다.

```text
일반 결과
SPEAKER_01: 9.920초 [==========] 10.983초
SPEAKER_00:          10.460초 [================] 14.746초
                       ↑ 두 화자의 예측 구간이 겹침

Exclusive 결과
SPEAKER_01: [9.920 ~ 10.544)
SPEAKER_00:          [10.544 ~ 14.678)
                       ↑ 이 시점에서 담당 화자가 바뀜
```

Exclusive가 항상 두 구간의 중간값으로 경계를 자른다고 단정해서는 안 된다. 위 수치는 해당 입력에 대해 파이프라인이 반환한 결과다.

## 8. 참가자의 목소리 등록 준비하기

참가자의 이름을 붙이려면 등록 음성과 회의 음성을 **같은 임베딩 모델**로 변환해야 한다. Community-1 내부의 화자 분리와 아래 임베딩 모델을 이용한 실명 매칭은 별개의 단계다.

```python
import sounddevice as sd
from pyannote.audio import Model, Inference

SR = 16000
MIN_RMS = 0.0008

embedding_model = Model.from_pretrained(
    "pyannote/embedding",
    token=HF_TOKEN,
)
embedding_model.to(DEVICE)

embedder = Inference(embedding_model, window="whole")
```

`Model`은 학습된 신경망을 불러오고, `Inference`는 그 모델에 오디오를 넣어 특징을 얻는 추론 인터페이스다. `window="whole"`은 전달된 음성 전체에서 하나의 임베딩을 구하는 설정이다. 여러 시간 창의 임베딩을 얻는 `sliding` 방식과 구분한다. [pyannote 임베딩 모델](https://huggingface.co/pyannote/embedding)

### 마이크에서 음성 녹음하기

```python
def record_voice(seconds=12):
    print(f"{seconds}초 녹음 중... 자연스럽게 말하세요.")

    recording = sd.rec(
        int(SR * seconds),
        samplerate=SR,
        channels=1,
        dtype="float32",
    )
    sd.wait()

    return recording[:, 0].copy()
```

| 코드 | 의미 |
|---|---|
| `int(SR * seconds)` | 녹음할 샘플 수 |
| `channels=1` | 모노 녹음 |
| `sd.wait()` | 녹음이 끝날 때까지 대기 |
| `recording[:, 0]` | `(샘플 수, 1)`에서 `(샘플 수,)`로 변환 |
| `.copy()` | 선택한 파형을 별도의 배열로 복사 |

기본 12초 녹음에서는 192,000개의 샘플을 얻는다. 운영체제의 마이크 권한과 입력 장치 설정도 필요하다.

## 9. 화자 임베딩 추출과 정규화

```python
def embedding_of(wave):
    wave = np.asanyarray(wave, dtype=np.float32).reshape(-1)

    if len(wave) < SR:
        raise ValueError("화자 식별에는 최소 1초 이상의 음성이 필요합니다.")

    tensor = torch.from_numpy(wave).unsqueeze(0)

    with torch.inference_mode():
        vector = np.asarray(
            embedder({"waveform": tensor, "sample_rate": SR})
        ).reshape(-1)

    norm = np.linalg.norm(vector)
    if norm < 1e-10:
        raise ValueError("유효한 화자 특징을 추출하지 못했습니다.")

    return vector / norm
```

처리 순서는 배열 형식 통일 → 길이 검사 → 텐서 변환 → 임베딩 추출 → L2 정규화다.

- `reshape(-1)`은 배열을 1차원으로 펼친다. 이 함수는 이미 모노인 입력을 전제로 하며, 스테레오를 올바르게 모노로 변환하는 코드는 아니다.
- `len(wave) < SR`는 이 구현에서 정한 최소 길이 검사다. 1초 이상이면 반드시 정확하게 식별된다는 뜻은 아니다.
- `torch.inference_mode()`는 추론에 불필요한 기울기 추적 등을 비활성화한다.
- `np.linalg.norm(vector)`는 벡터의 L2 길이를 구한다.
- `vector / norm`은 방향은 유지하면서 길이를 1로 맞춘다.

예를 들어 `[3, 4]`의 길이는 5이고, 정규화 결과는 `[0.6, 0.8]`이다. 목소리 벡터는 실제로 더 많은 차원을 가지지만 정규화 원리는 같다.

## 10. 이름과 기준 임베딩 저장하기

```python
registered = {}

def enroll(name, seconds=12):
    name = name.strip()
    if not name:
        raise ValueError("이름을 입력하세요.")

    audio = record_voice(seconds)
    rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))

    if rms < MIN_RMS:
        raise ValueError("녹음 음량이 너무 작습니다. 다시 등록하세요.")

    registered[name] = embedding_of(audio)
    print(f"등록 완료: {name} (RMS={rms:.4f})")
```

RMS는 샘플을 제곱하고 평균 낸 뒤 제곱근을 구한 값이다.

```text
RMS = sqrt(mean(샘플 값²))
```

소리가 너무 작은 등록 음성을 걸러내는 데 사용한다. 하지만 큰 배경 소음도 RMS를 높일 수 있으므로 **RMS 검사만으로 사람이 제대로 말했는지 판단할 수는 없다.** `MIN_RMS=0.0008`은 이 코드의 기준값이며 장치와 녹음 환경에 따라 조정해야 한다.

```python
enroll("김사과")
enroll("오렌지")
print("현재 등록된 참석자:", list(registered))
```

노트북에 저장된 출력은 다음과 같다.

```text
12초 녹음 중... 자연스럽게 말하세요.
등록 완료: 김사과 (RMS=0.0035)
12초 녹음 중... 자연스럽게 말하세요.
등록 완료: 오렌지 (RMS=0.0047)
현재 등록된 참석자: ['김사과', '오렌지']
```

`registered`에는 음성 원본이 아니라 이름별 정규화 임베딩이 들어간다. 같은 이름으로 다시 등록하면 이전 벡터를 덮어쓴다. 메모리에만 저장하므로 커널을 재시작하거나 `registered = {}` 셀을 다시 실행하면 등록 정보가 사라진다.

## 11. 내적으로 가장 비슷한 참가자 찾기

```python
def identify_speaker(audio, threshold):
    if len(audio) < SR:
        return "목소리를 판정할 수 없습니다."

    vector = embedding_of(audio)

    scores = {
        name: float(np.dot(vector, reference))
        for name, reference in registered.items()
    }

    best_name = max(scores, key=scores.get)

    if scores[best_name] < threshold:
        return "미등록된 화자입니다."

    return best_name
```

등록 벡터와 비교 벡터를 모두 길이 1로 정규화했으므로, 두 벡터의 내적은 코사인 유사도와 같다.

$$
\operatorname{cosine}(u,v)
= \frac{u \cdot v}{\lVert u\rVert\lVert v\rVert}
= u\cdot v
\quad (\lVert u\rVert=\lVert v\rVert=1)
$$

`max(scores, key=scores.get)`은 가장 큰 점수 자체가 아니라, 그 점수에 해당하는 **이름**을 반환한다.

다음은 판단 방식을 설명하는 가상 점수이며, 실제 모델 출력은 아니다.

| 비교 대상 | 유사도 |
|---|---|
| 김사과 | 0.82 |
| 오렌지 | 0.35 |

`threshold=0.6`이면 김사과를 반환한다. 최고 점수가 0.55라면 등록된 사람 중 가장 비슷한 사람이 있더라도 임계값 미만이므로 미등록 화자로 처리한다.

**유사도 0.82는 동일 인물일 확률 82%라는 의미가 아니다.** 임계값을 높이면 등록된 사람도 거절할 수 있고, 낮추면 다른 사람을 잘못 연결할 수 있다. 실제 녹음으로 두 종류의 오류를 확인하면서 정해야 한다.

이 함수 자체에는 빈 `registered` 검사가 없다. 뒤의 `meeting_log()`가 등록 여부를 먼저 검사하는 사용 흐름이다.

## 12. Qwen3-ASR 준비 코드와 실제 전사 모델 구분하기

노트북에는 다음 Qwen3-ASR 로딩 코드가 있다. 원본의 중첩 조건문은 같은 동작을 하는 형태로 풀어서 적었다.

```python
from qwen_asr import Qwen3ASRModel

ASR_MODEL_ID = "Qwen/Qwen3-ASR-0.6B"
use_mps = torch.backends.mps.is_available()

asr_dtype = torch.bfloat16 if use_mps else torch.float32

asr_model = Qwen3ASRModel.from_pretrained(
    ASR_MODEL_ID,
    dtype=asr_dtype,
    device_map="mps" if use_mps else "cpu",
    max_inference_batch_size=1,
    max_new_tokens=256,
)
```

이 분기는 MPS가 가능하면 MPS, 그렇지 않으면 CPU를 선택한다. 앞서 `DEVICE`를 CUDA로 정했더라도 이 코드가 자동으로 CUDA를 쓰지는 않는다. 모델과 장치의 dtype 지원 여부도 따로 확인해야 한다.

Qwen3-ASR는 음성 인식 모델이지만, 이 노트북에는 로딩 이후 `asr_model`로 전사하는 호출이 없다. [Qwen3-ASR 모델 설명](https://huggingface.co/Qwen/Qwen3-ASR-0.6B)

최종 회의록 함수에서 사용하는 모델은 다음과 같다.

```python
from datetime import datetime, timedelta

import whisper

stt_model = whisper.load_model("base")
```

`whisper`라는 이름으로 import하지만 설치 패키지 이름은 `openai-whisper`다. 이 예제는 로컬 모델 호출이며 OpenAI API 키를 전달하지 않는다. [Whisper 설치와 Python 사용법](https://github.com/openai/whisper)

`stt_model`은 앞서 선택한 `DEVICE`를 인자로 받지 않는다. 따라서 pyannote가 MPS를 사용한다고 Whisper도 MPS를 사용한다고 해석해서는 안 된다. 최종 회의록만 실행하려면 사용하지 않는 Qwen 로딩 단계는 필요하지 않다.

## 13. 겹치지 않은 음성으로 이름을 매칭하기

여러 사람이 동시에 말한 음성을 그대로 임베딩에 넣으면 어느 사람의 특징인지 판단하기 어렵다. 회의록 함수는 일반 화자 분리 결과에서 겹치는 시간을 제거한 뒤, 남은 구간을 화자별로 이어 붙인다.

```python
diarization = result.speaker_diarization

# 여러 화자가 동시에 말한다고 예측한 시간 구간
overlap = diarization.get_overlap()

# 겹치는 시간 부분을 제외한 새 Annotation
clean = diarization.extrude(overlap)
```

예를 들어 다음과 같이 동작한다.

```text
원래 예측
SPEAKER_00: [0초 -------- 3초)
SPEAKER_01:       [2초 -------- 5초)
겹침 구간:       [2초 -- 3초)

이름 매칭에 사용할 구간
SPEAKER_00: [0초 -- 2초)
SPEAKER_01:                 [3초 -- 5초)
```

제외하는 것은 시간 정보다. 원본 파형에서 목소리 하나만 추출하는 음원 분리를 수행하는 것은 아니다.

```python
speaker_names = {}

for speaker in clean.labels():
    pieces = [
        audio[
            max(0, int(segment.start * SR)):
            min(len(audio), int(segment.end * SR))
        ]
        for segment in clean.label_timeline(speaker)
    ]

    speaker_audio = np.concatenate(pieces)
    speaker_names[speaker] = identify_speaker(
        speaker_audio,
        threshold,
    )
```

| 코드 | 역할 |
|---|---|
| `clean.labels()` | 남아 있는 화자 라벨 조회 |
| `clean.label_timeline(speaker)` | 해당 화자의 구간 조회 |
| `int(segment.start * SR)` | 시작 시간을 샘플 인덱스로 변환 |
| `audio[start:end]` | 해당 구간의 파형 추출 |
| `np.concatenate(pieces)` | 떨어진 발화 구간들을 하나로 연결 |
| `speaker_names[speaker]` | 임시 화자 라벨과 이름 연결 |

16kHz 음성에서 2.5~4초는 `audio[40000:64000]`에 해당한다. 여기서 `max()`와 `min()`은 잘라낼 인덱스를 배열 범위 안으로 제한한다.

여러 발화 구간을 이어 붙이는 목적은 등록 음성과 비교할 음성을 확보하는 것이다. 이어 붙인 배열의 시간은 원래 회의 시간과 달라지므로, 전사 시각 계산에는 사용하지 않는다.

## 14. 참가자별 회의록 함수

다음 함수는 화자별 이름 매칭과 구간별 전사를 한 번에 수행한다. 앞에서 정의한 `record_voice()`, `identify_speaker()`, `pipeline`, `stt_model`, `registered`, `SR`를 사용한다.

```python
def meeting_log(seconds=12, threshold=0.6):
    if not registered:
        raise ValueError("먼저 화자를 등록하세요.")

    recording_start = datetime.now().astimezone()
    audio = record_voice(seconds)

    result = pipeline({
        "waveform": torch.from_numpy(audio).unsqueeze(0),
        "sample_rate": SR,
    })

    diarization = result.speaker_diarization
    clean = diarization.extrude(diarization.get_overlap())

    speaker_names = {}

    for speaker in clean.labels():
        pieces = [
            audio[
                max(0, int(segment.start * SR)):
                min(len(audio), int(segment.end * SR))
            ]
            for segment in clean.label_timeline(speaker)
        ]

        speaker_audio = np.concatenate(pieces)
        speaker_names[speaker] = identify_speaker(
            speaker_audio,
            threshold,
        )

    logs = []

    for segment, speaker in result.exclusive_speaker_diarization:
        chunk = audio[
            max(0, int(segment.start * SR)):
            min(len(audio), int(segment.end * SR))
        ]

        if len(chunk) == 0:
            continue

        if SR != 16000:
            chunk = librosa.resample(
                chunk,
                orig_sr=SR,
                target_sr=16000,
            )

        transcription = stt_model.transcribe(
            chunk.astype(np.float32),
            language="ko",
            fp16=False,
            condition_on_previous_text=False,
        )

        text = transcription["text"].strip()
        if not text:
            continue

        name = speaker_names.get(speaker, "판정 불가")
        spoken_at = recording_start + timedelta(
            seconds=segment.start,
        )

        line = f"[{spoken_at:%H:%M:%S}] {name}: {text}"
        print(line, flush=True)
        logs.append(line)

    return logs
```

### 이름 매칭과 전사에 다른 결과를 사용하는 이유

```text
일반 화자 분리
    → 겹침 제거
    → 화자별 파형 연결
    → 등록 목소리와 비교
    → {화자 라벨: 참가자 이름}

Exclusive 화자 분리
    → 원본 파형에서 구간 추출
    → Whisper로 전사
    → 화자 라벨에 대응하는 이름 조회
    → 시간·이름·문장 출력
```

이름 매칭에는 다른 사람 목소리가 덜 섞인 구간을 사용한다. 반면 전사에는 Exclusive 시간 구간을 사용해 각 줄에 하나의 이름을 붙인다.

다만 Exclusive 구간의 원본 음성에 동시 발화가 남아 있을 수 있다. 따라서 그 구간의 전사 문장이 전부 표시된 화자 한 사람의 말이라는 보장은 없다.

### 전사 옵션

| 옵션 | 의미 |
|---|---|
| `language="ko"` | 한국어로 인식하도록 지정 |
| `fp16=False` | FP16 대신 FP32 방식으로 전사 |
| `condition_on_previous_text=False` | 이전 전사 텍스트를 다음 디코딩 창의 조건으로 사용하지 않음 |
| `transcription["text"].strip()` | 전사 텍스트 양쪽 공백 제거 |

각 `transcribe()` 호출에는 하나의 구간만 전달한다. `condition_on_previous_text=False`는 이 호출 안에서의 디코딩 설정이지, 다른 화자의 음성을 제거하는 설정은 아니다.

### 발화 시간을 시각으로 바꾸기

`recording_start`는 녹음을 시작하기 직전의 현재 시각이다. 여기에 구간 시작까지 지난 초를 더한다.

```text
녹음 시작: 11:49:00
구간 시작: 3.2초
표시 시각: 11:49:03
```

초 단위로 표시하므로 소수점 부분은 출력되지 않는다. 녹음 시작 직전에 읽은 시스템 시각을 기준으로 하므로 정밀하게 동기화한 타임코드는 아니다.

`print(..., flush=True)`는 출력 버퍼를 즉시 비우지만, **실시간으로 음성을 처리한다는 뜻은 아니다.** 이 함수는 지정 시간만큼 녹음을 모두 끝낸 뒤 화자 분리와 전사를 진행한다.

## 15. 실행 방법과 확인된 결과

기존 참가자를 등록한 뒤 다음과 같이 호출한다.

```python
logs = meeting_log(seconds=30, threshold=0.6)
```

반환값은 출력한 회의록 줄들을 담은 `list[str]`다. 이 함수에는 파일 저장이나 데이터베이스 저장 코드가 없다.

다음은 노트북의 Markdown 셀에 적힌 **출력 형식 예시**다. 실제 성공 실행 결과로 저장된 문장은 아니다.

```text
[11:49:01] 김사과: 오늘 회의를 시작하겠습니다.
[11:49:11] 오렌지: 네, 첫 번째 안건을 말씀드리겠습니다.
[11:50:03] 김사과: 예산안을 다시 검토해보세요.
```

마지막 줄의 시각까지 포함한 예시 전체는 위의 30초 호출 결과를 뜻하지 않는다.

### 저장된 실행에서 확인할 수 있는 범위

| 항목 | 저장된 내용 |
|---|---|
| 입력 파일 | 16kHz, 480,000개 샘플, 30초 |
| 선택 장치 | `mps` |
| 파일 화자 분리 | `SPEAKER_00`, `SPEAKER_01` 구간 출력 |
| 일반·Exclusive 비교 | 겹침 부분에서 경계가 다른 결과 |
| 등록 | 김사과, 오렌지의 등록 완료와 RMS 출력 |
| 추가 등록 | 일부 참가자의 등록 출력이 있으며 모든 등록 셀의 실행 기록이 있는 것은 아님 |
| 최종 회의록 호출 | 녹음 안내 이후 `NameError`로 종료 |

저장된 마지막 오류는 다음과 같다.

```text
NameError: name 'segement' is not defined
```

오류 기록에는 `segement.start`라는 오타가 있지만, 현재 함수 소스에는 `segment.start`로 적혀 있다. **수정된 소스와 이전 실행 출력이 함께 저장된 상태**이므로, 함수 정의 셀을 다시 실행한 뒤 호출해야 현재 코드의 결과를 확인할 수 있다.

따라서 저장된 파일만으로 최종 이름 매칭과 회의록 전사가 성공했다고 판단할 수는 없다.

## 16. 결과를 해석할 때 주의할 점

| 상황 | 현재 코드의 동작 또는 한계 |
|---|---|
| 한 화자의 발화가 짧음 | 연결한 음성이 1초 미만이면 판정 불가 문구 반환 |
| 어떤 화자가 겹친 구간에만 등장 | `clean`에 남지 않아 이름 매핑이 없을 수 있음 |
| 이름 매핑 없음 | 전사 출력에서 `"판정 불가"` 사용 |
| 미등록 화자 | 최고 유사도가 임계값 미만이면 미등록 문구 사용 |
| 등록 목소리와 다른 마이크·거리·소음 | 임베딩과 유사도가 달라질 수 있음 |
| 높은 RMS의 잡음 | RMS 검사만으로 걸러내기 어려움 |
| 매우 짧은 Exclusive 구간 | 문장 일부가 잘려 전사 품질이 낮아질 수 있음 |
| 같은 사람을 여러 이름으로 등록 | 이름별 유사도를 비교할 뿐 중복 등록을 자동 판별하지 않음 |
| 커널 재시작 | 등록 벡터가 사라지므로 다시 등록 필요 |

파이프라인이 예측한 화자 구간을 바탕으로 후속 처리가 이루어진다. 화자 분리에서 잘못 묶인 구간이 있으면 이름 매칭과 전사 표기에도 영향을 준다.

등록 벡터는 사람의 목소리에서 추출한 특징이므로, 음성 원본과 함께 동의·보관·공유 범위를 신중하게 관리해야 한다.

## 핵심 정리

- 화자 분리는 **시간과 임시 라벨**, 화자 식별은 **등록된 사람과의 연결**, ASR은 **발화 내용**을 다룬다.
- 일반 화자 분리는 겹침을 표현하고, Exclusive는 시간별 최대 한 명을 배정한다. 어느 쪽도 음원 분리 자체를 뜻하지 않는다.
- 등록 음성과 회의 음성의 임베딩을 정규화하면 내적으로 코사인 유사도를 비교할 수 있다.
- 이름 매칭에는 겹침을 제외한 화자별 음성을, 전사에는 원본에서 잘라낸 Exclusive 구간을 사용한다.
- 최종 함수는 녹음 후 처리하는 구조이며, Qwen3-ASR가 아닌 Whisper를 호출한다.
- 화자 분리와 등록 결과는 저장되어 있지만, 최종 회의록은 오류 기록이 있어 성공 결과와 출력 예시를 구분해야 한다.

