chrome.storage.local.get(["url", "tok"], v => {
  if (v.url) url.value = v.url;
  st.textContent = v.tok ? "Token saved. Keep Chrome open." : "No token saved yet.";
});
save.onclick = () => chrome.storage.local.set({ url: url.value.trim().replace(/\/$/, ""), tok: tok.value.trim() }, () => {
  tok.value = "";
  st.textContent = "Saved. Keep Chrome open; an ÖBB tab opens by itself.";
});
