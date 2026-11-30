
import os
import time
import hmac
import modal

# ==========================================
# Environment Configuration
# ==========================================

def env(name, converter=str):
    value = os.getenv(name)

    if value is None:
        return None

    value = value.strip()

    if value.lower() in ("", "null", "none"):
        return None

    return converter(value)


def parse_bool(value):
    if value.lower() == "true":
        return True

    if value.lower() == "false":
        return False

    raise ValueError("Boolean values must be true or false.")


APP_NAME = env("APP_NAME")
MODEL_ID = env("MODEL_ID")

CPU = env("CPU", float)
RAM = env("RAM", int)
GPU = env("GPU")

TORCH_THREADS = env("TORCH_THREADS", int)

SCALEDOWN_SECONDS = env("SCALEDOWN_SECONDS", int)
TIMEOUT_SECONDS = env("TIMEOUT_SECONDS", int)

MAX_TOKENS_LIMIT = env("MAX_TOKENS_LIMIT", int)

CHAT_API_KEY = env("CHAT_API_KEY")
ALLOW_PUBLIC = env("ALLOW_PUBLIC", parse_bool)
CORS_ORIGINS = env("CORS_ORIGINS")

if GPU and GPU.lower() == "cpu":
    GPU = None

# ==========================================
# Configuration Validation
# ==========================================

if APP_NAME is None:
    raise ValueError("APP_NAME을 설정해 주세요.")

if MODEL_ID is None:
    raise ValueError("MODEL_ID를 설정해 주세요.")

for name, value in {
    "CPU": CPU,
    "RAM": RAM,
    "TORCH_THREADS": TORCH_THREADS,
    "TIMEOUT_SECONDS": TIMEOUT_SECONDS,
    "MAX_TOKENS_LIMIT": MAX_TOKENS_LIMIT
}.items():
    if value is not None and value <= 0:
        raise ValueError(f"{name}은 0보다 커야 합니다.")

if SCALEDOWN_SECONDS is not None and SCALEDOWN_SECONDS < 0:
    raise ValueError("SCALEDOWN_SECONDS는 음수일 수 없습니다.")

# ==========================================
# Modal Setup
# ==========================================

app = modal.App(APP_NAME)

cache = modal.Volume.from_name(
    f"{APP_NAME}-hf-cache",
    create_if_missing=True
)

runtime_env = {
    "HF_HOME": "/cache",
    "APP_NAME": APP_NAME,
    "MODEL_ID": MODEL_ID,
    "CPU": CPU,
    "RAM": RAM,
    "GPU": GPU,
    "TORCH_THREADS": TORCH_THREADS,
    "SCALEDOWN_SECONDS": SCALEDOWN_SECONDS,
    "TIMEOUT_SECONDS": TIMEOUT_SECONDS,
    "MAX_TOKENS_LIMIT": MAX_TOKENS_LIMIT,
    "ALLOW_PUBLIC": (
        str(ALLOW_PUBLIC).lower()
        if ALLOW_PUBLIC is not None
        else None
    ),
    "CORS_ORIGINS": CORS_ORIGINS
}

runtime_env = {
    key: str(value)
    for key, value in runtime_env.items()
    if value is not None
}

image = (
    modal.Image.debian_slim(
        python_version="3.11"
    )
    .pip_install(
        "torch",
        "transformers>=5.2.0",
        "accelerate",
        "fastapi[standard]"
    )
    .env(runtime_env)
)

# ==========================================
# Modal Resource Configuration
# ==========================================

model_options = {
    "image": image,
    "volumes": {
        "/cache": cache
    }
}

optional_resources = {
    "cpu": CPU,
    "memory": RAM,
    "gpu": GPU,
    "scaledown_window": SCALEDOWN_SECONDS,
    "timeout": TIMEOUT_SECONDS
}

model_options.update({
    key: value
    for key, value in optional_resources.items()
    if value is not None
})

api_options = {
    "image": image
}

if TIMEOUT_SECONDS is not None:
    api_options["timeout"] = TIMEOUT_SECONDS

