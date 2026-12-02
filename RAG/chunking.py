from sentence_transformers import SentenceTransformer

MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"


def load_embedding_model():
    """Load the Qwen3 0.6B text embedding model."""
    return SentenceTransformer(MODEL_NAME)


if __name__ == "__main__":
    model = load_embedding_model()
    sample_text = "This is a sample text to embed."
    embedding = model.encode(sample_text)
    print(f"Embedding shape: {embedding.shape}")
