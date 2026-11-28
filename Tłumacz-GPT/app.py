import json
import time
import threading
from pathlib import Path
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import streamlit as st
from dotenv import dotenv_values
from openai import OpenAI
import streamlit.components.v1 as components


# ============================================================
# KONFIGURACJA
# ============================================================

APP_NAME = "Pelen_GPT v4.1"

# Zwykły czat tekstowy
MODEL = "gpt-6-luna"

# Rozmowa głosowa
REALTIME_MODEL = "gpt-realtime-2.1-mini"

REALTIME_VOICE = "marin"

# ------------------------------------------------------------
# Ceny GPT-6 Luna
# ------------------------------------------------------------

INPUT_PRICE_PER_MILLION = 0.10
OUTPUT_PRICE_PER_MILLION = 0.50

USD_TO_PLN = 3.85

# ------------------------------------------------------------
# Ceny Realtime 2.1 mini
# ------------------------------------------------------------

REALTIME_AUDIO_INPUT_PRICE = 10.00
REALTIME_AUDIO_INPUT_CACHED_PRICE = 0.30

REALTIME_AUDIO_OUTPUT_PRICE = 20.00

REALTIME_TEXT_INPUT_PRICE = 0.60
REALTIME_TEXT_INPUT_CACHED_PRICE = 0.06

REALTIME_TEXT_OUTPUT_PRICE = 2.40


# ============================================================
# ŚCIEŻKI
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DB_DIR = BASE_DIR / "db"
CONVERSATIONS_DIR = DB_DIR / "conversations"

CURRENT_CONVERSATION_FILE = DB_DIR / "current.json"
MEMORY_FILE = DB_DIR / "memory.json"

USAGE_FILE = DB_DIR / "usage.json"
REALTIME_USAGE_FILE = DB_DIR / "realtime_usage.json"

VOICE_COMPONENT_FILE = BASE_DIR / "voice_component.html"

DB_DIR.mkdir(exist_ok=True)
CONVERSATIONS_DIR.mkdir(exist_ok=True)


# ============================================================
# STREAMLIT
# ============================================================

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🤖",
    layout="wide",
)


# ============================================================
# OPENAI
# ============================================================

env = dotenv_values(BASE_DIR / ".env")

