import type { CapacitorConfig } from "@capacitor/cli";

const agoraOrigin = "https://agora-pi.tail122df4.ts.net";

const config: CapacitorConfig = {
  appId: "fr.agora.mobile",
  appName: "AGORA",
  webDir: "../../web/dist",
  bundledWebRuntime: false,
  // Load the live AGORA website so web releases appear in the APK without
  // rebuilding or reinstalling it. Capacitor keeps local assets available
  // for the offline error page configured below.
  server: {
    url: agoraOrigin,
    cleartext: false,
    errorPath: "offline.html",
    allowNavigation: ["agora-pi.tail122df4.ts.net"]
  },
  android: {
    allowMixedContent: false
  }
};

export default config;
