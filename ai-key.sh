#!/bin/bash
# Подключает помощника: проверяет ключ, сохраняет его и перезапускает программу.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
[ -f .env ] || { echo "Сначала установите программу: bash install.sh"; exit 1; }
echo "Вставьте ключ Gemini API и отправьте (на экране он не появится):"
KEY=
for _ in $(seq 8); do
  read -rs LINE || break
  KEY=$(printf %s "$LINE" | grep -oE '[A-Za-z0-9_.-]{30,}' | head -1)
  [ -n "$KEY" ] && break
  echo "Ключа не вижу. Вставьте ещё раз:"
done
[ -n "$KEY" ] || { echo "ОСТАНОВКА: ключ не получен."; exit 1; }
MODEL=$(sed -n 's/^AI_MODEL=//p' .env); MODEL=${MODEL:-gemini-3.8-flash}
echo "Проверяю ключ..."
# Ключ передаётся через ввод, поэтому его не видно в списке процессов
ANSWER=$(printf 'header = "x-goog-api-key: %s"\n' "$KEY" | curl -sS -m 40 -K - -H 'Content-Type: application/json' \
  -d "{\"model\":\"$MODEL\",\"input\":\"Ответь одним словом: да\",\"store\":false}" \
  https://generativelanguage.googleapis.com/v1beta/interactions 2>&1)
if [[ $ANSWER != *'"steps"'* ]]; then
  echo "$ANSWER" | head -c 600; echo
  echo "ОСТАНОВКА: Google не принял запрос. Ключ не сохранён, программа работает как раньше."
  exit 1
fi
(umask 077; grep -v '^AI_KEY=' .env > .env.new; echo "AI_KEY=$KEY" >> .env.new; mv .env.new .env)
docker compose up -d && echo && echo "ГОТОВО: помощник подключён. Отправьте боту голосовое."
