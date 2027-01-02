#!/bin/bash
# Собирает приложение для Android и кладёт его в app/arenda.apk, откуда его рассылает бот.
# Нужны пакеты Ubuntu: openjdk-21-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
#   KEY=путь/arenda.jks KEY_PASS=пароль bash android/build.sh [https://адрес]
# Ключ подписи в репозиторий не кладём. С другим ключом приложение не обновится поверх старого.
set -euo pipefail
cd "$(dirname "$0")"
: "${KEY:?Укажите файл ключа KEY}" "${KEY_PASS:?Укажите пароль ключа KEY_PASS}"
URL=${1:-https://arenda.188-227-106-113.sslip.io}
CODE=2 NAME=1.1   # увеличивайте CODE при каждом новом выпуске
JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
mkdir -p "$W/gen/uz/dadom/arenda" "$W/classes"
printf 'package uz.dadom.arenda;\nfinal class Address { static final String URL = "%s/"; }\n' "${URL%/}" > "$W/gen/uz/dadom/arenda/Address.java"
aapt package -f -m -J "$W/gen" -M AndroidManifest.xml -S res -I $JAR -F "$W/raw.apk" -0 arsc \
  --min-sdk-version 24 --target-sdk-version 34 --version-code $CODE --version-name $NAME
javac -nowarn -Xlint:-options -encoding UTF-8 -source 8 -target 8 -bootclasspath $JAR -d "$W/classes" $(find src "$W/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=24 --output="$W/classes.dex" "$W/classes"
(cd "$W" && aapt add raw.apk classes.dex >/dev/null)
zipalign -f 4 "$W/raw.apk" "$W/aligned.apk"
export KEY_PASS
apksigner sign --ks "$KEY" --ks-pass env:KEY_PASS --min-sdk-version 24 --v1-signing-enabled false --out "$W/arenda.apk" "$W/aligned.apk"
apksigner verify --min-sdk-version 24 "$W/arenda.apk"
mv "$W/arenda.apk" ../app/arenda.apk
echo $CODE > ../app/apk_version.txt   # по нему приложение узнаёт о новом файле
echo "Готово: app/arenda.apk"
