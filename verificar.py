"""Checagens automáticas simples antes de o conteúdo seguir para aprovação."""
import re

PROIBIDAS = re.compile(r"garant(ia|ido|ida|imos)|sem risco|100% seguro|calote zero|nunca mais (leve|tome)", re.I)
NUMERO_SENSIVEL = re.compile(r"(\d+\s?%|R\$\s?\d|\d+\s?(milh|bilh))", re.I)


def verificar(dados):
    alertas = []
    textos = [dados.get("legenda", ""), dados.get("comentario_fixado", "")]
    for s in dados.get("slides", []):
        textos += [s.get("titulo", ""), s.get("apoio", ""), s.get("botao", "")]
    for c in dados.get("roteiro_reel", []) or []:
        textos += [c.get("fala", ""), c.get("texto_na_tela", "")]
    junto = "\n".join(textos)

    if PROIBIDAS.search(junto):
        alertas.append("ATENÇÃO: o texto tem termo de garantia/ausência de risco (ex.: 'garantia', 'sem risco'). Revise antes de publicar.")
    if NUMERO_SENSIVEL.search(junto) and not dados.get("fontes"):
        alertas.append("ATENÇÃO: há porcentagem ou valor em reais/milhões no texto, mas nenhuma fonte foi informada. Confirme o número.")
    if dados.get("formato", "").lower() == "carrossel":
        n = len(dados.get("slides", []))
        if not 5 <= n <= 10:
            alertas.append(f"Carrossel com {n} slides (o ideal é de 7 a 9; o máximo é 10).")
        for s in dados.get("slides", []):
            if len(s.get("titulo", "")) > 80:
                alertas.append(f"Slide {s.get('n')}: título longo ({len(s['titulo'])} caracteres).")
    if len(dados.get("hashtags", [])) > 5:
        alertas.append("Mais de 5 hashtags.")
    return alertas
