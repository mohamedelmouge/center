#!/usr/bin/env bash
# Decoder tests: the app's Code128Decoder over the center's real printed cards
# plus degraded synthetic frames. Runs on a desktop JVM, no phone needed.
#
#   JAVA_HOME=<jdk> ./run_scan_tests.sh
set -euo pipefail
cd "$(dirname "$0")/.."

ZXING_VERSION="${ZXING_VERSION:-3.5.3}"
ZXING_SHA256="8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82"
ZXING_JAR="build/libs/core-${ZXING_VERSION}.jar"
mkdir -p build/libs build/test-cards build/test-classes

if [ ! -f "$ZXING_JAR" ]; then
  curl -fsSL -o "$ZXING_JAR" \
    "https://repo1.maven.org/maven2/com/google/zxing/core/$ZXING_VERSION/core-$ZXING_VERSION.jar"
fi
echo "$ZXING_SHA256  $ZXING_JAR" | sha256sum -c - >/dev/null

echo "1/3 frames from barcode/code128.py"
python3 test/make_cards.py build/test-cards | tail -3

echo "2/3 javac"
rm -rf build/test-classes && mkdir -p build/test-classes
# The decoder is four files now: the pipeline, the bands, the QR attempt, and
# the ZXing readers. The test compiles all of them, without Android.
javac -encoding UTF-8 -d build/test-classes \
  -classpath "$ZXING_JAR" \
  app/src/main/java/eg/smartmanager/manager/CardDecoder.java \
  app/src/main/java/eg/smartmanager/manager/CardBands.java \
  app/src/main/java/eg/smartmanager/manager/CardQr.java \
  app/src/main/java/eg/smartmanager/manager/CardReaders.java \
  test/ScanDecodeTest.java

echo "3/3 run"
java -cp "build/test-classes:$ZXING_JAR" ScanDecodeTest build/test-cards
