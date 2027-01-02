"""Membuat models/helmet-type.pt, pembeda helm proyek dan helm motor (dipakai vision/helmet_type.py).

Tidak ada training: bagian gambar CLIP ViT-B/32 dari OpenAI (lisensi MIT) dipakai apa adanya, lalu dua kelompok kalimat di
bawah diubah jadi vektor sekali saja di sini. Bobot aslinya diunduh kalau belum ada (354 MB). Selesai dalam hitungan detik.

    .venv\\Scripts\\python training\\build_helmet_type.py
"""

import hashlib
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vision"))
from clip_image import ClipImage  # noqa: E402
from helmet_type import DEFAULT_FILE  # noqa: E402

SHA256 = "40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af"
URL = f"https://openaipublic.azureedge.net/clip/models/{SHA256}/ViT-B-32.pt"
SOURCE = ROOT / "weights" / "clip" / "ViT-B-32.pt"
START, END, LENGTH = 49406, 49407, 77
# Kalimat dan nomor tokennya dari tokenizer CLIP, ditulis di sini supaya tokenizer-nya tidak perlu dipasang
HARD_HAT = {
    "a person wearing a construction hard hat": [320, 2533, 3309, 320, 4585, 1626, 3801],
    "a worker wearing a safety helmet": [320, 8098, 3309, 320, 3406, 11122],
    "a white plastic hard hat with a short brim": [320, 1579, 6102, 1626, 3801, 593, 320, 3005, 1036, 332],
    "an industrial safety helmet": [550, 7520, 3406, 11122],
}
MOTORCYCLE = {
    "a person wearing a motorcycle helmet": [320, 2533, 3309, 320, 10297, 11122],
    "a half-face motorcycle helmet with a visor": [320, 2349, 268, 1710, 10297, 11122, 593, 320, 24217],
    "an open-face scooter helmet": [550, 1488, 268, 1710, 14199, 652, 11122],
    "a motorbike rider's helmet": [320, 33341, 9707, 568, 11122],
}


@torch.no_grad()
def encode_text(state, tokens):
    """Bagian teks CLIP: transformer 12 lapis dengan mask supaya tiap kata hanya melihat kata sebelumnya."""
    width = state["text_projection"].shape[0]
    x = state["token_embedding.weight"][tokens] + state["positional_embedding"]
    mask = torch.full((LENGTH, LENGTH), float("-inf")).triu(1)
    for i in range(12):
        part = {k.split(f"resblocks.{i}.", 1)[1]: v for k, v in state.items() if k.startswith(f"transformer.resblocks.{i}.")}
        norm = lambda y, n: torch.nn.functional.layer_norm(y, (width,), part[f"{n}.weight"], part[f"{n}.bias"])  # noqa: E731
        attn = torch.nn.MultiheadAttention(width, width // 64, batch_first=True).eval()
        attn.load_state_dict({k[5:]: v for k, v in part.items() if k.startswith("attn.")})
        y = norm(x, "ln_1")
        x = x + attn(y, y, y, attn_mask=mask, need_weights=False)[0]
        y = norm(x, "ln_2") @ part["mlp.c_fc.weight"].T + part["mlp.c_fc.bias"]
        x = x + (y * torch.sigmoid(1.702 * y)) @ part["mlp.c_proj.weight"].T + part["mlp.c_proj.bias"]
    x = torch.nn.functional.layer_norm(x, (width,), state["ln_final.weight"], state["ln_final.bias"])
    x = x[torch.arange(len(x)), tokens.argmax(1)] @ state["text_projection"]  # token END bernomor paling besar
    return x / x.norm(dim=-1, keepdim=True)


def main():
    if not SOURCE.exists():
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        torch.hub.download_url_to_file(URL, str(SOURCE), hash_prefix=SHA256)
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA256:
        raise SystemExit(f"{SOURCE} bukan bobot CLIP ViT-B/32 yang asli; hapus lalu jalankan lagi")
    state = {k: v.float() for k, v in torch.jit.load(str(SOURCE), map_location="cpu").state_dict().items()}
    vectors = []
    for group in (HARD_HAT, MOTORCYCLE):
        tokens = torch.zeros(len(group), LENGTH, dtype=torch.long)
        for row, ids in zip(tokens, group.values()):
            row[:len(ids) + 2] = torch.tensor([START, *ids, END])
        mean = encode_text(state, tokens).mean(0)
        vectors.append(mean / mean.norm())
    image = {k[len("visual."):]: v.half() for k, v in state.items() if k.startswith("visual.")}
    ClipImage().load_state_dict(image)  # berhenti di sini kalau ada parameter yang tidak cocok
    DEFAULT_FILE.parent.mkdir(exist_ok=True)
    torch.save({"image": image, "text": torch.stack(vectors)}, DEFAULT_FILE)
    print(f"{DEFAULT_FILE} jadi, {DEFAULT_FILE.stat().st_size / 2**20:.0f} MB")


if __name__ == "__main__":
    main()
