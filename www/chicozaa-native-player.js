(function (window) {
    'use strict';
    const PLUGIN_NAME = 'ChicoZaaPlayer';
    let nativePlugin = null;
    function getCapacitor() { return window.Capacitor || null; }
    function isAndroidNative() {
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
        if (!nativePlugin) nativePlugin = getCapacitor().registerPlugin(PLUGIN_NAME);
        return nativePlugin;
    }
    function canPlay(url, kind) {
        if (!['hls', 'dash', 'file', 'embed'].includes(String(kind || 'file').toLowerCase()) || typeof url !== 'string' || !url.trim() || !isAndroidNative()) return false;
        try {
            const parsed = new URL(url, window.location.href);
            return parsed.protocol === 'http:' || parsed.protocol === 'https:';
        } catch (_error) { return false; }
    }
    async function open(url, kind) {
        const plugin = getPlugin();
        if (!plugin || typeof plugin.open !== 'function') {
            throw new Error('مشغل SHERIF PLAYER غير متاح على هذا الجهاز');
        }
        await plugin.open({ url: String(url), kind: String(kind || "file") });
        return true;
    }
    window.ChicoZaaNativePlayer = Object.freeze({
        isAndroidNative: isAndroidNative,
        canPlay: canPlay,
        open: open
    });
})(window);