OPENAI_API_KEY = env.get("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    st.error("❌ Brak OPENAI_API_KEY w pliku .env")
    st.stop()

client = OpenAI(api_key=OPENAI_API_KEY)


# ============================================================
# NORMALIZACJA WIADOMOŚCI
# ============================================================

def normalize_messages(data):
    """
    Pilnuje, żeby historia rozmowy miała poprawną strukturę.
    """

    if not isinstance(data, list):
        return []

    result = []

    for item in data:

        if not isinstance(item, dict):
            continue

        role = item.get("role")

        if role not in ("user", "assistant"):
            continue

        content = item.get("content", "")

        if not isinstance(content, str):
            content = str(content)

        message = {
            "role": role,
            "content": content,
        }

        if "usage" in item:
            message["usage"] = item["usage"]

        result.append(message)

    return result


# ============================================================
# BIEŻĄCA ROZMOWA
# ============================================================

def load_current_conversation():

    if not CURRENT_CONVERSATION_FILE.exists():
        return []

    try:

        with open(
            CURRENT_CONVERSATION_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        return normalize_messages(data)

    except Exception:
        return []


def save_current_conversation(messages):

    with open(
        CURRENT_CONVERSATION_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            messages,
            f,
            ensure_ascii=False,
            indent=2
        )


# ============================================================
# HISTORIA ROZMÓW
# ============================================================

def conversation_filename():

    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    return CONVERSATIONS_DIR / f"conversation_{timestamp}.json"


def save_conversation_to_history(
    messages,
    title=None
):

    if not messages:
        return

    filepath = conversation_filename()

    data = {
        "title": title or "Rozmowa",
        "created_at": datetime.now().isoformat(),
        "messages": messages,
    }

    with open(
        filepath,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )


def get_saved_conversations():

    files = sorted(
        CONVERSATIONS_DIR.glob("conversation_*.json"),
        reverse=True
    )

    return files


def load_conversation_from_file(filepath):

    try:

        with open(
            filepath,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        if isinstance(data, dict):
            return normalize_messages(
                data.get("messages", [])
            )

        return normalize_messages(data)

    except Exception:
        return []


# ============================================================
# PAMIĘĆ
# ============================================================

def load_memory():

    if not MEMORY_FILE.exists():
        return []

    try:

        with open(
            MEMORY_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        if isinstance(data, list):
            return data

        return []

    except Exception:
        return []


def save_memory(memory):

    with open(
        MEMORY_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            memory,
            f,
            ensure_ascii=False,
            indent=2
        )


def build_memory_text():

    memory = load_memory()

    if not memory:
        return ""

    lines = []

    for item in memory:

        if isinstance(item, str):
            lines.append(f"- {item}")

    if not lines:
        return ""

    return (
        "\n\nPAMIĘĆ O UŻYTKOWNIKU:\n"
        + "\n".join(lines)
    )


def maybe_save_memory(user_message):

    lowered = user_message.lower()

    triggers = [
        "zapamiętaj",
        "pamiętaj",
        "od teraz",
        "lubię",
        "wolę",
    ]

    if not any(
        trigger in lowered
        for trigger in triggers
    ):
        return

    memory = load_memory()

    if user_message not in memory:

        memory.append(user_message)

        save_memory(memory)


# ============================================================
# ZWYKŁE ZUŻYCIE GPT-6 LUNA
# ============================================================

def load_usage():

    defaults = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "cost_usd": 0.0,
    }

    if not USAGE_FILE.exists():

        return defaults

    try:

        with open(
            USAGE_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        if not isinstance(data, dict):
            data = {}

        for key, value in defaults.items():
            data.setdefault(key, value)

        return data

    except Exception:
        return defaults


def save_usage(usage):

    with open(
        USAGE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            usage,
            f,
            ensure_ascii=False,
            indent=2
        )


def calculate_cost(
    input_tokens,
    output_tokens
):

    input_cost = (
        input_tokens
        / 1_000_000
        * INPUT_PRICE_PER_MILLION
    )

    output_cost = (
        output_tokens
        / 1_000_000
        * OUTPUT_PRICE_PER_MILLION
    )

    return input_cost + output_cost


def add_usage(
    input_tokens,
    output_tokens
):

    usage = load_usage()

    total_tokens = (
        input_tokens
        + output_tokens
    )

    cost = calculate_cost(
        input_tokens,
        output_tokens
    )

    usage["input_tokens"] += input_tokens
    usage["output_tokens"] += output_tokens
    usage["total_tokens"] += total_tokens
    usage["cost_usd"] += cost

    save_usage(usage)

    return cost


# ============================================================
# REALTIME USAGE
# ============================================================

def load_realtime_usage():

    defaults = {
        "audio_input_tokens": 0,
        "audio_input_cached_tokens": 0,
        "audio_output_tokens": 0,

        "text_input_tokens": 0,
        "text_input_cached_tokens": 0,
        "text_output_tokens": 0,

        "total_tokens": 0,

        "cost_usd": 0.0,

        "responses": 0,
    }

    if not REALTIME_USAGE_FILE.exists():
        return defaults

    try:

        with open(
            REALTIME_USAGE_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        if not isinstance(data, dict):
            data = {}

        for key, value in defaults.items():
            data.setdefault(key, value)

        return data

    except Exception:
        return defaults


def save_realtime_usage(usage):

    with open(
        REALTIME_USAGE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            usage,
            f,
            ensure_ascii=False,
            indent=2
        )


def calculate_realtime_cost(
    audio_input_tokens,
    audio_input_cached_tokens,
    audio_output_tokens,
    text_input_tokens,
    text_input_cached_tokens,
    text_output_tokens,
):

    # Niecached audio input
    audio_input_uncached = max(
        0,
        audio_input_tokens
        - audio_input_cached_tokens
    )

    # Niecached text input
    text_input_uncached = max(
        0,
        text_input_tokens
        - text_input_cached_tokens
    )

    cost_audio_input = (
        audio_input_uncached
        / 1_000_000
        * REALTIME_AUDIO_INPUT_PRICE
    )

    cost_audio_cached = (
        audio_input_cached_tokens
        / 1_000_000
        * REALTIME_AUDIO_INPUT_CACHED_PRICE
    )

    cost_audio_output = (
        audio_output_tokens
        / 1_000_000
        * REALTIME_AUDIO_OUTPUT_PRICE
    )

    cost_text_input = (
        text_input_uncached
        / 1_000_000
        * REALTIME_TEXT_INPUT_PRICE
    )

    cost_text_cached = (
        text_input_cached_tokens
        / 1_000_000
        * REALTIME_TEXT_INPUT_CACHED_PRICE
    )

    cost_text_output = (
        text_output_tokens
        / 1_000_000
        * REALTIME_TEXT_OUTPUT_PRICE
    )

    return (
        cost_audio_input
        + cost_audio_cached
        + cost_audio_output
        + cost_text_input
        + cost_text_cached
        + cost_text_output
    )


def add_realtime_usage(data):

    usage = load_realtime_usage()

    audio_input_tokens = int(
        data.get("audio_input_tokens", 0)
    )

    audio_input_cached_tokens = int(
        data.get("audio_input_cached_tokens", 0)
    )

    audio_output_tokens = int(
        data.get("audio_output_tokens", 0)
    )

    text_input_tokens = int(
        data.get("text_input_tokens", 0)
    )

    text_input_cached_tokens = int(
        data.get("text_input_cached_tokens", 0)
    )

    text_output_tokens = int(
        data.get("text_output_tokens", 0)
    )

    total_tokens = int(
        data.get("total_tokens", 0)
    )

    cost = calculate_realtime_cost(
        audio_input_tokens,
        audio_input_cached_tokens,
        audio_output_tokens,
        text_input_tokens,
        text_input_cached_tokens,
        text_output_tokens,
    )

    usage["audio_input_tokens"] += audio_input_tokens
    usage["audio_input_cached_tokens"] += audio_input_cached_tokens

    usage["audio_output_tokens"] += audio_output_tokens

    usage["text_input_tokens"] += text_input_tokens
    usage["text_input_cached_tokens"] += text_input_cached_tokens

    usage["text_output_tokens"] += text_output_tokens

    usage["total_tokens"] += total_tokens

    usage["cost_usd"] += cost

    usage["responses"] += 1

    save_realtime_usage(usage)

    return cost


# ============================================================
# LOKALNY KANAŁ JS -> PYTHON
# ============================================================

USAGE_SERVER_PORT = 8765


class UsageRequestHandler(BaseHTTPRequestHandler):

    def _send_json(self, status_code, data):

        body = json.dumps(
            data,
            ensure_ascii=False
        ).encode("utf-8")

        self.send_response(status_code)

        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )

        self.send_header(
            "Access-Control-Allow-Origin",
            "*"
        )

        self.send_header(
            "Access-Control-Allow-Methods",
            "POST, GET, OPTIONS"
        )

        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type"
        )

        self.send_header(
            "Content-Length",
            str(len(body))
        )

        self.end_headers()

        self.wfile.write(body)

    def do_OPTIONS(self):

        self._send_json(
            200,
            {"ok": True}
        )

    def do_GET(self):

        if self.path == "/usage":

            usage = load_realtime_usage()

            self._send_json(
                200,
                usage
            )

            return

        self._send_json(
            404,
            {"error": "Not found"}
        )

    def do_POST(self):

        if self.path != "/realtime-usage":

            self._send_json(
                404,
                {"error": "Not found"}
            )

            return

        try:

            content_length = int(
                self.headers.get(
                    "Content-Length",
                    "0"
                )
            )

            raw = self.rfile.read(
                content_length
            )

            data = json.loads(
                raw.decode("utf-8")
            )

            cost = add_realtime_usage(data)

            self._send_json(
                200,
                {
                    "ok": True,
                    "cost_usd": cost,
                }
            )

        except Exception as e:

            self._send_json(
                500,
                {
                    "ok": False,
                    "error": str(e),
                }
            )

    def log_message(
        self,
        format,
        *args
    ):
        # Nie zaśmiecamy konsoli Streamlit
        pass


@st.cache_resource
def start_usage_server():

    server = ThreadingHTTPServer(
        (
            "127.0.0.1",
            USAGE_SERVER_PORT
        ),
        UsageRequestHandler
    )

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True
    )

    thread.start()

    return server


# Uruchamiamy tylko raz
start_usage_server()


# ============================================================
# GPT-6 LUNA
# ============================================================

def ask_gpt(user_message):

    memory_text = build_memory_text()

    system_prompt = """
Jesteś Janek — pomocnym, naturalnym asystentem użytkownika.

Odpowiadaj po polsku, chyba że użytkownik poprosi o inny język.
Nie udawaj pewności, jeśli czegoś nie wiesz.
Zachowuj ciągłość rozmowy.
"""

    if memory_text:
        system_prompt += memory_text

    history = st.session_state.messages[-30:]

    input_messages = [
        {
            "role": "system",
            "content": system_prompt,
        }
    ]

    for message in history:

        input_messages.append(
            {
                "role": message["role"],
                "content": message["content"],
            }
        )

    input_messages.append(
        {
            "role": "user",
            "content": user_message,
        }
    )

    response = client.responses.create(
        model=MODEL,
        input=input_messages,
        reasoning={
            "effort": "none"
        },
        max_output_tokens=1200,
    )

    answer = response.output_text

    usage_data = getattr(
        response,
        "usage",
        None
    )

    if usage_data:

        input_tokens = getattr(
            usage_data,
            "input_tokens",
            0
        )

        output_tokens = getattr(
            usage_data,
            "output_tokens",
            0
        )

    else:

        input_tokens = 0
        output_tokens = 0

    turn_cost = add_usage(
        input_tokens,
        output_tokens
    )

    return (
        answer,
        turn_cost,
        {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        }
    )


# ============================================================
# REALTIME CLIENT SECRET
# ============================================================

def create_realtime_client_secret():

    memory_text = build_memory_text()

    recent_messages = (
        st.session_state.messages[-12:]
    )

    context_lines = []

    for message in recent_messages:

        role = message["role"]
        content = message["content"]

        context_lines.append(
            f"{role.upper()}: {content}"
        )

    conversation_context = "\n".join(
        context_lines
    )

    instructions = f"""
Jesteś Janek — głosowy asystent użytkownika.

Rozmawiaj naturalnie po polsku.
Mów swobodnie, jak podczas normalnej rozmowy.
Nie powtarzaj niepotrzebnie pytania użytkownika.
Odpowiadaj raczej zwięźle, chyba że użytkownik poprosi o szczegóły.

Użytkownik może Ci przerwać podczas mówienia.
Jeżeli Cię przerwie, natychmiast przestań mówić i słuchaj.

{memory_text}

Ostatni kontekst rozmowy:
{conversation_context}
"""

    session_config = {
        "type": "realtime",
        "model": REALTIME_MODEL,

        "output_modalities": [
            "audio"
        ],

        "instructions": instructions,

        "audio": {
            "input": {
                "turn_detection": {
                    "type": "semantic_vad"
                }
            },

            "output": {
                "voice": REALTIME_VOICE
            }
        }
    }

    secret = client.realtime.client_secrets.create(

        expires_after={
            "anchor": "created_at",
            "seconds": 120,
        },

        session=session_config,
    )

    return secret.value


# ============================================================
# KOMPONENT GŁOSOWY
# ============================================================

def build_voice_component():

    # Nowy token albo odświeżenie
    now = time.time()

    token_created = st.session_state.get(
        "realtime_token_created",
        0
    )

    token = st.session_state.get(
        "realtime_token"
    )

    if (
        token is None
        or now - token_created > 90
    ):

        token = create_realtime_client_secret()

        st.session_state.realtime_token = token

        st.session_state.realtime_token_created = now

    if not VOICE_COMPONENT_FILE.exists():

        st.error(
            f"❌ Nie znaleziono pliku:\n"
            f"{VOICE_COMPONENT_FILE}"
        )

        return

    html = VOICE_COMPONENT_FILE.read_text(
        encoding="utf-8"
    )

    config = {
        "token": token,
        "model": REALTIME_MODEL,
        "voice": REALTIME_VOICE,
        "usage_port": USAGE_SERVER_PORT,
    }

    html = html.replace(
        "__REALTIME_CONFIG__",
        json.dumps(config)
    )

    components.html(
        html,
        height=700,
        scrolling=False,
    )


# ============================================================
# SESSION STATE
# ============================================================

if "messages" not in st.session_state:

    st.session_state.messages = (
        load_current_conversation()
    )


if "last_turn_cost" not in st.session_state:

    st.session_state.last_turn_cost = 0.0


if "voice_mode" not in st.session_state:

    st.session_state.voice_mode = False


if "realtime_token" not in st.session_state:

    st.session_state.realtime_token = None


if "realtime_token_created" not in st.session_state:

    st.session_state.realtime_token_created = 0


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.title("🤖 PelenGPT v4.1")

    st.divider()

    voice_mode = st.toggle(
        "🎙️ Tryb rozmowy głosowej",
        value=st.session_state.voice_mode,
    )

    if voice_mode != st.session_state.voice_mode:

        st.session_state.voice_mode = voice_mode

        st.rerun()

    st.caption(
        f"Tekst: `{MODEL}`"
    )

    st.caption(
        f"Głos: `{REALTIME_MODEL}` / `{REALTIME_VOICE}`"
    )

    st.divider()

    # --------------------------------------------------------
    # LUNA
    # --------------------------------------------------------

    st.subheader("💬 GPT-6 Luna")

    usage = load_usage()

    st.write(
        f"Input: **{usage['input_tokens']:,}**"
    )

    st.write(
        f"Output: **{usage['output_tokens']:,}**"
    )

    st.write(
        f"Koszt: **${usage['cost_usd']:.4f}**"
    )

    st.write(
        f"≈ **{usage['cost_usd'] * USD_TO_PLN:.2f} zł**"
    )

    st.divider()

    # --------------------------------------------------------
    # REALTIME
    # --------------------------------------------------------

    st.subheader("🎙️ Realtime")

    realtime_usage = load_realtime_usage()

    st.write(
        f"Odpowiedzi: **{realtime_usage['responses']:,}**"
    )

    st.write(
        f"Audio input: "
        f"**{realtime_usage['audio_input_tokens']:,}**"
    )

    st.write(
        f"Audio output: "
        f"**{realtime_usage['audio_output_tokens']:,}**"
    )

    st.write(
        f"Tekst input: "
        f"**{realtime_usage['text_input_tokens']:,}**"
    )

    st.write(
        f"Tekst output: "
        f"**{realtime_usage['text_output_tokens']:,}**"
    )

    st.write(
        f"Koszt: "
        f"**${realtime_usage['cost_usd']:.4f}**"
    )

    st.write(
        f"≈ "
        f"**{realtime_usage['cost_usd'] * USD_TO_PLN:.2f} zł**"
    )

    st.caption(
        "Licznik Realtime aktualizuje się po zakończeniu "
        "każdej odpowiedzi głosowej."
    )

    st.divider()

    # --------------------------------------------------------
    # NOWA ROZMOWA
    # --------------------------------------------------------

    if st.button(
        "🆕 Nowa rozmowa",
        use_container_width=True
    ):

        if st.session_state.messages:

            save_conversation_to_history(
                st.session_state.messages
            )

        st.session_state.messages = []

        save_current_conversation([])

        st.session_state.realtime_token = None

        st.rerun()

    # --------------------------------------------------------
    # HISTORIA
    # --------------------------------------------------------

    st.subheader("📚 Historia")

    conversations = (
        get_saved_conversations()
    )

    if not conversations:

        st.caption(
            "Brak zapisanych rozmów."
        )

    else:

        for filepath in conversations:

            label = filepath.stem

            if st.button(
                label,
                key=f"history_{filepath.name}",
                use_container_width=True,
            ):

                messages = (
                    load_conversation_from_file(
                        filepath
                    )
                )

                st.session_state.messages = messages

                save_current_conversation(
                    messages
                )

                st.session_state.realtime_token = None

                st.rerun()


# ============================================================
# GŁÓWNY EKRAN
# ============================================================

st.title("🤖 PelenGPT v4.1")


# ============================================================
# TRYB GŁOSOWY
# ============================================================

if st.session_state.voice_mode:

    st.info(
        "🎙️ Tryb rozmowy głosowej aktywny. "
        "Kliknij START ROZMOWY i mów normalnie."
    )

    build_voice_component()

    st.divider()

    st.subheader("📝 Historia rozmowy")

    for message in st.session_state.messages:

        with st.chat_message(
            message["role"]
        ):

            st.write(
                message["content"]
            )


# ============================================================
# TRYB TEKSTOWY
# ============================================================

else:

    for message in st.session_state.messages:

        with st.chat_message(
            message["role"]
        ):

            st.write(
                message["content"]
            )

    user_message = st.chat_input(
        "Napisz wiadomość..."
    )

    if user_message:

        maybe_save_memory(
            user_message
        )

        st.session_state.messages.append(
            {
                "role": "user",
                "content": user_message,
            }
        )

        save_current_conversation(
            st.session_state.messages
        )

        with st.chat_message("user"):

            st.write(user_message)

        with st.chat_message("assistant"):

            with st.spinner(
                "Janek myśli..."
            ):

                answer, turn_cost, usage_data = ask_gpt(
                    user_message
                )

            st.write(answer)

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer,
                "usage": usage_data,
            }
        )

        st.session_state.last_turn_cost = (
            turn_cost
        )

        save_current_conversation(
            st.session_state.messages
        )

        st.rerun()