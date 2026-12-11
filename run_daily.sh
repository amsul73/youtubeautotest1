#!/usr/bin/env bash
# 기초금융노트: 매일 1편 자동 제작 + 업로드 (맥·리눅스 cron 용)
cd "$(dirname "$0")"
mkdir -p logs
echo "===== $(date) =====" >> logs/daily.log
claude -p "CLAUDE.md 의 '매일 업로드 절차' 1~7단계를 처음부터 끝까지 실행해줘. 확신이 없거나 오류가 나면 업로드 준비를 하지 말고 멈춘 뒤 logs/upload_log.md 에 이유를 남겨." --permission-mode acceptEdits >> logs/daily.log 2>&1
