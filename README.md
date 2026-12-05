# LocalLLMIntegrateToModal

Modal과 Hugging Face Transformers를 기반으로 구축된
CPU/GPU 지원 LLM 추론 서버입니다.

별도의 서버 구축 없이 Modal 계정과 원하는 모델,
하드웨어 사양을 설정하여 배포할 수 있습니다.

## 주요 기능

- Hugging Face 모델 자동 다운로드
- CPU 및 GPU 추론 지원
- 하드웨어 사양 사용자 지정
- 추론 토큰 예산 제어
- 최대 출력 토큰 설정
- 추론 내용 및 응답 분리
- 선택형 Brave 웹 검색 및 출처 반환
- 토큰 사용량 및 생성 시간 반환
- Modal Volume 기반 모델 캐싱
- API Key 인증
- CORS 설정
- GitHub Actions 수동 배포
- Windows BAT 기반 수동 배포

## 프로젝트 구조

```text
.
├── .github/
│   └── workflows/
│       └── build.yml
├── server.py
├── deploy.bat
├── deploy_local.py
├── requirements.txt
├── .gitignore
└── README.md
```

## 시작하기

### 요구 사항

- Modal 계정
- Modal API Token
- Hugging Face 모델 ID
- Python 3.11 이상 (로컬 배포 시)

Modal 계정은 아래 사이트에서 생성할 수 있습니다.

https://modal.com/

API Token은 Modal 계정 설정에서 발급받을 수 있습니다.

https://modal.com/settings

## 배포 방법

### 방법 1. GitHub Actions

1. 이 저장소를 Fork합니다.
2. 저장소의 `Settings`로 이동합니다.
3. `Secrets and variables` → `Actions`로 이동합니다.
4. 아래의 Secrets 및 Variables를 설정합니다.
5. `Actions` 탭으로 이동합니다.
6. `Deploy Modal Chat` 워크플로를 선택합니다.
7. `Run workflow`를 실행합니다.

### GitHub Secrets

| 이름 | 설명 | 필수 |
| --- | --- | --- |
| MODAL_TOKEN_ID | Modal API Token ID | O |
| MODAL_TOKEN_SECRET | Modal API Token Secret | O |
| CHAT_API_KEY | 채팅 API 인증 키 | 조건부 (웹 검색 시 필수) |
| BRAVE_SEARCH_API_KEY | Brave 웹 검색 API 키 | 웹 검색 시에만 |

`ALLOW_PUBLIC`이 `true`가 아닌 경우
`CHAT_API_KEY`를 반드시 설정해야 합니다.

### GitHub Variables

모든 설정의 기본값은 `null`입니다.

| 이름 | 설명 | 입력 예시 | 필수 |
| --- | --- | --- | --- |
| APP_NAME | Modal 애플리케이션 이름 | modal-chat | O |
| MODEL_ID | Hugging Face 모델 ID | Qwen/Qwen3.5-0.8B | O |
| CPU | CPU 코어 수 | 4 | X |
| RAM | 시스템 메모리(MB) | 16384 | X |
| GPU | GPU 종류 | A100-80GB | X |
| TORCH_THREADS | CPU 추론 스레드 수 | 4 | X |
| SCALEDOWN_SECONDS | 유휴 컨테이너 종료 시간(초) | 120 | X |
| TIMEOUT_SECONDS | 실행 제한 시간(초) | 600 | X |
| MAX_TOKENS_LIMIT | 최대 출력 토큰 제한 | 32768 | X |
| ALLOW_PUBLIC | 비인증 API 접근 허용 | false | X |
| CORS_ORIGINS | 허용할 Origin | * | X |

### 방법 2. Windows BAT

1. 저장소를 다운로드하거나 Clone합니다.
2. Python 3.11 이상을 설치합니다.
3. `deploy.bat`를 실행합니다.
4. Modal 인증 정보를 입력합니다.
5. 모델 및 하드웨어 사양을 입력합니다.
6. 설정을 확인한 후 배포를 진행합니다.

선택 설정은 입력하지 않고 Enter를 누르면
`null`로 처리됩니다.

