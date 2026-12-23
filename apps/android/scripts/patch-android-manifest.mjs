import { readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const manifestPath = resolve("android/app/src/main/AndroidManifest.xml");
let xml = await readFile(manifestPath, "utf8");
const permissions = [
  "android.permission.INTERNET",
  "android.permission.ACCESS_NETWORK_STATE",
  "android.permission.CAMERA",
  "android.permission.RECORD_AUDIO",
  "android.permission.MODIFY_AUDIO_SETTINGS",
  "android.permission.POST_NOTIFICATIONS"
];
for (const permission of permissions) {
  const declaration = `    <uses-permission android:name="${permission}" />`;
  if (!xml.includes(permission)) {
    xml = xml.replace("<application", `${declaration}\n    <application`);
  }
}
await writeFile(manifestPath, xml, "utf8");
console.log("Permissions Android AGORA configurées.");
