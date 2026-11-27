"""Envia a prévia do post para o seu Telegram."""
import json

import requests


def _post(token, metodo, **kw):
    r = requests.post(f"https://api.telegram.org/bot{token}/{metodo}", timeout=120, **kw)
    if not r.ok:
        raise RuntimeError(f"Telegram respondeu {r.status_code}: {r.text[:300]}")


def enviar(token, chat_id, texto, imagens=None, video=None, legenda_video=""):
    if imagens:
        arquivos, midia = {}, []
        for i, caminho in enumerate(imagens[:10]):
            arquivos[f"f{i}"] = open(caminho, "rb")
            midia.append({"type": "photo", "media": f"attach://f{i}"})
        _post(token, "sendMediaGroup", data={"chat_id": chat_id, "media": json.dumps(midia)}, files=arquivos)
    if video:
        with open(video, "rb") as f:
            _post(token, "sendVideo", data={"chat_id": chat_id, "supports_streaming": "true", "width": 1080, "height": 1920,
                                            "caption": legenda_video[:1000]}, files={"video": f})
    for i in range(0, len(texto), 3800):
        _post(token, "sendMessage", data={"chat_id": chat_id, "text": texto[i:i + 3800], "disable_web_page_preview": "true"})
