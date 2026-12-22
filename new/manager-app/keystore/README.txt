manager-app.keystore goes here (never committed, never shipped in a zip).

Put the center's signing key here by hand, with this exact name:

    manager-app/keystore/manager-app.keystore

or point CENTER_KEYSTORE at the file before building.

* With the key here, build.bat and build_apk.sh sign the APK with it, and the
  new APK installs straight over the one already on the phones.
* Without it, build.bat still builds, but signs with the machine's debug key,
  so the phone has to uninstall the old app first.

The key is not in the repository and is not in any zip we hand out.
