"""Pede ao Claude o conteúdo do post do dia (texto dos slides, legenda etc.)."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import anthropic

from comum import CFG, RAIZ


def _contexto_spc():
    txt = (RAIZ / "config" / "contexto_spc.txt").read_text(encoding="utf-8").strip()
    return "" if txt.upper().startswith("PREENCHER") else txt


def _extrair_json(texto):
    ini, fim = texto.find("{"), texto.rfind("}")
    if ini < 0 or fim < 0:
        raise ValueError("A resposta não trouxe um JSON.")
    return json.loads(texto[ini:fim + 1])


def gerar(linha):
    cliente = anthropic.Anthropic()  # lê a chave ANTHROPIC_API_KEY
    noticia = linha["tipo"] == "Notícia/dado"
    modelo = CFG["modelo_noticia"] if noticia else CFG["modelo_padrao"]
    sistema = (RAIZ / "config" / "prompt_sistema.txt").read_text(encoding="utf-8")
    hoje = datetime.now(ZoneInfo(CFG["fuso"])).strftime("%d/%m/%Y")
    entrada = {
        "data_de_hoje": hoje,
        "data_do_post": linha["data"],
        "formato": linha["formato"],
        "editoria": linha["editoria"],
        "tipo": linha["tipo"],
        "titulo_sugerido": linha["titulo_sugerido"],
        "fontes": [],
        "contexto_spc": _contexto_spc(),
    }
    pedido = "Gere o conteúdo desta pauta. Responda somente com o JSON.\n\n" + json.dumps(entrada, ensure_ascii=False, indent=2)
    if noticia:
        pedido += ("\n\nEsta pauta depende de dados atuais: pesquise na web (priorize Banco Central, IBGE, CNC, SPC Brasil, "
                   "Serasa e veículos de imprensa reconhecidos), use apenas o que encontrar e preencha 'fontes' com título, url e data.")
    mensagens = [{"role": "user", "content": pedido}]
    args = dict(model=modelo, max_tokens=CFG["max_tokens"], system=sistema)
    if noticia:
        args["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]

    ultimo_erro = None
    for _ in range(2):
        resp = cliente.messages.create(messages=mensagens, **args)
        texto = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        try:
            return _extrair_json(texto)
        except Exception as e:  # tenta mais uma vez pedindo só o JSON
            ultimo_erro = e
            mensagens = [mensagens[0], {"role": "assistant", "content": texto or "..."},
                         {"role": "user", "content": "Responda novamente somente com o objeto JSON válido."}]
    raise RuntimeError(f"Não consegui obter um JSON válido: {ultimo_erro}")
