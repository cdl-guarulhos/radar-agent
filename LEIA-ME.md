# Agente de conteúdo — Radar Crédito B2B (Fase 1)

O que ele faz, todo dia útil às 8h (horário de Brasília):
1. Lê o post do dia no `calendario.csv`.
2. Pede ao Claude o texto (slides, legenda, hashtags, stories) seguindo `config/prompt_sistema.txt`.
3. Cria os slides em JPEG no padrão visual da marca (`src/renderizar.py`).
4. Manda a prévia para o seu Telegram.

Onde mexer sem programar:
- `calendario.csv`: datas e títulos dos posts.
- `config/contexto_spc.txt`: texto aprovado pela CDL sobre o serviço do SPC Brasil.
- `config/config.json`: cores e modelos de IA.
- `conteudo/AAAA-MM-DD.json`: se esse arquivo existir, o agente usa o texto dele em vez de pedir à IA.

Fases seguintes: publicar no Instagram (Fase 2) e enviar ao TikTok (Fase 3).
