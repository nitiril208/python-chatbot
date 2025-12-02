# chatbot_engine.py
import re
import json
import os
from datetime import datetime
from collections import defaultdict, Counter
import math
import sqlite3


class ChatbotEngine:
    def __init__(self):
        self.default_knowledge = {
            "hi": "Hello! 😄 How can I help you today?",
            "hello": "Hi there! What can I do for you?",
            "hey": "Hey! How's everything going?",
            "good morning": "Good morning! ☀️",
            "good night": "Good night! 🌙 Sleep well!",
            "how are you": "I'm a chatbot, but I'm doing great!",
            "bye": "Bye! Have a nice day!",
            "thanks": "You're welcome! 😊",
        }

        self.entity_patterns = {
            "name": r"(my name is|i am)\s+(\w+)",
            "email": r"[a-zA-Z0-9+._-]+@[a-zA-Z0-9._-]+\.[a-zA-Z]+",
            "mobile": r"\b\d{10}\b"
        }

        self.conversation_memory = defaultdict(list)
        self.knowledge_file = "knowledge.json"
        self.load_knowledge()
        self.connect_db()

    # --------------------------------------------------------------------------------
    #  ⭐ Database for chat logs (multi-user support)
    # --------------------------------------------------------------------------------
    def connect_db(self):
        self.conn = sqlite3.connect("chat_logs.db", check_same_thread=False)
        self.c = self.conn.cursor()
        self.c.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                role TEXT,
                message TEXT,
                timestamp TEXT
            )""")
        self.conn.commit()

    def log_chat(self, user_id, role, message):
        self.c.execute("INSERT INTO logs (user_id, role, message, timestamp) VALUES (?, ?, ?, ?)",
                        (user_id, role, message, datetime.now().isoformat()))
        self.conn.commit()

    # --------------------------------------------------------------------------------
    #  📚 Custom NLP pipeline
    # --------------------------------------------------------------------------------
    def tokenize(self, text):
        return re.findall(r"\w+", text.lower())

    def cosine_similarity(self, v1, v2):
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    def vectorize(self, tokens, vocab):
        counts = Counter(tokens)
        return [counts.get(word, 0) for word in vocab]

    # --------------------------------------------------------------------------------
    #  🧠 Intent Matching + Auto-Learning + Entity Recognition
    # --------------------------------------------------------------------------------
    def detect_intent(self, message: str):
        tokens = self.tokenize(message)

        knowledge = {**self.default_knowledge, **self.custom_knowledge}
        vocab = sorted({word for q in knowledge.keys() for word in self.tokenize(q)})
        query_vec = self.vectorize(tokens, vocab)

        best_score = 0.0
        best_key = None

        for key in knowledge.keys():
            key_vec = self.vectorize(self.tokenize(key), vocab)
            score = self.cosine_similarity(query_vec, key_vec)
            if score > best_score:
                best_score = score
                best_key = key

        if best_score >= 0.1:
            return knowledge[best_key]

        return None

    def extract_entities(self, message):
        extracted = {}
        for key, pattern in self.entity_patterns.items():
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                extracted[key] = match.group() if key != "name" else match.group(2)
        return extracted

    def memory_store(self, user_id, entities):
        for key, value in entities.items():
            self.conversation_memory[user_id].append((key, value))

    def generate_reply(self, user_id, message):
        self.log_chat(user_id, "user", message)

        entities = self.extract_entities(message)
        if entities:
            self.memory_store(user_id, entities)
            reply = f"I noted your {', '.join([f'{k}: {v}' for k, v in entities.items()])}. Anything else?"
            self.log_chat(user_id, "bot", reply)
            return reply

        reply = self.detect_intent(message)
        if reply:
            self.log_chat(user_id, "bot", reply)
            return reply

        # Auto-learn new knowledge
        self.custom_knowledge[message.lower()] = "Okay! I'll remember that."
        self.save_knowledge()

        reply = "I'm learning 🧠… please tell me more!"
        self.log_chat(user_id, "bot", reply)
        return reply

    # --------------------------------------------------------------------------------
    #  📌 Persistence
    # --------------------------------------------------------------------------------
    def load_knowledge(self):
        if os.path.exists(self.knowledge_file):
            with open(self.knowledge_file, "r", encoding="utf8") as f:
                self.custom_knowledge = json.load(f)
        else:
            self.custom_knowledge = {}

    def save_knowledge(self):
        with open(self.knowledge_file, "w") as f:
            json.dump(self.custom_knowledge, f, indent=2)
    
    def get_all_knowledge(self):
        return {**self.default_knowledge, **self.custom_knowledge}


