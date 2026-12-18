# 한국어 악성 댓글 분류: TF-IDF와 KLUE-BERT

한국어 뉴스 댓글을 `none`, `offensive`, `hate`로 분류한다. TF-IDF와 로지스틱 회귀를 기준선으로 사용하고, 전처리와 문자 n-gram, 클래스 가중치, KLUE-BERT를 적용해 성능을 비교한다.

본문의 성능과 학습 기록은 `NLP_exam.ipynb`에 저장된 실행 결과다. 학습을 다시 실행한 결과는 아니다.

## 1. 데이터와 문제 정의

[Korean HateSpeech Dataset](https://github.com/kocohub/korean-hate-speech)의 `labeled/train.tsv`와 `dev.tsv`를 사용한다. 한 댓글에 세 라벨 중 하나를 예측하는 **단일 라벨 다중 클래스 분류**다.

| 라벨 | ID | 의미 | 원본 train 개수 |
|---|---:|---|---:|
| none | 0 | 해당 악성 표현 없음 | 3,486 |
| offensive | 1 | 공격적 표현 | 2,499 |
| hate | 2 | 혐오 표현 | 1,911 |

모델 입력은 `comments`이고 정답은 `hate` 컬럼이다. `bias`와 `contain_gender_bias`는 입력 피처로 사용하지 않는다. 컬럼 이름이 `hate`여도 값에는 세 클래스가 모두 들어 있다.

| 분석 항목 | 결과 |
|---|---:|
| 댓글 수 | 7,896 |
| 평균 문자 수 | 약 38.7 |
| 최대 문자 수 | 135 |
| 같은 문자가 3번 이상 연속된 댓글 | 1,931 |
| URL 패턴이 포함된 댓글 | 6 |
| 한글 자음·모음 패턴이 포함된 댓글 | 1,882 |
| comments 결측치 | 0 |

URL보다 반복 문자와 짧은 표현이 더 자주 보인다. 다만 반복이나 자모가 있다는 사실 자체가 악성 표현의 근거는 아니다.

## 2. 학습·검증·평가 분리

```python
LABELS = ["none", "offensive", "hate"]
label2id = {label: i for i, label in enumerate(LABELS)}
id2label = {i: label for label, i in label2id.items()}

tr_df, val_df = train_test_split(
    train_df,
    test_size=0.2,
    stratify=train_df["hate"],
    random_state=2026,
)

y_tr = tr_df["hate"].map(label2id).values
y_val = val_df["hate"].map(label2id).values
y_test = test_df["hate"].map(label2id).values
```

| 역할 | 원본 | 개수 |
|---|---|---:|
| 학습 | train.tsv의 80% | 6,316 |
| 검증·체크포인트 선택 | train.tsv의 20% | 1,580 |
| 모델 비교 | dev.tsv | 471 |

`stratify`는 분할 시 라벨 비율을 비슷하게 유지하기 위한 설정이다. 코드에서 `test_df`라고 부르는 데이터는 **공식 dev.tsv**이며, 공식 비공개 테스트 결과가 아니다.

## 3. 기준선: TF-IDF + Logistic Regression

```python
baseline_vec = TfidfVectorizer(max_features=20000)
X_tr_tfidf = baseline_vec.fit_transform(tr_df["comments"])
X_eval_tfidf = baseline_vec.transform(test_df["comments"])

baseline_model = LogisticRegression(max_iter=1000)
baseline_model.fit(X_tr_tfidf, y_tr)

baseline_pred = baseline_model.predict(X_eval_tfidf)
```

학습 댓글에서 단어 사전을 만들고 TF-IDF 값으로 변환한다. 평가 댓글에는 이미 만든 사전만 적용한다. `fit_transform()`을 평가 데이터에 다시 사용하면 같은 표현의 열 위치가 달라지거나 평가 정보가 섞일 수 있다.

기본 `TfidfVectorizer`는 정규식 기반 단어 토큰을 사용한다. 엄밀히 말하면 공백으로만 나누는 구현은 아니며, 기본 설정은 한 글자 토큰 등도 제외한다. 단어 순서를 직접 표현하지 않는 단어 unigram 기준선이다. [TF-IDF 기본 옵션](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)

기준선의 Accuracy는 `0.4756`, Macro F1은 `0.4286`이다. 클래스별 Recall은 `none 0.88`, `offensive 0.31`, `hate 0.21`로 악성 클래스의 상당수를 놓친다.

## 4. 전처리와 문자 n-gram

```python
def clean_text(text):
    text = str(text)
    text = re.sub(r"http\S+", " ", text)
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
```

URL을 제거하고, 같은 문자가 세 번 이상 반복되면 두 번으로 줄인다. `ㅋㅋㅋㅋ`뿐 아니라 반복 구두점이나 숫자도 줄어든다는 점에 유의한다. 자모 자체를 삭제하는 처리는 아니다.

문자 단위 실험은 `analyzer="char_wb", ngram_range=(2, 4)`를 사용한다. 단어 경계 안에서 2~4글자의 부분 문자열을 피처로 삼아, 조사·어미가 붙은 표현도 일부 피처를 공유할 수 있게 한다. 단어 단위보다 표현 변형에 대응하기 쉽지만 문맥 이해를 완전히 대신하지는 않는다.

### 단계별 비교

| 구성 | Accuracy | Macro F1 |
|---|---:|---:|
| 원문 + 단어 TF-IDF | 0.4713 | 0.4179 |
| 전처리 추가 | 0.4798 | 0.4326 |
| 문자 n-gram으로 변경 | 0.5860 | 0.5626 |
| balanced 클래스 가중치 추가 | 0.5987 | 0.5902 |
| KLUE-BERT | 0.6497 | 0.6476 |

![단계별 Macro F1 비교](images/nlp_exam/03_ablation.png)

**첫 기준선과 표의 기준선 점수가 다른 이유:** 첫 모델은 `max_features=20000`, 이 단계별 실험의 모든 TF-IDF 모델은 `max_features=50000`이다. 같은 모델을 두 번 평가한 불일치가 아니라 설정이 다른 실험이다.

이 실행에서는 전처리 후 문자 n-gram으로 바꿀 때 Macro F1 증가가 약 `0.130`으로 가장 컸다. KLUE-BERT 단계는 표현 방식과 학습 방법 등을 함께 바꾸므로 단일 요소만의 효과로 분리해 해석하지 않는다.

## 5. KLUE-BERT 입력 구성

```python
MODEL_NAME = "klue/bert-base"
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

MAX_LEN = 64
BATCH_SIZE = 32

def encode_texts(texts, labels):
    encoded = tokenizer(
        list(texts),
        add_special_tokens=True,
        truncation=True,
        max_length=MAX_LEN,
        padding="max_length",
        return_tensors="pt",
    )
    return (
        encoded["input_ids"],
        encoded["attention_mask"],
        torch.tensor(labels, dtype=torch.long),
    )
```

| 값 | 역할 |
|---|---|
| input_ids | 토큰을 사전의 ID로 변환한 입력 |
| attention_mask | 실제 토큰과 패딩 위치 구분 |
| labels | 각 댓글의 클래스 ID |
| MAX_LEN | 특수 토큰을 포함한 최대 길이. 넘으면 잘림 |

전처리 후 학습 댓글의 토큰 길이는 95% 지점이 `54`, 최대가 `77`이었다. 이 측정은 `tokenizer.tokenize()` 기준으로 특수 토큰을 포함하지 않는다. `MAX_LEN=64`는 대부분을 담는 선택이지만 모든 댓글을 보존하지는 않는다.

학습에는 `RandomSampler`, 검증·평가에는 `SequentialSampler`를 사용한다. 평가 순서를 유지해야 예측값과 원본 댓글을 같은 행에 정확히 연결할 수 있다.

## 6. 클래스 가중치와 학습 설정

```python
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_NAME,
    num_labels=len(LABELS),
    id2label=id2label,
    label2id=label2id,
).to(DEVICE)

counts = np.bincount(y_tr, minlength=len(LABELS))
class_weights = torch.tensor(
    len(y_tr) / (len(LABELS) * counts),
    dtype=torch.float32,
).to(DEVICE)

criterion = nn.CrossEntropyLoss(weight=class_weights)
```

가중치는 `전체 학습 수 / (클래스 수 × 해당 클래스 수)`다. 출력은 약 `[0.7551, 1.0532, 1.3769]`로, 적은 `hate` 클래스의 오류에 더 큰 가중치를 준다. 데이터 개수를 복제하는 방식은 아니다.

모델의 출력은 세 클래스의 logit이다. 학습에는 Softmax를 따로 적용하지 않고 `CrossEntropyLoss`에 전달한다. 예측 클래스는 `argmax`로 고르고, 확률을 볼 때만 `softmax`를 사용한다.

| 설정 | 값 |
|---|---|
| 장치 | 저장된 실행은 MPS |
| 최대 Epoch | 2 |
| 학습률 | 2e-5 |
| Optimizer | AdamW, weight_decay=0.01 |
| Scheduler | 전체 step의 10% warmup 후 선형 감소 |
| Gradient clipping | max_norm=1.0 |
| 모델 선택 | 검증 Macro F1 최고 체크포인트 |
| Early stopping | 개선 없는 검증 1회면 중단 |

사전학습 모델을 분류 모델로 불러올 때 출력된 `classifier.weight`와 `classifier.bias`의 MISSING 안내는 새 분류층이 초기화되었다는 뜻이다. 분류층을 실제 데이터로 학습하는 단계가 필요하다.

### 학습 루프의 핵심

```python
optimizer.zero_grad(set_to_none=True)
logits = model(
    input_ids=input_ids,
    attention_mask=attention_mask,
).logits

loss = criterion(logits, labels)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
scheduler.step()
```

검증은 `model.eval()`과 `torch.no_grad()`로 수행한다. 최고 점수를 갱신하면 `copy.deepcopy(model.state_dict())`로 파라미터를 복사하고, 학습 종료 후 다시 불러온다.

| Epoch | Train Loss | Validation Loss | Validation Macro F1 | 소요 시간 |
|---:|---:|---:|---:|---:|
| 1 | 0.9164 | 0.7798 | 0.6402 | 약 18.2분 |
| 2 | 0.6966 | 0.7619 | 0.6552 | 약 14.2분 |

![학습·검증 기록](images/nlp_exam/01_training_history.png)

두 점 사이에서는 검증 성능이 개선되었다. 다만 2 Epoch의 기록만으로 과적합이 없다고 확정하거나, 더 오래 학습하면 반드시 좋아진다고 판단할 수는 없다.

## 7. 최종 비교와 오분류

| 모델 | Accuracy | Macro F1 | Weighted F1 |
|---|---:|---:|---:|
| TF-IDF 20,000 + LR | 0.4756 | 0.4286 | 0.4370 |
| KLUE-BERT | 0.6497 | 0.6476 | 0.6400 |

Accuracy는 전체 정답 비율, Macro F1은 세 클래스의 F1을 같은 비중으로 평균한 값이다. Weighted F1은 각 클래스의 실제 개수에 따라 가중 평균한다. 클래스가 불균형한 문제에서는 전체 정확도뿐 아니라 Macro F1과 클래스별 지표를 함께 봐야 한다.

![모델별 혼동행렬](images/nlp_exam/02_confusion_matrix.png)

| 클래스 | BERT Precision | BERT Recall | BERT F1 |
|---|---:|---:|---:|
| none | 0.63 | 0.88 | 0.73 |
| offensive | 0.62 | 0.49 | 0.55 |
| hate | 0.73 | 0.61 | 0.66 |

전체 471개 중 165개를 오분류했다.

| 실제 → 예측 | 건수 |
|---|---:|
| offensive → none | 75 |
| hate → offensive | 41 |
| offensive → hate | 22 |
| none → offensive | 15 |
| hate → none | 7 |
| none → hate | 5 |

`offensive`를 `none`으로 놓치는 경우가 가장 많다. 원문 확인에서는 외모 평가, 비꼼처럼 표현과 맥락의 해석이 필요한 사례가 보인다. 이는 오류를 살펴본 해석이며, 모든 오분류 원인이 같은 것은 아니다.

전처리 후 문자 길이별 오류율은 20자 이하 `40.4%`, 20~40자 `32.1%`, 40~80자 `30.7%`, 80~200자 `39.6%`다. 양 끝 구간의 오류율이 높지만 구간별 표본 수와 라벨 구성까지 보지 않고 길이를 원인으로 단정하지 않는다.

## 8. 모델 저장과 재사용

```python
MODEL_DIR = PROJECT_DIR / "model" / "kohate_klue_bert"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

model.save_pretrained(MODEL_DIR)
tokenizer.save_pretrained(MODEL_DIR)

loaded_model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR
).to(DEVICE)
loaded_tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
loaded_model.eval()
```

모델뿐 아니라 토크나이저도 함께 저장한다. 재사용할 때도 학습과 같은 전처리, 라벨 순서, 최대 길이를 사용한다. 추론은 최대 배치 크기 32로 나누고, 각 배치에서 가장 큰 Softmax 값과 라벨을 반환한다.

| 저장물 | 내용 |
|---|---|
| model/kohate_klue_bert | 학습한 분류 모델과 토크나이저 |
| model/baseline_tfidf_lr.pkl | TF-IDF 변환기와 LR |
| comparison.csv | 두 모델 비교 |
| ablation.csv | 단계별 실험 비교 |
| personal_predictions.csv | 댓글별 예측 라벨과 최대 Softmax 값 |

최대 Softmax 값은 모델의 확신 정도를 보는 값이지, 보정된 정답 확률이라고 보장할 수는 없다.

## 9. 결과를 해석할 때 남는 한계

개인 검증 파일이 없어 마지막 셀은 `dev.tsv`를 다시 평가했다. 따라서 마지막 검증 점수가 일치하는 것은 독립된 새 데이터에서 재현된 결과가 아니다. 같은 dev를 여러 개선 실험에 반복 사용한 만큼, 최종 일반화 성능은 별도의 미사용 데이터로 확인해야 한다.

또한 기사 제목은 현재 모델의 입력에 없다. 외부 맥락이 필요한 댓글이나 혐오·공격 표현의 경계 사례에는 한계가 있다. 전처리와 토큰 표현을 바꿔 성능이 개선되었지만, 자동 분류 결과를 사람의 판단을 완전히 대체하는 기준으로 사용해서는 안 된다.
