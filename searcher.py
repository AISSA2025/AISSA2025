"""Find channels that posted the same / a very similar product image."""
import config
from embedder import get_embedder, load_index


class Searcher:
    def __init__(self):
        self.embedder = get_embedder()
        self.reload()

    def reload(self) -> None:
        self.index, self.items = load_index()
        self._mtime = config.INDEX_FILE.stat().st_mtime if config.INDEX_FILE.exists() else None

    def _reload_if_changed(self) -> None:
        mtime = config.INDEX_FILE.stat().st_mtime if config.INDEX_FILE.exists() else None
        if mtime != self._mtime:
            self.reload()

    @property
    def size(self) -> int:
        return 0 if self.index is None else self.index.ntotal

    def search(self, image, top_k: int = config.TOP_K, threshold: float = config.SIMILARITY_THRESHOLD,
               one_per_channel: bool = True) -> list[dict]:
        """Return matches sorted by similarity.

        image: path, file-like object or PIL image.
        one_per_channel: keep only the best match from each channel.
        Each result: channel, channel_title, message_id, link, date, caption,
        image_path (absolute), similarity (0..1), percent (0..100).
        """
        self._reload_if_changed()
        if not self.size:
            return []
        query = self.embedder.embed_image(image).reshape(1, -1)
        # Over-fetch so per-channel grouping still yields up to top_k channels.
        k = min(self.size, top_k * 10 if one_per_channel else top_k)
        scores, ids = self.index.search(query, k)

        results, seen = [], set()
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0 or score < threshold:
                continue
            item = self.items[idx]
            if one_per_channel:
                if item["channel"] in seen:
                    continue
                seen.add(item["channel"])
            sim = float(max(0.0, min(1.0, score)))
            results.append({
                **item,
                "image_path": str(config.DATA_DIR / item["image_path"]),
                "similarity": sim,
                "percent": round(sim * 100, 1),
            })
            if len(results) >= top_k:
                break
        return results


_searcher: Searcher | None = None


def search_image(image, **kwargs) -> list[dict]:
    """Convenience function using a shared Searcher instance."""
    global _searcher
    if _searcher is None:
        _searcher = Searcher()
    return _searcher.search(image, **kwargs)
