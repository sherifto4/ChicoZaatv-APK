
from pathlib import Path
import re

ROOT = Path("android")
APP = ROOT / "app"
SRC = APP / "src/main"
PACKAGE = "com.sherifto4.chicozaatv"
JAVA_DIR = SRC / "java/com/sherifto4/chicozaatv"

if not APP.exists():
    raise SystemExit("Android app folder was not found.")

# 1. Set compile SDK to 35
variables = ROOT / "variables.gradle"

if not variables.exists():
    raise SystemExit("variables.gradle was not found.")

content = variables.read_text(encoding="utf-8")

updated, count = re.subn(
    r"(?m)^(\s*compileSdkVersion\s*=\s*)\d+",
    r"\g<1>35",
    content,
    count=1
)

if count:
    variables.write_text(updated, encoding="utf-8")
elif not re.search(r"(?m)^\s*compileSdkVersion\s*=\s*35\s*$", content):
    raise SystemExit("Could not set compileSdkVersion to 35.")

# 2. Create native player Java sources
JAVA_DIR.mkdir(parents=True, exist_ok=True)

plugin_java = r'''package com.sherifto4.chicozaatv;

import android.content.Intent;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name = "ChicoZaaPlayer")
public class ChicoZaaPlayerPlugin extends Plugin {

    @PluginMethod
    public void open(PluginCall call) {
        String url = call.getString("url");

        if (url == null) {
            call.reject("رابط الفيديو غير صالح");
            return;
        }

        url = url.trim();

        if (!(url.startsWith("https://") || url.startsWith("http://"))) {
            call.reject("رابط الفيديو غير صالح");
            return;
        }

        Intent intent = new Intent(getContext(), ChicoZaaPlayerActivity.class);
        intent.putExtra(ChicoZaaPlayerActivity.EXTRA_URL, url);
        getContext().startActivity(intent);
        call.resolve();
    }
}
'''

activity_java = r'''package com.sherifto4.chicozaatv;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.widget.FrameLayout;

import androidx.media3.common.MediaItem;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.ui.PlayerView;

public class ChicoZaaPlayerActivity extends Activity {

    public static final String EXTRA_URL = "chicozaa_media_url";
    private ExoPlayer exoPlayer;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_FULLSCREEN
            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        );

        String url = getIntent().getStringExtra(EXTRA_URL);

        if (url == null || url.trim().isEmpty()) {
            finish();
            return;
        }

        PlayerView playerView = new PlayerView(this);
        playerView.setUseController(true);
        playerView.setControllerShowTimeoutMs(3000);
        playerView.setShowBuffering(PlayerView.SHOW_BUFFERING_ALWAYS);

        playerView.setLayoutParams(
            new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        );

        setContentView(playerView);

        exoPlayer = new ExoPlayer.Builder(this).build();
        playerView.setPlayer(exoPlayer);

        exoPlayer.setMediaItem(MediaItem.fromUri(url));
        exoPlayer.prepare();
        exoPlayer.setPlayWhenReady(true);
    }

    @Override
    protected void onStop() {
        super.onStop();

        if (exoPlayer != null) {
            exoPlayer.release();
            exoPlayer = null;
        }
    }
}
'''

(JAVA_DIR / "ChicoZaaPlayerPlugin.java").write_text(
    plugin_java, encoding="utf-8"
)

(JAVA_DIR / "ChicoZaaPlayerActivity.java").write_text(
    activity_java, encoding="utf-8"
)

# 3. Add Media3 dependencies
gradle = APP / "build.gradle"

if not gradle.exists():
    raise SystemExit("app/build.gradle was not found.")

gradle_content = gradle.read_text(encoding="utf-8")

dependencies = [
    'implementation "androidx.media3:media3-exoplayer:1.5.1"',
    'implementation "androidx.media3:media3-ui:1.5.1"',
    'implementation "androidx.media3:media3-exoplayer-hls:1.5.1"',
    'implementation "androidx.media3:media3-exoplayer-dash:1.5.1"',
]

for dependency in dependencies:
    if dependency not in gradle_content:
        match = re.search(r"dependencies\s*\{", gradle_content)
        if not match:
            raise SystemExit("Could not find dependencies block.")

        pos = match.end()
        gradle_content = (
            gradle_content[:pos]
            + "\n    " + dependency
            + gradle_content[pos:]
        )

gradle.write_text(gradle_content, encoding="utf-8")

# 4. Register player Activity in manifest
manifest = SRC / "AndroidManifest.xml"

if not manifest.exists():
    raise SystemExit("AndroidManifest.xml was not found.")

manifest_content = manifest.read_text(encoding="utf-8")

activity_entry = '''
        <activity
            android:name=".ChicoZaaPlayerActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="unspecified"
            android:theme="@android:style/Theme.Material.NoActionBar" />
'''

if "ChicoZaaPlayerActivity" not in manifest_content:
    if "</application>" not in manifest_content:
        raise SystemExit("Manifest application tag was not found.")

    manifest_content = manifest_content.replace(
        "</application>",
        activity_entry + "\n    </application>"
    )

    manifest.write_text(manifest_content, encoding="utf-8")

# 5. Register plugin in Capacitor MainActivity
java_root = SRC / "java"
main_files = list(java_root.rglob("MainActivity.java"))

if not main_files:
    raise SystemExit("MainActivity.java was not found.")

main_file = main_files[0]
main_content = main_file.read_text(encoding="utf-8")

import_statement = (
    "import com.sherifto4.chicozaatv.ChicoZaaPlayerPlugin;"
)

if import_statement not in main_content:
    bridge_import = "import com.getcapacitor.BridgeActivity;"

    if bridge_import not in main_content:
        raise SystemExit("BridgeActivity import was not found.")

    main_content = main_content.replace(
        bridge_import,
        bridge_import + "\n" + import_statement
    )

if "registerPlugin(ChicoZaaPlayerPlugin.class)" not in main_content:
    pattern = r"(public class MainActivity extends BridgeActivity\s*\{)"

    replacement = (
        r"\1\n"
        "    @Override\n"
        "    public void onCreate(android.os.Bundle savedInstanceState) {\n"
        "        registerPlugin(ChicoZaaPlayerPlugin.class);\n"
        "        super.onCreate(savedInstanceState);\n"
        "    }\n"
    )

    main_content, count = re.subn(
        pattern, replacement, main_content, count=1
    )

    if count != 1:
        raise SystemExit("Could not register the native player safely.")

main_file.write_text(main_content, encoding="utf-8")

print("ChicoZaa Media3 Java player installed successfully.")
print("compileSdkVersion: 35")
print("Native player classes generated as Java.")
