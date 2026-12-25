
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
        r"\g<1>36",
        updated
    )

    updated = re.sub(
        r"(\bcompileSdk\s*=?\s*)\d+",
        r"\g<1>36",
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

# SHERIF PLAYER uses current AndroidX/Media3 artifacts that require AGP 8.9.1+.
# Capacitor 6 initially generates AGP 8.2.1, so align the generated build toolchain.
root_text = re.sub(
    r"(com\\.android\\.tools\\.build:gradle:)[0-9.]+",
    r"\\g<1>8.9.1",
    root_text
)
root_text = re.sub(
    r"(com\\.android\\.application['\\\"]?\\s+version\\s+['\\\"])[0-9.]+",
    r"\\g<1>8.9.1",
    root_text
)
root_gradle.write_text(root_text, encoding="utf-8")

wrapper = ANDROID / "gradle" / "wrapper" / "gradle-wrapper.properties"
if not wrapper.is_file():
    raise SystemExit("Gradle wrapper properties were not found.")
wrapper_text = wrapper.read_text(encoding="utf-8")
wrapper_text, wrapper_count = re.subn(
    r"distributionUrl=.*gradle-[0-9.]+-(?:all|bin)\\.zip",
    "distributionUrl=https\\://services.gradle.org/distributions/gradle-8.11.1-bin.zip",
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

# Install the SHERIF player layout, theme and all referenced drawables.
(RES / "layout" / "activity_player.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android" xmlns:app="http://schemas.android.com/apk/res-auto" android:id="@+id/playerRoot" android:layout_width="match_parent" android:layout_height="match_parent" android:background="#000000" android:layoutDirection="ltr">
<FrameLayout android:id="@+id/videoFrame" android:layout_width="match_parent" android:layout_height="match_parent"><androidx.media3.ui.PlayerView android:id="@+id/playerView" android:layout_width="match_parent" android:layout_height="match_parent" android:background="#000000" app:surface_type="texture_view" app:use_controller="false" app:show_buffering="when_playing" app:resize_mode="fit"/></FrameLayout>
<View android:id="@+id/playerDim" android:layout_width="match_parent" android:layout_height="match_parent" android:background="#59000000"/>
<LinearLayout android:id="@+id/playerTopBar" android:layout_width="match_parent" android:layout_height="52dp" android:layout_gravity="top" android:gravity="center_vertical" android:orientation="horizontal" android:paddingStart="5dp" android:paddingEnd="16dp"><TextView android:id="@+id/playerBackButton" android:layout_width="48dp" android:layout_height="48dp" android:gravity="center" android:text="‹" android:textColor="#FFFFFF" android:textSize="36sp"/><TextView android:id="@+id/playerTitle" android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1" android:singleLine="true" android:ellipsize="end" android:text="SHERIF PLAYER" android:textColor="#FFFFFF" android:textSize="15dp"/><TextView android:id="@+id/playerShareButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/></LinearLayout>
<LinearLayout android:id="@+id/playerSettingsOverlay" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_gravity="top" android:layout_marginTop="58dp" android:orientation="vertical"><HorizontalScrollView android:id="@+id/playerToolsContainer" android:layout_width="match_parent" android:layout_height="wrap_content" android:scrollbars="none"><LinearLayout android:id="@+id/playerTools" android:layout_width="wrap_content" android:layout_height="wrap_content" android:orientation="horizontal" android:paddingStart="8dp" android:paddingEnd="8dp"><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/speedButton" style="@style/ReferencePlayerTool" android:text="1×" android:contentDescription="سرعة التشغيل" android:tooltipText="سرعة التشغيل"/><TextView style="@style/ReferencePlayerLabel" android:text="السرعة"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/brightnessButton" style="@style/ReferencePlayerTool" android:text="☀" android:contentDescription="السطوع" android:tooltipText="السطوع"/><TextView style="@style/ReferencePlayerLabel" android:text="السطوع"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/volumeButton" style="@style/ReferencePlayerTool" android:text="♫" android:contentDescription="مستوى الصوت" android:tooltipText="مستوى الصوت"/><TextView style="@style/ReferencePlayerLabel" android:text="الصوت"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/muteButton" style="@style/ReferencePlayerTool" android:text="×" android:contentDescription="كتم الصوت" android:tooltipText="كتم الصوت"/><TextView style="@style/ReferencePlayerLabel" android:text="كتم"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/rotateButton" style="@style/ReferencePlayerTool" android:text="↻" android:contentDescription="تدوير الشاشة" android:tooltipText="تدوير الشاشة"/><TextView style="@style/ReferencePlayerLabel" android:text="تدوير"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/pipButton" style="@style/ReferencePlayerTool" android:text="▣" android:contentDescription="نافذة عائمة" android:tooltipText="نافذة عائمة"/><TextView style="@style/ReferencePlayerLabel" android:text="نافذة"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/nightButton" style="@style/ReferencePlayerTool" android:text="☾" android:contentDescription="الوضع الليلي" android:tooltipText="الوضع الليلي"/><TextView style="@style/ReferencePlayerLabel" android:text="ليلي"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/screenshotButton" style="@style/ReferencePlayerTool" android:text="▣"/><TextView style="@style/ReferencePlayerLabel" android:text="لقطة"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/mirrorButton" style="@style/ReferencePlayerTool" android:text="⇄" android:contentDescription="عكس الصورة" android:tooltipText="عكس الصورة"/><TextView style="@style/ReferencePlayerLabel" android:text="انعكاس"/></LinearLayout><LinearLayout  android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/subtitleSettingsButton" style="@style/ReferencePlayerTool" android:text="⚙" android:contentDescription="إعدادات الصوت والترجمة والتكرار" android:tooltipText="إعدادات الصوت والترجمة والتكرار"/><TextView style="@style/ReferencePlayerLabel" android:text="الإعدادات"/></LinearLayout><LinearLayout android:id="@+id/moreTool" android:layout_width="54dp" android:layout_height="wrap_content" android:gravity="center" android:orientation="vertical"><Button android:id="@+id/moreButton" style="@style/ReferencePlayerTool" android:text="«" android:contentDescription="طي الأدوات" android:tooltipText="طي الأدوات"/><TextView style="@style/ReferencePlayerLabel" android:text="أقل"/></LinearLayout></LinearLayout></HorizontalScrollView><TextView android:id="@+id/playerSettingsTitle" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/></LinearLayout>
<LinearLayout android:id="@+id/centerPlaybackControls" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_gravity="center" android:orientation="horizontal" android:gravity="center"><Button android:id="@+id/rewindButton" style="@style/ReferencePlayerCenter" android:text="↶ 10" android:contentDescription="رجوع عشر ثوانٍ" android:tooltipText="رجوع 10 ثوانٍ"/><Button android:id="@+id/centerPlayButton" style="@style/ReferencePlayerPlay" android:text="▶" android:contentDescription="تشغيل أو إيقاف مؤقت" android:tooltipText="تشغيل أو إيقاف مؤقت"/><Button android:id="@+id/forwardButton" style="@style/ReferencePlayerCenter" android:text="10 ↷" android:contentDescription="تقديم عشر ثوانٍ" android:tooltipText="تقديم 10 ثوانٍ"/></LinearLayout>
<TextView android:id="@+id/gestureFeedback" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_gravity="center" android:padding="12dp" android:background="#CC141414" android:textColor="#FFFFFF" android:textSize="16dp" android:visibility="gone"/>
<LinearLayout android:id="@+id/progressControls" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_gravity="bottom" android:orientation="horizontal" android:gravity="center_vertical" android:paddingStart="24dp" android:paddingEnd="24dp" android:paddingBottom="28dp"><TextView android:id="@+id/currentTimeText" android:layout_width="52dp" android:layout_height="wrap_content" android:gravity="center" android:text="00:00" android:textColor="#FF3344" android:textSize="11dp"/><SeekBar android:id="@+id/playerProgress" android:layout_width="0dp" android:layout_height="48dp" android:layout_weight="1" android:max="1000" android:thumbTint="#E50914" android:progressTint="#E50914" android:progressBackgroundTint="#B3FFFFFF" android:splitTrack="false"/><TextView android:id="@+id/totalTimeText" android:layout_width="52dp" android:layout_height="wrap_content" android:gravity="center" android:text="00:00" android:textColor="#FFFFFF" android:textSize="11dp"/></LinearLayout>
<LinearLayout android:id="@+id/bottomRightControls" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_gravity="bottom|end" android:orientation="horizontal" android:gravity="center" android:layout_marginEnd="8dp" android:layout_marginBottom="3dp" android:background="@android:color/transparent" android:paddingStart="4dp" android:paddingEnd="4dp" android:paddingTop="3dp" android:paddingBottom="3dp">
<LinearLayout android:layout_width="58dp" android:layout_height="wrap_content" android:orientation="vertical" android:gravity="center"><Button android:id="@+id/aspectButton" style="@style/ReferencePlayerBottom" android:text="⛶" android:contentDescription="تغيير أبعاد الفيديو" android:tooltipText="أبعاد الفيديو"/><TextView android:layout_width="match_parent" android:layout_height="wrap_content" android:text="الأبعاد" android:textColor="#FFFFFF" android:textSize="10dp" android:textStyle="bold" android:gravity="center"/></LinearLayout>
<LinearLayout android:layout_width="58dp" android:layout_height="wrap_content" android:orientation="vertical" android:gravity="center"><Button android:id="@+id/lockButton" style="@style/ReferencePlayerBottom" android:text="♙" android:contentDescription="قفل أدوات المشغل" android:tooltipText="قفل الشاشة"/><TextView android:layout_width="match_parent" android:layout_height="wrap_content" android:text="القفل" android:textColor="#FFFFFF" android:textSize="10dp" android:textStyle="bold" android:gravity="center"/></LinearLayout>
</LinearLayout>
<TextView android:id="@+id/playerQualityBadge" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/><TextView android:id="@+id/playerFormatBadge" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/><Button android:id="@+id/fullscreenExitButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/>
<ScrollView android:id="@+id/playerDetailsScroll" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"><LinearLayout android:layout_width="match_parent" android:layout_height="wrap_content" android:orientation="vertical"><TextView android:id="@+id/playerMediaTitle" android:layout_width="wrap_content" android:layout_height="wrap_content"/><TextView android:id="@+id/playerMediaDetails" android:layout_width="wrap_content" android:layout_height="wrap_content"/><Button android:id="@+id/playerDownloadButton" android:layout_width="1dp" android:layout_height="1dp"/><Button android:id="@+id/playerShareAction" android:layout_width="1dp" android:layout_height="1dp"/><Button android:id="@+id/playerSaveButton" android:layout_width="1dp" android:layout_height="1dp"/><Button android:id="@+id/playerFavoriteButton" android:layout_width="1dp" android:layout_height="1dp"/></LinearLayout></ScrollView>
<Button android:id="@+id/qualityButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/><Button android:id="@+id/audioTrackButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/><Button android:id="@+id/subtitleButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/><Button android:id="@+id/fullscreenButton" android:layout_width="1dp" android:layout_height="1dp" android:visibility="gone"/>
</FrameLayout>''', encoding="utf-8")
(RES / "values" / "chicozaa_player_styles.xml").write_text(r'''<resources>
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

<style name="ReferencePlayerTool"><item name="android:layout_width">37dp</item><item name="android:layout_height">37dp</item><item name="android:minWidth">0dp</item><item name="android:minHeight">0dp</item><item name="android:padding">0dp</item><item name="android:background">@drawable/bg_reference_tool_circle</item><item name="android:backgroundTint">@null</item><item name="android:textColor">#FFFFFF</item><item name="android:textSize">21dp</item><item name="android:textAllCaps">false</item><item name="android:stateListAnimator">@null</item></style>
<style name="ReferencePlayerLabel"><item name="android:layout_width">match_parent</item><item name="android:layout_height">wrap_content</item><item name="android:layout_marginTop">4dp</item><item name="android:gravity">center</item><item name="android:textColor">#FFFFFF</item><item name="android:textSize">12dp</item><item name="android:textStyle">bold</item><item name="android:shadowColor">#CC000000</item><item name="android:shadowRadius">2</item><item name="android:includeFontPadding">false</item><item name="android:maxLines">1</item></style>
<style name="ReferencePlayerCenter"><item name="android:layout_width">68dp</item><item name="android:layout_height">60dp</item><item name="android:minWidth">0dp</item><item name="android:minHeight">0dp</item><item name="android:padding">0dp</item><item name="android:background">@drawable/bg_player_glass_control</item><item name="android:backgroundTint">@null</item><item name="android:textColor">#FFFFFF</item><item name="android:textSize">17dp</item><item name="android:textStyle">bold</item><item name="android:textAllCaps">false</item><item name="android:stateListAnimator">@null</item></style>
<style name="ReferencePlayerPlay" parent="ReferencePlayerCenter"><item name="android:layout_width">72dp</item><item name="android:layout_height">72dp</item><item name="android:background">@android:color/transparent</item><item name="android:textSize">38dp</item><item name="android:textColor">#FFFFFFFF</item><item name="android:fontFamily">sans</item></style>
<style name="ReferencePlayerBottom"><item name="android:layout_width">44dp</item><item name="android:layout_height">44dp</item><item name="android:minWidth">0dp</item><item name="android:minHeight">0dp</item><item name="android:padding">0dp</item><item name="android:background">@drawable/bg_player_glass_control</item><item name="android:backgroundTint">@null</item><item name="android:textColor">#FFFFFF</item><item name="android:textSize">24dp</item><item name="android:textAllCaps">false</item><item name="android:stateListAnimator">@null</item></style>
</resources>''', encoding="utf-8")
for name, content in {
    "bg_player_glass_control.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<ripple xmlns:android="http://schemas.android.com/apk/res/android" android:color="#44FFFFFF">
    <item>
        <shape android:shape="oval">
            <solid android:color="#12FFFFFF"/>
            <stroke android:width="1dp" android:color="#55FFFFFF"/>
        </shape>
    </item>
</ripple>''',
    "bg_reference_tool_circle.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="oval">
    <solid android:color="#BDE50914"/>
    <stroke android:width="1dp" android:color="#FFFF6872"/>
    <size android:width="33dp" android:height="33dp"/>
</shape>''',
    "bg_player_settings_glass.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <corners android:radius="16dp" />
    <solid android:color="#D9161116" />
    <stroke android:width="1dp" android:color="#66E50914" />
    <padding
        android:left="2dp"
        android:top="2dp"
        android:right="2dp"
        android:bottom="2dp" />
</shape>''',
    "bg_player_glass_bottom.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<ripple xmlns:android="http://schemas.android.com/apk/res/android" android:color="#44FFFFFF">
    <item>
        <shape android:shape="rectangle">
            <corners android:radius="14dp"/>
            <solid android:color="#12FFFFFF"/>
            <stroke android:width="1dp" android:color="#55FFFFFF"/>
        </shape>
    </item>
</ripple>''',
    "ic_notification_close.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M19,6.41L17.59,5 12,10.59 6.41,5 5,6.41 10.59,12 5,17.59 6.41,19 12,13.41 17.59,19 19,17.59 13.41,12z"/>
</vector>''',
    "bg_category_selected.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android">
    <solid android:color="#E50914" />
    <corners android:radius="24dp" />
    <stroke android:width="1dp" android:color="#FF2438" />
</shape>''',
    "bg_category_normal.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android">
    <solid android:color="#141414" />
    <corners android:radius="24dp" />
    <stroke android:width="1dp" android:color="#33222222" />
</shape>'''
}.items():
    (RES / "drawable" / name).write_text(content, encoding="utf-8")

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