if CHAT_API_KEY is not None:
    api_options["secrets"] = [
        modal.Secret.from_dict({
            "CHAT_API_KEY": CHAT_API_KEY
        })
    ]

# ==========================================
# Model
# ==========================================

@app.cls(**model_options)
class Model:

    @modal.enter()
    def load(self):
        import torch
        from transformers import (
            AutoTokenizer,
            AutoModelForCausalLM
        )

        self.device = (
            "cuda" if GPU is not None else "cpu"
        )

        if self.device == "cpu":
            if TORCH_THREADS is not None:
                torch.set_num_threads(TORCH_THREADS)

        print(f"모델을 불러오는 중입니다: {MODEL_ID}")
        print(f"실행 장치: {self.device}")

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_ID
        )

        if self.device == "cuda":
            self.model = (
                AutoModelForCausalLM.from_pretrained(
                    MODEL_ID,
                    dtype=torch.float16,
                    device_map={"": "cuda:0"},
                    low_cpu_mem_usage=True
                )
            )
        else:
            self.model = (
                AutoModelForCausalLM.from_pretrained(
                    MODEL_ID,
                    dtype=torch.float32,
                    low_cpu_mem_usage=True
                )
            )

        self.model.eval()

        cache.commit()

        print("모델 로딩이 완료되었습니다.")

    # ======================================
    # Health
    # ======================================

    @modal.method()
    def health(self):
        return {
            "status": "ready",
            "model": MODEL_ID,
            "hardware": {
                "cpu": CPU,
                "ram_mb": RAM,
                "gpu": GPU,
                "torch_threads": TORCH_THREADS
            },
            "configuration": {
                "scaledown_seconds": SCALEDOWN_SECONDS,
                "timeout_seconds": TIMEOUT_SECONDS,
                "max_tokens_limit": MAX_TOKENS_LIMIT
            }
        }

    # ======================================
    # Chat Generation
    # ======================================

    @modal.method()
    def generate(
        self,
        messages,
        max_tokens=2048,
        thinking_budget=512
    ):
        import torch
        from transformers import (
            LogitsProcessor,
            LogitsProcessorList
        )

        start = time.perf_counter()

        tokenizer = self.tokenizer
        thinking = thinking_budget != 0

        inputs = tokenizer.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=thinking,
            return_tensors="pt",
            return_dict=True
        ).to(self.device)

        prompt_length = inputs["input_ids"].shape[-1]

        # ==================================
        # Context Validation
        # ==================================

        context_limit = getattr(
            self.model.config,
            "max_position_embeddings",
            None
        )

        if (
            context_limit is not None
            and prompt_length + max_tokens > context_limit
        ):
            raise ValueError(
                "요청이 모델의 최대 컨텍스트 길이를 초과합니다."
            )

        # ==================================
        # Thinking Budget Controller
        # ==================================

        processors = LogitsProcessorList()

        if thinking and thinking_budget is not None:

            end_think_id = tokenizer.convert_tokens_to_ids(
                "</think>"
            )

            if (
                end_think_id is None
                or end_think_id == tokenizer.unk_token_id
                or tokenizer.convert_ids_to_tokens(
                    end_think_id
                ) != "</think>"
            ):
                raise RuntimeError(
                    "추론 종료 토큰을 찾을 수 없습니다."
                )

            class ThinkingBudgetProcessor(LogitsProcessor):

                def __call__(self, input_ids, scores):

                    generated = input_ids[0][prompt_length:]

                    if (generated == end_think_id).any():
                        return scores

                    if len(generated) >= thinking_budget:
                        scores[:] = float("-inf")
                        scores[:, end_think_id] = 0.0

                    return scores

            processors.append(
                ThinkingBudgetProcessor()
            )

        # ==================================
        # Generation
        # ==================================

        generation_kwargs = {
            "max_new_tokens": max_tokens,
            "do_sample": True,
            "temperature": 0.7,
            "top_p": 0.9,
            "pad_token_id": tokenizer.eos_token_id
        }

        if len(processors) > 0:
            generation_kwargs["logits_processor"] = (
                processors
            )

        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                **generation_kwargs
            )

        # ==================================
        # Decode Response
        # ==================================

        generated_tokens = output[0][prompt_length:]

        full_response = tokenizer.decode(
            generated_tokens,
            skip_special_tokens=False
        )

        thinking_text = ""
        response_text = full_response

        if "</think>" in full_response:
            thinking_text, response_text = (
                full_response.split("</think>", 1)
            )

            thinking_text = thinking_text.replace(
                "<think>", ""
            ).strip()

        elif thinking:
            thinking_text = full_response.replace(
                "<think>", ""
            ).strip()

            response_text = ""

        def clean(text):
            for token in tokenizer.all_special_tokens:
                text = text.replace(token, "")

            return text.strip()

        thinking_text = clean(thinking_text)
        response_text = clean(response_text)

        return {
            "response": response_text,
            "thinking": thinking_text,
            "model": MODEL_ID,
            "usage": {
                "input_tokens": prompt_length,
                "output_tokens": len(generated_tokens)
            },
            "elapsed": round(
                time.perf_counter() - start, 2
            )
        }