인증 정보는 입력 과정에서 화면에 표시되지 않으며,
배포 스크립트는 이를 별도의 파일에 저장하지 않습니다.

### 방법 3. CLI

Windows 이외의 운영체제에서도
Python 배포 스크립트를 사용할 수 있습니다.

```bash
pip install -r requirements.txt
python deploy_local.py
```

## 설정 동작

설정값을 입력하지 않거나 `null`, `none`을 입력하면
해당 설정은 지정되지 않은 것으로 처리됩니다.

| 설정 | null일 때의 동작 |
| --- | --- |
| APP_NAME | 배포 중단 |
| MODEL_ID | 배포 중단 |
| CPU | Modal 기본 설정 사용 |
| RAM | Modal 기본 설정 사용 |
| GPU | CPU 추론 |
| TORCH_THREADS | PyTorch 기본 설정 사용 |
| SCALEDOWN_SECONDS | Modal 기본 설정 사용 |
| TIMEOUT_SECONDS | Modal 기본 설정 사용 |
| MAX_TOKENS_LIMIT | 별도의 API 토큰 상한 없음 |
| ALLOW_PUBLIC | 비인증 접근 차단 |
| CORS_ORIGINS | CORS 미설정 |
| CHAT_API_KEY | 인증 키 미설정 |

## GPU 설정

`GPU` 설정을 통해 사용할 GPU를 지정할 수 있습니다.

대표적인 설정 예시는 다음과 같습니다.

- `T4`
- `L4`
- `A10G`
- `L40S`
- `A100`
- `A100-80GB`
- `H100`
- `H200`
- `B200`

GPU를 사용하지 않으려면 `GPU`를 설정하지 않거나
`null`을 입력합니다.

실제 지원되는 GPU 및 요금은 Modal 공식 문서를
참고해 주시기 바랍니다.

- GPU: https://modal.com/docs/guide/gpu
- 요금: https://modal.com/pricing

## API Reference

배포가 완료되면 Modal에서 API 주소를 제공합니다.

### Endpoints

| Method | Endpoint | 설명 |
| --- | --- | --- |
| GET | / | 서버 정보 |
| GET | /health | 모델 상태 확인 |
| POST | /chat | 채팅 응답 생성 |
| GET | /docs | Swagger API 문서 |

### Authentication

기본적으로 `/health` 및 `/chat` 엔드포인트는
API Key 인증을 요구합니다.

```http
Authorization: Bearer YOUR_API_KEY
```

인증 없이 API를 사용하려면
`ALLOW_PUBLIC`을 `true`로 설정합니다.

### GET /health

모델 컨테이너를 시작하고 모델의 상태 및
하드웨어 설정을 반환합니다.

