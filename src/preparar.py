"""Prepara o post do dia: gera o texto, cria os slides e manda a prévia no Telegram."""
import argparse
import csv
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from comum import CFG, RAIZ
from renderizar import renderizar_post
from verificar import verificar


def ler_linha(data):
    with open(RAIZ / "calendario.csv", encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            if linha["data"] == data:
                return linha
    return None


def montar_mensagem(linha, dados, alertas, data):
    partes = [f"📌 POST DE {data[8:10]}/{data[5:7]} — {linha['formato']} · {linha['editoria']} · {linha['tipo']}",
              f"Título: {linha['titulo_sugerido']}"]
    if dados.get("roteiro_reel"):
        partes.append("🎬 ROTEIRO DO REEL")
        for c in dados["roteiro_reel"]:
            partes.append(f"[{c.get('tempo', '')}] Fala: {c.get('fala', '')}\nTela: {c.get('texto_na_tela', '')}\nVisual: {c.get('visual', '')}")
    partes += ["📝 LEGENDA", dados.get("legenda", ""), " ".join(dados.get("hashtags", [])),
               "📍 COMENTÁRIO FIXADO", dados.get("comentario_fixado", "")]
    if dados.get("stories"):
        partes += ["📲 STORIES DO DIA (manuais)"] + [f"{i}) {s}" for i, s in enumerate(dados["stories"], 1)]
    if dados.get("fontes"):
        partes += ["🔗 FONTES"] + [f"- {f.get('titulo', '')} ({f.get('data', '')}) {f.get('url', '')}" for f in dados["fontes"]]
    todos = list(dados.get("alertas", [])) + alertas
    partes += ["⚠️ CONFIRA ANTES DE PUBLICAR"] + ([f"- {a}" for a in todos] if todos else ["- Nenhum alerta automático. Leia mesmo assim."])
    return "\n\n".join(partes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="")
    args = ap.parse_args()
    data = args.data.strip() or datetime.now(ZoneInfo(CFG["fuso"])).strftime("%Y-%m-%d")

    linha = ler_linha(data)
    if not linha:
        print(f"Nenhum post no calendário para {data}. Nada a fazer.")
        return

    arquivo = RAIZ / "conteudo" / f"{data}.json"
    if arquivo.exists():
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        print("Usando o conteúdo que já existe em", arquivo.name)
    else:
        from gerar import gerar
        dados = gerar(linha)
        arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Conteúdo gerado e salvo em", arquivo.name)

    imagens = []
    if dados.get("formato", "").lower() == "carrossel" and dados.get("slides"):
        imagens = renderizar_post(dados, RAIZ / "docs" / "posts" / data)
        print(f"{len(imagens)} slides criados.")

    mensagem = montar_mensagem(linha, dados, verificar(dados), data)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        from avisar import enviar
        enviar(token, chat, mensagem, imagens)
        print("Prévia enviada para o Telegram.")
    else:
        print("Telegram não configurado. Mensagem que seria enviada:\n")
        print(mensagem)


if __name__ == "__main__":
    main()
