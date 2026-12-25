
from pathlib import Path
import re
import shutil

ANDROID = Path("android")
APP = ANDROID / "app"
MAIN = APP / "src" / "main"

SOURCE_DIR = Path(
    "native-media3/src/main/java/com/sherifto4/chicozaatv"
)

PACKAGE_DIR = (
    MAIN / "java" / "com" / "sherifto4" / "chicozaatv"
)

KOTLIN_VERSION = "2.2.10"


def insert_into_block(content, block_name, addition):
    match = re.search(r"\b" + re.escape(block_name) + r"\s*\{", content)

    if not match:
        raise SystemExit(f"Could not find {block_name} block.")

    depth = 1
    pos = match.end()

    while pos < len(content) and depth:
        if content[pos] == "{":
            depth += 1
        elif content[pos] == "}":
            depth -= 1
        pos += 1

    if depth:
        raise SystemExit(f"Could not read {block_name} block.")

    return content[:pos - 1] + "\n" + addition + "\n" + content[pos - 1:]


if not APP.is_dir() or not MAIN.is_dir():
    raise SystemExit("Android project is missing. Run npx cap sync android first.")

# --------------------------------------------------
# 1. Update compileSdk
# --------------------------------------------------

gradle_files = (
    list(ANDROID.rglob("*.gradle"))
    + list(ANDROID.rglob("*.gradle.kts"))
)

for file in gradle_files:
    original = file.read_text(encoding="utf-8")
    updated = original

    updated = re.sub(
        r"(\bcompileSdkVersion\s*=?\s*)\d+",
        r"\g<1>36",
        updated
    )

    updated = re.sub(
        r"(\bcompileSdk\s*=?\s*)\d+",
        r"\g<1>36",
        updated
    )

    # Media3 1.11.1 requires Android API 23 or newer.
    updated = re.sub(
        r"(\bminSdkVersion\s*=?\s*)\d+",
        r"\g<1>23",
        updated
    )
    updated = re.sub(
        r"(\bminSdk\s*=?\s*)\d+",
        r"\g<1>23",
        updated
    )

    if updated != original:
        file.write_text(updated, encoding="utf-8")

# --------------------------------------------------
# 2. Copy native player Kotlin files
# --------------------------------------------------

PACKAGE_DIR.mkdir(parents=True, exist_ok=True)

for filename in (
    "ChicoZaaPlayerPlugin.kt",
    "ChicoZaaPlayerActivity.kt",
    "PlaybackService.kt",
):
    source = SOURCE_DIR / filename

    if not source.is_file():
        raise SystemExit(f"Missing native source file: {source}")

    shutil.copy2(source, PACKAGE_DIR / filename)

# --------------------------------------------------
# 3. Enable Kotlin in the Android project
# --------------------------------------------------

root_gradle = ANDROID / "build.gradle"

if not root_gradle.is_file():
    root_gradle = ANDROID / "build.gradle.kts"

if not root_gradle.is_file():
    raise SystemExit("Android root Gradle file was not found.")

root_text = root_gradle.read_text(encoding="utf-8")

# SHERIF PLAYER uses current AndroidX/Media3 artifacts that require AGP 8.10.2+.
# Capacitor 6 initially generates AGP 8.2.1, so align the generated build toolchain.
root_text = re.sub(
    r"(com\.android\.tools\.build:gradle:)[0-9.]+",
    r"\g<1>8.10.2",
    root_text
)
root_text = re.sub(
    r"(com\.android\.application['\"]?\s+version\s+['\"])[0-9.]+",
    r"\g<1>8.9.1",
    root_text
)
root_gradle.write_text(root_text, encoding="utf-8")

