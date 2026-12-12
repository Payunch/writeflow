# WriteFlow AI — Complete Android APK Build, Install & Test Guide

This guide covers building, signing, installing, and testing the WriteFlow AI Android client (`com.writeflow.ai`) on Windows from scratch.

---

## 1. Project Overview & App Components

| Property / Component | Value / Purpose | Source |
| :--- | :--- | :--- |
| **Application ID** | `com.writeflow.ai` (`versionName = "1.0.0"`, `versionCode = 1`) | [app/build.gradle.kts](android/app/build.gradle.kts) |
| **SDK Targets** | `minSdk = 24` (Android 7.0+), `targetSdk = 34`, `compileSdk = 34` | [app/build.gradle.kts](android/app/build.gradle.kts) |
| **Toolchain** | Android Gradle Plugin `8.5.2`, Kotlin `1.9.24`, Java `17` | [build.gradle.kts](android/build.gradle.kts) |
| **Main Launcher** | Sign in / register (with data-improvement consent), enable & pick keyboard, open Icon Studio | [MainActivity.kt](android/app/src/main/java/com/writeflow/ai/MainActivity.kt) |
| **Custom Keyboard (IME)** | QWERTY keyboard with manual **Improve** / **Apply** / **Dismiss** toolbar (disabled on password fields) | [WriteFlowKeyboardService.kt](android/app/src/main/java/com/writeflow/ai/WriteFlowKeyboardService.kt) |
| **Selection Menu Action** | Adds **"Fix with WriteFlow AI"** (`ACTION_PROCESS_TEXT`) to text selection menus across apps without `AccessibilityService` | [ProcessTextActivity.kt](android/app/src/main/java/com/writeflow/ai/ProcessTextActivity.kt) |
| **Permissions** | `INTERNET` only (`allowBackup="false"`) | [AndroidManifest.xml](android/app/src/main/AndroidManifest.xml) |

---

## 2. Prerequisites on Windows

