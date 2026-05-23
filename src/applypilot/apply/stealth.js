// Stealth script: hardens browser fingerprint against bot detection services.
// Injected via Playwright MCP as a browser_evaluate call at the start of
// each job application session.
//
// This overrides known bot-detection signals that services like
// Cloudflare, DataDome, and PerimeterX check for.

(function () {
  "use strict";

  // ---------------------------------------------------------------------------
  // 1. navigator.webdriver — the most common bot detection signal
  // ---------------------------------------------------------------------------
  // Chrome with --disable-blink-features=AutomationControlled should already
  // hide this, but we add defense-in-depth by redefining the property.
  if (navigator.webdriver !== undefined) {
    try {
      Object.defineProperty(navigator, "webdriver", {
        get: () => false,
        configurable: true,
        enumerable: false,
      });
    } catch (e) {
      // Some environments don't allow redefining navigator.webdriver
    }
  }

  // ---------------------------------------------------------------------------
  // 2. navigator.plugins — real Chrome has a PluginArray (length > 0)
  //    Automated Chrome has plugins.length === 0
  // ---------------------------------------------------------------------------
  if (!navigator.plugins || navigator.plugins.length === 0) {
    try {
      // Create a fake PluginArray with realistic-looking entries
      const fakePlugins = [
        {
          name: "Chrome PDF Plugin",
          filename: "internal-pdf-viewer",
          description: "Portable Document Format",
          mimeTypes: [{ type: "application/pdf", suffixes: "pdf" }],
        },
        {
          name: "Chrome PDF Viewer",
          filename: "mhjfbmdgcfjbbbaeojoftfzzwounlifr",
          description: "Chromium PDF Plugin",
          mimeTypes: [{ type: "application/pdf", suffixes: "pdf" }],
        },
        {
          name: "Native Client",
          filename: "internal-nacl-plugin",
          description: "Native Client Executable Loader",
          mimeTypes: [
            { type: "application/x-nacl", suffixes: "nexe" },
            { type: "application/x-ppapi-nacl-elf", suffixes: "elf" },
          ],
        },
      ];

      // Build a PluginArray-like object
      const pluginArray = fakePlugins.map((p) => {
        const mimeTypes = p.mimeTypes.map((m) => ({
          type: m.type,
          suffixes: m.suffixes,
          enabledPlugin: pluginArray,
        }));
        return Object.assign(
          function () {},
          {
            name: p.name,
            filename: p.filename,
            description: p.description,
            length: mimeTypes.length,
            0: mimeTypes[0] || null,
            1: mimeTypes[1] || null,
          }
        );
      });

      // Make it array-like
      pluginArray.item = function (index) {
        return this[index] || null;
      };
      pluginArray.namedItem = function (name) {
        return this.find((p) => p.name === name) || null;
      };
      pluginArray[Symbol.iterator] = function* () {
        for (const p of fakePlugins) yield p;
      };

      Object.defineProperty(navigator, "plugins", {
        get: () => pluginArray,
        configurable: true,
      });
    } catch (e) {
      // Cannot redefine — stealth already active
    }
  }

  // ---------------------------------------------------------------------------
  // 3. navigator.languages — automated Chrome may have only ["en"]
  //    Real Chrome typically has ["en-US", "en", ...]
  // ---------------------------------------------------------------------------
  if (!navigator.languages || navigator.languages.length < 2) {
    try {
      Object.defineProperty(navigator, "languages", {
        get: () => ["en-US", "en"],
        configurable: true,
      });
    } catch (e) {
      // Cannot redefine
    }
  }

  // ---------------------------------------------------------------------------
  // 4. window.chrome — ensure Chrome-specific objects exist
  //    Automated Chrome may have a partial chrome object
  // ---------------------------------------------------------------------------
  if (window.chrome) {
    // Ensure runtime exists (some bot detectors check chrome.runtime)
    if (!window.chrome.runtime) {
      window.chrome.runtime = {
        connect: function () {},
        sendMessage: function () {},
        onMessage: { addListener: function () {} },
      };
    }
  }

  // ---------------------------------------------------------------------------
  // 5. window.chrome.loadTimes — removed in newer Chrome but some detectors
  //    still check for its presence/absence pattern
  // ---------------------------------------------------------------------------
  // Leave as-is; don't add it back.

  // ---------------------------------------------------------------------------
  // 6. navigator.connection — real mobile/tablet devices have this
  //    Desktop Chrome may not. Don't add it — it's not a strong signal.
  // ---------------------------------------------------------------------------

  // ---------------------------------------------------------------------------
  // 7. navigator.hardwareConcurrency — real devices vary (2-16+)
  //    Don't override — it's already set to the real value.
  // ---------------------------------------------------------------------------

  // ---------------------------------------------------------------------------
  // 8. screen resolution — already set by --window-size flag.
  //    Don't override; that would be detectable.
  // ---------------------------------------------------------------------------

  // ---------------------------------------------------------------------------
  // 9. Permissions API — override to always return "denied" for sensitive perms
  // ---------------------------------------------------------------------------
  const originalQueryPermissions = window.navigator.permissions?.query;
  if (originalQueryPermissions) {
    const sensitivePerms = ["camera", "microphone", "notifications", "geolocation"];
    window.navigator.permissions.query = function (queryObj) {
      const req = typeof queryObj === "string" ? queryObj : queryObj?.name;
      if (sensitivePerms.includes(req)) {
        return Promise.resolve({
          state: "denied",
          onchange: null,
          addEventListener: () => {},
          removeEventListener: () => {},
          dispatchEvent: () => false,
        });
      }
      return originalQueryPermissions.call(this, queryObj);
    };
  }

  // ---------------------------------------------------------------------------
  // 10. Remove automation-related properties from the prototype chain
  // ---------------------------------------------------------------------------
  // Some detectors check for __proto__ patterns left by automation tools.
  // We don't add any, but we ensure nothing was added.
  if (window.__playwright) {
    delete window.__playwright;
  }
  if (window.__puppeteer_version__) {
    delete window.__puppeteer_version__;
  }
  if (window.webdriver) {
    delete window.webdriver;
  }

  // ---------------------------------------------------------------------------
  // Done — return a status object for logging
  // ---------------------------------------------------------------------------
  return {
    webdriver: navigator.webdriver,
    pluginsCount: navigator.plugins?.length || 0,
    languages: navigator.languages?.join(",") || "",
    chromeRuntime: !!window.chrome?.runtime,
    stealthApplied: true,
  };
})();