#!/bin/bash
cd "$(dirname "$0")"
[ -f settings.txt ] || cp settings.example.txt settings.txt
if [ ! -f .venv/ok ]; then
  echo "처음이라 설치하고 있어요..."
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && touch .venv/ok || { echo "설치하지 못했어요. Python 3.10 이상과 인터넷 연결을 확인해주세요."; exit 1; }
fi
.venv/bin/python server.py