### A. Java JDK 17
Android Gradle Plugin `8.5.2` requires JDK 17 (or Android Studio's bundled JetBrains Runtime).
- **Option 1 — Reuse Android Studio's JBR (if Android Studio is installed):**
  ```powershell
  $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
  $env:Path = "$env:JAVA_HOME\bin;$env:Path"
  java -version
  ```
- **Option 2 — Install Eclipse Temurin JDK 17:**
  ```powershell
  winget install EclipseAdoptium.Temurin.17.JDK
  ```
  Then verify `java -version` prints version `17.x`.

### B. Android SDK (`API 34`) & Platform Tools
1. Default Windows SDK path:
   `C:\Users\<YourUser>\AppData\Local\Android\Sdk`
2. Set `ANDROID_HOME` and add `platform-tools` (`adb.exe`) and `cmdline-tools`:
   ```powershell
   $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
   $env:Path = "$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\cmdline-tools\latest\bin;$env:Path"
   adb version
   ```
3. Ensure SDK Platform 34 and Build-Tools 34 are installed (via **Android Studio -> SDK Manager** or `sdkmanager`):
   ```powershell
   sdkmanager "platforms;android-34" "build-tools;34.0.0" "platform-tools"
   ```
4. Create `android/local.properties` (if not using `ANDROID_HOME` globally; do not commit this file):
   ```properties
   sdk.dir=C\:\\Users\\<YourUser>\\AppData\\Local\\Android\\Sdk
   ```

### C. Gradle / Gradle Wrapper (Important)
The repository's `android/` folder does **not** include `gradlew.bat` or `gradle/wrapper/` yet. Choose one of the following:
- **Option 1 — Android Studio (Easiest):**
  Open `C:\Desktop\JR\writeflow\android` in Android Studio; it automatically provisions the Gradle wrapper and syncs dependencies.
- **Option 2 — Install Gradle CLI & generate the wrapper:**
  ```powershell
  winget install Gradle.Gradle
  Set-Location C:\Desktop\JR\writeflow\android
  gradle wrapper --gradle-version 8.7
  ```
  After running `gradle wrapper --gradle-version 8.7`, `.\gradlew.bat` will exist inside `android\`. (If you don't generate the wrapper, replace `.\gradlew.bat` in the commands below with `gradle`.)

---

## 3. Configure the API Endpoint (`BuildConfig.API_BASE_URL`)

`android/app/build.gradle.kts` reads `WRITEFLOW_API_BASE_URL` from `android/gradle.properties` (or an environment variable of the same name) and injects it into `BuildConfig.API_BASE_URL`.

- **Production (Oracle Cloud — current default in `android/gradle.properties`):**
  ```properties
  WRITEFLOW_API_BASE_URL=https://writeflow.141.148.222.24.sslip.io/api/v1
  ```
- **Local Backend Testing Caveat (`ApiClient.kt`):**
  `ApiClient.kt` strictly rejects non-HTTPS URLs (`if (!baseUrl.startsWith("https://", ignoreCase = true))`).
  - Therefore, pointing `WRITEFLOW_API_BASE_URL` to plain `http://10.0.2.2:8001/api/v1` will fail in `ApiClient.postJson()` unless you either:
    1. Serve your local backend behind a local HTTPS tunnel/reverse proxy (e.g., Caddy / ngrok / Cloudflare Tunnel), **or**
    2. For debug-only local testing, relax the `https://` check in `ApiClient.kt` for `BuildConfig.DEBUG` and add `android:usesCleartextTraffic="true"` in a `src/debug/AndroidManifest.xml`, then run `adb reverse tcp:8001 tcp:8001` (or use `http://10.0.2.2:8001/api/v1` on the emulator).
- **Important `ApiClient.kt` Check Before Building:**
  Inspect `android/app/src/main/java/com/writeflow/ai/ApiClient.kt` lines 29, 35, 42, and 61: `login`, `register`, and `checkText` currently pass `"$baseUrl/..."` into `postJson(url, ...)`, while `postJson` opens `URL("$baseUrl$url")`. Before distributing an APK, change `URL("$baseUrl$url")` to `URL(url)` (or pass relative paths like `"/auth/login"` to `postJson`) so the base URL is not duplicated.

---

## 4. Build the Debug APK

From PowerShell in `C:\Desktop\JR\writeflow\android`:
```powershell
# Using generated wrapper:
.\gradlew.bat clean assembleDebug

# Or directly with system Gradle:
gradle clean assembleDebug
```

- **Expected output:**
  `android\app\build\outputs\apk\debug\app-debug.apk`
- **Verify APK package & permissions (optional):**
  ```powershell
  & "$env:ANDROID_HOME\build-tools\34.0.0\aapt2.exe" dump badging app\build\outputs\apk\debug\app-debug.apk | Select-String "package:|sdkVersion:|targetSdkVersion:|uses-permission:"
  ```

---

## 5. Install on Emulator or Physical Android Device

### A. Physical Phone (USB)
1. On the phone: **Settings -> About phone -> tap Build number 7 times** to unlock Developer Options.
2. Open **Settings -> System -> Developer options -> enable USB debugging**.
3. Connect via USB and accept the **Allow USB debugging** RSA prompt on the phone.

### B. Physical Phone (Wireless ADB — Android 11+)
```powershell
adb pair <PHONE_IP>:<PAIRING_PORT>
adb connect <PHONE_IP>:<DEBUG_PORT>
```

### C. Android Emulator
Start an AVD from Android Studio **Device Manager** (or `emulator -avd <avd_name>`).

### D. Install & Launch
```powershell
Set-Location C:\Desktop\JR\writeflow\android
adb devices
adb install -r app\build\outputs\apk\debug\app-debug.apk
adb shell am start -n com.writeflow.ai/.MainActivity
```

If you previously installed an APK signed with a different debug/release key and hit `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, uninstall first:
```powershell
adb uninstall com.writeflow.ai
adb install app\build\outputs\apk\debug\app-debug.apk
```

---

## 6. Post-Install Setup & End-to-End Verification Checklist

1. **Sign In:** Open **WriteFlow AI**, enter your email & password, check the Free Tier consent box (for new accounts), and tap **Create Free Account** or **Login**.
2. **Enable & Select Keyboard:**
   - Tap **Enable WriteFlow Keyboard** (opens Android Input Method settings) and toggle **WriteFlow AI Keyboard** ON.
   - Tap **Choose WriteFlow Keyboard** (or tap the keyboard switcher icon while typing) and select **WriteFlow AI Keyboard**.
3. **Test Keyboard Mode:**
   - Open any app (Messages, Keep, Chrome, Notes), type a sentence with errors (e.g., `He dont know it wasnt worked.`), and tap **Improve** on the keyboard toolbar.
   - Verify the **W** indicator animates, then tap **Apply** to replace the text (or **Dismiss** to cancel).
   - Focus a password field and verify WriteFlow hides/disables suggestions for privacy.
4. **Test Selection Menu (`ProcessTextActivity`):**
   - Switch back to Gboard or any keyboard, highlight text in an editable field, tap the `⋮` selection menu, and choose **Fix with WriteFlow AI**.
5. **Inspect Logs if Anything Fails:**
   ```powershell
   adb logcat -s AndroidRuntime:E System.err:W WriteFlow:*
   ```

---

## 7. Build a Signed Release APK / App Bundle (Distribution)

Notice `android/app/build.gradle.kts` enables minification (`isMinifyEnabled = true`) for `release` builds and references `proguard-rules.pro`.

1. **Ensure `android/app/proguard-rules.pro` exists:**
   Create `android/app/proguard-rules.pro` (even an empty file or standard keep rules for `org.json` / `kotlinx.coroutines`) before running `assembleRelease`, otherwise Gradle will fail looking for `proguard-rules.pro`.
2. **Generate a Release Keystore (one time; keep this file & passwords outside git):**
   ```powershell
   keytool -genkeypair -v -keystore C:\Users\<YourUser>\writeflow-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias writeflow
   ```
3. **Configure Signing in `android/app/build.gradle.kts`:**
   Add a `signingConfigs { create("release") { ... } }` block inside `android { ... }` (reading `storeFile`, `storePassword`, `keyAlias`, `keyPassword` from `gradle.properties` or environment variables) and set `signingConfig = signingConfigs.getByName("release")` inside `buildTypes { release { ... } }`.
   *(Alternatively, use Android Studio: **Build -> Generate Signed App Bundle / APK...**.)*
4. **Build Release APK (sideloading) or AAB (Google Play Store):**
   ```powershell
   Set-Location C:\Desktop\JR\writeflow\android
   .\gradlew.bat assembleRelease   # -> app\build\outputs\apk\release\app-release.apk
   .\gradlew.bat bundleRelease     # -> app\build\outputs\bundle\release\app-release.aab
   ```

---

## 8. Common Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `.\gradlew.bat` is not recognized | Gradle wrapper is not committed in `android/` | Open `android/` in Android Studio or run `gradle wrapper --gradle-version 8.7` |
| `Unsupported class file major version` / AGP requires Java 17 | `JAVA_HOME` points to JDK 8/11 or older/newer incompatible JDK | Set `$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"` (JDK 17) |
| `SDK location not found` | Missing `ANDROID_HOME` or `android/local.properties` | Set `$env:ANDROID_HOME` or create `android/local.properties` with `sdk.dir=...` |
| `proguard-rules.pro` not found during `assembleRelease` | `isMinifyEnabled = true` in `app/build.gradle.kts` without the file | Create `android/app/proguard-rules.pro` |
| `"Configure WRITEFLOW_API_BASE_URL with the HTTPS API URL"` | `ApiClient.kt` requires `https://` | Use the Oracle HTTPS URL in `android/gradle.properties` or HTTPS tunnel for local dev |
| API call fails with malformed/doubled URL | `ApiClient.kt` passes `"$baseUrl/..."` to `postJson` which prepends `$baseUrl` again | Fix `URL("$baseUrl$url")` -> `URL(url)` in `ApiClient.kt` before building |
