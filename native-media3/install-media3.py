from pathlib import Path
import re, shutil
root = Path("android")
app = root / "app"
src = app / "src/main"
pkg = src / "java/com/sherifto4/chicozaatv"
pkg.mkdir(parents=True, exist_ok=True)
template = Path("native-media3/src/main/java/com/sherifto4/chicozaatv")
for name in ("ChicoZaaPlayerPlugin.kt", "ChicoZaaPlayerActivity.kt"):
    shutil.copy2(template / name, pkg / name)

gradle = app / "build.gradle"
g = gradle.read_text(encoding="utf-8")
if "androidx.media3:media3-exoplayer" not in g:
    deps = """
    // Isolated ChicoZaa Media3 player
    implementation "androidx.media3:media3-exoplayer:1.5.1"
    implementation "androidx.media3:media3-ui:1.5.1"
    implementation "androidx.media3:media3-exoplayer-hls:1.5.1"
    implementation "androidx.media3:media3-exoplayer-dash:1.5.1"
"""
    g = re.sub(r"(dependencies\s*\{)", lambda m: m.group(1) + deps, g, count=1)
    gradle.write_text(g, encoding="utf-8")

manifest = src / "AndroidManifest.xml"
m = manifest.read_text(encoding="utf-8")
activity = """
        <activity
            android:name="com.sherifto4.chicozaatv.ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:theme="@android:style/Theme.Material.NoActionBar" />
"""
if "ChicoZaaPlayerActivity" not in m:
    m = m.replace("</application>", activity + "\n    </application>")
manifest.write_text(m, encoding="utf-8")

mains = list((src / "java").rglob("MainActivity.kt")) + list((src / "java").rglob("MainActivity.java"))
if not mains:
    raise SystemExit("Capacitor MainActivity source was not found")
main = mains[0]
code = main.read_text(encoding="utf-8")
if "ChicoZaaPlayerPlugin" not in code:
    if main.suffix == ".kt":
        code = code.replace(
            "import com.getcapacitor.BridgeActivity",
            "import com.getcapacitor.BridgeActivity\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin"
        )
        if "import com.getcapacitor.BridgeActivity" not in code:
            raise SystemExit("Could not locate BridgeActivity import in MainActivity.kt")
        code = re.sub(
            r"(class MainActivity\s*:\s*BridgeActivity\(\)\s*\{)",
            r"\1\n    override fun onCreate(savedInstanceState: android.os.Bundle?) {\n        registerPlugin(ChicoZaaPlayerPlugin::class.java)\n        super.onCreate(savedInstanceState)\n    }",
            code, count=1
        )
    else:
        code = code.replace(
            "import com.getcapacitor.BridgeActivity;",
            "import com.getcapacitor.BridgeActivity;\nimport com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin;"
        )
        code = code.replace(
            "public class MainActivity extends BridgeActivity {",
            "public class MainActivity extends BridgeActivity {\n    @Override\n    public void onCreate(android.os.Bundle savedInstanceState) {\n        registerPlugin(ChicoZaaPlayerPlugin.class);\n        super.onCreate(savedInstanceState);\n    }"
        )
    if "registerPlugin(ChicoZaaPlayerPlugin" not in code:
        raise SystemExit("Could not safely register ChicoZaaPlayerPlugin in MainActivity")
    main.write_text(code, encoding="utf-8")

print("Media3 native player installed.")
