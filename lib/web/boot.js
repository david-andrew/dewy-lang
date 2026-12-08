// start the program once all runtime modules are registered
if (typeof DEWY_WASM !== "undefined") {
  const bin = typeof atob === "function" ? Uint8Array.from(atob(DEWY_WASM), c => c.charCodeAt(0)) : Buffer.from(DEWY_WASM, "base64");
  if (typeof window !== "undefined") {
    const fail = (e) => { const l = document.getElementById("log"); l.style.display = "block"; const d = document.createElement("div"); d.style.color = "#f77"; d.textContent = "error: " + dewy.errorText(e); l.appendChild(d); };
    window.addEventListener("error", (ev) => fail(ev.error || ev.message));
    window.addEventListener("load", () => { try { const r = dewy.run(bin); if (r && r.catch) r.catch(fail); } catch (e) { fail(e); } });
  } else dewy.run(bin);
}
