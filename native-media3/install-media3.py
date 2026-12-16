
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

KOTLIN_VERSION = "1.9.22"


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
        r"\g<1>35",
        updated
    )

    updated = re.sub(
        r"(\bcompileSdk\s*=?\s*)\d+",
        r"\g<1>35",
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
    implementation("androidx.media3:media3-exoplayer:1.5.1")
    implementation("androidx.media3:media3-ui:1.5.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.5.1")
    implementation("androidx.media3:media3-exoplayer-dash:1.5.1")
    implementation("androidx.media3:media3-exoplayer-smoothstreaming:1.5.1")
"""
    else:
        media_dependencies = """
    implementation "androidx.media3:media3-exoplayer:1.5.1"
    implementation "androidx.media3:media3-ui:1.5.1"
    implementation "androidx.media3:media3-exoplayer-hls:1.5.1"
    implementation "androidx.media3:media3-exoplayer-dash:1.5.1"
    implementation "androidx.media3:media3-exoplayer-smoothstreaming:1.5.1"
"""

    app_text = insert_into_block(
        app_text,
        "dependencies",
        media_dependencies
    )

    app_gradle.write_text(app_text, encoding="utf-8")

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

# --------------------------------------------------
# 8. Final checks
# --------------------------------------------------

for filename in (
    "ChicoZaaPlayerPlugin.kt",
    "ChicoZaaPlayerActivity.kt",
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
