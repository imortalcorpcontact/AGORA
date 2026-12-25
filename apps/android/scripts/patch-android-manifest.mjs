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
const applicationTag = xml.match(/<application\b[^>]*>/);
if (!applicationTag) {
  throw new Error("Balise <application> introuvable dans AndroidManifest.xml.");
}
let application = applicationTag[0];
for (const [attribute, value] of [
  ["android:usesCleartextTraffic", "false"],
  ["android:allowBackup", "false"]
]) {
  const pattern = new RegExp(attribute + '="[^"]*"');
  if (pattern.test(application)) {
    application = application.replace(pattern, `${attribute}="${value}"`);
  } else {
    application = application.replace(/>$/, ` ${attribute}="${value}">`);
  }
}
xml = xml.replace(applicationTag[0], application);

await writeFile(manifestPath, xml, "utf8");
console.log("Permissions Android AGORA configurées.");


// Keep the generated Android project compatible with the AndroidX WorkManager
// version used by the Capacitor OTA updater.
const variablesPath = resolve("android/variables.gradle");
let variables = await readFile(variablesPath, "utf8");
if (!/compileSdkVersion\s*=\s*\d+/.test(variables)) {
  throw new Error("compileSdkVersion not found in android/variables.gradle");
}
variables = variables.replace(/compileSdkVersion\s*=\s*\d+/, "compileSdkVersion = 35");
variables = variables.replace(/targetSdkVersion\s*=\s*\d+/, "targetSdkVersion = 35");
await writeFile(variablesPath, variables, "utf8");

const rootGradlePath = resolve("android/build.gradle");
let rootGradle = await readFile(rootGradlePath, "utf8");
rootGradle = rootGradle.replace(
  /com\.android\.tools\.build:gradle:[0-9.]+/g,
  "com.android.tools.build:gradle:8.6.1"
);
if (!rootGradle.includes("com.android.tools.build:gradle:8.6.1")) {
  throw new Error("Unable to set Android Gradle Plugin 8.6.1");
}
await writeFile(rootGradlePath, rootGradle, "utf8");

const wrapperPath = resolve("android/gradle/wrapper/gradle-wrapper.properties");
let wrapper = await readFile(wrapperPath, "utf8");
wrapper = wrapper.replace(/gradle-[0-9.]+-all\.zip/, "gradle-8.7-all.zip");
if (!wrapper.includes("gradle-8.7-all.zip")) {
  throw new Error("Unable to set Gradle 8.7 wrapper");
}
await writeFile(wrapperPath, wrapper, "utf8");
console.log("Android compile/target SDK 35, AGP 8.6.1 et Gradle 8.7 configurés.");

const appGradlePath = resolve("android/app/build.gradle");
let appGradle = await readFile(appGradlePath, "utf8");
appGradle = appGradle.replace(/versionCode\s+\d+/, "versionCode 2");
appGradle = appGradle.replace(/versionName\s+["'][^"']+["']/, 'versionName "1.0.0"');
if (!appGradle.includes("versionCode 2") || !appGradle.includes('versionName "1.0.0"')) {
  throw new Error("Unable to set AGORA Android version 1.0.0 (code 2)");
}
await writeFile(appGradlePath, appGradle, "utf8");
console.log("Version native AGORA 1.0.0 (versionCode 2) configurée.");
