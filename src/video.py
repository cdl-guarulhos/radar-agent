"""Monta o vídeo do Reel (MP4 1080x1920) a partir do roteiro: fundo animado da marca,
texto na tela, legendas e locução em português (opcional)."""
import asyncio
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

from comum import CFG
from renderizar import C, PERFIL, _LOGO, ajustar, desenhar_linhas, fonte, logo, quebrar, tag

VW, VH, FPS = 1080, 1920, 25
MARGEM = 80
LARG = VW - 2 * MARGEM - 40  # sobra à direita para os botões do app
VOZ = CFG.get("voz_reel", "pt-BR-AntonioNeural")
COM_VOZ = CFG.get("reel_com_voz", True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TAXA = 44100


# ---------------- áudio ----------------
def _duracao(arquivo):
    r = subprocess.run([FFMPEG, "-i", str(arquivo)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _tts(texto, destino):
    """Gera a locução com a voz neural gratuita do edge-tts. Devolve None se falhar."""
    try:
        import edge_tts

        async def _go():
            await edge_tts.Communicate(texto, VOZ, rate="+8%").save(str(destino))

        asyncio.run(asyncio.wait_for(_go(), timeout=60))
        return destino if destino.exists() and destino.stat().st_size > 0 else None
    except Exception as e:  # sem internet, serviço fora do ar etc.
        print("Aviso: não consegui gerar a voz:", str(e)[:200])
        return None


def _wav_padded(mp3, duracao, destino):
    subprocess.run([FFMPEG, "-y", "-i", str(mp3), "-ar", str(TAXA), "-ac", "1", "-sample_fmt", "s16",
                    "-af", "apad", "-t", f"{duracao:.3f}", str(destino)], capture_output=True, check=True)


def _juntar_wavs(partes, destino):
    """partes: lista de caminhos de WAV (mesmo formato) ou números (segundos de silêncio)."""
    with wave.open(str(destino), "wb") as saida:
        saida.setnchannels(1)
        saida.setsampwidth(2)
        saida.setframerate(TAXA)
        for p in partes:
            if isinstance(p, (int, float)):
                saida.writeframes(b"\x00\x00" * int(p * TAXA))
            else:
                with wave.open(str(p), "rb") as w:
                    saida.writeframes(w.readframes(w.getnframes()))


# ---------------- camadas visuais ----------------
def _fundo(com_logo=True):
    grad = Image.linear_gradient("L").resize((VW, VH))
    img = Image.composite(Image.new("RGB", (VW, VH), C["fundo"]), Image.new("RGB", (VW, VH), C["fundo_escuro"]), grad).convert("RGBA")
    if com_logo:
        logo(img, 120, VW / 2, 110)
    return img


def _dinamica(t, progresso):
    """Anéis de radar que se expandem + barra de progresso."""
    cam = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    cx, cy = VW / 2, 930
    for i in range(4):
        p = (t * 0.22 + i / 4) % 1
        r = 120 + p * 820
        a = int(130 * (1 - p) ** 1.3)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=C["azul"] + (a,), width=5)
    d.rectangle((MARGEM, 48, VW - MARGEM, 56), fill=(255, 255, 255, 40))
    d.rectangle((MARGEM, 48, MARGEM + (VW - 2 * MARGEM) * progresso, 56), fill=C["destaque"] + (255,))
    return cam


def _destaques_padrao(texto, destaques):
    if destaques:
        return destaques
    palavras = texto.split()
    return [palavras[-1]] if len(palavras) > 2 else []


def _camada_titulo(texto, destaques, editoria):
    cam = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    tag(d, MARGEM, 360, editoria)
    f, linhas, alt = ajustar(d, texto, _destaques_padrao(texto, destaques), LARG, 5, 112, 60, "ExtraBold", max_alt=640)
    y = 470 + (640 - len(linhas) * alt) / 2
    desenhar_linhas(d, linhas, f, MARGEM, y, alt, C["texto"], C["destaque"], largura=LARG)
    return cam


def _camada_legenda(texto):
    cam = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    f = fonte("Bold", 54)
    linhas = quebrar(d, [(p, False) for p in texto.split()], f, LARG - 60)
    alt = 68
    h = len(linhas) * alt + 44
    y0 = 1260
    d.rounded_rectangle((MARGEM - 20, y0, MARGEM + LARG + 20, y0 + h), radius=28, fill=(5, 24, 42, 215))
    desenhar_linhas(d, linhas, f, MARGEM, y0 + 22, alt, C["texto"], C["texto"], centralizar=True, largura=LARG)
    return cam


def _camada_final():
    cam = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    tam = 440
    l = _LOGO.resize((tam, tam), Image.LANCZOS)
    cam.paste(l, ((VW - tam) // 2, 520), l)
    f = fonte("ExtraBold", 66)
    txt = "Siga " + PERFIL
    d.text(((VW - d.textlength(txt, font=f)) / 2, 1020), txt, font=f, fill=C["destaque"])
    f2 = fonte("Medium", 42)
    sub = "Crédito e economia para vender com segurança"
    d.text(((VW - d.textlength(sub, font=f2)) / 2, 1120), sub, font=f2, fill=C["texto_apoio"])
    return cam


def _pedacos_fala(fala, max_palavras=8):
    frases = [s for s in re.split(r"(?<=[.!?…])\s+", fala.strip()) if s]
    saida = []
    for s in frases:
        pal = s.split()
        n = max(1, math.ceil(len(pal) / max_palavras))
        tam = math.ceil(len(pal) / n)
        saida += [" ".join(pal[i:i + tam]) for i in range(0, len(pal), tam)]
    return saida or [""]


def _fade(camada, k, dy=0):
    """Aplica opacidade k (0 a 1) e um leve deslocamento vertical."""
    a = camada.getchannel("A").point(lambda v: int(v * k))
    c = camada.copy()
    c.putalpha(a)
    if dy:
        deslocada = Image.new("RGBA", camada.size, (0, 0, 0, 0))
        deslocada.paste(c, (0, int(dy)))
        return deslocada
    return c


# ---------------- montagem ----------------
def gerar_video(dados, destino):
    """Cria o MP4 do Reel. Devolve (caminho, com_voz)."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    cenas = dados.get("roteiro_reel") or []
    if not cenas:
        raise ValueError("O roteiro do Reel está vazio.")
    editoria = dados.get("editoria", "Crédito")
    tmp = Path(tempfile.mkdtemp())

    # 1) duração e áudio de cada cena
    voz_ok = COM_VOZ
    segmentos = []
    for i, c in enumerate(cenas):
        fala = (c.get("fala") or "").strip()
        mp3, dur = None, None
        if voz_ok and fala:
            mp3 = _tts(fala, tmp / f"cena{i}.mp3")
            if mp3 is None:
                voz_ok = False  # se a voz falhar uma vez, o vídeo sai sem voz
            else:
                dur = (_duracao(mp3) or 0) + 0.45
        if dur is None:
            dur = max(len(fala.split()) / 2.5 + 0.6, 2.2)
        quadros = max(int(round(dur * FPS)), int(2 * FPS))
        segmentos.append({"cena": c, "fala": fala, "mp3": mp3, "quadros": quadros})
    # se a voz falhou depois de algumas cenas, descarta os áudios parciais
    if not voz_ok:
        for s in segmentos:
            s["mp3"] = None
    quadros_final = int(2.4 * FPS)
    total = sum(s["quadros"] for s in segmentos) + quadros_final

    # 2) trilha de áudio
    audio = None
    if voz_ok and any(s["mp3"] for s in segmentos):
        partes = []
        for i, s in enumerate(segmentos):
            if s["mp3"]:
                w = tmp / f"cena{i}.wav"
                _wav_padded(s["mp3"], s["quadros"] / FPS, w)
                partes.append(w)
            else:
                partes.append(s["quadros"] / FPS)
        partes.append(quadros_final / FPS)
        audio = tmp / "trilha.wav"
        _juntar_wavs(partes, audio)

    # 3) camadas estáticas por cena
    fundo_logo, fundo_final = _fundo(True), _fundo(False)
    camada_final = _camada_final()
    for s in segmentos:
        c = s["cena"]
        s["titulo"] = _camada_titulo(c.get("texto_na_tela") or c.get("fala", ""), c.get("destaque"), editoria)
        pedacos = _pedacos_fala(s["fala"]) if s["fala"] else []
        pesos = [max(len(p), 1) for p in pedacos]
        resto, s["legendas"] = s["quadros"], []
        for j, (p, w) in enumerate(zip(pedacos, pesos)):
            q = resto if j == len(pedacos) - 1 else int(round(s["quadros"] * w / sum(pesos)))
            s["legendas"].append((q, _camada_legenda(p)))
            resto -= q

    # 4) quadros -> ffmpeg
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VW}x{VH}", "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    cmd += [str(destino)]
    log = open(tmp / "ffmpeg.log", "wb")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)

    n = 0
    for s in segmentos:
        legendas = list(s["legendas"])
        quadro_leg = 0
        idx_leg, restante = 0, legendas[0][0] if legendas else 0
        for k in range(s["quadros"]):
            t = n / FPS
            quadro = Image.alpha_composite(fundo_logo, _dinamica(t, n / total))
            entrada = min(1.0, k / 7)
            quadro = Image.alpha_composite(quadro, _fade(s["titulo"], entrada, (1 - entrada) * 36) if entrada < 1 else s["titulo"])
            if legendas:
                while restante <= 0 and idx_leg < len(legendas) - 1:
                    idx_leg += 1
                    restante = legendas[idx_leg][0]
                quadro = Image.alpha_composite(quadro, legendas[idx_leg][1])
                restante -= 1
            proc.stdin.write(quadro.convert("RGB").tobytes())
            n += 1
    for k in range(quadros_final):
        t = n / FPS
        quadro = Image.alpha_composite(fundo_final, _dinamica(t, n / total))
        entrada = min(1.0, k / 8)
        quadro = Image.alpha_composite(quadro, _fade(camada_final, entrada) if entrada < 1 else camada_final)
        proc.stdin.write(quadro.convert("RGB").tobytes())
        n += 1
    proc.stdin.close()
    proc.wait()
    log.close()
    if proc.returncode != 0 or not destino.exists():
        raise RuntimeError("O ffmpeg não conseguiu montar o vídeo: " + (tmp / "ffmpeg.log").read_text(errors="ignore")[-400:])
    return destino, audio is not None
