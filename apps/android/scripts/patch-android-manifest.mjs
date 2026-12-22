import { readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const manifestPath = resolve("android/app/src/main/AndroidManifest.xml");
let xml = await readFile(manifestPath, "utf8");
const permissions = [
  "android.permission.INTERNET",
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
const applicationTag = xml.match(/<application\\b[^>]*>/);
if (!applicationTag) {
  throw new Error("Balise <application> introuvable dans AndroidManifest.xml.");
}
let application = applicationTag[0];
for (const [attribute, value] of [
  ["android:usesCleartextTraffic", "false"],
  ["android:allowBackup", "false"]
]) {
  const escaped = attribute.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\await writeFile(manifestPath, xml, "utf8");");
  const pattern = new RegExp(escaped + '="[^"]*"');
  if (pattern.test(application)) {
    application = application.replace(pattern, `${attribute}="${value}"`);
  } else {
    application = application.replace(/>$/, ` ${attribute}="${value}">`);
  }
}
xml = xml.replace(applicationTag[0], application);

await writeFile(manifestPath, xml, "utf8");
console.log("Permissions Android AGORA configurées.");
