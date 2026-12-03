"""Explicitly download Khojra's pinned BGE model. No jobs API is used."""

from backend.app.embeddings import DIMENSIONS, MODEL_KEY, encoder, model_path


def main():
    path = model_path(allow_download=True)
    encoder.cache_clear()
    model = encoder()
    vector = next(iter(model.embed(["offline internship search"])))
    if len(vector) != DIMENSIONS:
        raise RuntimeError("Downloaded model has the wrong embedding dimension")
    print(f"Model ready: {MODEL_KEY}")
    print(f"Local cache: {path}")


if __name__ == "__main__":
    main()