# Upgrade Kotlin versions already declared by the Capacitor template.
# Adding a newer classpath alone does not override an existing 1.9.x plugin.
for gradle_file in gradle_files:
    gradle_text = gradle_file.read_text(encoding="utf-8")
    upgraded = gradle_text
    upgraded = re.sub(
        r"(com\\.android\\.tools\\.build:gradle:)[0-9.]+",
        r"\\g<1>8.10.2",
        upgraded,
    )
    upgraded = re.sub(
        r"(com\\.android\\.application['\\"]?\\s+version\\s+['\\"])[0-9.]+(['\\"])",
        r"\\g<1>8.10.2\\g<2>",
        upgraded,
    )
    upgraded = re.sub(
        r"(?m)(kotlin_version\s*=\s*['\"])[^'\"]+(['\"])",
        r"\g<1>" + KOTLIN_VERSION + r"\g<2>",
        upgraded,
    )
    upgraded = re.sub(
        r"(?m)(kotlinVersion\s*=\s*['\"])[^'\"]+(['\"])",
        r"\g<1>" + KOTLIN_VERSION + r"\g<2>",
        upgraded,
    )
    upgraded = re.sub(
        r"(org\.jetbrains\.kotlin:kotlin-gradle-plugin:)[0-9.]+",
        r"\g<1>" + KOTLIN_VERSION,
        upgraded,
    )
    upgraded = re.sub(
        r"(org\.jetbrains\.kotlin\.android['\"]?\s+version\s+['\"])[0-9.]+(['\"])",
        r"\g<1>" + KOTLIN_VERSION + r"\g<2>",
        upgraded,
    )
    upgraded = re.sub(
        r"(kotlin-android['\"]?\s+version\s+['\"])[0-9.]+(['\"])",
        r"\g<1>" + KOTLIN_VERSION + r"\g<2>",
        upgraded,
    )
    if upgraded != gradle_text:
        gradle_file.write_text(upgraded, encoding="utf-8")

wrapper = ANDROID / "gradle" / "wrapper" / "gradle-wrapper.properties"
if not wrapper.is_file():
    raise SystemExit("Gradle wrapper properties were not found.")
wrapper_text = wrapper.read_text(encoding="utf-8")
wrapper_text, wrapper_count = re.subn(
    r"distributionUrl=.*gradle-[0-9.]+-(?:all|bin)\.zip",
    r"distributionUrl=https\://services.gradle.org/distributions/gradle-8.11.1-bin.zip",
    wrapper_text
)
if wrapper_count != 1:
    raise SystemExit("Could not safely upgrade the Gradle wrapper to 8.11.1.")
wrapper.write_text(wrapper_text, encoding="utf-8")

if "kotlin-gradle-plugin" not in root_text:
    if root_gradle.suffix == ".kts":
        kotlin_classpath = (
            'classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:'
            + KOTLIN_VERSION + '")'
        )
    else:
        kotlin_classpath = (
            'classpath "org.jetbrains.kotlin:kotlin-gradle-plugin:'
            + KOTLIN_VERSION + '"'
        )

    root_text = insert_into_block(
        root_text,
        "dependencies",
        kotlin_classpath
    )

    root_gradle.write_text(root_text, encoding="utf-8")

# --------------------------------------------------
# 4. Apply Kotlin plugin to the Android app
# --------------------------------------------------

app_gradle = APP / "build.gradle"

if not app_gradle.is_file():
    app_gradle = APP / "build.gradle.kts"

if not app_gradle.is_file():
    raise SystemExit("App Gradle file was not found.")

app_text = app_gradle.read_text(encoding="utf-8")

if "kotlin-android" not in app_text and "org.jetbrains.kotlin.android" not in app_text:
    if "apply plugin: 'com.android.application'" in app_text:
        marker = "apply plugin: 'com.android.application'"
        app_text = app_text.replace(
            marker,
            marker + "\napply plugin: 'kotlin-android'",
            1
        )

    elif "plugins {" in app_text:
        start = app_text.index("plugins {")
        depth = 1
        pos = start + len("plugins {")

        while pos < len(app_text) and depth:
            if app_text[pos] == "{":
                depth += 1
            elif app_text[pos] == "}":
                depth -= 1
            pos += 1

        if depth:
            raise SystemExit("Could not read app plugins block.")

        app_text = (
            app_text[:pos]
            + "\n\napply plugin: 'kotlin-android'\n"
            + app_text[pos:]
        )

    else:
        app_text = "apply plugin: 'kotlin-android'\n" + app_text

    app_gradle.write_text(app_text, encoding="utf-8")

# --------------------------------------------------
# 5. Add Media3 dependencies
# --------------------------------------------------

app_text = app_gradle.read_text(encoding="utf-8")

