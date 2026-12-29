"""Explicit, Windows-only DeepSeek configuration. Never load a key during import."""
import argparse
from getpass import getpass
import os
from pathlib import Path
import re
import sys

import requests

URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
KEY_FILE = Path(__file__).resolve().parents[1] / "private" / "deepseek.dpapi"


def save(value):
    import win32crypt
    if not re.fullmatch(r"sk-[a-zA-Z0-9_-]{16,160}", value):
        raise ValueError("密钥格式不正确。")
    encrypted = win32crypt.CryptProtectData(value.encode("ascii"), "ReviewMind DeepSeek", None, None, None, 1)
    if win32crypt.CryptUnprotectData(encrypted, None, None, None, 1)[1] != value.encode("ascii"):
        raise ValueError("密钥加密验证失败。")
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = KEY_FILE.with_suffix(".tmp")
    tmp.write_bytes(encrypted)
    tmp.replace(KEY_FILE)


def key():
    try:
        import win32crypt
        return win32crypt.CryptUnprotectData(KEY_FILE.read_bytes(), None, None, None, 1)[1].decode("ascii")
    except Exception as exc:
        raise ValueError("无法读取当前 Windows 用户的凭据，请重新配置。") from exc


def activate():
    if not key():
        raise ValueError("密钥为空。")
    os.environ.update(REVIEWMIND_CHAT_URL=URL, REVIEWMIND_MODEL=MODEL,
                      REVIEWMIND_DEEPSEEK_DPAPI="1", REVIEWMIND_LOCAL_QWEN="0")


def probe():
    """Validate the model list without sending reviews or generating text."""
    try:
        result = requests.get("https://api.deepseek.com/models",
                              headers={"Authorization":"Bearer "+key()},
                              timeout=(5,10), allow_redirects=False)
        if result.status_code != 200:
            print("模型列表请求未通过，HTTP", result.status_code)
            return False
        if not any(item.get("id") == MODEL for item in result.json()["data"]):
            print("模型列表未包含", MODEL)
            return False
    except requests.RequestException:
        print("连接失败，请检查网络与 DNS。尚未验证密钥。")
        return False
    except (KeyError, ValueError, AttributeError, TypeError):
        print("无法确认连接，请检查凭据和模型配置。")
        return False
    print("模型列表认证通过。")
    return True


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--setup", action="store_true")
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--test", action="store_true", help="One billed synthetic chat request")
    args = cli.parse_args()
    if args.setup:
        if not sys.stdin.isatty():
            raise SystemExit("请使用交互式终端。")
        save(getpass("DeepSeek API key (hidden): ").strip())
        print("已保存 Windows 当前用户加密凭据。")
    if args.check or args.test:
        activate()
        if not probe():
            return 2
        if args.test:
            from ml.grounded import generate
            sample = {"evidence":[{"id":1, "rating":2, "text":"My refund took a month."}]}
            try:
                generate("退款等了多久？", sample)
            except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
                print("对话接口或引文检查未通过。")
                return 3
            print("对话与原文匹配通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
