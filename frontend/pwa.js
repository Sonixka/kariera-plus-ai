// Registrace Service Workeru
if ("serviceWorker" in navigator) {
  window.addEventListener("load", async () => {
    try {
      const registration = await navigator.serviceWorker.register("./sw.js");

      console.log("PWA: Service Worker je aktivní.", registration.scope);
    } catch (error) {
      console.error("PWA: Registrace Service Workeru selhala:", error);
    }
  });
}
