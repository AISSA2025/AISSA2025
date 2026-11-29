"""CLIP image embeddings (open_clip) stored in a FAISS cosine-similarity index."""
import json
import logging
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np
import open_clip
import torch
from PIL import Image, ImageOps
from tqdm import tqdm

import config
from scraper import load_records

log = logging.getLogger(__name__)


class Embedder:
    def __init__(self, model_name: str = config.CLIP_MODEL, pretrained: str = config.CLIP_PRETRAINED):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_name, pretrained=pretrained, device=self.device
        )
        self.model.eval()
        self.model_id = f"{model_name}/{pretrained}"

    @staticmethod
    def load_image(source) -> Image.Image:
        """Accept a path, file-like object or PIL image and return an RGB image."""
        img = source if isinstance(source, Image.Image) else Image.open(source)
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")

    @torch.no_grad()
    def embed_images(self, images: list[Image.Image]) -> np.ndarray:
        batch = torch.stack([self.preprocess(img) for img in images]).to(self.device)
        feats = self.model.encode_image(batch).float()
        feats = feats / feats.norm(dim=-1, keepdim=True)  # L2-normalize -> inner product = cosine
        return feats.cpu().numpy().astype("float32")

    def embed_image(self, source) -> np.ndarray:
        return self.embed_images([self.load_image(source)])[0]


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    return Embedder()


def load_index() -> tuple[faiss.Index | None, list[dict]]:
    if not config.INDEX_FILE.exists() or not config.INDEX_META_FILE.exists():
        return None, []
    index = faiss.read_index(str(config.INDEX_FILE))
    with open(config.INDEX_META_FILE, encoding="utf-8") as fh:
        meta = json.load(fh)
    return index, meta["items"]


def save_index(index: faiss.Index, items: list[dict], model_id: str) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(config.INDEX_FILE))
    with open(config.INDEX_META_FILE, "w", encoding="utf-8") as fh:
        json.dump({"model": model_id, "items": items}, fh, ensure_ascii=False)


def build_index(rebuild: bool = False) -> int:
    """Embed every downloaded photo not yet indexed. Returns the number added."""
    embedder = get_embedder()
    index, items = (None, []) if rebuild else load_index()

    if index is not None and config.INDEX_META_FILE.exists():
        with open(config.INDEX_META_FILE, encoding="utf-8") as fh:
            stored_model = json.load(fh).get("model")
        if stored_model != embedder.model_id:
            log.warning("Index built with %s, current model %s -> rebuilding.", stored_model, embedder.model_id)
            index, items = None, []

    if index is None:
        dim = embedder.model.visual.output_dim
        index = faiss.IndexFlatIP(dim)
        items = []

    indexed = {f"{it['channel']}/{it['message_id']}" for it in items}
    pending = [rec for key, rec in load_records().items() if key not in indexed]
    if not pending:
        log.info("Index up to date (%d images).", index.ntotal)
        return 0

    added = 0
    bs = config.EMBED_BATCH_SIZE
    for start in tqdm(range(0, len(pending), bs), desc="Embedding", unit="batch"):
        chunk = pending[start:start + bs]
        images, ok = [], []
        for rec in chunk:
            path = config.DATA_DIR / rec["image_path"]
            try:
                images.append(Embedder.load_image(path))
                ok.append(rec)
            except Exception as exc:
                log.warning("Skipping unreadable image %s: %s", path, exc)
        if not images:
            continue
        index.add(embedder.embed_images(images))
        items.extend(ok)
        added += len(ok)

    save_index(index, items, embedder.model_id)
    log.info("Added %d images, index now has %d.", added, index.ntotal)
    return added
