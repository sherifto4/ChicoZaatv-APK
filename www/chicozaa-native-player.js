(function (window) {
    'use strict';
    const PLUGIN_NAME = 'ChicoZaaPlayer';
    let nativePlugin = null;
    let closeListenerAttached = false;
    let nativeSessionOpen = false;
    function getCapacitor() { return window.Capacitor || null; }
    function isAndroidNative() {
        const capacitor = getCapacitor();
        try {
            return !!(capacitor &&
                typeof capacitor.isNativePlatform === 'function' &&
                capacitor.isNativePlatform() &&
                typeof capacitor.getPlatform === 'function' &&
                capacitor.getPlatform() === 'android');
        } catch (_error) { return false; }
    }
    function getPlugin() {
        if (!isAndroidNative()) return null;
        if (!nativePlugin) {
            const capacitor = getCapacitor();
            // Native Capacitor plugins are exposed through Capacitor.Plugins.
            // registerPlugin() is an @capacitor/core module export.
            nativePlugin = capacitor.Plugins && capacitor.Plugins[PLUGIN_NAME]
                ? capacitor.Plugins[PLUGIN_NAME] : null;
        }
        if (nativePlugin && !closeListenerAttached && typeof nativePlugin.addListener === 'function') {
            closeListenerAttached = true;
            const returnToChannels = function () {
                nativeSessionOpen = false;
                if (typeof window.goBack === 'function') window.goBack();
            };
            nativePlugin.addListener('closed', returnToChannels);
            nativePlugin.addListener('failed', function (event) {
                if (typeof window.__chicozaaTryNextServer === 'function') {
                    window.__chicozaaTryNextServer(event && event.message);
                }
            });
        }
        return nativePlugin;
    }
    function canPlay(url, kind) {
        if (kind === 'embed' || typeof url !== 'string' || !url.trim() ||
            !isAndroidNative()) return false;
        try {
            const parsed = new URL(url, window.location.href);
            if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false;
            return !/\.(?:html?|xhtml)$/i.test(parsed.pathname);
        } catch (_error) { return false; }
    }
    async function open(url, kind) {
        const plugin = getPlugin();
        if (!plugin || typeof plugin.open !== 'function') {
            throw new Error('مشغل الفيديو الأصلي غير متصل بالتطبيق');
        }
        nativeSessionOpen = true;
        try {
            await plugin.open({ url: String(url), kind: String(kind || 'file') });
            return true;
        } catch (error) {
            nativeSessionOpen = false;
            throw error;
        }
    }
    async function switchStream(url, kind) {
        const plugin = getPlugin();
        if (!nativeSessionOpen || !plugin || typeof plugin.switchStream !== 'function') return false;
        await plugin.switchStream({ url: String(url), kind: String(kind || 'file') });
        return true;
    }
    window.ChicoZaaNativePlayer = Object.freeze({
        canPlay: canPlay,
        open: open,
        switchStream: switchStream
    });
})(window);
