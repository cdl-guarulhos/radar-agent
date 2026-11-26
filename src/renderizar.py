"""Cria os slides (JPEG 1080x1350) a partir do JSON de conteúdo, no padrão visual do Radar Crédito B2B."""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from comum import CFG, RAIZ


def _cor(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


C = {k: _cor(v) for k, v in CFG["cores"].items()}
W, H = CFG["tamanho_slide"]
MARGEM = 72
LARGURA_TEXTO = W - 2 * MARGEM
PERFIL = CFG["perfil"]
_LOGO = Image.open(RAIZ / "assets" / "logo.png").convert("RGBA")


def fonte(peso, tam):
    return ImageFont.truetype(str(RAIZ / "assets" / "fonts" / f"Barlow-{peso}.ttf"), tam)


# ---------- fundo e elementos gráficos ----------
def fundo(topo=None, base=None):
    topo = topo or C["fundo_escuro"]
    base = base or C["fundo"]
    grad = Image.linear_gradient("L").resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), base), Image.new("RGB", (W, H), topo), grad)


def aneis(img, centro, raios, cor, alpha, largura=4):
    camada = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    for r in raios:
        d.ellipse((centro[0] - r, centro[1] - r, centro[0] + r, centro[1] + r), outline=cor + (alpha,), width=largura)
    img.paste(Image.alpha_composite(img.convert("RGBA"), camada).convert("RGB"))


