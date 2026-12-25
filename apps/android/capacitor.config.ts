import type { CapacitorConfig } from "@capacitor/cli";

const agoraOrigin = "https://agora-pi.tail122df5.ts.net";

const config: CapacitorConfig = {
  appId: "fr.agora.mobile",
  appName: "AGORA",
  webDir: "../../web/dist",
  bundledWebRuntime: false,
  android: {
    allowMixedContent: false
  },
  plugins: {
    CapacitorUpdater: {
      appId: "fr.agora.mobile",
      updateUrl: `${agoraOrigin}/api/v1/mobile-updates/check`,
      statsUrl: "",
      autoUpdate: "atBackground",
      version: "1.0.0"
    },
    SplashScreen: {
      launchShowDuration: 1800,
      launchAutoHide: true,
      backgroundColor: "#11121e",
      androidScaleType: "CENTER_CROP"
    },
    StatusBar: {
      style: "LIGHT",
      backgroundColor: "#11121e"
    }
  }
};

export default config;
