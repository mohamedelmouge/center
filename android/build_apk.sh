#!/usr/bin/env bash
# Builds the student app APK without Gradle or Android Studio.
#
#   aapt2 compile/link -> javac -> d8 -> zip -> zipalign -> apksigner
#
# Needs: a JDK 17 (javac, keytool) and Android SDK build-tools + platform:
#   ANDROID_SDK=$HOME/android-sdk BUILD_TOOLS=34.0.0 PLATFORM_API=34 ./build_apk.sh
#
# Output: android/student-app.apk (signed with the local key in build/, which is
# created on the first run — a real release would use the center's own key).
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_SDK:-$HOME/android-sdk}"
BUILD_TOOLS="${BUILD_TOOLS_DIR:-$SDK/build-tools/${BUILD_TOOLS:-34.0.0}}"
PLATFORM="${PLATFORM_JAR:-$SDK/platforms/android-${PLATFORM_API:-34}/android.jar}"
VERSION_CODE="${VERSION_CODE:-3}"
VERSION_NAME="${VERSION_NAME:-1.2}"
# the app must know its own version before the assets are packaged, so it can
# compare itself with what the server publishes
sed -i "s/var APP_VERSION_CODE = [0-9]*;/var APP_VERSION_CODE = ${VERSION_CODE};/; s/var APP_VERSION_NAME = .*/var APP_VERSION_NAME = '${VERSION_NAME}';/" assets/app.js
# the APK's own manifest must carry the version too: without it a phone
# refuses the update as the same version it already has
sed -i "s/android:versionCode=\"[0-9]*\"/android:versionCode=\"${VERSION_CODE}\"/; s/android:versionName=\"[^\"]*\"/android:versionName=\"${VERSION_NAME}\"/" AndroidManifest.xml

# shared web code lives once, at the repo root, and is copied in for the build
SHARED="$(cd .. && pwd)/shared/web"
mkdir -p assets/shared
cp "$SHARED"/*.js assets/shared/

for tool in aapt2 d8 zipalign apksigner; do
  [ -x "$BUILD_TOOLS/$tool" ] || { echo "missing $BUILD_TOOLS/$tool (set ANDROID_SDK / BUILD_TOOLS_DIR)" >&2; exit 1; }
done
[ -f "$PLATFORM" ] || { echo "missing $PLATFORM (set ANDROID_SDK / PLATFORM_JAR)" >&2; exit 1; }
command -v javac >/dev/null || { echo "javac not on PATH (set JAVA_HOME to a JDK)" >&2; exit 1; }

rm -rf build/classes build/dex build/gen build/res.zip build/base.apk build/aligned.apk
mkdir -p build/classes build/dex build/gen

echo "1/6 aapt2 compile + link"
"$BUILD_TOOLS/aapt2" compile --dir res -o build/res.zip
"$BUILD_TOOLS/aapt2" link \
  -o build/base.apk \
  -I "$PLATFORM" \
  --manifest AndroidManifest.xml \
  -A assets \
  --java build/gen \
  --min-sdk-version 21 \
  --target-sdk-version "${PLATFORM_API:-34}" \
  --replace-version \
  --version-code "$VERSION_CODE" \
  --version-name "$VERSION_NAME" \
  build/res.zip

echo "2/6 javac"
javac -encoding UTF-8 -source 8 -target 8 -Xlint:-options \
  -bootclasspath "$PLATFORM" -classpath "$PLATFORM" \
  -d build/classes \
  $(find src -name '*.java') $(find ../shared/android -name '*.java')

echo "3/6 d8"
"$BUILD_TOOLS/d8" --lib "$PLATFORM" --min-api 21 --output build/dex \
  $(find build/classes -name '*.class')

echo "4/6 add classes.dex"
( cd build/dex && zip -q -u ../base.apk classes.dex )

echo "5/6 zipalign"
"$BUILD_TOOLS/zipalign" -f 4 build/base.apk build/aligned.apk

echo "6/6 sign"
# The signing key is NOT generated here: a new key cannot install over an app
# already on a phone. Keep the real keystore in build/ (gitignored) or point
# KEYSTORE at it.
KEYSTORE="${KEYSTORE:-build/student-app.keystore}"
KS_PASS="${KS_PASS:-studentapp}"
KEY_PASS="${KEY_PASS:-studentapp}"
if [ ! -f "$KEYSTORE" ]; then
  echo "missing signing keystore: $KEYSTORE" >&2
  echo "Refusing to build. Put the real keystore there (or set KEYSTORE=...)." >&2
  exit 1
fi
"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" --ks-key-alias studentapp \
  --ks-pass "pass:$KS_PASS" --key-pass "pass:$KEY_PASS" \
  --out student-app.apk build/aligned.apk
"$BUILD_TOOLS/apksigner" verify --print-certs student-app.apk | head -5

echo
echo "built: $(pwd)/student-app.apk ($(du -h student-app.apk | cut -f1))"
