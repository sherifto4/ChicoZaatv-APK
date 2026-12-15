
from pathlib import Path
import re
import shutil

root = Path("android")
app = root / "app"
src = app / "src/main"
pkg = src / "java/com/sherifto4/chicozaatv"

# تأكد أن مشروع Android تم إنشاؤه
if not app.exists():
    raise SystemExit("Android app folder was not found.")

# ضبط compileSdk إلى 35 لحل تعارض Media3
variables = root / "variables.gradle"

if not variables.exists():
    raise SystemExit("android/variables.gradle was not found.")

variables_content = variables.read_text(encoding="utf-8")

updated_content, changes = re.subn(
    r"(?m)^(\s*compileSdkVersion\s*=\s*)\d+",
    r"\g<1>35",
    variables_content,
    count=1
)

if changes == 0:
    if re.search(
        r"(?m)^\s*compileSdkVersion\s*=\s*35\s*$",
        variables_content
    ):
        print("compileSdkVersion is already 35.")
    else:
        raise SystemExit(
            "Could not safely update compileSdkVersion in variables.gradle."
        )
else:
    variables.write_text(updated_content, encoding="utf-8")
    print("compileSdkVersion updated to 35.")

# نسخ ملفات مشغل ChicoZaa الأصلي
template = Path(
    "native-media3/src/main/java/com/sherifto4/chicozaatv"
)

if not template.exists():
    raise SystemExit("Media3 source files were not found.")

pkg.mkdir(parents=True, exist_ok=True)

for name in (
    "ChicoZaaPlayerPlugin.kt",
    "ChicoZaaPlayerActivity.kt"
):
    source_file = template / name

    if not source_file.exists():
        raise SystemExit(f"Missing source file: {name}")

    shutil.copy2(source_file, pkg / name)

# إضافة مكتبات Media3
gradle = app / "build.gradle"

if not gradle.exists():
    raise SystemExit("app/build.gradle was not found.")

gradle_content = gradle.read_text(encoding="utf-8")

if "androidx.media3:media3-exoplayer" not in gradle_content:
    dependencies = """
    // ChicoZaa Media3 Native Player
    implementation "androidx.media3:media3-exoplayer:1.5.1"
    implementation "androidx.media3:media3-ui:1.5.1"
    implementation "androidx.media3:media3-exoplayer-hls:1.5.1"
    implementation "androidx.media3:media3-exoplayer-dash:1.5.1"
"""

    updated_gradle, count = re.subn(
        r"(dependencies\s*\{)",
        lambda match: match.group(1) + dependencies,
        gradle_content,
        count=1
    )

    if count == 0:
        raise SystemExit(
            "Could not find dependencies block in app/build.gradle."
        )

    gradle.write_text(updated_gradle, encoding="utf-8")

# تسجيل شاشة المشغل في AndroidManifest
manifest = src / "AndroidManifest.xml"

if not manifest.exists():
    raise SystemExit("AndroidManifest.xml was not found.")

manifest_content = manifest.read_text(encoding="utf-8")

activity = """
        <activity
            android:name="com.sherifto4.chicozaatv.ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:theme="@android:style/Theme.Material.NoActionBar" />
"""

if "ChicoZaaPlayerActivity" not in manifest_content:
    if "</application>" not in manifest_content:
        raise SystemExit("Could not find application tag in manifest.")

    manifest_content = manifest_content.replace(
        "</application>",
        activity + "\n    </application>"
    )

    manifest.write_text(manifest_content, encoding="utf-8")

# تسجيل إضافة المشغل داخل MainActivity
java_folder = src / "java"

main_files = (
    list(java_folder.rglob("MainActivity.kt"))
    + list(java_folder.rglob("MainActivity.java"))
)

if not main_files:
    raise SystemExit("Capacitor MainActivity source was not found.")

main_file = main_files[0]
main_content = main_file.read_text(encoding="utf-8")

if "ChicoZaaPlayerPlugin" not in main_content:
    if main_file.suffix == ".kt":
        import_line = (
            "import com.getcapacitor.BridgeActivity"
        )

        if import_line not in main_content:
            raise SystemExit(
                "Could not locate BridgeActivity import."
            )

        main_content = main_content.replace(
            import_line,
            import_line
            + "\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin"
        )

        class_pattern = (
            r"(class MainActivity\s*:\s*BridgeActivity\(\)\s*\{)"
        )

        replacement = (
            r"\1\n"
            "    override fun onCreate(savedInstanceState: "
            "android.os.Bundle?) {\n"
            "        registerPlugin(ChicoZaaPlayerPlugin::class.java)\n"
            "        super.onCreate(savedInstanceState)\n"
            "    }"
        )

        main_content, count = re.subn(
            class_pattern,
            replacement,
            main_content,
            count=1
        )

    else:
        import_line = (
            "import com.getcapacitor.BridgeActivity;"
        )

        if import_line not in main_content:
            raise SystemExit(
                "Could not locate BridgeActivity import."
            )

        main_content = main_content.replace(
            import_line,
            import_line
            + "\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin;"
        )

        class_pattern = (
            r"(public class MainActivity extends BridgeActivity \{)"
        )

        replacement = (
            r"\1\n"
            "    @Override\n"
            "    public void onCreate(android.os.Bundle savedInstanceState) {\n"
            "        registerPlugin(ChicoZaaPlayerPlugin.class);\n"
            "        super.onCreate(savedInstanceState);\n"
            "    }"
        )

        main_content, count = re.subn(
            class_pattern,
            replacement,
            main_content,
            count=1
        )

    if count == 0:
        raise SystemExit(
            "Could not safely register ChicoZaaPlayerPlugin."
        )

    main_file.write_text(main_content, encoding="utf-8")

print("ChicoZaa Media3 player installed successfully.")
print("Android compileSdkVersion: 35")
