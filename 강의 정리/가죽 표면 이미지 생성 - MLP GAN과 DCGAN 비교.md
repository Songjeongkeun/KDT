# 가죽 표면 이미지 생성: MLP GAN과 DCGAN 비교

MVTec AD의 정상 가죽 이미지로 새로운 표면 이미지를 생성한다. MLP GAN을 기준선으로 학습한 뒤, DCGAN 구조·데이터 증강·학습 안정화 설정을 바꾸어 비교했다. 이상 여부를 판별하는 모델이 아니라 **정상 이미지 생성 실험**이다.

본문의 학습 로그·이미지·수치는 `GAN_test.ipynb`의 저장된 결과다. 모델을 다시 학습하지 않았다.

## 1. 데이터 준비와 정규화

`leather/train/good`의 PNG 245장을 RGB, 64×64로 읽어 사용한다. `LeatherDataset`은 리사이즈한 PIL 이미지를 메모리에 보관하고, `__getitem__()`에서 transform을 적용한다.

```python
base_transform = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(
        (0.5, 0.5, 0.5),
        (0.5, 0.5, 0.5),
    ),
])
train_loader = DataLoader(
    train_dataset,
    batch_size=32,
    shuffle=True,
    num_workers=0,
)
```

`ToTensor()`로 바뀐 `[0, 1]` 값을 `(x - 0.5) / 0.5`로 변환하면 `[-1, 1]` 범위가 된다. 생성자의 마지막 `Tanh` 출력 범위와 맞추기 위한 설정이다. 이미지를 표시하거나 PNG로 저장할 때는 `(x + 1) / 2`로 되돌린다.

![학습에 사용한 정상 가죽 이미지](images/gan_exam/01_real_images.png)

| 설정 | 값 |
|---|---|
| 이미지 | RGB 64×64 |
| 잠재벡터 차원 | 100 |
| 배치 크기 | 32 |
| 실험별 학습 | 100 Epoch |
| 샘플 확인 | 1·50·100 Epoch |
| Optimizer | Adam, betas=(0.5, 0.999) |

## 2. 기준선: 완전연결층 GAN

생성자는 100차원 잡음을 256 → 512 → 1024 → 12,288차원으로 변환하고, `(N, 3, 64, 64)` 이미지로 바꾼다. 판별자는 이미지를 펼쳐 512 → 256 → 1로 변환한다.

```python
# 입력과 출력 형태 확인
z = torch.randn(8, 100, device=DEVICE)
with torch.no_grad():
    fake = G(z)
    logits = D(fake)

print(z.shape)
print(fake.shape)
print(logits.shape)
```

```text
torch.Size([8, 100])
torch.Size([8, 3, 64, 64])
torch.Size([8, 1])
```

판별자의 마지막 값은 확률이 아니라 logit이다. `BCEWithLogitsLoss`에 바로 전달하고, 기록용 `D(x)`와 `D(G(z))`를 볼 때만 Sigmoid를 적용한다.

MLP도 픽셀 사이의 관계를 학습할 수 있지만, 합성곱처럼 주변 픽셀에 같은 필터를 적용하는 구조는 없다. 이 실험에서는 가죽의 국소적인 질감을 얻지 못해 합성곱 구조로 변경했다.

## 3. 판별자와 생성자를 번갈아 학습하기

### 판별자 D 갱신

```python
optimizer_D.zero_grad()

real_logits = D(real)
real_target = torch.full_like(real_logits, real_label)
d_real_loss = criterion(real_logits, real_target)

z = torch.randn(batch_size, LATENT_DIM, device=DEVICE)
fake = G(z)
fake_logits = D(fake.detach())
d_fake_loss = criterion(fake_logits, torch.zeros_like(fake_logits))

d_loss = d_real_loss + d_fake_loss
d_loss.backward()
optimizer_D.step()
```

실제 이미지의 타깃은 기본 `1`, 가짜의 타깃은 `0`이다. `fake.detach()`는 D의 손실에서 G로 기울기가 전달되지 않게 한다.

### 생성자 G 갱신

