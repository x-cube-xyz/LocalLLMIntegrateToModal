
import os
import sys
import getpass
import subprocess
from pathlib import Path

# ==========================================
# Input Helpers
# ==========================================

def ask(
    name,
    required=False,
    secret=False
):

    while True:

        prompt = f"{name}: "

        if secret:
            value = getpass.getpass(prompt)
        else:
            value = input(prompt)

        value = value.strip()

        if value.lower() in ("", "null", "none"):

            if required:
                print("필수 입력 항목입니다.")
                continue

            return None

        return value


def ask_bool(name):

    while True:

        value = ask(name)

        if value is None:
            return None

        value = value.lower()

        if value in ("true", "false"):
            return value

        print("true, false 또는 null을 입력해 주세요.")


def ask_number(name, converter=int, minimum=1):

    while True:

        value = ask(name)

        if value is None:
            return None

        try:
            number = converter(value)

            if number < minimum:
                raise ValueError()

            return str(number)

        except ValueError:
            print("유효한 숫자를 입력해 주세요.")

# ==========================================
# Authentication
# ==========================================

print()
print("==========================================")
print("Modal 계정 인증")
print("==========================================")
print()

config = {}

config["MODAL_TOKEN_ID"] = ask(
    "MODAL_TOKEN_ID",
    required=True,
    secret=True
)

config["MODAL_TOKEN_SECRET"] = ask(
    "MODAL_TOKEN_SECRET",
    required=True,
    secret=True
)

# ==========================================
# Model Configuration
# ==========================================

print()
print("==========================================")
print("모델 설정")
print("==========================================")
print()

config["APP_NAME"] = ask(
    "APP_NAME",
    required=True
)

config["MODEL_ID"] = ask(
    "MODEL_ID",
    required=True
)

# ==========================================
# Hardware Configuration
# ==========================================

print()
print("==========================================")
print("하드웨어 설정")
print("미입력 시 null로 처리됩니다.")
print("==========================================")
print()

config["CPU"] = ask_number(
    "CPU",
    converter=float,
    minimum=0.001
)

config["RAM"] = ask_number("RAM (MB)")

config["GPU"] = ask("GPU")

config["TORCH_THREADS"] = ask_number(
    "TORCH_THREADS"
)

# ==========================================
# Runtime Configuration
# ==========================================

print()
print("==========================================")
print("런타임 설정")
print("==========================================")
print()

config["SCALEDOWN_SECONDS"] = ask_number(
    "SCALEDOWN_SECONDS",
    minimum=0
)

config["TIMEOUT_SECONDS"] = ask_number(
    "TIMEOUT_SECONDS"
)

# ==========================================
# API Configuration
# ==========================================

print()
print("==========================================")
print("API 설정")
print("==========================================")
print()

config["MAX_TOKENS_LIMIT"] = ask_number(
    "MAX_TOKENS_LIMIT"
)

config["ALLOW_PUBLIC"] = ask_bool(
    "ALLOW_PUBLIC (true/false)"
)

config["CHAT_API_KEY"] = ask(
    "CHAT_API_KEY",
    required=config["ALLOW_PUBLIC"] != "true",
    secret=True
)

config["BRAVE_SEARCH_API_KEY"] = ask(
    "BRAVE_SEARCH_API_KEY (웹 검색 사용 시에만)",
    secret=True
)

if config["BRAVE_SEARCH_API_KEY"] and not config["CHAT_API_KEY"]:
    raise SystemExit("웹 검색을 사용하려면 CHAT_API_KEY도 설정해야 합니다.")

config["CORS_ORIGINS"] = ask(
    "CORS_ORIGINS"
)

# ==========================================
# Configuration Summary
# ==========================================

print()
print("==========================================")
print("배포 설정 확인")
print("==========================================")
print()

secret_keys = {
    "MODAL_TOKEN_ID",
    "MODAL_TOKEN_SECRET",
    "CHAT_API_KEY",
    "BRAVE_SEARCH_API_KEY"
}

for key, value in config.items():

    if key in secret_keys:
        display = "********" if value else "null"
    else:
        display = value if value is not None else "null"

    print(f"{key}: {display}")

print()

if config["ALLOW_PUBLIC"] == "true":
    print("경고: 인증 없이 API에 접근할 수 있습니다.")
    print("외부 사용으로 인해 비용이 발생할 수 있습니다.")

confirm = input("배포하시겠습니까? (y/N): ")

if confirm.lower() != "y":
    print("배포가 취소되었습니다.")
    sys.exit(0)

# ==========================================
# Environment Variables
# ==========================================

environment = os.environ.copy()

for key, value in config.items():

    if value is None:
        environment.pop(key, None)
    else:
        environment[key] = str(value)

# ==========================================
# Deploy
# ==========================================

print()
print("Modal에 배포하는 중입니다.")
print()

result = subprocess.run(
    [
        sys.executable,
        "-m",
        "modal",
        "deploy",
        "server.py"
    ],
    cwd=Path(__file__).resolve().parent,
    env=environment
)

sys.exit(result.returncode)
