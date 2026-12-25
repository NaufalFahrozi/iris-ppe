// Gambar kamera dari vision/preview_server.py. Hanya dicoba kalau dashboard dibuka di laptop yang menjalankan vision:
// servernya terikat ke 127.0.0.1, jadi gambar tidak pernah keluar dari laptop itu.

const LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);
const NEXT_MS = 40;  // server yang membatasi jumlah gambar per detik

export function createPreview(canvas, { onChange, onFrame }) {
  const ctx = canvas.getContext("2d", { alpha: false });
  let ports = [], node = "", index = 0, fails = 0, tries = 0, on = false, timer = 0, running = false, stopped = false;
  const set = (v) => { if (v !== on) { on = v; onChange(v); } };

  function again(delay) {
    clearTimeout(timer);
    if (!stopped && ports.length) timer = setTimeout(load, delay);
    else running = false;
  }

  async function load() {
    if (!ports.length) return again(0);
    if (document.hidden) return again(500);  // tab tidak terlihat: jangan minta gambar, supaya vision tidak terbebani
    const asked = node;
    try {
      const res = await fetch(`http://${location.hostname}:${ports[index % ports.length]}/${asked}/frame.jpg`,
        { cache: "no-store", signal: AbortSignal.timeout(2000) });
      if (!res.ok) throw new Error(res.status);
      const picture = await createImageBitmap(await res.blob());
      if (stopped || asked !== node) { picture.close(); return again(0); }
      const { width, height } = picture;
      if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
      ctx.drawImage(picture, 0, 0);
      picture.close();
      onFrame(JSON.parse(res.headers.get("X-Iris-Marks") || "[]"), width, height);
      fails = 0;
      set(true);
      again(NEXT_MS);
    } catch {
      fails += 1;
      if (fails >= 4) set(false);
      if (on) return again(250);
      // Server baru menyiapkan gambar setelah diminta sekali, jadi tiap port dicoba dua kali berdekatan
      tries += 1;
      if (tries % 2) return again(400);
      index += 1;
      again(index % ports.length ? 50 : 1500);
    }
  }

  return {
    watch(newPorts, newNode) {
      if (newNode !== node) { set(false); fails = 0; }
      ports = LOCAL ? newPorts : [];
      node = newNode;
      if (!ports.length) { set(false); clearTimeout(timer); running = false; }
      else if (!running && !stopped) { running = true; again(0); }
    },
    stop() { stopped = true; clearTimeout(timer); },
  };
}
