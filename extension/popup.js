chrome.storage.local.get(["url", "tok"], v => { url.value = v.url || ""; });
save.onclick = () => chrome.storage.local.set({ url: url.value.replace(/\/$/, ""), tok: tok.value }, () => { st.textContent = "Saved. Keep an ÖBB tab open."; });