```python
optimizer_G.zero_grad()

z = torch.randn(batch_size, LATENT_DIM, device=DEVICE)
fake = G(z)
fake_logits_g = D(fake)
g_targets = torch.ones_like(fake_logits_g)

g_loss = criterion(fake_logits_g, g_targets)
g_loss.backward()
optimizer_G.step()
```

가짜를 실제로 판단하도록 타깃을 `1`로 놓는다. 이 단계에는 `detach()`가 없어 D를 거친 기울기가 G까지 전달된다. D의 경사도 계산될 수 있지만 `optimizer_D.step()`은 하지 않으므로 여기서 갱신하는 파라미터는 G다.

`fixed_noise`를 고정하면 Epoch마다 같은 입력이 어떤 이미지로 변하는지 확인할 수 있다. 여러 모델의 마지막 샘플도 같은 잡음으로 비교한다.

## 4. DCGAN 구조로 변경

생성자는 `ConvTranspose2d`로 해상도를 늘리고, 판별자는 `Conv2d`로 줄인다.

| 단계 | 생성자 출력 | 판별자 출력 |
|---|---|---|
| 입력 | 100×1×1 | 3×64×64 |
| 1 | 512×4×4 | 64×32×32 |
| 2 | 256×8×8 | 128×16×16 |
| 3 | 128×16×16 | 256×8×8 |
| 4 | 64×32×32 | 512×4×4 |
| 5 | 3×64×64 | 1×1×1 → (N, 1) |

생성자 구조는 다음과 같다. `ngf`는 기본 채널 수다.

```python
class DCGenerator(nn.Module):
    def __init__(self, latent_dim=100, ngf=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.ConvTranspose2d(latent_dim, ngf * 8, 4, 1, 0, bias=False),
            nn.BatchNorm2d(ngf * 8),
            nn.ReLU(True),
            nn.ConvTranspose2d(ngf * 8, ngf * 4, 4, 2, 1, bias=False),
            nn.BatchNorm2d(ngf * 4),
            nn.ReLU(True),
            nn.ConvTranspose2d(ngf * 4, ngf * 2, 4, 2, 1, bias=False),
            nn.BatchNorm2d(ngf * 2),
            nn.ReLU(True),
            nn.ConvTranspose2d(ngf * 2, ngf, 4, 2, 1, bias=False),
            nn.BatchNorm2d(ngf),
            nn.ReLU(True),
            nn.ConvTranspose2d(ngf, 3, 4, 2, 1, bias=False),
            nn.Tanh(),
        )

    def forward(self, z):
        return self.net(z.view(z.size(0), -1, 1, 1))
```

판별자는 `LeakyReLU`를 사용하고, 출력층에는 Sigmoid를 넣지 않는다. 합성곱 가중치는 평균 0, 표준편차 0.02로 초기화한다.

## 5. 네 실험의 설정

| 실험 | G / D 구조 | 증강 | D의 정규화 | 실제 타깃 | G / D 학습률 |
|---|---|---|---|---:|---|
| Baseline | MLP | 없음 | 해당 없음 | 1.0 | 2e-4 / 2e-4 |
| 실험 1 | DCGAN | 없음 | BatchNorm | 1.0 | 2e-4 / 2e-4 |
| 실험 2 | DCGAN | 좌우·상하 반전, 90도 회전 | BatchNorm | 1.0 | 2e-4 / 2e-4 |
| 실험 3 | DCGAN | 동일 | Spectral Norm, BatchNorm 제외 | 0.9 | 2e-4 / 4e-4 |

### 증강은 데이터를 꺼낼 때 적용

```python
class RandomRotate90:
    def __call__(self, image):
        return image.rotate(90 * random.randint(0, 3))


aug_transform = transforms.Compose([
    transforms.RandomHorizontalFlip(),
    transforms.RandomVerticalFlip(),
    RandomRotate90(),
    transforms.ToTensor(),
    transforms.Normalize((0.5,) * 3, (0.5,) * 3),
])
```