if "androidx.media3:media3-exoplayer" not in app_text:
    if app_gradle.suffix == ".kts":
        media_dependencies = """
    implementation("androidx.media3:media3-exoplayer:1.11.1")
    implementation("androidx.media3:media3-ui:1.11.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.11.1")
    implementation("androidx.media3:media3-exoplayer-dash:1.11.1")
"""
    else:
        media_dependencies = """
    implementation "androidx.media3:media3-exoplayer:1.11.1"
    implementation "androidx.media3:media3-ui:1.11.1"
    implementation "androidx.media3:media3-exoplayer-hls:1.11.1"
    implementation "androidx.media3:media3-exoplayer-dash:1.11.1"
"""

    app_text = insert_into_block(
        app_text,
        "dependencies",
        media_dependencies
    )

    app_gradle.write_text(app_text, encoding="utf-8")

# --------------------------------------------------
# 5B. Add dependencies used by the advanced player UI and media session
# --------------------------------------------------

app_text = app_gradle.read_text(encoding="utf-8")
if "androidx.media3:media3-session" not in app_text:
    if app_gradle.suffix == ".kts":
        extra_dependencies = """
    implementation("androidx.appcompat:appcompat:1.7.1")
    implementation("androidx.activity:activity-ktx:1.11.0")
    implementation("androidx.core:core-ktx:1.17.0")
    implementation("com.google.android.material:material:1.13.0")
    implementation("androidx.media3:media3-session:1.11.1")
"""
    else:
        extra_dependencies = """
    implementation "androidx.appcompat:appcompat:1.7.1"
    implementation "androidx.activity:activity-ktx:1.11.0"
    implementation "androidx.core:core-ktx:1.17.0"
    implementation "com.google.android.material:material:1.13.0"
    implementation "androidx.media3:media3-session:1.11.1"
"""
    app_text = insert_into_block(app_text, "dependencies", extra_dependencies)
    app_gradle.write_text(app_text, encoding="utf-8")

# Copy the advanced SHERIF PLAYER interface and resources into ChicoZaa.
RES = MAIN / "res"
(RES / "layout").mkdir(parents=True, exist_ok=True)
(RES / "drawable").mkdir(parents=True, exist_ok=True)
(RES / "values").mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 6. Register native player Activity
# --------------------------------------------------

manifest = MAIN / "AndroidManifest.xml"

if not manifest.is_file():
    raise SystemExit("AndroidManifest.xml was not found.")

manifest_text = manifest.read_text(encoding="utf-8")

if "ChicoZaaPlayerActivity" not in manifest_text:
    activity = """
        <activity
            android:name="com.sherifto4.chicozaatv.ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:theme="@android:style/Theme.Material.NoActionBar" />
"""

    if "</application>" not in manifest_text:
        raise SystemExit("Could not find application closing tag.")

    manifest_text = manifest_text.replace(
        "</application>",
        activity + "\n    </application>",
        1
    )

# Ensure the advanced player Activity uses its Material theme and supports PiP.
activity_pattern = r'<activity(?=[^>]*android:name="com\.sherifto4\.chicozaatv\.ChicoZaaPlayerActivity")[^>]*/>'
activity_match = re.search(activity_pattern, manifest_text, re.S)
if not activity_match:
    activity = """
        <activity
            android:name="com.sherifto4.chicozaatv.ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:supportsPictureInPicture="true"
            android:resizeableActivity="true"
            android:theme="@style/ChicoZaaPlayerTheme" />
"""
    manifest_text = manifest_text.replace("</application>", activity + "\n    </application>", 1)
else:
    tag = activity_match.group(0)
    for attr, value in (
        ("android:supportsPictureInPicture", "true"),
        ("android:resizeableActivity", "true"),
        ("android:theme", "@style/ChicoZaaPlayerTheme"),
    ):
        if attr not in tag:
            tag = tag[:-2] + f' {attr}="{value}" />'
    manifest_text = manifest_text[:activity_match.start()] + tag + manifest_text[activity_match.end():]

service_entry = """
        <service
            android:name="com.sherifto4.chicozaatv.PlaybackService"
            android:foregroundServiceType="mediaPlayback"
            android:exported="true">
            <intent-filter>
                <action android:name="androidx.media3.session.MediaSessionService" />
            </intent-filter>
        </service>
"""
if "com.sherifto4.chicozaatv.PlaybackService" not in manifest_text:
    manifest_text = manifest_text.replace("</application>", service_entry + "\n    </application>", 1)

for permission in (
    '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />',
    '<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />',
    '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />',
):
    if permission not in manifest_text:
        manifest_text = manifest_text.replace("<application", permission + "\n    <application", 1)

