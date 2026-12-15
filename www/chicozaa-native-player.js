(function (window) {
    'use strict';

    const PLUGIN_NAME = 'ChicoZaaPlayer';
    const DIRECT_MEDIA_EXTENSION = /\.(?:m3u8|mpd|mp4|m4v|webm|mp3|m4a|aac|ts)$/i;
    let nativePlugin = null;

    function getCapacitor() {
        return window.Capacitor || null;
    }

    function isAndroidNative() {
        const capacitor = getCapacitor();
        try {
            return !!(
                capacitor &&
                typeof capacitor.isNativePlatform === 'function' &&
                capacitor.isNativePlatform() &&
                typeof capacitor.getPlatform === 'function' &&
                capacitor.getPlatform() === 'android' &&
                typeof capacitor.registerPlugin === 'function'
            );
        } catch (_error) {
            return false;
        }
    }

    function getPlugin() {
        if (!isAndroidNative()) return null;

        if (!nativePlugin) {
            const capacitor = getCapacitor();
            nativePlugin = capacitor.registerPlugin(PLUGIN_NAME);
        }

        return nativePlugin;
    }

    function canPlay(url, kind) {
        if (kind === 'embed' || typeof url !== 'string' || !url.trim()) {
            return false;
        }

        if (!isAndroidNative()) return false;

        try {
            const parsed = new URL(url, window.location.href);
            if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
                return false;
            }

            // Only route formats supported by this Media3 setup.
            // Embed pages and unknown/extensionless URLs remain on the web player.
            return DIRECT_MEDIA_EXTENSION.test(parsed.pathname);
        } catch (_error) {
            return false;
        }
    }

    async function open(url) {
        const plugin = getPlugin();
        if (!plugin || typeof plugin.open !== 'function') {
            return false;
        }

        await plugin.open({ url: String(url) });
        // Resolves after the native player closes; rejects on playback errors.
        return true;
    }

    window.ChicoZaaNativePlayer = Object.freeze({
        canPlay: canPlay,
        open: open
    });
})(window);