# ==========================================
# FastAPI
# ==========================================

@app.function(**api_options)
@modal.asgi_app()
def api():

    from fastapi import (
        FastAPI,
        HTTPException,
        Header,
        Depends
    )

    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    from typing import Literal

    web = FastAPI(
        title="Modal Chat API",
        version="4.0.0"
    )

    api_key = env("CHAT_API_KEY")

    if CORS_ORIGINS is not None:

        origins = [
            origin.strip()
            for origin in CORS_ORIGINS.split(",")
            if origin.strip()
        ]

        web.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"]
        )

    # ======================================
    # Authentication
    # ======================================

    def authenticate(
        authorization: str | None = Header(default=None)
    ):

        if ALLOW_PUBLIC is True:
            return

        if api_key is None:
            raise HTTPException(
                status_code=503,
                detail="API 인증 키가 설정되지 않았습니다."
            )

        if authorization is None:
            raise HTTPException(
                status_code=401,
                detail="인증 정보가 필요합니다."
            )

        expected = f"Bearer {api_key}"

        if not hmac.compare_digest(
            authorization.encode("utf-8"),
            expected.encode("utf-8")
        ):
            raise HTTPException(
                status_code=401,
                detail="유효하지 않은 API 키입니다."
            )

    # ======================================
    # Request Models
    # ======================================

    class Message(BaseModel):

        role: Literal[
            "system",
            "user",
            "assistant"
        ]

        content: str

    class ChatRequest(BaseModel):

        messages: list[Message] = Field(
            min_length=1
        )

        max_tokens: int = Field(
            default=2048,
            ge=1,
            le=MAX_TOKENS_LIMIT
        )

        thinking_budget: int | None = Field(
            default=512,
            ge=0,
            le=MAX_TOKENS_LIMIT
        )

    # ======================================
    # Routes
    # ======================================

    @web.get("/")
    def root():

        return {
            "status": "online",
            "service": APP_NAME,
            "model": MODEL_ID,
            "endpoints": {
                "health": "/health",
                "chat": "/chat",
                "docs": "/docs"
            }
        }

    @web.get(
        "/health",
        dependencies=[Depends(authenticate)]
    )
    def health():

        return Model().health.remote()

    @web.post(
        "/chat",
        dependencies=[Depends(authenticate)]
    )
    def chat(req: ChatRequest):

        if (
            MAX_TOKENS_LIMIT is not None
            and req.max_tokens > MAX_TOKENS_LIMIT
        ):
            raise HTTPException(
                status_code=422,
                detail="최대 토큰 제한을 초과했습니다."
            )

        if (
            req.thinking_budget is not None
            and req.thinking_budget > 0
            and req.thinking_budget + 1 >= req.max_tokens
        ):
            raise HTTPException(
                status_code=422,
                detail="추론 예산은 최대 출력 토큰보다 작아야 합니다."
            )

        try:
            return Model().generate.remote(
                messages=[
                    m.model_dump()
                    for m in req.messages
                ],
                max_tokens=req.max_tokens,
                thinking_budget=req.thinking_budget
            )

        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail=str(error)
            )

    return web