manifest.write_text(manifest_text, encoding="utf-8")

# --------------------------------------------------
# 7. Register plugin in Capacitor MainActivity
# --------------------------------------------------

main_activities = (
    list((MAIN / "java").rglob("MainActivity.java"))
    + list((MAIN / "java").rglob("MainActivity.kt"))
)

if not main_activities:
    raise SystemExit("Capacitor MainActivity was not found.")

main_activity = main_activities[0]
main_text = main_activity.read_text(encoding="utf-8")

if main_activity.suffix == ".java":
    import_line = "import com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin;"

    if import_line not in main_text:
        package_match = re.search(r"^package\s+[^;]+;", main_text, re.M)

        if not package_match:
            raise SystemExit("Could not find Java package declaration.")

        main_text = (
            main_text[:package_match.end()]
            + "\n\n" + import_line
            + main_text[package_match.end():]
        )

    registration = "registerPlugin(ChicoZaaPlayerPlugin.class)"

    if registration not in main_text:
        on_create = re.search(
            r"public\s+void\s+onCreate\s*\([^)]*\)\s*\{",
            main_text
        )

        if on_create:
            insert_at = on_create.end()
            main_text = (
                main_text[:insert_at]
                + "\n        " + registration + ";"
                + main_text[insert_at:]
            )
        else:
            class_match = re.search(
                r"public\s+class\s+MainActivity[^{]*\{",
                main_text
            )

            if not class_match:
                raise SystemExit("Could not find Java MainActivity class.")

            insert_at = class_match.end()

            method = """
    @Override
    public void onCreate(android.os.Bundle savedInstanceState) {
        registerPlugin(ChicoZaaPlayerPlugin.class);
        super.onCreate(savedInstanceState);
    }
"""

            main_text = (
                main_text[:insert_at]
                + method
                + main_text[insert_at:]
            )

else:
    import_line = (
        "import com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin"
    )

    if import_line not in main_text:
        package_match = re.search(r"^package\s+[^\n]+", main_text, re.M)

        if not package_match:
            raise SystemExit("Could not find Kotlin package declaration.")

        main_text = (
            main_text[:package_match.end()]
            + "\n\n" + import_line
            + main_text[package_match.end():]
        )

    registration = "registerPlugin(ChicoZaaPlayerPlugin::class.java)"

    if registration not in main_text:
        on_create = re.search(
            r"override\s+fun\s+onCreate\s*\([^)]*\)\s*\{",
            main_text
        )

        if not on_create:
            raise SystemExit("Could not find Kotlin onCreate method.")

        main_text = (
            main_text[:on_create.end()]
            + "\n        " + registration
            + main_text[on_create.end():]
        )

main_activity.write_text(main_text, encoding="utf-8")

# Use the exact upstream layout/resources copied by sync-sherif-player.py.
# Never overwrite the upstream player screen with a local approximation.
# ChicoZaa has its own Activity theme name; keep upstream player styles intact.
(RES / "values" / "chicozaa_player_theme.xml").write_text(r'''<resources>
    <style name="ChicoZaaPlayerTheme" parent="Theme.Material3.DayNight.NoActionBar">
        <item name="colorPrimary">#E50914</item>
        <item name="colorOnPrimary">#FFFFFF</item>
        <item name="colorSecondary">#FF2438</item>
        <item name="android:fontFamily">sans</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="android:statusBarColor">#050505</item>
        <item name="android:navigationBarColor">#050505</item>
        <item name="android:windowBackground">#050505</item>
    </style>
</resources>''', encoding="utf-8")

# --------------------------------------------------
# 8. Final checks
# --------------------------------------------------

for filename in (
    "ChicoZaaPlayerPlugin.kt",
    "ChicoZaaPlayerActivity.kt",
    "PlaybackService.kt",
):
    if not (PACKAGE_DIR / filename).is_file():
        raise SystemExit(f"Final check failed: {filename}")

if "kotlin-gradle-plugin" not in root_gradle.read_text(encoding="utf-8"):
    raise SystemExit("Kotlin Gradle dependency was not installed.")

if "kotlin-android" not in app_gradle.read_text(encoding="utf-8"):
    raise SystemExit("Kotlin Android plugin was not enabled.")

print("ChicoZaa Media3 installation completed.")
print("Kotlin support enabled.")
print("Media3 dependencies installed.")
print("Native player files copied and registered.")