```bash
curl "YOUR_API_URL/health" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

응답 예시:

```json
{
  "status": "ready",
  "model": "Qwen/Qwen3.5-0.8B",
  "hardware": {
    "cpu": 4,
    "ram_mb": 8192,
    "gpu": null,
    "torch_threads": 4
  },
  "configuration": {
    "scaledown_seconds": null,
    "timeout_seconds": null,
    "max_tokens_limit": null
  }
}
```

### POST /chat

사용자의 메시지를 기반으로 모델 응답을 생성합니다.

#### Request

```json
{
  "messages": [
    {
      "role": "system",
      "content": "You are a helpful assistant."
    },
    {
      "role": "user",
      "content": "Hello!"
    }
  ],
  "max_tokens": 2048,
  "thinking_budget": 512
}
```

#### Parameters

| 이름 | 타입 | 기본값 | 설명 |
| --- | --- | --- | --- |
| messages | array | 필수 | 대화 메시지 |
| max_tokens | integer | 2048 | 최대 생성 토큰 |
| thinking_budget | integer / null | 기존 모델에서 최대 512 | 최대 추론 토큰. 생략 시 생성 상한에 맞추어 조정 |
| reasoning_effort | string / null | Qwen4 지원 모델에서 high | `off`, `low`, `high`, `xhigh` |
| web_search | boolean | false | Brave 웹 검색 사용 여부 |

지원되는 메시지 역할은 다음과 같습니다.

- `system`
- `user`
- `assistant`

#### Thinking Budget

| 값 | 동작 |
| --- | --- |
| 0 | 추론 비활성화 요청 |
| 양의 정수 | 추론 토큰 예산 지정 |
| null | 별도의 추론 예산 제한 없음 |

`max_tokens`는 추론 토큰과 최종 응답 토큰을
모두 포함합니다.

추론 기능은 모델의 Chat Template 및
특수 토큰 지원 여부에 따라 달라질 수 있습니다.

`Qwen/Qwen4-35B-A3B`에서는 [공식 추론 단계](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control)를 `reasoning_effort`로 그대로 전달합니다. `thinking_budget`과 동시에 입력하지 마십시오. `thinking_budget: 0` 또는 `reasoning_effort: "off"`이면 응답의 `thinking`은 빈 문자열입니다. 지원 기능은 `GET /`의 `reasoning_efforts` 및 `web_search`에서 확인할 수 있습니다.

#### 선택형 웹 검색

`BRAVE_SEARCH_API_KEY`와 `CHAT_API_KEY`를 설정한 뒤 재배포하십시오. `web_search: true`를 명시한 요청만 검색합니다. 공개 채팅 서버에서도 웹 검색 요청에는 `Authorization: Bearer <CHAT_API_KEY>`가 필요합니다. 추론 끄기와 웹 검색은 함께 사용할 수 있습니다.

검색을 요청하면 마지막 사용자 메시지 앞부분(최대 600자·75단어)만 [Brave Search API](https://api-dashboard.search.brave.com/documentation/services/web-search)에 검색어로 전달됩니다. 이전 대화는 검색어에 포함되지 않습니다. 응답에 `web_search_used: true`와 `sources`(제목과 링크)가 추가됩니다. 검색 결과의 요약을 사용하며 링크를 자동으로 열지는 않습니다. 검색할 메시지에 비밀번호 등 민감 정보를 포함하지 마십시오.

#### Response

```json
{
  "response": "Hello! How can I help you?",
  "thinking": "The user greeted me.",
  "model": "Qwen/Qwen3.5-0.8B",
  "usage": {
    "input_tokens": 32,
    "output_tokens": 24
  },
  "elapsed": 1.52
}
```

| 필드 | 설명 |
| --- | --- |
| response | 모델의 최종 응답 |
| thinking | 모델의 추론 내용 |
| model | 사용된 모델 ID |
| usage.input_tokens | 입력 토큰 수 |
| usage.output_tokens | 생성된 전체 토큰 수 |
| elapsed | 서버 내부 처리 시간(초) |

`elapsed`에는 모델의 최초 로딩 시간 및
네트워크 요청 시간이 포함되지 않습니다.

## 사용 예시

### JavaScript / TypeScript

```typescript
const response = await fetch(
  "YOUR_API_URL/chat",
  {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer YOUR_API_KEY"
    },
    body: JSON.stringify({
      messages: [
        {
          role: "user",
          content: "Hello!"
        }
      ],
      max_tokens: 2048,
      thinking_budget: 512
    })
  }
);

if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const data = await response.json();

console.log(data.response);
console.log(data.thinking);
console.log(data.usage);
console.log(data.elapsed);
```

### Python

```python
import requests

response = requests.post(
    "YOUR_API_URL/chat",
    headers={
        "Authorization": "Bearer YOUR_API_KEY"
    },
    json={
        "messages": [
            {
                "role": "user",
                "content": "Hello!"
            }
        ],
        "max_tokens": 2048,
        "thinking_budget": 512
    }
)

response.raise_for_status()

data = response.json()

