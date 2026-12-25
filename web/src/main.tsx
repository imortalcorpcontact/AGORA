import { Capacitor } from "@capacitor/core";
import { App as NativeApp } from "@capacitor/app";
import { CapacitorUpdater } from "@capgo/capacitor-updater";
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./rework.css";
import { applySavedBackground } from "./components/BackgroundStudio";

applySavedBackground();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode><App /></React.StrictMode>,
);

if ("serviceWorker" in navigator && import.meta.env.PROD && !Capacitor.isNativePlatform()) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js");
  });
}

if (Capacitor.isNativePlatform()) {
  void NativeApp.addListener("backButton", ({ canGoBack }) => {
    if (canGoBack) window.history.back();
    else void NativeApp.exitApp();
  });
  void CapacitorUpdater.notifyAppReady().catch((error) => {
    console.error("AGORA native bundle readiness check failed", error);
  });
}
