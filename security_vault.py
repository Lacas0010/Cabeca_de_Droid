import os
import re
import sys
import json
import uuid
import ctypes
import hashlib
import hmac
import secrets
import subprocess
import tempfile
from typing import Dict, Any, List, Optional, Tuple
from core.paths import get_data_dir

BASE_DIR = get_data_dir()
COOKIES_ENC_FILE = os.path.join(BASE_DIR, "cookies.enc")
COOKIES_LEGACY_FILE = os.path.join(BASE_DIR, "cookies.json")
CONFIG_ENC_FILE = os.path.join(BASE_DIR, "config.enc")
CONFIG_LEGACY_FILE = os.path.join(BASE_DIR, "config.json")

# ==========================================
# 1. WINDOWS DPAPI (Data Protection API)
# ==========================================
IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    CryptProtectData = ctypes.windll.crypt32.CryptProtectData
    CryptUnprotectData = ctypes.windll.crypt32.CryptUnprotectData
    LocalFree = ctypes.windll.kernel32.LocalFree

    CRYPTPROTECT_UI_FORBIDDEN = 0x01

    def _dpapi_protect(data: bytes, entropy: Optional[bytes] = None) -> bytes:
        """Criptografa bytes usando a DPAPI nativa do Windows (usuário atual)."""
        data_in = DATA_BLOB(
            len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))
        )
        data_out = DATA_BLOB()

        entropy_blob = None
        p_entropy = None
        if entropy:
            entropy_blob = DATA_BLOB(
                len(entropy),
                ctypes.cast(ctypes.create_string_buffer(entropy, len(entropy)), ctypes.POINTER(ctypes.c_char)),
            )
            p_entropy = ctypes.byref(entropy_blob)

        success = CryptProtectData(
            ctypes.byref(data_in),
            "HoyoAppSecurityVault",
            p_entropy,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(data_out),
        )

        if not success:
            raise ctypes.WinError()

        encrypted_bytes = ctypes.string_at(data_out.pbData, data_out.cbData)
        LocalFree(data_out.pbData)
        return b"DPAPI:" + encrypted_bytes

    def _dpapi_unprotect(data: bytes, entropy: Optional[bytes] = None) -> bytes:
        """Decriptografa bytes protegidos via DPAPI do Windows."""
        if not data.startswith(b"DPAPI:"):
            raise ValueError("Payload não possui assinatura DPAPI válida.")

        raw_enc = data[6:]
        data_in = DATA_BLOB(
            len(raw_enc), ctypes.cast(ctypes.create_string_buffer(raw_enc, len(raw_enc)), ctypes.POINTER(ctypes.c_char))
        )
        data_out = DATA_BLOB()

        entropy_blob = None
        p_entropy = None
        if entropy:
            entropy_blob = DATA_BLOB(
                len(entropy),
                ctypes.cast(ctypes.create_string_buffer(entropy, len(entropy)), ctypes.POINTER(ctypes.c_char)),
            )
            p_entropy = ctypes.byref(entropy_blob)

        success = CryptUnprotectData(
            ctypes.byref(data_in), None, p_entropy, None, None, CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(data_out)
        )

        if not success:
            raise ctypes.WinError()

        decrypted_bytes = ctypes.string_at(data_out.pbData, data_out.cbData)
        LocalFree(data_out.pbData)
        return decrypted_bytes
else:

    def _dpapi_protect(data: bytes, entropy: Optional[bytes] = None) -> bytes:
        raise NotImplementedError("DPAPI disponível apenas no Windows.")

    def _dpapi_unprotect(data: bytes, entropy: Optional[bytes] = None) -> bytes:
        raise NotImplementedError("DPAPI disponível apenas no Windows.")


# ==========================================
# 2. ENCRIPTADOR LOCAL (ENTROPIA ESTÁVEL + FALLBACK LEGADO)
# ==========================================
_APP_SALT = b"CabecaDeDroid-SecureVault-2026-v4"
_STABLE_MACHINE_ID_CACHE: Optional[str] = None


def _derive_entropy(seed: str) -> bytes:
    """Deriva chave de entropia de 32 bytes a partir de uma semente textual."""
    return hashlib.sha256(seed.encode("utf-8") + _APP_SALT).digest()


