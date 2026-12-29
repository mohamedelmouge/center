#!/usr/bin/env bash
# Builds the management app APK without Gradle or Android Studio.
#
#   aapt2 compile/link -> javac -> d8 -> zip -> zipalign -> apksigner
#
# Needs: a JDK (javac, keytool) and Android SDK build-tools + platform:
#   ANDROID_SDK=$HOME/android-sdk BUILD_TOOLS=34.0.0 PLATFORM_API=34 ./build_apk.sh
#
# Output: manager-app/manager-app.apk (signed with the local key in build/,
# created on the first run — a real release would use the center's own key).
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_SDK:-$HOME/android-sdk}"
BUILD_TOOLS="${BUILD_TOOLS_DIR:-$SDK/build-tools/${BUILD_TOOLS:-34.0.0}}"
PLATFORM="${PLATFORM_JAR:-$SDK/platforms/android-${PLATFORM_API:-34}/android.jar}"
VERSION_CODE="${VERSION_CODE:-7}"
VERSION_NAME="${VERSION_NAME:-1.6}"
# the app must know its own version before the assets are packaged
sed -i "s/var APP_VERSION_CODE = [0-9]*;/var APP_VERSION_CODE = ${VERSION_CODE};/; s/var APP_VERSION_NAME = .*/var APP_VERSION_NAME = '${VERSION_NAME}';/" app/src/main/assets/app.js
# the APK's own manifest must carry the version too: without it a phone
# refuses the update as the same version it already has
sed -i "s/android:versionCode=\"[0-9]*\"/android:versionCode=\"${VERSION_CODE}\"/; s/android:versionName=\"[^\"]*\"/android:versionName=\"${VERSION_NAME}\"/" app/src/main/AndroidManifest.xml

# Code 128 decoding for the card scanner (Apache-2.0, ZXing core).
# Downloaded once into build/libs and checked against the pinned hash.
ZXING_VERSION="${ZXING_VERSION:-3.5.3}"
ZXING_SHA256="8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82"
ZXING_JAR="build/libs/core-${ZXING_VERSION}.jar"

# shared web code lives once, at the repo root, and is copied in for the build
SHARED="$(cd .. && pwd)/shared/web"
mkdir -p app/src/main/assets/shared
cp "$SHARED"/*.js app/src/main/assets/shared/

for tool in aapt2 d8 zipalign apksigner; do
  [ -x "$BUILD_TOOLS/$tool" ] || { echo "missing $BUILD_TOOLS/$tool (set ANDROID_SDK / BUILD_TOOLS_DIR)" >&2; exit 1; }
done
[ -f "$PLATFORM" ] || { echo "missing $PLATFORM (set ANDROID_SDK / PLATFORM_JAR)" >&2; exit 1; }
command -v javac >/dev/null || { echo "javac not on PATH (set JAVA_HOME to a JDK)" >&2; exit 1; }

rm -rf build/classes build/dex build/gen build/res.zip build/base.apk build/aligned.apk
mkdir -p build/classes build/dex build/gen build/libs

if [ ! -f "$ZXING_JAR" ]; then
  echo "0/6 zxing core $ZXING_VERSION"
  curl -fsSL -o "$ZXING_JAR" \
    "https://repo1.maven.org/maven2/com/google/zxing/core/$ZXING_VERSION/core-$ZXING_VERSION.jar"
fi
echo "$ZXING_SHA256  $ZXING_JAR" | sha256sum -c - >/dev/null || {
  echo "zxing jar does not match the pinned checksum: $ZXING_JAR" >&2; exit 1; }

echo "1/6 aapt2 compile + link"
"$BUILD_TOOLS/aapt2" compile --dir app/src/main/res -o build/res.zip
# aapt2 needs the package name in the manifest; Gradle wants it in build.gradle.
# One manifest, stamped here, so the two builds can never disagree.
sed 's|<manifest |<manifest package="eg.smartmanager.manager" |' \
  app/src/main/AndroidManifest.xml > build/AndroidManifest.xml

"$BUILD_TOOLS/aapt2" link \
  -o build/base.apk \
  -I "$PLATFORM" \
  --manifest build/AndroidManifest.xml \
  -A app/src/main/assets \
  --java build/gen \
  --min-sdk-version 21 \
  --target-sdk-version "${PLATFORM_API:-34}" \
  --replace-version \
  --version-code "$VERSION_CODE" \
  --version-name "$VERSION_NAME" \
  build/res.zip

echo "2/6 javac"
javac -source 8 -target 8 -encoding UTF-8 -Xlint:-options \
  -bootclasspath "$PLATFORM" -classpath "$PLATFORM:$ZXING_JAR" \
  -d build/classes \
  $(find app/src/main/java -name '*.java') $(find ../shared/android -name '*.java')

echo "3/6 d8"
"$BUILD_TOOLS/d8" --lib "$PLATFORM" --min-api 21 --output build/dex \
  $(find build/classes -name '*.class') "$ZXING_JAR"

echo "4/6 add classes.dex"
( cd build/dex && zip -q -u ../base.apk classes.dex )

echo "5/6 zipalign"
"$BUILD_TOOLS/zipalign" -f 4 build/base.apk build/aligned.apk

echo "6/6 sign"
# The signing key is NOT generated here. Generating one silently would sign this
# build with a different key and every phone would have to uninstall the app
# before it could install an update. Keep the real keystore in build/ (gitignored)
# or point KEYSTORE at it.
KEYSTORE="${KEYSTORE:-build/manager-app.keystore}"
KS_PASS="${KS_PASS:-managerapp}"
KEY_PASS="${KEY_PASS:-managerapp}"
if [ ! -f "$KEYSTORE" ]; then
  echo "missing signing keystore: $KEYSTORE" >&2
  echo "Refusing to build. Put the real keystore there (or set KEYSTORE=...)." >&2
  echo "A new key would break in-place upgrades on every installed phone." >&2
  exit 1
fi
"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" --ks-key-alias managerapp \
  --ks-pass "pass:$KS_PASS" --key-pass "pass:$KEY_PASS" \
  --out manager-app.apk build/aligned.apk
"$BUILD_TOOLS/apksigner" verify --print-certs manager-app.apk | head -5

echo
echo "built: $(pwd)/manager-app.apk ($(du -h manager-app.apk | cut -f1))"

# Tell the app its own version, and write what the server publishes.
sed -i "s/var APP_VERSION_CODE = [0-9]*;/var APP_VERSION_CODE = ${VERSION_CODE};/; s/var APP_VERSION_NAME = .*/var APP_VERSION_NAME = '${VERSION_NAME}';/" app/src/main/assets/app.js
SHA=$(sha256sum manager-app.apk | cut -d' ' -f1)
printf '{"version_code": %s, "version_name": "%s", "sha256": "%s", "notes": ""}\n' \
  "$VERSION_CODE" "$VERSION_NAME" "$SHA" > build/release.json
echo "release.json: $(cat build/release.json)"
