# model.py
import re
import math
from collections import Counter
from typing import List, Tuple


class SimpleChatModel:
    def __init__(self, pairs: List[Tuple[str, str]]):
        """
        pairs: list of (user_pattern, bot_reply)
        """
        self.pairs = pairs

        # Tokenize all questions
        self.docs_tokens = [self._tokenize(q) for q, _ in pairs]

        # Build vocabulary
        vocab_set = set()
        for tokens in self.docs_tokens:
            vocab_set.update(tokens)
        self.vocab = sorted(vocab_set)
        self.word_index = {word: idx for idx, word in enumerate(self.vocab)}

        # Precompute vectors for all questions
        self.doc_vectors = [self._vectorize(tokens) for tokens in self.docs_tokens]

    def _tokenize(self, text: str) -> List[str]:
        # Simple tokenizer: words only, lowercase
        return re.findall(r"\w+", text.lower())

    def _vectorize(self, tokens: List[str]) -> List[float]:
        counts = Counter(tokens)
        vec = [0.0] * len(self.vocab)
        for word, count in counts.items():
            idx = self.word_index.get(word)
            if idx is not None:
                vec[idx] = float(count)
        return vec

    def _cosine_similarity(self, v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    def get_reply(self, message: str) -> str:
        tokens = self._tokenize(message)
        query_vec = self._vectorize(tokens)

        best_score = -1.0
        best_index = None

        for i, doc_vec in enumerate(self.doc_vectors):
            score = self._cosine_similarity(query_vec, doc_vec)
            if score > best_score:
                best_score = score
                best_index = i

        # If similarity is too low, fallback
        if best_index is None or best_score < 0.1:
            return "I'm not sure I understand. Can you please rephrase?"

        return self.pairs[best_index][1]


def build_default_model() -> SimpleChatModel:
    # You can customize this training data
    training_pairs = [
        ("hi", "Hello! How can I help you today?"),
        ("hello", "Hi there! What can I do for you?"),
        ("hey", "Hey! How's it going?"),

        ("what is your name", "I'm a custom Python + Flask chatbot."),
        ("who are you", "I'm a simple chatbot built from scratch in Python."),
        ("what can you do", "I can reply based on patterns I've been trained on."),

        ("how are you", "I'm just code, but I'm running fine 😄."),
        ("bye", "Goodbye! Have a great day!"),
        ("thank you", "You're welcome! Happy to help."),
        ("thanks", "No problem at all!"),

        ("help", "You can ask me simple questions like 'hi', 'who are you', 'what can you do', etc."),
        ("what is flask", "Flask is a lightweight web framework for Python."),
        ("what language do you use", "I'm written entirely in Python."),
    ]

    return SimpleChatModel(training_pairs)