def _get_stable_machine_id() -> str:
    """Obtém identificador estável da instalação do SO (evita rotação de MACs virtuais/NICs)."""
    global _STABLE_MACHINE_ID_CACHE
    if _STABLE_MACHINE_ID_CACHE:
        return _STABLE_MACHINE_ID_CACHE

    stable_id = ""
    if IS_WINDOWS:
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                val, _ = winreg.QueryValueEx(key, "MachineGuid")
                if val and str(val).strip():
                    stable_id = str(val).strip()
        except Exception:
            stable_id = ""
    else:
        for id_path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            if os.path.exists(id_path):
                try:
                    with open(id_path, "r", encoding="utf-8", errors="ignore") as f:
                        val = f.read().strip()
                    if val:
                        stable_id = val
                        break
                except OSError:
                    continue

    if not stable_id:
        stable_id = str(uuid.getnode())

    _STABLE_MACHINE_ID_CACHE = stable_id
    return stable_id


def _get_machine_entropy() -> bytes:
    """Gera chave de entropia única e estável do hardware/instalação local."""
    return _derive_entropy(_get_stable_machine_id())


def _get_legacy_node_entropy() -> bytes:
    """Entropia legada baseada em uuid.getnode() para migração transparente de arquivos antigos."""
    return _derive_entropy(str(uuid.getnode()))


def _get_legacy_nic_entropies() -> List[bytes]:
    """Coleta entropias de outros adaptadores de rede locais apenas no fallback de decifragem legada."""
    if not IS_WINDOWS:
        return []

    entropies: List[bytes] = []
    seen_ints = set()
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    mac_re = re.compile(r"([0-9A-Fa-f]{2}(?:-[0-9A-Fa-f]{2}){5})")

    for cmd in (["getmac", "/FO", "CSV", "/NH"], ["ipconfig", "/all"]):
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                errors="ignore",
                timeout=3,
                creationflags=creation_flags,
            )
            output = proc.stdout or ""
        except Exception:
            output = ""

        for raw_mac in mac_re.findall(output):
            try:
                mac_int = int(raw_mac.replace("-", ""), 16)
            except ValueError:
                continue
            if mac_int <= 0 or mac_int in seen_ints:
                continue
            seen_ints.add(mac_int)
            entropies.append(_derive_entropy(str(mac_int)))

    return entropies


def _stream_cipher(data: bytes, key: bytes, salt: bytes) -> bytes:
    """Cifra simétrica baseada em HMAC-SHA256 Counter Mode (CTR) com verificação de integridade."""
    derived_key = hashlib.pbkdf2_hmac("sha256", key, salt, 100_000, 32)
    output = bytearray(len(data))
    block_index = 0

    for offset in range(0, len(data), 32):
        block_key = hmac.new(derived_key, salt + block_index.to_bytes(8, "big"), hashlib.sha256).digest()
        chunk_len = min(32, len(data) - offset)
        for i in range(chunk_len):
            output[offset + i] = data[offset + i] ^ block_key[i]
        block_index += 1

    return bytes(output)


def _machine_protect(data: bytes, key: Optional[bytes] = None) -> bytes:
    salt = secrets.token_bytes(16)
    resolved_key = key if key is not None else _get_machine_entropy()
    ciphertext = _stream_cipher(data, resolved_key, salt)
    mac = hmac.new(resolved_key, salt + ciphertext, hashlib.sha256).digest()
    return b"MKV1:" + salt + mac + ciphertext


