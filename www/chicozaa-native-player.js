(function (window) {
    'use strict';
    const PLUGIN_NAME = 'ChicoZaaPlayer';
    let nativePlugin = null;
    function getCapacitor() { return window.Capacitor || null; }
    function isAndroidNative() {
        // This bridge is injected only into the generated Android app asset.
        // Do not depend on Capacitor's optional platform helper to suppress HTML playback.
        if (window.__CHICOZAA_ANDROID_APP__ === true) return true;
        const capacitor = getCapacitor();
        try {
            return !!(capacitor &&
                typeof capacitor.isNativePlatform === 'function' &&
                capacitor.isNativePlatform() &&
                typeof capacitor.getPlatform === 'function' &&
                capacitor.getPlatform() === 'android' &&
                typeof capacitor.registerPlugin === 'function');
        } catch (_error) { return false; }
    }
    function getPlugin() {
        if (!isAndroidNative()) return null;
        if (nativePlugin) return nativePlugin;

        const capacitor = getCapacitor();
        if (!capacitor) {
            throw new Error('جسر Capacitor الأصلي غير متاح داخل التطبيق.');
        }

        // The native plugin is registered in MainActivity before BridgeActivity
        // creates its bridge. Capacitor 6 exposes that registration here.
        const plugins = capacitor.Plugins || {};
        if (plugins[PLUGIN_NAME]) {
            nativePlugin = plugins[PLUGIN_NAME];
            return nativePlugin;
        }

        // Keep compatibility with builds that expose the registration helper globally.
        if (typeof capacitor.registerPlugin === 'function') {
            nativePlugin = capacitor.registerPlugin(PLUGIN_NAME);
            return nativePlugin;
        }

        const registered = Array.isArray(capacitor.PluginHeaders)
            ? capacitor.PluginHeaders.map(item => item && item.name).filter(Boolean)
            : [];
        throw new Error(
            'إضافة ChicoZaaPlayer غير مسجلة في Android. الإضافات المتاحة: ' +
            (registered.join(', ') || 'لا توجد إضافات ظاهرة')
        );
    }

    function showError(message) {
        try {
            let notice = document.getElementById('chicozaa-native-launch-error');
            if (!notice) {
                notice = document.createElement('div');
                notice.id = 'chicozaa-native-launch-error';
                notice.setAttribute('role', 'alert');
                notice.style.cssText = 'position:fixed;z-index:2147483647;left:16px;right:16px;top:18%;padding:16px;border:1px solid #ff5252;border-radius:14px;background:#171717;color:#fff;text-align:center;font: bold 14px/1.6 sans-serif;box-shadow:0 8px 30px #000b';
                document.body.appendChild(notice);
            }
            notice.textContent = String(message || 'تعذر فتح المشغل.');
            notice.style.display = 'block';
        } catch (_ignored) {}
    }
    function canPlay(url, kind) {
        if (!['hls', 'dash', 'file', 'embed'].includes(String(kind || 'file').toLowerCase()) || typeof url !== 'string' || !url.trim() || !isAndroidNative()) return false;
        try {
            const parsed = new URL(url, window.location.href);
            return parsed.protocol === 'http:' || parsed.protocol === 'https:';
        } catch (_error) { return false; }
    }
    const SERVER_DEFINITIONS = [
        ['url', 'الأساسي'],
        ['hd', 'HD'],
        ['sd', 'SD'],
        ['low', 'Low'],
        ['backup1', 'احتياطي 1'],
        ['backup2', 'احتياطي 2']
    ];
    function detectKind(value) {
        try {
            const parsed = new URL(String(value), window.location.href);
            const path = parsed.pathname.toLowerCase();
            if (/\.m3u8$/.test(path)) return 'hls';
            if (/\.mpd$/.test(path)) return 'dash';
            if (/\.(mp4|m4v|mov|webm|ogv|ogg|mp3|m4a|aac|ts)$/.test(path)) return 'file';
            if (/\/(embed|player|video)\//.test(path) || /[?&](embed|iframe)=true(?:&|$)/i.test(parsed.search)) return 'embed';
            return 'file';
        } catch (_error) { return 'file'; }
    }
    function collectServers(streamData) {
        if (!streamData || typeof streamData !== 'object') return [];
        return SERVER_DEFINITIONS.map(([key, label]) => {
            const value = streamData[key];
            if (typeof value !== 'string' || !/^https?:\/\//i.test(value.trim())) return null;
            return { key, label, url: value.trim(), kind: detectKind(value) };
        }).filter(Boolean);
    }
    async function logEvent(source, message) {
        try {
            const plugin = getPlugin();
            if (plugin && typeof plugin.logEvent === 'function') {
                await plugin.logEvent({ source: String(source || 'WEB'), message: String(message || 'Unknown error') });
            }
        } catch (_ignored) {}
    }
    async function exportDiagnostics() {
        const plugin = getPlugin();
        if (!plugin || typeof plugin.exportDiagnostics !== 'function') {
            throw new Error('ميزة تصدير تقرير الأخطاء غير متاحة');
        }
        return plugin.exportDiagnostics();
    }
    async function open(url, kind, streamData, selectedServer) {
        try {
            const plugin = getPlugin();
            if (!plugin || typeof plugin.open !== 'function') {
                throw new Error('دالة فتح SHERIF PLAYER غير متاحة في إضافة Android.');
            }
            const servers = collectServers(streamData);
            await plugin.open({
                url: String(url),
                kind: String(kind || "file"),
                serversJson: JSON.stringify(servers),
                selectedServer: String(selectedServer || '')
            });
            return true;
        } catch (error) {
            const message = error && error.message ? error.message : String(error);
            showError('تعذر فتح المشغل: ' + message);
            await logEvent('JS_OPEN_PLAYER_ERROR', error && (error.stack || error.message) || String(error));
            throw error;
        }
    }
    function installDiagnosticsShortcut() {
        const mount = async function () {
            try {
                const plugin = getPlugin();
                if (!plugin || typeof plugin.hasDiagnostics !== 'function') return;
                const status = await plugin.hasDiagnostics();
                if (!status || !status.available || document.getElementById('chicozaa-diagnostics-export')) return;
                const button = document.createElement('button');
                button.id = 'chicozaa-diagnostics-export';
                button.type = 'button';
                button.textContent = 'إرسال تقرير الأخطاء';
                button.setAttribute('aria-label', 'حفظ تقرير أخطاء ChicoZaa');
                button.style.cssText = 'position:fixed;z-index:2147483647;left:12px;bottom:18px;padding:12px 15px;border:1px solid #ff5252;border-radius:22px;background:#171717;color:#fff;font:bold 13px sans-serif;box-shadow:0 3px 16px #0008;';
                button.addEventListener('click', async function () {
                    button.disabled = true;
                    button.textContent = 'جاري حفظ التقرير...';
                    try {
                        await exportDiagnostics();
                        button.textContent = 'تم حفظ التقرير';
                        window.alert('تم حفظ تقرير الأخطاء باسم ChicoZaa-Diagnostics.txt داخل مجلد التنزيلات. ابعته هنا كمرفق.');
                    } catch (error) {
                        button.textContent = 'تعذر حفظ التقرير';
                        window.alert(error && error.message ? error.message : 'تعذر حفظ التقرير');
                        button.disabled = false;
                    }
                });
                document.body.appendChild(button);
            } catch (_error) {}
        };
        if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, { once: true });
        else mount();
    }
    window.ChicoZaaNativePlayer = Object.freeze({
        isAndroidNative: isAndroidNative,
        canPlay: canPlay,
        open: open,
        logEvent: logEvent,
        exportDiagnostics: exportDiagnostics,
        showError: showError
    });
    window.addEventListener('error', function (event) {
        logEvent('WEBVIEW_JS_ERROR', (event.message || 'JavaScript error') + ' at ' + (event.filename || '') + ':' + (event.lineno || 0));
    });
    window.addEventListener('unhandledrejection', function (event) {
        const reason = event.reason;
        logEvent('WEBVIEW_PROMISE_REJECTION', reason && (reason.stack || reason.message) || String(reason));
    });
    // Verify the native plugin after Capacitor has injected its bridge scripts.
    window.addEventListener('load', function () {
        if (!isAndroidNative()) return;
        try {
            const plugin = getPlugin();
            if (!plugin || typeof plugin.open !== 'function') {
                throw new Error('إضافة ChicoZaaPlayer لا تحتوي على دالة open.');
            }
            console.info('[ChicoZaa] Native player bridge ready.');
        } catch (error) {
            const message = error && error.message ? error.message : String(error);
            console.error('[ChicoZaa] Native player bridge unavailable:', error);
            showError('مشغل SHERIF PLAYER غير متصل: ' + message);
        }
    }, { once: true });

    installDiagnosticsShortcut();
})(window);