같은 원본도 꺼낼 때마다 다른 방향으로 보일 수 있다. 파일 245장이 더 많은 독립 촬영 이미지로 바뀐다는 뜻은 아니다. 표면 질감은 방향 변환을 적용하기 비교적 자연스럽지만, 모든 제품 이미지에 같은 증강을 적용할 수 있는 것은 아니다.

### 안정화 설정은 함께 바뀐다

실험 3은 판별자에 Spectral Normalization을 적용하고 BatchNorm을 제외했다. 실제 이미지 타깃을 `0.9`로 낮추는 one-sided label smoothing과, D 학습률을 G보다 높이는 TTUR도 함께 적용했다.

따라서 결과가 나빠졌더라도 어느 한 기법만이 원인이라고 분리해 판단할 수 없다. 안정화라는 이름이 붙은 기법이 모든 데이터에서 품질을 개선하는 것도 아니다.

## 6. 이미지와 학습 로그 비교

![같은 잡음으로 만든 모델별 이미지와 실제 이미지](images/gan_exam/02_model_comparison.png)

위에서부터 **Baseline → DCGAN → DCGAN+증강 → 안정화 추가 → 실제 이미지** 순서다.

| 모델 | 100 Epoch 로그의 D Loss / G Loss | D(x) / D(G(z)) | 저장된 샘플 관찰 |
|---|---|---|---|
| Baseline | 1.4014 / 1.3484 | 0.560 / 0.549 | 픽셀 노이즈와 큰 색 변화 |
| 실험 1 | 0.0001 / 9.6442 | 1.000 / 0.000 | 실제와 다른 회색 계열, 샘플 간 변화가 작음 |
| 실험 2 | 0.6826 / 1.6013 | 0.700 / 0.235 | 갈색 표면과 명암·질감 변화 |
| 실험 3 | 1.3864 / 0.7238 | 0.481 / 0.484 | 갈색이지만 비슷한 이미지가 반복됨 |

로그는 해당 Epoch **마지막 미니배치**의 값이다. 뒤의 비교 표에서 사용하는 마지막 10 Epoch 평균과는 다른 집계다. `D(G(z))` 기록은 D 학습 단계의 가짜 출력이며, G를 한 번 갱신한 뒤 같은 입력을 다시 평가한 수치는 아니다.

`D(x)`와 `D(G(z))`가 0.5 부근이라고 좋은 생성기가 되었다고 결론 내릴 수 없다. 실제 샘플과 통계를 함께 봐야 한다. 실험 1의 출력은 D가 강하게 구분하는 상황과, 실험 3의 출력은 샘플 다양성이 줄어든 현상과 함께 나타난다. 이 기록만으로 D 과적합이나 mode collapse의 정확한 원인까지 확정하지는 않는다.

## 7. 정량 지표와 최종 모델 선정

통계는 `[-1, 1]`로 정규화된 이미지에서 계산한다. 생성 샘플은 같은 고정 잡음의 마지막 Epoch 32장을 사용했다.

| 지표 | 실제 | Baseline | 실험 1 | 실험 2 | 실험 3 |
|---|---:|---:|---:|---:|---:|
| 인접 픽셀 절대 차이 | 0.018 | 0.222 | 0.164 | **0.021** | 0.027 |
| 포화 비율(%) | 0.00 | 9.19 | 0.00 | **0.00** | 0.00 |
| 이미지별 평균값의 표준편차 | 0.016 | 0.244 | 0.001 | **0.036** | 0.004 |
| 실제 평균값 범위 이탈 | 0/32 | 23/32 | 32/32 | **0/32** | 0/32 |
| 이미지 쌍 평균 L2 거리 | 3.81 | 47.84 | 1.41 | **8.47** | 1.40 |
| 학습 이미지 최근접 거리 | 2.73 | 31.84 | 39.85 | **5.78** | 8.08 |

