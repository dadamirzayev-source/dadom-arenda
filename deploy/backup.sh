#!/bin/sh
# Файл сначала пишется под временным именем: оборванная копия не примется за целую
set -u
while true; do
  day=$(date +%F)
  if [ ! -f "/backups/db-$day.dump" ]; then
    if pg_dump -h db -U arenda -Fc arenda > /backups/.db.tmp; then
      mv /backups/.db.tmp "/backups/db-$day.dump"
      tar -czf /backups/.photos.tmp -C /photos . && mv /backups/.photos.tmp "/backups/photos-$day.tar.gz"
      find /backups -name 'db-*.dump' -mtime +14 -delete
      find /backups -name 'photos-*.tar.gz' -mtime +14 -delete
      echo "Копия за $day готова"
    else
      echo "Не удалось сделать копию за $day, повтор через час"
    fi
  fi
  sleep 3600
done
