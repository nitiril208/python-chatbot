# app.py
from flask import Flask, request, jsonify, render_template
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt,
    decode_token,
)
from flask_socketio import SocketIO, emit
from chatbot_engine import ChatbotEngine

app = Flask(__name__)

# ================= JWT SETUP =================
app.config["JWT_SECRET_KEY"] = "REPLACE_WITH_A_LONG_RANDOM_SECRET"
jwt = JWTManager(app)

# ================= SOCKET.IO SETUP =================
# eventlet async mode allows high concurrency
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

# ================= CHAT ENGINE =================
engine = ChatbotEngine()

# Simple in-memory users (for demo). Replace with DB in production.
USERS = {
    "admin": {"password": "admin123", "role": "admin"},
    "trainer": {"password": "trainer123", "role": "trainer"},
    "guest": {"password": "guest123", "role": "user"},  # normal user for chat
}


# =====================================================
# BASIC PAGES
# =====================================================
@app.route("/")
def index():
    # Public chat page, also supports optional user login for personalization
    return render_template("index.html")


@app.route("/admin")
def admin_login_page():
    # Admin / Trainer login page (uses JWT via /api/login)
    return render_template("admin.html")


@app.route("/admin/panel")
def admin_panel_page():
    # Admin / Trainer dashboard UI (data loaded via JWT-protected APIs)
    return render_template("admin_panel.html")


# =====================================================
# AUTH / JWT
# =====================================================
@app.route("/api/login", methods=["POST"])
def login():
    """
    Login for:
    - admin
    - trainer
    - user (e.g., 'guest')
    Returns JWT token + role.
    """
    data = request.json or {}
    username = data.get("username")
    password = data.get("password")

    user = USERS.get(username)
    if not user or user["password"] != password:
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_access_token(identity=username, additional_claims={"role": user["role"]})
    return jsonify({"token": token, "role": user["role"], "username": username})


def role_required(required_roles):
    """
    Decorator for protecting HTTP routes with specific roles.
    Example: @role_required(["admin", "trainer"])
    """
    def decorator(fn):
        @jwt_required()
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            if claims.get("role") not in required_roles:
                return jsonify({"error": "Unauthorized"}), 403
            return fn(*args, **kwargs)
        wrapper.__name__ = fn.__name__
        return wrapper
    return decorator


# =====================================================
# OPTIONAL HTTP CHAT (fallback / testing)
# =====================================================
@app.route("/api/chat", methods=["POST"])
def chat_http():
    """
    Simple HTTP-based chat endpoint (fallback).
    WebSocket is preferred for live chat.
    """
    data = request.json or {}
    msg = data.get("message", "")
    user_id = request.remote_addr or "anonymous_http"
    reply = engine.generate_reply(user_id, msg)
    return jsonify({"reply": reply})


# =====================================================
# ADMIN / TRAINER KNOWLEDGE APIs (JWT + ROLE PROTECTED)
# =====================================================
@app.route("/api/admin/knowledge", methods=["GET"])
@role_required(["admin", "trainer"])
def load_knowledge():
    return jsonify(engine.get_all_knowledge())


@app.route("/api/admin/add", methods=["POST"])
@role_required(["admin", "trainer"])
def add_or_update_knowledge():
    data = request.json or {}
    key = (data.get("key") or "").lower().strip()
    value = (data.get("value") or "").strip()

    if not key or not value:
        return jsonify({"success": False, "error": "Missing key/value"}), 400

    engine.custom_knowledge[key] = value
    engine.save_knowledge()
    return jsonify({"success": True})


@app.route("/api/admin/delete", methods=["POST"])
@role_required(["admin"])
def delete_knowledge():
    data = request.json or {}
    key = (data.get("key") or "").lower().strip()

    if key in engine.custom_knowledge:
        del engine.custom_knowledge[key]
        engine.save_knowledge()
        return jsonify({"success": True})

    return jsonify({"success": False, "error": "Key not found"}), 404


# =====================================================
# WEBSOCKET / SOCKET.IO CHAT (REAL-TIME, MULTI-USER)
# =====================================================
@socketio.on("connect")
def on_connect():
    # You could track active sockets here if needed (for analytics)
    print(f"Client connected: {request.sid}")


@socketio.on("disconnect")
def on_disconnect():
    print(f"Client disconnected: {request.sid}")


@socketio.on("user_message")
def handle_user_message(data):
    """
    WebSocket chat handler.
    Incoming data (from client):
    {
      "message": "hi",
      "token": "<optional JWT for 'user' role>"
    }

    Modes:
    - Guest / Public chat: no token → user_id = request.sid
    - Logged-in user: token → decode to get username → stable user_id
    """
    data = data or {}
    message = data.get("message", "") or ""
    token = data.get("token")

    if not message.strip():
        emit("bot_reply", {"reply": "Please type something 🙂"})
        return

    # Default user_id for guests: use WebSocket connection id
    user_id = request.sid

    # If JWT provided, try to decode and use username as user_id
    if token:
        try:
            decoded = decode_token(token)
            identity = decoded.get("sub")  # this is `identity` we set in create_access_token
            claims = decoded.get("claims", {}) or decoded
            role = claims.get("role")

            # Only treat as logged-in personalized user if role is 'user'
            if identity and role == "user":
                user_id = f"user:{identity}"
        except Exception as e:
            # Invalid token → ignore, treat as guest
            print(f"JWT decode error in WebSocket: {e}")

    # Generate reply using custom NLP engine (per-user memory via user_id)
    reply = engine.generate_reply(user_id, message)

    # Send reply back only to this client
    emit("bot_reply", {"reply": reply})


# =====================================================
# MAIN ENTRY
# =====================================================
if __name__ == "__main__":
    # For dev. For production/high concurrency, use gunicorn with eventlet.
    # app.run(debug=True)
    # socketio.run(app, host="127.0.0.1", port=5000, debug=True)
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
