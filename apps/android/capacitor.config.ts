import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "fr.agora.mobile",
  appName: "AGORA",
  webDir: "../../web/dist",
  bundledWebRuntime: false,
  android: {
    allowMixedContent: false
  }
};

export default config;