| 지표 | 확인하려는 점 | 해석상 주의점 |
|---|---|---|
| 인접 픽셀 차이 | 급격한 픽셀 노이즈 여부 | 작다고 무조건 좋은 질감은 아님 |
| 포화 비율 | 절댓값 0.95 초과 픽셀의 비율 | 색 분포에 따라 달라짐 |
| 샘플 평균값 편차 | 이미지별 전체 밝기·색 변화 | RGB 전체 평균으로, 엄밀한 지각 밝기는 아님 |
| 쌍별 L2 거리 | 생성 이미지 간 변화 | 랜덤 노이즈도 높게 나오므로 높을수록 좋지 않음 |
| 학습 최근접 거리 | 학습 이미지와의 픽셀 공간 차이 | 지각적 유사도나 복제 여부를 완전히 판정하지 못함 |

실제 이미지 행의 최근접 거리는 자기 자신을 제외한 전체 245장의 이웃을 기준으로 계산한다. 다른 실제 통계는 앞 32장을 사용한다.

실험 2는 이미지의 색·국소 변화와 통계를 함께 고려해 최종 모델로 선택했다. 하지만 쌍별 거리 `8.47`은 실제 `3.81`보다 크다. 모든 지표가 실제와 같아진 것은 아니다. FID·KID나 별도 검증 이미지 기반 평가는 구현하지 않아 이 표를 표준적인 생성 품질 점수로 해석하지 않는다.

## 8. 생성자 저장 후 새로운 이미지 만들기

```python
torch.save({
    "config": {
        "arch": "dcgan",
        "augment": True,
        "latent_dim": LATENT_DIM,
        "image_size": IMAGE_SIZE,
        "epochs": EPOCHS,
    },
    "G": G2.state_dict(),
}, FINAL_PATH)

ckpt = torch.load(FINAL_PATH, map_location=DEVICE)
G_final = DCGenerator(LATENT_DIM).to(DEVICE)
G_final.load_state_dict(ckpt["G"])
G_final.eval()

torch.manual_seed(SEED)
z = torch.randn(64, LATENT_DIM, device=DEVICE)
with torch.no_grad():
    gen_images = G_final(z).cpu()

for i, img in enumerate(gen_images):
    save_image((img + 1) / 2, GEN_DIR / f"leather_{i+1:03d}.png")
```

`FINAL_PATH`는 `outputs/models/final_generator.pth`, `GEN_DIR`는 `outputs/generated`다. 생성만 할 때는 판별자가 필요하지 않다. 저장한 설정에 맞는 생성자 구조를 다시 만들고 가중치를 불러온다. 학습 중 BatchNorm을 사용했으므로 추론 전 `eval()`도 필요하다.

![최종 생성자로 만든 64장](images/gan_exam/03_final_generated.png)

노트북의 저장 결과는 이미지 64장이다. 폴더의 PNG 개수를 세는 출력은 기존 파일까지 포함하므로, 새로운 실행에서 파일 수가 그대로 64인지 확인할 때는 폴더 상태도 살펴봐야 한다.

## 9. 학습 이미지와 가장 가까운 샘플 비교

```python
dist = torch.cdist(gen_images.flatten(1), real_all.flatten(1))
gen_nn, nn_idx = dist.min(dim=1)

rr = torch.cdist(real_all.flatten(1), real_all.flatten(1))
rr.fill_diagonal_(float("inf"))
real_nn = rr.min(dim=1).values
```

```text
생성 → 학습 최근접 거리: 평균 5.29, 최소 2.83
학습 → 학습 최근접 거리: 평균 2.73, 최소 2.16
```

![생성 이미지와 가장 가까운 학습 이미지](images/gan_exam/04_nearest_training.png)

윗줄은 생성 이미지, 아랫줄은 각 생성 이미지와 픽셀 L2 거리가 가장 가까운 학습 이미지다. 자기 자신과 비교하면 거리가 0이므로 실제 이미지끼리 비교할 때는 대각선을 무한대로 바꿔 제외한다.

이 결과는 완전히 동일한 픽셀 복제가 있는지 살펴보는 보조 자료다. 평균 거리가 더 크다는 이유만으로 학습 이미지를 기억하지 않았다고 보장하지 않는다. 더 높은 해상도, 독립 데이터, 여러 시드와 반복 실험을 통한 확인은 별도로 필요하다.