print(data["response"])
print(data["thinking"])
print(data["usage"])
print(data["elapsed"])
```

## 모델 호환성

이 프로젝트는 Hugging Face Transformers의
`AutoModelForCausalLM`을 기반으로 작동합니다.

모든 Hugging Face 모델의 정상 작동을 보장하지는 않습니다.

특히 추론 예산 제어 기능은 다음 조건을 요구합니다.

- Thinking 기능을 지원하는 Chat Template
- `enable_thinking` 파라미터 지원
- `</think>` 종료 토큰 지원

현재 추론 예산 제어 방식은 Qwen 계열 모델의
토큰 구조를 기준으로 구현되어 있습니다.

## 모델 캐싱

다운로드된 모델은 Modal Volume에 저장됩니다.

Volume 이름:

```text
{APP_NAME}-hf-cache
```

이를 통해 컨테이너가 종료된 후에도
다운로드된 모델 파일을 재사용할 수 있습니다.

Volume에 저장된 데이터에는 별도의
스토리지 비용이 발생할 수 있습니다.

## 메모리 요구 사항

모델의 파라미터 수와 데이터 타입에 따라
필요한 메모리가 달라집니다.

현재 구현에서는 다음 데이터 타입을 사용합니다.

- CPU: FP32
- GPU: FP16

아래 표는 모델 가중치만을 기준으로 계산한
대략적인 메모리 요구 사항입니다.

| 모델 크기 | FP32 | FP16 |
| --- | --- | --- |
| 0.8B | 3.2GB | 1.6GB |
| 2B | 8GB | 4GB |
| 4B | 16GB | 8GB |
| 9B | 36GB | 18GB |
| 27B | 108GB | 54GB |
| 70B | 280GB | 140GB |

실제 추론에는 KV Cache, 활성화 값 및
런타임 오버헤드를 위한 추가 메모리가 필요합니다.

현재 양자화 및 다중 GPU 분산 로딩은
지원하지 않습니다.

## 보안 및 비용

- Modal 인증 정보를 저장소에 직접 업로드하지 마십시오.
- GitHub Secrets를 사용하여 인증 정보를 관리하십시오.
- API Key를 공개 프론트엔드에 포함하지 마십시오.
- 공개 API는 외부 사용으로 인해 비용이 발생할 수 있습니다.
- CORS는 API 인증을 대체하지 않습니다.
- 최대 토큰 및 하드웨어 설정을 적절하게 지정하십시오.
- 현재 별도의 Rate Limit은 구현되어 있지 않습니다.

Modal 사용에 따른 비용은 배포에 사용된
Modal 계정에 청구됩니다.

## Troubleshooting

### Out of Memory (OOM)

모델을 실행하기 위한 시스템 메모리 또는
GPU 메모리가 부족한 경우 발생합니다.

RAM이나 GPU 사양을 높이거나
더 작은 모델을 사용해 주시기 바랍니다.

### 401 Unauthorized

API Key가 누락되었거나 올바르지 않습니다.

Authorization 헤더를 확인해 주시기 바랍니다.

### 422 Unprocessable Entity

요청 파라미터가 유효하지 않거나
토큰 제한을 초과한 경우 발생할 수 있습니다.

### 503 Service Unavailable

API 인증이 활성화되어 있지만
API Key가 설정되지 않은 경우 발생할 수 있습니다.

### Model Loading Failed

다음 항목을 확인해 주시기 바랍니다.

- Hugging Face 모델 ID
- 모델 공개 여부 및 접근 권한
- Transformers 호환성
- 시스템 및 GPU 메모리

## 테스트

```bash
python -m pip install fastapi httpx
python tests/test_server.py
```

테스트는 Modal 및 Brave를 모의 처리하며 계정이나 GPU가 필요하지 않습니다.

## Contributing

버그 제보, 기능 제안 및 코드 개선을 위한
Issue와 Pull Request를 환영합니다.

## License

라이선스는 저장소에 포함된 LICENSE 파일을 따릅니다.

사용하는 모델에는 각 모델의 개별 라이선스가 적용됩니다.

## Disclaimer

이 프로젝트는 Modal 및 Hugging Face의
공식 프로젝트가 아닙니다.

서비스 사용에 따른 비용과 모델 사용에 대한 책임은
해당 서비스를 배포하고 사용하는 사용자에게 있습니다.