def seta_grafico(draw, pontos, cor, largura=22):
    for a, b in zip(pontos, pontos[1:]):
        draw.line([a, b], fill=cor, width=largura)
    for p in pontos[1:-1]:
        draw.ellipse((p[0] - largura / 2, p[1] - largura / 2, p[0] + largura / 2, p[1] + largura / 2), fill=cor)
    (x0, y0), (x1, y1) = pontos[-2], pontos[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    t = 70
    ponta = (x1 + math.cos(ang) * t * 0.6, y1 + math.sin(ang) * t * 0.6)
    e = (x1 + math.cos(ang + 2.5) * t, y1 + math.sin(ang + 2.5) * t)
    dd = (x1 + math.cos(ang - 2.5) * t, y1 + math.sin(ang - 2.5) * t)
    draw.polygon([ponta, e, (x1 - math.cos(ang) * 8, y1 - math.sin(ang) * 8), dd], fill=cor)


def logo(img, tam, centro_x, topo):
    l = _LOGO.resize((tam, tam), Image.LANCZOS)
    img.paste(l, (int(centro_x - tam / 2), topo), l)


def seta_direita(draw, x, y, comp, cor, esp=5):
    draw.line([(x, y), (x + comp, y)], fill=cor, width=esp)
    draw.line([(x + comp - 14, y - 14), (x + comp, y)], fill=cor, width=esp)
    draw.line([(x + comp - 14, y + 14), (x + comp, y)], fill=cor, width=esp)


# ---------- texto com destaque ----------
def _norm(s):
    return re.sub(r"[^\w%$]", "", s.lower())


def marcar(texto, destaques):
    """Divide o texto em pedaços; frases destacadas formam um único pedaço (não quebram de linha)."""
    palavras = texto.split()
    frases = sorted([[_norm(x) for x in d.split()] for d in (destaques or []) if d.split()], key=len, reverse=True)
    toks, i = [], 0
    while i < len(palavras):
        achou = 0
        for alvo in frases:
            n = len(alvo)
            if [_norm(x) for x in palavras[i:i + n]] == alvo:
                achou = n
                break
        if achou:
            toks.append((" ".join(palavras[i:i + achou]), True))
            i += achou
        else:
            toks.append((palavras[i], False))
            i += 1
    return toks


def quebrar(draw, toks, fnt, largura):
    esp = draw.textlength(" ", font=fnt)
    linhas, atual, larg = [], [], 0
    for palavra, m in toks:
        w = draw.textlength(palavra, font=fnt)
        extra = esp if atual else 0
        if atual and larg + extra + w > largura:
            linhas.append(atual)
            atual, larg = [(palavra, m)], w
        else:
            atual.append((palavra, m))
            larg += extra + w
    if atual:
        linhas.append(atual)
    return linhas


def ajustar(draw, texto, destaques, largura, max_linhas, tam_ini, tam_min, peso, max_alt=10000):
    toks = marcar(texto, destaques)
    tam = tam_ini
    while True:
        f = fonte(peso, tam)
        linhas = quebrar(draw, toks, f, largura)
        if (len(linhas) <= max_linhas and len(linhas) * int(tam * 1.08) <= max_alt) or tam <= tam_min:
            return f, linhas, int(tam * 1.08)
        tam -= 4


def desenhar_linhas(draw, linhas, f, x, y, alt, cor_base, cor_dest, centralizar=False, largura=LARGURA_TEXTO):
    esp = draw.textlength(" ", font=f)
    for linha in linhas:
        larg = sum(draw.textlength(p, font=f) for p, _ in linha) + esp * (len(linha) - 1)
        cx = x + (largura - larg) / 2 if centralizar else x
        for palavra, m in linha:
            draw.text((cx, y), palavra, font=f, fill=cor_dest if m else cor_base)
            cx += draw.textlength(palavra, font=f) + esp
        y += alt
    return y


def tag(draw, x, y, texto):
    draw.rectangle((x, y, x + 8, y + 38), fill=C["destaque"])
    f = fonte("Bold", 30)
    draw.text((x + 24, y + 1), " ".join(texto.upper()) if False else texto.upper(), font=f, fill=C["destaque"])


def rodape(draw, n, total, claro=False):
    y = H - 96
    draw.line([(MARGEM, y), (W - MARGEM, y)], fill=C["destaque"], width=3)
    f = fonte("SemiBold", 30)
    draw.text((MARGEM, y + 22), PERFIL, font=f, fill=C["texto_apoio"])
    txt = f"{n}/{total}"
    draw.text((W - MARGEM - draw.textlength(txt, font=f), y + 22), txt, font=f, fill=C["texto_apoio"])


# ---------- tipos de slide ----------
def slide_capa(s, editoria, n, total):
    img = fundo()
    aneis(img, (W * 0.62, 400), [120, 210, 300, 390, 480], C["azul"], 90, 5)
    d = ImageDraw.Draw(img)
    seta_grafico(d, [(110, 610), (310, 450), (430, 520), (650, 320), (760, 385), (960, 170)], C["destaque"], 24)
    logo(img, 120, W / 2, 44)
    d.rectangle((0, 730, W, H), fill=C["fundo_escuro"])
    d.rectangle((0, 730, W, 736), fill=C["destaque"])
    tag(d, MARGEM, 778, editoria)
    f, linhas, alt = ajustar(d, s["titulo"], s.get("destaque"), LARGURA_TEXTO, 4, 88, 56, "ExtraBold", max_alt=360)
    desenhar_linhas(d, linhas, f, MARGEM, 842, alt, C["texto"], C["destaque"])
    fz = fonte("SemiBold", 30)
    d.text((MARGEM, H - 74), PERFIL, font=fz, fill=C["texto_apoio"])
    rot = "ARRASTE"
    wr = d.textlength(rot, font=fz)
    d.text((W - MARGEM - 70 - wr, H - 74), rot, font=fz, fill=C["destaque"])
    seta_direita(d, W - MARGEM - 56, H - 56, 56, C["destaque"])
    return img


def _numero(titulo):
    m = re.match(r"^\s*(\d+)\s*[.)\-]\s*(.+)$", titulo)
    return (m.group(1), m.group(2)) if m else (None, titulo)


def slide_conteudo(s, editoria, n, total):
    img = fundo()
    aneis(img, (W + 40, -20), [200, 320, 440, 560], C["azul"], 40, 4)
    d = ImageDraw.Draw(img)
    logo(img, 96, W / 2, 40)
    tag(d, MARGEM, 190, editoria)
    numero, titulo = _numero(s["titulo"])
    f, linhas, alt = ajustar(d, titulo, s.get("destaque"), LARGURA_TEXTO, 4, 84 if numero else 92, 56, "ExtraBold")
    fa = fonte("Medium", 44)
    apoio = quebrar(d, [(p, False) for p in s.get("apoio", "").split()], fa, LARGURA_TEXTO)
    alt_a = 60
    bloco = (250 if numero else 0) + len(linhas) * alt + 40 + len(apoio) * alt_a
    y = 270 + max(0, (900 - bloco) / 2)
    if numero:
        d.text((MARGEM - 6, y - 40), numero, font=fonte("ExtraBold", 260), fill=C["destaque"])
        y += 250
    y = desenhar_linhas(d, linhas, f, MARGEM, y, alt, C["texto"], C["destaque"]) + 36
    desenhar_linhas(d, apoio, fa, MARGEM, y, alt_a, C["texto_apoio"], C["texto_apoio"])
    rodape(d, n, total)
    return img


def slide_checklist(s, editoria, n, total):
    img = fundo()
    aneis(img, (W + 40, -20), [200, 320, 440, 560], C["azul"], 40, 4)
    d = ImageDraw.Draw(img)
    logo(img, 96, W / 2, 40)
    tag(d, MARGEM, 190, editoria)
    f, linhas, alt = ajustar(d, s["titulo"], s.get("destaque"), LARGURA_TEXTO, 3, 80, 56, "ExtraBold")
    y = desenhar_linhas(d, linhas, f, MARGEM, 262, alt, C["texto"], C["destaque"]) + 50
    itens = [i.strip() for i in s.get("apoio", "").split("✔") if i.strip()]
    fi = fonte("SemiBold", 46)
    for item in itens:
        d.ellipse((MARGEM, y + 4, MARGEM + 56, y + 60), fill=C["destaque"])
        d.line([(MARGEM + 14, y + 33), (MARGEM + 25, y + 45), (MARGEM + 43, y + 20)], fill=C["fundo_escuro"], width=8, joint="curve")
        d.text((MARGEM + 84, y + 6), item, font=fi, fill=C["texto"])
        y += 106
    rodape(d, n, total)
    return img


def slide_cta(s, editoria, n, total):
    img = fundo()
    aneis(img, (W / 2, 330), [260, 340, 420, 500, 580], C["azul"], 45, 4)
    d = ImageDraw.Draw(img)
    logo(img, 360, W / 2, 150)
    f, linhas, alt = ajustar(d, s["titulo"], s.get("destaque"), LARGURA_TEXTO, 3, 76, 52, "ExtraBold")
    y = desenhar_linhas(d, linhas, f, MARGEM, 560, alt, C["texto"], C["destaque"], centralizar=True) + 30
    fa = fonte("Medium", 40)
    apoio = quebrar(d, [(p, False) for p in s.get("apoio", "").split()], fa, LARGURA_TEXTO - 40)
    y = desenhar_linhas(d, apoio, fa, MARGEM + 20, y, 54, C["texto_apoio"], C["texto_apoio"], centralizar=True, largura=LARGURA_TEXTO - 40) + 34
    if s.get("botao"):
        fb = fonte("ExtraBold", 46)
        wb = d.textlength(s["botao"], font=fb)
        x0 = (W - wb) / 2 - 56
        d.rounded_rectangle((x0, y, x0 + wb + 112, y + 96), radius=48, fill=C["destaque"])
        d.text(((W - wb) / 2, y + 17), s["botao"], font=fb, fill=C["fundo_escuro"])
    fz = fonte("SemiBold", 30)
    txt = PERFIL
    d.text(((W - d.textlength(txt, font=fz)) / 2, H - 74), txt, font=fz, fill=C["texto_apoio"])
    return img


def renderizar_post(dados, pasta_saida):
    """Cria slide_01.jpg, slide_02.jpg ... e devolve a lista de caminhos."""
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    slides = dados["slides"]
    total = len(slides)
    editoria = dados.get("editoria", "Crédito")
    caminhos = []
    for i, s in enumerate(slides, 1):
        fn = s.get("funcao", "ponto")
        if fn == "capa":
            img = slide_capa(s, editoria, i, total)
        elif fn == "cta":
            img = slide_cta(s, editoria, i, total)
        elif fn == "resumo" or "✔" in s.get("apoio", ""):
            img = slide_checklist(s, editoria, i, total)
        else:
            img = slide_conteudo(s, editoria, i, total)
        destino = pasta / f"slide_{i:02d}.jpg"
        img.convert("RGB").save(destino, "JPEG", quality=92, optimize=True)
        caminhos.append(destino)
    return caminhos


if __name__ == "__main__":
    import json
    import sys

    dados = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for c in renderizar_post(dados, sys.argv[2]):
        print(c)
