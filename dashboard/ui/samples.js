// Pemetaan keadaan simulasi (daftar orang + status helm/rompi) ke foto contoh lokal di dashboard/ui/contoh/.
// Kotak deteksi selalu sesuai posisi orang di foto; kalau jumlah orang atau susunan APD-nya tidak punya foto
// yang cocok, dipakai latar kosong tanpa orang dan tanpa kotak (rincian APD tetap tampil di panel kanan).

export const SAMPLE_LABEL = "Contoh, bukan kamera langsung";
export const NO_PEOPLE_LABEL = "Latar contoh, orangnya tidak digambar";
export const EMPTY_PHOTO = "/iris/ui/contoh/kosong.jpg";

// Kunci: "h,v|h,v|..." dari kiri ke kanan (1 = pakai, 0 = tidak)
const CATALOG = {
  "": { src: EMPTY_PHOTO, boxes: [] },
  "1,1": {
    src: "/iris/ui/contoh/lengkap-1.jpg",
    boxes: [[0.325, 0.208, 0.737, 0.995]],
  },
  "1,1|1,1": {
    src: "/iris/ui/contoh/lengkap-2.jpg",
    boxes: [
      [0.325, 0.369, 0.464, 0.95],
      [0.491, 0.395, 0.581, 0.938],
    ],
  },
  "0,1": {
    src: "/iris/ui/contoh/tanpa-helm-1.jpg",
    boxes: [[0.238, 0.221, 0.694, 0.995]],
  },
  "1,0": {
    src: "/iris/ui/contoh/tanpa-rompi-1.jpg",
    boxes: [[0.389, 0.272, 0.637, 0.995]],
  },
  "0,0": {
    src: "/iris/ui/contoh/tanpa-apd-1.jpg",
    boxes: [[0.628, 0.245, 0.93, 0.995]],
  },
  "1,0|1,0|1,0|0,0": {
    src: "/iris/ui/contoh/ramai-4.jpg",
    boxes: [
      [0.117, 0.066, 0.329, 0.995],
      [0.319, 0.121, 0.507, 0.995],
      [0.49, 0.132, 0.71, 0.995],
      [0.672, 0.068, 0.877, 0.995],
    ],
  },
  "1,1|1,0": {
    src: "/iris/ui/contoh/campuran-2.jpg",
    boxes: [
      [0.507, 0.128, 0.781, 0.995],
      [0.728, 0.139, 0.962, 0.995],
    ],
  },
  "0,0|0,1": {
    src: "/iris/ui/contoh/tanpa-apd-2.jpg",
    boxes: [
      [0.27, 0.314, 0.4, 0.886],
      [0.439, 0.329, 0.553, 0.904],
    ],
  },
};

export function signature(people) {
  if (!Array.isArray(people) || !people.length) return "";
  return people.map((p) => `${p.helmet ? 1 : 0},${p.vest ? 1 : 0}`).join("|");
}

export function pickSample(people) {
  const sig = signature(people);
  const hit = CATALOG[sig];
  if (!hit) return { src: EMPTY_PHOTO, boxes: [], matched: false };
  return { src: hit.src, boxes: hit.boxes, matched: true };
}
