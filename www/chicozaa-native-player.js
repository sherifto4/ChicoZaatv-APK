/*
 * ChicoZaa isolated native-player bridge.
 * Deliberately does not replace the existing web player automatically.
 * Existing Supabase, server selection, HLS/DASH and Embed flows remain unchanged.
 */
(function () {
  'use strict';

  window.ChicoZaaNativePlayer = {
    isAvailable: function () {
      return !!(window.Capacitor &&
        window.Capacitor.isNativePlatform &&
        window.Capacitor.isNativePlatform() &&
        window.Capacitor.Plugins &&
        window.Capacitor.Plugins.ChicoZaaPlayer);
    },

    open: async function (url, title) {
      if (!this.isAvailable()) {
        throw new Error('مشغل ChicoZaa الأصلي غير متاح على هذا الجهاز');
      }
      if (typeof url !== 'string' || !/^https?:\/\//i.test(url)) {
        throw new Error('رابط الفيديو غير صالح');
      }
      return window.Capacitor.Plugins.ChicoZaaPlayer.open({
        url: url,
        title: title || 'ChicoZaa'
      });
    }
  };
})();