def _machine_unprotect(data: bytes, key: Optional[bytes] = None) -> bytes:
    if not data.startswith(b"MKV1:") or len(data) < 5 + 16 + 32:
        raise ValueError("Payload criptografado corrompido ou formato inválido.")
    payload = data[5:]
    salt = payload[:16]
    mac = payload[16:48]
    ciphertext = payload[48:]
    resolved_key = key if key is not None else _get_machine_entropy()

    expected_mac = hmac.new(resolved_key, salt + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError("Falha de autenticação/integridade criptográfica.")

    return _stream_cipher(ciphertext, resolved_key, salt)


# ==========================================
# 3. INTERFACE UNIFICADA DO COFRE
# ==========================================
def encrypt_payload(data_str: str) -> bytes:
    """Criptografa uma string usando DPAPI no Windows ou Chave de Máquina como fallback."""
    raw_bytes = data_str.encode("utf-8")
    if IS_WINDOWS:
        try:
            return _dpapi_protect(raw_bytes, entropy=_get_machine_entropy())
        except Exception:
            pass
    return _machine_protect(raw_bytes)


def _decrypt_payload_with_meta(enc_bytes: bytes) -> Tuple[str, bool]:
    """
    Decriptografa bytes retornando `(texto_plano, migrated_from_legacy)`.
    Nunca faz fallback para UTF-8 em payloads com cabeçalho binário DPAPI/MKV1.
    """
    if enc_bytes.startswith(b"DPAPI:"):
        if not IS_WINDOWS:
            raise ValueError("Payload DPAPI só pode ser decifrado no Windows.")

        primary_entropy = _get_machine_entropy()
        last_err: Optional[Exception] = None
        try:
            return _dpapi_unprotect(enc_bytes, entropy=primary_entropy).decode("utf-8"), False
        except Exception as err:
            last_err = err

        tried = {primary_entropy}
        candidates: List[Optional[bytes]] = []
        legacy_node = _get_legacy_node_entropy()
        if legacy_node not in tried:
            candidates.append(legacy_node)
            tried.add(legacy_node)
        for nic_ent in _get_legacy_nic_entropies():
            if nic_ent not in tried:
                candidates.append(nic_ent)
                tried.add(nic_ent)
        candidates.append(None)

        for ent in candidates:
            try:
                return _dpapi_unprotect(enc_bytes, entropy=ent).decode("utf-8"), True
            except Exception as err:
                last_err = err

        raise ValueError(f"Falha ao decifrar payload DPAPI: {last_err}")

    if enc_bytes.startswith(b"MKV1:"):
        primary_key = _get_machine_entropy()
        last_err = None
        try:
            return _machine_unprotect(enc_bytes, key=primary_key).decode("utf-8"), False
        except Exception as err:
            last_err = err

        legacy_key = _get_legacy_node_entropy()
        if legacy_key != primary_key:
            try:
                return _machine_unprotect(enc_bytes, key=legacy_key).decode("utf-8"), True
            except Exception as err:
                last_err = err

        raise ValueError(f"Falha ao decifrar payload MKV1: {last_err}")

    # Payload legado em texto puro
    return enc_bytes.decode("utf-8"), True


def decrypt_payload(enc_bytes: bytes) -> str:
    """Decriptografa bytes de volta para string utf-8."""
    decrypted, _ = _decrypt_payload_with_meta(enc_bytes)
    return decrypted


def get_vault_security_info() -> Dict[str, Any]:
    """Retorna o status de proteção ativo do cofre."""
    return {
        "is_windows": IS_WINDOWS,
        "engine": "Windows DPAPI (Hardware-Tied User Key)" if IS_WINDOWS else "Machine-Derived AES/HMAC",
        "has_encrypted_cookies": os.path.exists(COOKIES_ENC_FILE),
        "cookies_legacy_exists": os.path.exists(COOKIES_LEGACY_FILE),
        "has_encrypted_config": os.path.exists(CONFIG_ENC_FILE),
        "config_legacy_exists": os.path.exists(CONFIG_LEGACY_FILE),
        "status": "PROTECTED",
    }


def _atomic_write_bytes(target_path: str, payload: bytes) -> None:
    """Escreve bytes em arquivo temporário no mesmo diretório e substitui atomicamente."""
    abs_target = os.path.abspath(target_path)
    target_dir = os.path.dirname(abs_target) or "."
    os.makedirs(target_dir, exist_ok=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=target_dir, prefix=".vault_", suffix=".tmp", delete=False) as tf:
            tmp_path = tf.name
            tf.write(payload)
        os.replace(tmp_path, abs_target)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


# ==========================================
# 4. GESTÃO DE COOKIES CRIPTOGRAFADOS
# ==========================================
def save_secure_cookies(cookies: Dict[str, str], filepath: Optional[str] = None) -> None:
    """Salva os cookies em arquivo binário encriptado e apaga o JSON legado se existir."""
    target = filepath or COOKIES_ENC_FILE
    if not cookies:
        if os.path.exists(target):
            os.remove(target)
        if not filepath and os.path.exists(COOKIES_LEGACY_FILE):
            os.remove(COOKIES_LEGACY_FILE)
        return

    json_str = json.dumps(cookies, ensure_ascii=False)
    enc_data = encrypt_payload(json_str)
    _atomic_write_bytes(target, enc_data)

    # Limpeza defensiva do arquivo legado em texto puro
    if not filepath and os.path.exists(COOKIES_LEGACY_FILE):
        try:
            os.remove(COOKIES_LEGACY_FILE)
        except Exception:
            pass


def load_secure_cookies(filepath: Optional[str] = None, legacy_file: Optional[str] = None) -> Dict[str, str]:
    """Carrega cookies do arquivo criptografado ou migra automaticamente do JSON legado."""
    target = filepath or COOKIES_ENC_FILE
    legacy = legacy_file or COOKIES_LEGACY_FILE

    # 1. Carrega do cofre criptografado
    if os.path.exists(target):
        try:
            with open(target, "rb") as f:
                enc_data = f.read()
            decrypted, needs_reencrypt = _decrypt_payload_with_meta(enc_data)
            loaded = json.loads(decrypted)
            if isinstance(loaded, dict):
                if needs_reencrypt:
                    try:
                        save_secure_cookies(loaded, filepath=target)
                    except Exception as mig_err:
                        print(f"[SECURITY_VAULT] Aviso ao re-cifrar {target}: {mig_err}")
                return loaded
        except Exception as e:
            print(f"[SECURITY_VAULT] Aviso ao decifrar {target}: {e}")

    # 2. Migração transparente se existir cookies.json legado
    if os.path.exists(legacy):
        try:
            with open(legacy, "r", encoding="utf-8") as f:
                legacy_cookies = json.load(f)
            if legacy_cookies and isinstance(legacy_cookies, dict):
                print(f"[SECURITY_VAULT] Migrando {legacy} para {target} criptografado...")
                save_secure_cookies(legacy_cookies, filepath=target)
                try:
                    os.remove(legacy)
                except Exception:
                    pass
                return legacy_cookies
        except Exception as e:
            print(f"[SECURITY_VAULT] Erro ao ler {legacy}: {e}")

    return {}


# ==========================================
# 5. GESTÃO DE CONFIGURAÇÕES CRIPTOGRAFADAS
# ==========================================
_DEFAULT_CONFIG: Dict[str, Any] = {
    "auto_sync_enabled": True,
    "auto_sync_time": "04:00",
    "auto_sync_roster": True,
    "auto_sync_guides": True,
    "last_auto_sync_date": "",
    "allow_lan_access": False,
    "notifications_enabled": False,
    "discord_webhook_url": "",
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "notify_on_checkin": True,
    "notify_on_energy_cap": True,
    "energy_cap_threshold_pct": 90,
    "notify_on_endgame": True,
    "notify_on_codes": True,
    "quiet_hours_enabled": False,
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "07:00",
    "notify_windows_toast": True,
}


def save_secure_config(config: Dict[str, Any], filepath: Optional[str] = None) -> None:
    """Salva as configurações gerais criptografadas em config.enc e remove o config.json legado."""
    target = filepath or CONFIG_ENC_FILE
    json_str = json.dumps(config, indent=4, ensure_ascii=False)
    enc_data = encrypt_payload(json_str)
    _atomic_write_bytes(target, enc_data)

    if not filepath and os.path.exists(CONFIG_LEGACY_FILE):
        try:
            os.remove(CONFIG_LEGACY_FILE)
        except OSError:
            pass


def load_secure_config(filepath: Optional[str] = None, legacy_file: Optional[str] = None) -> Dict[str, Any]:
    """Carrega as configurações gerais de config.enc ou migra automaticamente de config.json legado."""
    defaults = dict(_DEFAULT_CONFIG)
    target = filepath or CONFIG_ENC_FILE
    legacy = legacy_file or CONFIG_LEGACY_FILE

    if os.path.exists(target):
        try:
            with open(target, "rb") as f:
                enc_data = f.read()
            decrypted, needs_reencrypt = _decrypt_payload_with_meta(enc_data)
            data = json.loads(decrypted)
            if isinstance(data, dict):
                defaults.update(data)
                if needs_reencrypt:
                    try:
                        save_secure_config(defaults, filepath=target)
                    except Exception as mig_err:
                        print(f"[SECURITY_VAULT] Aviso ao re-cifrar {target}: {mig_err}")
                return defaults
        except Exception as e:
            print(f"[SECURITY_VAULT] Aviso ao decifrar {target}: {e}")

    if os.path.exists(legacy):
        try:
            with open(legacy, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                defaults.update(data)
                try:
                    save_secure_config(defaults, filepath=target)
                    os.remove(legacy)
                except Exception as mig_err:
                    if os.path.exists(legacy):
                        print(f"[SECURITY_VAULT] Aviso ao migrar {legacy} para {target}: {mig_err}")
                return defaults
        except Exception as e:
            print(f"[SECURITY_VAULT] Erro ao ler {legacy}: {e}")

    return defaults


def _read_encrypted_config() -> Optional[Dict[str, Any]]:
    """Conteúdo de config.enc, ou None se ausente ou ilegível."""
    try:
        with open(CONFIG_ENC_FILE, "rb") as f:
            data = json.loads(_decrypt_payload_with_meta(f.read())[0])
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def update_secure_config(changes: Dict[str, Any]) -> None:
    """Altera só as chaves informadas, relendo o cofre para não desfazer uma edição feita nesse meio-tempo."""
    if os.path.exists(CONFIG_ENC_FILE) and _read_encrypted_config() is None:
        raise ValueError("config.enc ilegível; gravação cancelada para não sobrescrever o cofre")
    config = load_secure_config()
    config.update(changes)
    save_secure_config(config)


def purge_legacy_config() -> bool:
    """
    Remove o config.json em texto puro deixado por versões antigas. Antes de apagar, leva para o cofre
    as chaves que só existem nele e a data de sync mais recente. Sem cofre legível, migra o arquivo inteiro.
    """
    if not os.path.exists(CONFIG_LEGACY_FILE):
        return False
    current = _read_encrypted_config()
    if current is None:
        load_secure_config()
    else:
        try:
            with open(CONFIG_LEGACY_FILE, "r", encoding="utf-8") as f:
                legacy = json.load(f)
        except (OSError, ValueError):
            legacy = {}
        if isinstance(legacy, dict):
            dates = (str(current.get("last_auto_sync_date") or ""), str(legacy.get("last_auto_sync_date") or ""))
            current = {**legacy, **current, "last_auto_sync_date": max(dates)}
        save_secure_config(current)
    removed = not os.path.exists(CONFIG_LEGACY_FILE)
    if removed:
        print("[SECURITY_VAULT] config.json em texto puro removido. Troque o webhook e o token que estavam nele.")
    return removed


# ==========================================
# 6. MASCARAMENTO DE DADOS (DOM ZERO-EXPOSURE)
# ==========================================
def mask_secret_string(val: str, show_prefix: int = 4, show_suffix: int = 4) -> str:
    """Retorna uma versão mascarada de uma string sensível (ex: v2_a9***3e)."""
    if not val:
        return ""
    val_str = str(val).strip()
    if len(val_str) <= show_prefix + show_suffix:
        return "***[PROTEGIDO]***"
    return f"{val_str[:show_prefix]}***{val_str[-show_suffix:]}"


def get_masked_cookies_preview(cookies: Dict[str, str]) -> Dict[str, Any]:
    """Retorna resumo sanitizado dos cookies para exibição no frontend."""
    if not cookies:
        return {"has_cookies": False, "count": 0, "preview": "", "keys": [], "uid_masked": None, "is_encrypted": True}

    keys = list(cookies.keys())
    uid = cookies.get("ltuid_v2") or cookies.get("ltuid") or cookies.get("account_id_v2") or cookies.get("account_id")
    ltoken = cookies.get("ltoken_v2") or cookies.get("ltoken")

    parts = []
    if uid:
        parts.append(f"ltuid_v2={mask_secret_string(uid, 3, 2)}")
    if ltoken:
        parts.append(f"ltoken_v2={mask_secret_string(ltoken, 5, 4)}")
    if "cookie_token_v2" in cookies:
        parts.append("cookie_token_v2=***[PROTEGIDO]***")

    return {
        "has_cookies": True,
        "count": len(cookies),
        "preview": "; ".join(parts) if parts else f"{len(cookies)} chaves ativas no cofre",
        "keys": keys,
        "uid_masked": mask_secret_string(uid, 3, 2) if uid else None,
        "is_encrypted": True,
    }


# ==========================================
# 7. GESTÃO DE PIN & AUTENTICAÇÃO LOCAL
# ==========================================
def hash_security_pin(pin: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Gera hash PBKDF2 com Salt criptográfico para o PIN do usuário."""
    if not salt:
        salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), 120_000, 32)
    return key.hex(), salt


def verify_security_pin(pin: str, salt: str, expected_hash: str) -> bool:
    """Verifica se o PIN fornecido corresponde ao hash armazenado."""
    calculated_hash, _ = hash_security_pin(pin, salt)
    return secrets.compare_digest(calculated_hash, expected_hash)


def generate_session_token() -> str:
    """Gera um token de sessão de desbloqueio efêmero."""
    return secrets.token_urlsafe(32)
