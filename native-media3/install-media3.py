
from pathlib import Path
import re
import shutil

ANDROID = Path("android")
APP = ANDROID / "app"
MAIN = APP / "src" / "main"
JAVA_ROOT = MAIN / "java"
PACKAGE_DIR = JAVA_ROOT / "com" / "sherifto4" / "chicozaatv"
TEMPLATE_DIR = Path("native-media3/src/main/java/com/sherifto4/chicozaatv")

if not APP.is_dir() or not MAIN.is_dir():
    raise SystemExit("Android project is missing. Run npx cap add android first.")

# Fix compileSdk for Media3 1.5.1
gradle_files = list(ANDROID.rglob("*.gradle")) + list(ANDROID.rglob("*.gradle.kts"))
patched = []

patterns = [
    re.compile(r"(\bcompileSdkVersion\s*=?\s*)\d+"),
    re.compile(r"(\bcompileSdk\s*=?\s*)\d+"),
]

for file in gradle_files:
    original = file.read_text(encoding="utf-8")
    updated = original

    for pattern in patterns:
        updated = pattern.sub(r"\g<1>35", updated)

    if updated != original:
        file.write_text(updated, encoding="utf-8")
        patched.append(str(file))

if not patched:
    raise SystemExit("Could not find compileSdk declaration to update to 35.")

# Copy native Media3 player sources
PACKAGE_DIR.mkdir(parents=True, exist_ok=True)

for filename in (
    "ChicoZaaPlayerPlugin.kt",
    "ChicoZaaPlayerActivity.kt",
):
    source = TEMPLATE_DIR / filename
    if not source.is_file():
        raise SystemExit(f"Missing native source: {source}")
    shutil.copy2(source, PACKAGE_DIR / filename)

# Add Media3 dependencies once
gradle_app = APP / "build.gradle"

if not gradle_app.exists():
    gradle_app = APP / "build.gradle.kts"

if not gradle_app.is_file():
    raise SystemExit("App Gradle file was not found.")

gradle_text = gradle_app.read_text(encoding="utf-8")

if "androidx.media3:media3-exoplayer" not in gradle_text:
    dependencies = """
    // Isolated ChicoZaa Media3 player
    implementation "androidx.media3:media3-exoplayer:1.5.1"
    implementation "androidx.media3:media3-ui:1.5.1"
    implementation "androidx.media3:media3-exoplayer-hls:1.5.1"
    implementation "androidx.media3:media3-exoplayer-dash:1.5.1"
"""
    match = re.search(r"dependencies\s*\{", gradle_text)

    if not match:
        raise SystemExit("Could not find dependencies block.")

    gradle_text = (
        gradle_text[:match.end()]
        + dependencies
        + gradle_text[match.end():]
    )

    gradle_app.write_text(gradle_text, encoding="utf-8")

# Register native player Activity
manifest = MAIN / "AndroidManifest.xml"

if not manifest.is_file():
    raise SystemExit("AndroidManifest.xml was not found.")

manifest_text = manifest.read_text(encoding="utf-8")

activity = """
        <activity
            android:name="com.sherifto4.chicozaatv.ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:theme="@android:style/Theme.Material.NoActionBar" />
"""

if "ChicoZaaPlayerActivity" not in manifest_text:
    if "</application>" not in manifest_text:
        raise SystemExit("Could not find application closing tag.")

    manifest_text = manifest_text.replace(
        "</application>",
        activity + "\n    </application>",
        1
    )

    manifest.write_text(manifest_text, encoding="utf-8")

# Register plugin in Capacitor MainActivity
main_activities = (
    list(JAVA_ROOT.rglob("MainActivity.kt"))
    + list(JAVA_ROOT.rglob("MainActivity.java"))
)

if not main_activities:
    raise SystemExit("Capacitor MainActivity was not found.")

main_activity = main_activities[0]
main_text = main_activity.read_text(encoding="utf-8")

if "ChicoZaaPlayerPlugin" not in main_text:

    if main_activity.suffix == ".kt":

        import_line = "import com.getcapacitor.BridgeActivity"

        if import_line not in main_text:
            raise SystemExit("BridgeActivity import not found.")

        main_text = main_text.replace(
            import_line,
            import_line
            + "\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin",
            1
        )

        class_pattern = re.compile(
            r"(class\s+MainActivity\s*:\s*BridgeActivity\(\)\s*\{)"
        )

        main_text, count = class_pattern.subn(
            r"\1\n"
            "    override fun onCreate(savedInstanceState: android.os.Bundle?) {\n"
            "        registerPlugin(ChicoZaaPlayerPlugin::class.java)\n"
            "        super.onCreate(savedInstanceState)\n"
            "    }\n",
            main_text,
            count=1
        )

        if count != 1:
            raise SystemExit("Could not register plugin in Kotlin MainActivity.")

    else:

        import_line = "import com.getcapacitor.BridgeActivity;"

        if import_line not in main_text:
            raise SystemExit("BridgeActivity import not found.")

        main_text = main_text.replace(
            import_line,
            import_line
            + "\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin;",
            1
        )

        class_line = "public class MainActivity extends BridgeActivity {"

        if class_line not in main_text:
            raise SystemExit("MainActivity class declaration not found.")

        main_text = main_text.replace(
            class_line,
            class_line
            + "\n"
            "    @Override\n"
            "    public void onCreate(android.os.Bundle savedInstanceState) {\n"
            "        registerPlugin(ChicoZaaPlayerPlugin.class);\n"
            "        super.onCreate(savedInstanceState);\n"
            "    }\n",
            1
        )

    if "registerPlugin(ChicoZaaPlayerPlugin" not in main_text:
        raise SystemExit("Plugin registration verification failed.")

    main_activity.write_text(main_text, encoding="utf-8")

print("Media3 native player installed successfully.")
print("compileSdk updated to 35 in:", ", ".join(patched))
