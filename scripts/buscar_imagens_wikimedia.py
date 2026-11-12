#!/usr/bin/env python3
"""Busca fotos livres na Wikimedia para os passeios sem imagem_url.

Lê um CSV exportado da tabela `passeios` e, para cada linha sem imagem, tenta em cascata:
  1. Wikidata (propriedade P18 do item encontrado pelo nome);
  2. Wikipédia em português (imagem principal do artigo);
  3. Wikimedia Commons (busca de arquivos).

Não grava nada no Supabase: gera um SQL para revisão e relatórios em --saida.
Usa só a biblioteca padrão. Exemplo:

    python3 scripts/buscar_imagens_wikimedia.py --entrada passeios_export.csv --limite 10

Modo automático (usado pelo GitHub Actions): lê do Supabase os passeios sem imagem e,
com --gravar, grava só os ACEITOS. Duvidosos e sem resultado ficam apenas no relatório.

    SUPABASE_URL=... SUPABASE_SERVICE_KEY=... \\
        python3 scripts/buscar_imagens_wikimedia.py --supabase --gravar

Proteções do modo automático:
  - fotos listadas em dados/catalogo/imagens_recusadas.csv nunca são usadas
    (arquivo "*" = nunca buscar foto automática para aquele passeio);
  - fotos de evento (inauguração, visita, cerimônia...) vão para revisão, não são gravadas;
  - no máximo --maximo fotos gravadas por execução (padrão 10);
  - cada gravação gera desfazer.sql e revisao_gravados.md (texto da issue de revisão).
"""

import argparse
import csv
import difflib
import html
import io
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------
USER_AGENT = "BSBora/1.0 (https://github.com/aleesousa/BsBora; script de imagens do catálogo)"
INTERVALO_SEGUNDOS = 1.0          # espera entre requisições reais (não conta o cache)
TENTATIVAS = 5                     # tentativas por requisição em erro de rede, 429 ou 5xx
LARGURA_MINIATURA = 800
# Respostas em cache vencem depois deste prazo, para que passeios hoje sem foto
# sejam procurados de novo quando a Wikimedia ganhar imagens novas.
VALIDADE_CACHE_DIAS = 30

LIMITE_ACEITO = 0.85               # similaridade (SequenceMatcher) a partir da qual o nome é considerado igual
LIMITE_DUVIDOSO = 0.60             # entre este valor e LIMITE_ACEITO, vai para revisão manual
# Quando o título está contido no nome (ex.: "Brasília" dentro de "Torre de TV de Brasília"),
# só aceita se o título tiver ao menos esta fração do tamanho do nome.
FRACAO_MINIMA_CONTIDO = 0.6

PALAVRAS_PROIBIDAS = ("map", "mapa", "logo", "brasao", "flag", "bandeira", "coat of arms")
# Fotos de evento mostram pessoas, não o lugar (ex.: "GDF inaugura agência na Feira do Guará").
# Nunca são gravadas automaticamente: vão para revisão. Compara o nome do arquivo sem acento.
PADRAO_EVENTO = re.compile(r"\b(inaugur\w*|visita\w*|cerimoni\w*|posse|solenidade\w*|reuni(ao|oes)"
                           r"|homologa\w*|assinatura\w*|discurso\w*|coletiva|lancamento\w*|audiencia\w*)\b")
MAXIMO_GRAVACOES = 10              # fotos gravadas por execução no modo automático
RECUSADAS_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "catalogo" / "imagens_recusadas.csv"
MIMES_ACEITOS = {"image/jpeg", "image/png"}
# Item do Wikidata (descrição) ou artigo da Wikipédia (introdução) só é ACEITO se citar o DF;
# senão vai para revisão, pois pode ser um homônimo de outra cidade.
TERMOS_DF = ("brasilia", "distrito federal", "df")

API_WIKIDATA = "https://www.wikidata.org/w/api.php"
API_WIKIPEDIA = "https://pt.wikipedia.org/w/api.php"
API_COMMONS = "https://commons.wikimedia.org/w/api.php"


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------
def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e sem pontuação, com espaços simples."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return " ".join(texto.split())


def contem(maior: str, menor: str) -> bool:
    """True se `menor` aparece em `maior` respeitando limites de palavra."""
    return bool(menor) and f" {menor} " in f" {maior} "


def titulo_arquivo(nome_arquivo: str) -> str:
    """'File:Catedral de Brasília.jpg' -> 'Catedral de Brasília'."""
    nome = re.sub(r"^(file|arquivo|ficheiro|imagem):", "", nome_arquivo, flags=re.I)
    return re.sub(r"\.[a-z0-9]{2,5}$", "", nome, flags=re.I)


def sem_html(valor: str) -> str:
    texto = html.unescape(re.sub(r"<[^>]+>", " ", valor or ""))
    return " ".join(texto.split())


def comparar(nome: str, titulo: str):
    """Retorna (situacao, pontuacao, motivo); situacao é 'ACEITO', 'DUVIDOSO' ou None.

    Compara também o nome sem o trecho entre parênteses: "Parque Nacional de Brasília (Água Mineral)".
    """
    ordem = {"ACEITO": 2, "DUVIDOSO": 1, None: 0}
    variantes = {nome, re.sub(r"\s*\([^)]*\)", "", nome)}
    return max((_comparar(v, titulo) for v in variantes), key=lambda r: (ordem[r[0]], r[1]))


def _comparar(nome: str, titulo: str):
    n, t = normalizar(nome), normalizar(titulo)
    if not n or not t:
        return None, 0.0, "texto vazio"
    if contem(t, n):
        return "ACEITO", 1.0, "título contém o nome do passeio"
    if contem(n, t) and len(t) >= FRACAO_MINIMA_CONTIDO * len(n):
        # Ex.: "Oscar Niemeyer" dentro de "Espaço Oscar Niemeyer" (pessoa, não o lugar): revisar.
        return "DUVIDOSO", LIMITE_ACEITO - 0.01, "nome do passeio contém o título, mas o título é mais genérico"
    razao = round(difflib.SequenceMatcher(None, n, t).ratio(), 3)
    if razao >= LIMITE_ACEITO:
        return "ACEITO", razao, f"nomes quase iguais ({razao})"
    if razao >= LIMITE_DUVIDOSO:
        return "DUVIDOSO", razao, f"nome bate parcialmente ({razao})"
    return None, razao, f"nome não confere ({razao})"


# ---------------------------------------------------------------------------
# Rede com cache
# ---------------------------------------------------------------------------
class ClienteWikimedia:
    def __init__(self, caminho_cache: Path):
        self.caminho_cache = caminho_cache
        self.cache = {}
        if caminho_cache.exists():
            try:
                bruto = json.loads(caminho_cache.read_text(encoding="utf-8"))
                limite = time.time() - VALIDADE_CACHE_DIAS * 86400
                # Formato: {url: {"t": epoch, "d": resposta}}. Entradas antigas ou vencidas são descartadas.
                self.cache = {url: v for url, v in bruto.items()
                              if isinstance(v, dict) and set(v) == {"t", "d"} and v["t"] >= limite}
            except (OSError, json.JSONDecodeError, AttributeError):
                print(f"Aviso: cache ilegível em {caminho_cache}; começando do zero.", file=sys.stderr)
        self.ultima = 0.0
        self.requisicoes = 0
        self.do_cache = 0

    def salvar_cache(self):
        self.caminho_cache.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

    def get(self, api: str, **params) -> dict | None:
        params.update(format="json", formatversion="2")
        url = f"{api}?{urllib.parse.urlencode(sorted(params.items()))}"
        if url in self.cache:
            self.do_cache += 1
            return self.cache[url]["d"]
        espera = 2.0
        for tentativa in range(1, TENTATIVAS + 1):
            pausa = INTERVALO_SEGUNDOS - (time.monotonic() - self.ultima)
            if pausa > 0:
                time.sleep(pausa)
            self.ultima = time.monotonic()
            self.requisicoes += 1
            try:
                pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(pedido, timeout=30) as resposta:
                    dados = json.load(resposta)
                if "error" in dados:
                    print(f"  Aviso: a API respondeu erro {dados['error'].get('code')}: "
                          f"{dados['error'].get('info')}", file=sys.stderr)
                    return None
                self.cache[url] = {"t": time.time(), "d": dados}
                self.salvar_cache()
                return dados
            except urllib.error.HTTPError as erro:
                if erro.code != 429 and erro.code < 500:
                    print(f"  Aviso: HTTP {erro.code} em {api}; ignorando esta consulta.", file=sys.stderr)
                    return None
                retry_after = erro.headers.get("Retry-After", "")
                atraso = float(retry_after) if retry_after.isdigit() else espera
                motivo = f"HTTP {erro.code}"
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as erro:
                atraso, motivo = espera, f"falha de rede ({erro})"
            if tentativa == TENTATIVAS:
                print(f"  Aviso: {motivo}; desistindo após {TENTATIVAS} tentativas.", file=sys.stderr)
                return None
            print(f"  {motivo}; nova tentativa em {atraso:.0f} s...", file=sys.stderr)
            time.sleep(atraso)
            espera *= 2
        return None

    # -- Metadados do arquivo no Commons ------------------------------------
    def info_arquivos(self, nomes: list[str]) -> dict:
        """Busca imageinfo de vários arquivos no Commons. Chave: título normalizado pela API."""
        titulos = ["File:" + titulo_arquivo(n) + Path(n).suffix if not n.lower().startswith("file:") else n
                   for n in nomes]
        dados = self.get(API_COMMONS, action="query", titles="|".join(titulos), prop="imageinfo",
                         iiprop="url|mime|extmetadata", iiurlwidth=str(LARGURA_MINIATURA))
        if not dados:
            return {}
        return {p["title"]: p for p in dados.get("query", {}).get("pages", []) if not p.get("missing")}


# ---------------------------------------------------------------------------
# Validação da imagem
# ---------------------------------------------------------------------------
def licenca_livre(curta: str, codigo: str) -> bool:
    texto = normalizar(f"{curta} {codigo}")
    if re.search(r"\b(nc|nd)\b", texto):          # não comercial / sem derivações
        return False
    return bool(re.search(r"\b(cc by|cc0|public domain|pd|dominio publico)\b", texto))


def montar_candidata(pagina: dict, origem: str, titulo_comparado: str):
    """Valida o arquivo e devolve dict da candidata, ou (None, motivo) se rejeitado."""
    infos = pagina.get("imageinfo") or []
    if not infos:
        return None, "sem imageinfo"
    info = infos[0]
    meta = info.get("extmetadata", {})
    nome_arquivo = pagina["title"]
    if info.get("mime") not in MIMES_ACEITOS:
        return None, f"tipo {info.get('mime')}"
    nome_norm = normalizar(titulo_arquivo(nome_arquivo))
    for palavra in PALAVRAS_PROIBIDAS:
        if contem(nome_norm, palavra):
            return None, f"arquivo com '{palavra}' no nome"
    licenca = sem_html(meta.get("LicenseShortName", {}).get("value", ""))
    codigo_licenca = meta.get("License", {}).get("value", "")
    if not licenca_livre(licenca, codigo_licenca):
        return None, f"licença não aceita ({licenca or 'ausente'})"
    url = info.get("thumburl") or info.get("url")
    pagina_arquivo = info.get("descriptionurl")
    if not url or not url.startswith("https://") or not pagina_arquivo:
        return None, "API não devolveu URL"
    autor = sem_html(meta.get("Artist", {}).get("value", "")) or "autor não informado"
    return {
        "origem": origem, "arquivo": nome_arquivo, "titulo_comparado": titulo_comparado,
        "url": url, "pagina": pagina_arquivo, "autor": autor, "licenca": licenca,
        "credito": f"Foto: {autor}, {licenca}, via Wikimedia Commons ({pagina_arquivo})",
    }, ""


# ---------------------------------------------------------------------------
# Fontes da cascata
# ---------------------------------------------------------------------------
def candidatos_wikidata(cliente: ClienteWikimedia, nome: str):
    """Yields (titulo_comparado, nome_arquivo) a partir do P18 dos itens encontrados."""
    busca = cliente.get(API_WIKIDATA, action="wbsearchentities", search=nome, language="pt",
                        uselang="pt", type="item", limit="5")
    resultados = (busca or {}).get("search", [])
    if not resultados:
        return []
    ids = [r["id"] for r in resultados]
    entidades = cliente.get(API_WIKIDATA, action="wbgetentities", ids="|".join(ids),
                            props="claims|labels", languages="pt|en")
    entidades = (entidades or {}).get("entities", {})
    saida = []
    for r in resultados:
        ent = entidades.get(r["id"], {})
        p18 = ent.get("claims", {}).get("P18", [])
        if not p18:
            continue
        arquivo = p18[0].get("mainsnak", {}).get("datavalue", {}).get("value")
        if not arquivo:
            continue
        rotulos = ent.get("labels", {})
        rotulo = (rotulos.get("pt") or rotulos.get("en") or {}).get("value") or r.get("label", "")
        # Compara com o rótulo e com o texto que casou na busca (pode ser um apelido).
        textos = [rotulo, r.get("match", {}).get("text", "")]
        melhor = max(textos, key=lambda t: comparar(nome, t)[1])
        descricao = r.get("description", "")
        no_df = any(contem(normalizar(descricao), termo) for termo in TERMOS_DF)
        saida.append((f"{melhor} [{r['id']}: {descricao or 'sem descrição'}]", melhor, arquivo, no_df))
    # Itens homônimos de outras cidades (ex.: "Memorial JK" de Jataí) ficam depois dos do DF.
    saida.sort(key=lambda s: not s[3])
    return saida


def candidatos_wikipedia(cliente: ClienteWikimedia, nome: str):
    saida = []
    consultas = [nome] if "brasilia" in normalizar(nome) else [f"{nome} Brasília", nome]
    for consulta in consultas:
        dados = cliente.get(API_WIKIPEDIA, action="query", generator="search", gsrsearch=consulta,
                            gsrlimit="3", gsrnamespace="0", prop="pageimages|extracts", piprop="name",
                            exintro="1", explaintext="1", exlimit="max", exchars="1200")
        paginas = sorted((dados or {}).get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
        for p in paginas:
            if p.get("pageimage"):
                # Artigos de homônimos (ex.: Santa Luzia de Mossoró) não citam o DF na introdução.
                no_df = any(contem(normalizar(p.get("extract", "")), termo) for termo in TERMOS_DF)
                saida.append((p["title"], p["title"], p["pageimage"], no_df))
        if any(comparar(nome, s[1])[0] == "ACEITO" for s in saida):
            break
    return saida


def candidatos_commons(cliente: ClienteWikimedia, nome: str):
    """Commons já devolve imageinfo junto da busca; yields (rotulo, titulo, pagina)."""
    consulta = nome if "brasilia" in normalizar(nome) else f"{nome} Brasília"
    dados = cliente.get(API_COMMONS, action="query", generator="search", gsrsearch=consulta,
                        gsrnamespace="6", gsrlimit="5", prop="imageinfo",
                        iiprop="url|mime|extmetadata", iiurlwidth=str(LARGURA_MINIATURA))
    paginas = sorted((dados or {}).get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
    return [(titulo_arquivo(p["title"]), titulo_arquivo(p["title"]), p) for p in paginas]


def chave_arquivo(nome: str) -> str:
    nome = re.sub(r"^(file|arquivo|ficheiro|imagem):", "", nome, flags=re.I).replace("_", " ")
    return "File:" + nome[:1].upper() + nome[1:]


def chave_recusada(valor: str) -> str:
    """Aceita 'File:X.jpg', 'X.jpg', o link da página do Commons ou a URL da imagem gravada no banco."""
    valor = valor.strip()
    if "/wiki/" in valor:
        valor = valor.split("/wiki/", 1)[1]
    elif "upload.wikimedia.org" in valor:
        partes = urllib.parse.urlsplit(valor).path.split("/")
        valor = partes[partes.index("thumb") + 3] if "thumb" in partes else partes[-1]
    return chave_arquivo(urllib.parse.unquote(valor))


def ler_recusadas(caminho: Path) -> dict[str, set]:
    """{codigo: {chaves de arquivo}}; '*' no lugar do arquivo bloqueia o passeio inteiro."""
    recusadas: dict[str, set] = {}
    if not caminho.exists():
        return recusadas
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        for linha in csv.DictReader(f):
            codigo, arquivo = (linha.get("codigo") or "").strip(), (linha.get("arquivo") or "").strip()
            if codigo and arquivo:
                recusadas.setdefault(codigo, set()).add("*" if arquivo == "*" else chave_recusada(arquivo))
    return recusadas


def foto_de_evento(nome_arquivo: str) -> str | None:
    achado = PADRAO_EVENTO.search(normalizar(titulo_arquivo(nome_arquivo)))
    return achado.group(0) if achado else None


def buscar(cliente: ClienteWikimedia, nome: str, recusados: set = frozenset()):
    """Executa a cascata. Retorna (situacao, candidata|None, pontuacao, motivo)."""
    melhor_duvidoso = None
    rejeicoes = []

    def avaliar(origem, rotulo, titulo, pagina, fora_do_df=False):
        nonlocal melhor_duvidoso
        situacao, pontos, motivo = comparar(nome, titulo)
        if situacao == "ACEITO" and fora_do_df:
            situacao, pontos, motivo = "DUVIDOSO", min(pontos, LIMITE_ACEITO - 0.01), \
                f"{motivo}, mas a descrição não cita o DF"
        if not situacao:
            rejeicoes.append(f"{origem}: {rotulo} - {motivo}")
            return None
        candidata, erro = montar_candidata(pagina, origem, rotulo)
        if not candidata:
            rejeicoes.append(f"{origem}: {pagina.get('title', rotulo)} - {erro}")
            return None
        if chave_arquivo(candidata["arquivo"]) in recusados:
            rejeicoes.append(f"{origem}: {candidata['arquivo']} - recusada em imagens_recusadas.csv")
            return None
        evento = foto_de_evento(candidata["arquivo"])
        if situacao == "ACEITO" and evento:
            situacao, pontos, motivo = "DUVIDOSO", min(pontos, LIMITE_ACEITO - 0.01), \
                f"{motivo}, mas parece foto de evento ('{evento}')"
        if situacao == "ACEITO":
            return ("ACEITO", candidata, pontos, f"{origem}: {motivo}")
        if not melhor_duvidoso or pontos > melhor_duvidoso[2]:
            melhor_duvidoso = ("DUVIDOSO", candidata, pontos, f"{origem}: {motivo}")
        return None

    # 1 e 2: Wikidata e Wikipédia apontam para arquivos; busca os metadados no Commons.
    for origem, gerador in (("Wikidata P18", candidatos_wikidata), ("Wikipédia", candidatos_wikipedia)):
        itens = gerador(cliente, nome)
        relevantes = [i for i in itens if comparar(nome, i[1])[0]]
        for item in itens:
            if item not in relevantes:
                rejeicoes.append(f"{origem}: {item[0]} - {comparar(nome, item[1])[2]}")
        if not relevantes:
            continue
        infos = cliente.info_arquivos([chave_arquivo(item[2]) for item in relevantes])
        for rotulo, titulo, arquivo, *extra in relevantes:
            pagina = infos.get(chave_arquivo(arquivo))
            if not pagina:
                rejeicoes.append(f"{origem}: {arquivo} - arquivo fora do Commons")
                continue
            resultado = avaliar(origem, rotulo, titulo, pagina, fora_do_df=bool(extra) and not extra[0])
            if resultado:
                return resultado

    # 3: Commons direto.
    for rotulo, titulo, pagina in candidatos_commons(cliente, nome):
        resultado = avaliar("Commons", rotulo, titulo, pagina)
        if resultado:
            return resultado

    if melhor_duvidoso:
        return melhor_duvidoso
    return ("SEM RESULTADO", None, 0.0, "; ".join(rejeicoes[:4]) or "nenhuma imagem encontrada")


# ---------------------------------------------------------------------------
# Saídas
# ---------------------------------------------------------------------------
def sql_texto(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


def escrever_saidas(pasta: Path, entrada: Path, resultados: list, total_csv: int, ja_com_imagem: int):
    aceitos = [r for r in resultados if r["situacao"] == "ACEITO"]
    duvidosos = [r for r in resultados if r["situacao"] == "DUVIDOSO"]
    sem = [r for r in resultados if r["situacao"] == "SEM RESULTADO"]

    linhas_sql = [
        "-- Gerado por scripts/buscar_imagens_wikimedia.py. Revise antes de rodar no Supabase.",
        "-- Só altera passeios que continuam sem imagem.",
        "begin;",
    ]
    for r in aceitos:
        c = r["candidata"]
        linhas_sql.append(
            f"update public.passeios set imagem_url = {sql_texto(c['url'])}, "
            f"imagem_credito = {sql_texto(c['credito'])}, atualizado_em = now() "
            f"where codigo = {sql_texto(r['codigo'])} and (imagem_url is null or btrim(imagem_url) = '');")
    linhas_sql.append("commit;")
    (pasta / "atualizar_imagens.sql").write_text("\n".join(linhas_sql) + "\n", encoding="utf-8")

    with open(pasta / "imagens_revisao.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "nome", "imagem_sugerida", "pagina_arquivo", "credito", "motivo", "pontuacao"])
        for r in duvidosos:
            c = r["candidata"]
            w.writerow([r["codigo"], r["nome"], c["url"], c["pagina"], c["credito"],
                        f"{r['motivo']} (comparado com: {c['titulo_comparado']})", r["pontuacao"]])

    with open(pasta / "imagens_sem_resultado.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "nome", "categoria"])
        for r in sem:
            w.writerow([r["codigo"], r["nome"], r["categoria"]])

    rel = [
        "Relatório de imagens Wikimedia - BSBora",
        f"Entrada: {entrada}",
        f"Linhas no CSV: {total_csv} | já tinham imagem: {ja_com_imagem} | processadas: {len(resultados)}",
        "",
        f"ACEITOS:       {len(aceitos)}",
        f"DUVIDOSOS:     {len(duvidosos)}  (ver imagens_revisao.csv)",
        f"SEM RESULTADO: {len(sem)}  (ver imagens_sem_resultado.csv; o site usa a imagem da categoria)",
        "",
        "Aceitos:",
    ]
    for r in aceitos:
        c = r["candidata"]
        rel.append(f"- {r['codigo']} {r['nome']} -> {c['pagina']}  [{r['motivo']}; {c['licenca']}]")
    (pasta / "relatorio.txt").write_text("\n".join(rel) + "\n", encoding="utf-8")
    return len(aceitos), len(duvidosos), len(sem)


# ---------------------------------------------------------------------------
# Supabase (modo automático)
# ---------------------------------------------------------------------------
SEM_IMAGEM = "or=(imagem_url.is.null,imagem_url.eq.)"


def ler_env_local() -> dict:
    """Lê backend/.env para rodar localmente sem exportar variáveis (o Actions usa secrets)."""
    caminho = Path(__file__).resolve().parent.parent / "backend" / ".env"
    valores = {}
    if caminho.exists():
        for linha in caminho.read_text(encoding="utf-8").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                chave, valor = linha.split("=", 1)
                valores[chave.strip()] = valor.strip()
    return valores


def config_supabase() -> tuple[str, str]:
    import os
    local = ler_env_local()
    url = os.environ.get("SUPABASE_URL") or local.get("SUPABASE_URL", "")
    chave = (os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_SECRET_KEY")
             or local.get("SUPABASE_SECRET_KEY", ""))
    if not url.startswith("https://") or not chave:
        raise SystemExit("Erro: defina SUPABASE_URL e SUPABASE_SERVICE_KEY (ou SUPABASE_SECRET_KEY no backend/.env).")
    return url.rstrip("/"), chave


def cabecalhos_supabase(chave: str) -> dict:
    # Sem User-Agent próprio: o Supabase recusa (HTTP 500) chaves sb_secret_ com User-Agent personalizado.
    cab = {"apikey": chave, "Content-Type": "application/json"}
    if chave.startswith("eyJ"):            # chave service_role antiga (JWT) também vai no Authorization
        cab["Authorization"] = f"Bearer {chave}"
    return cab


def supabase(metodo: str, url: str, chave: str, corpo=None, extras=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(url, data=dados, method=metodo,
                                    headers={**cabecalhos_supabase(chave), **(extras or {})})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            texto = resposta.read().decode()
            return json.loads(texto) if texto else None
    except urllib.error.HTTPError as erro:
        detalhe = erro.read().decode(errors="replace")[:300]
        raise SystemExit(f"Erro do Supabase (HTTP {erro.code}) em {metodo}: {detalhe}") from None
    except urllib.error.URLError as erro:
        raise SystemExit(f"Erro de rede ao acessar o Supabase: {erro}") from None


def ler_passeios_supabase(url: str, chave: str) -> list[dict]:
    """Todos os passeios sem imagem (publicados ou não), paginando de 1000 em 1000."""
    linhas, inicio = [], 0
    while True:
        pagina = supabase("GET", f"{url}/rest/v1/passeios?select=codigo,nome,categoria,imagem_url"
                                 f"&{SEM_IMAGEM}&order=codigo&limit=1000&offset={inicio}", chave)
        linhas += pagina
        if len(pagina) < 1000:
            return linhas
        inicio += len(pagina)


def gravar_aceitos(url: str, chave: str, resultados: list, maximo: int) -> list:
    """Grava até `maximo` ACEITOS, só se o passeio continuar sem imagem (não sobrescreve edição manual).

    Retorna os resultados efetivamente gravados. Os aceitos além do limite ficam para a próxima execução.
    """
    gravados = []
    for r in resultados:
        if r["situacao"] != "ACEITO" or len(gravados) >= maximo:
            continue
        c = r["candidata"]
        codigo = urllib.parse.quote(r["codigo"], safe="")
        resposta = supabase("PATCH", f"{url}/rest/v1/passeios?codigo=eq.{codigo}&{SEM_IMAGEM}", chave,
                            {"imagem_url": c["url"], "imagem_credito": c["credito"]},
                            {"Prefer": "return=representation"})
        if resposta:
            gravados.append(r)
    return gravados


def sql_desfazer(r: dict) -> str:
    """Remove a foto só se ela ainda for a gravada pelo script (não desfaz troca manual)."""
    return (f"update public.passeios set imagem_url = null, imagem_credito = null, atualizado_em = now() "
            f"where codigo = {sql_texto(r['codigo'])} and imagem_url = {sql_texto(r['candidata']['url'])};")


def linha_recusa(r: dict) -> str:
    saida = io.StringIO()
    csv.writer(saida, lineterminator="").writerow(
        [r["codigo"], r["candidata"]["arquivo"], "foto não representa o passeio"])
    return saida.getvalue()


def escrever_pos_gravacao(pasta: Path, gravados: list, adiados: int, maximo: int):
    """desfazer.sql (tudo da execução) e revisao_gravados.md (texto da issue de revisão no GitHub)."""
    data = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    sql = [f"-- Desfaz as fotos gravadas automaticamente em {data}.",
           "-- Só apaga a foto se ela ainda for a mesma (trocas manuais são preservadas).",
           "-- Depois, acrescente o passeio em dados/catalogo/imagens_recusadas.csv; senão a foto volta amanhã.",
           "begin;", *(sql_desfazer(r) for r in gravados), "commit;"]
    (pasta / "desfazer.sql").write_text("\n".join(sql) + "\n", encoding="utf-8")

    md = [f"### {len(gravados)} foto(s) gravada(s) automaticamente em {data}", "",
          "Confira se cada foto mostra mesmo o passeio. Se alguma estiver errada, veja **Como recusar** abaixo.", "",
          "| Foto | Passeio | Arquivo no Commons | Por que foi aceita |", "|---|---|---|---|"]
    for r in gravados:
        c = r["candidata"]
        nome_arquivo = titulo_arquivo(c["arquivo"]).replace("|", "\\|")
        md.append(f"| <img src=\"{c['url']}\" width=\"160\"> | {r['codigo']}<br>{r['nome'].replace('|', '/')} "
                  f"| [{nome_arquivo}]({c['pagina']}) | {r['motivo'].replace('|', '/')} |")
    if adiados:
        md += ["", f"Outros {adiados} aceito(s) ficaram para as próximas execuções "
                   f"(limite de {maximo} por execução)."]
    md += ["", "<details><summary>Como recusar uma foto</summary>", "",
           "1. No Supabase (SQL Editor), rode a linha do passeio:", "", "```sql"]
    for r in gravados:
        md += [f"-- {r['codigo']} {r['nome']}", sql_desfazer(r)]
    md += ["```", "", "2. Acrescente a linha correspondente em `dados/catalogo/imagens_recusadas.csv` "
           "e faça commit (assim a mesma foto não volta):", "", "```csv"]
    md += [linha_recusa(r) for r in gravados]
    md += ["```", "", "Para nunca buscar foto automática para um passeio, use `*` no lugar do arquivo.",
           "", "</details>"]
    (pasta / "revisao_gravados.md").write_text("\n".join(md) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Principal
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Busca fotos livres na Wikimedia para passeios sem imagem.")
    origem = parser.add_mutually_exclusive_group(required=True)
    origem.add_argument("--entrada", type=Path, help="CSV exportado da tabela passeios")
    origem.add_argument("--supabase", action="store_true",
                        help="lê os passeios sem imagem direto do Supabase (SUPABASE_URL e SUPABASE_SERVICE_KEY)")
    parser.add_argument("--gravar", action="store_true",
                        help="com --supabase: grava os ACEITOS no banco (sem isso, só gera os relatórios)")
    parser.add_argument("--maximo", type=int, default=MAXIMO_GRAVACOES,
                        help=f"com --gravar: máximo de fotos gravadas por execução (padrão {MAXIMO_GRAVACOES})")
    parser.add_argument("--recusadas", type=Path, default=RECUSADAS_PADRAO,
                        help="CSV codigo,arquivo com fotos que nunca devem ser usadas")
    parser.add_argument("--limite", type=int, default=None, help="processa só os N primeiros passeios sem imagem")
    parser.add_argument("--saida", type=Path, default=Path(__file__).resolve().parent / "saida_imagens",
                        help="pasta dos arquivos gerados (padrão: scripts/saida_imagens)")
    args = parser.parse_args(argv)

    if args.gravar and not args.supabase:
        parser.error("--gravar só funciona com --supabase; com CSV, use o atualizar_imagens.sql gerado")
    if args.supabase:
        sb_url, sb_chave = config_supabase()
        linhas = ler_passeios_supabase(sb_url, sb_chave)
        nome_entrada = f"Supabase ({sb_url}), passeios sem imagem"
    else:
        if not args.entrada.exists():
            parser.error(f"arquivo de entrada não encontrado: {args.entrada}")
        with open(args.entrada, newline="", encoding="utf-8-sig") as f:
            linhas = list(csv.DictReader(f))
        if not linhas or "codigo" not in linhas[0] or "nome" not in linhas[0]:
            parser.error("o CSV precisa ter as colunas 'codigo' e 'nome'")
        nome_entrada = str(args.entrada)

    recusadas = ler_recusadas(args.recusadas)
    pendentes = [l for l in linhas if not (l.get("imagem_url") or "").strip()]
    ja_com_imagem = len(linhas) - len(pendentes)
    bloqueados = [l for l in pendentes if "*" in recusadas.get(l["codigo"].strip(), ())]
    pendentes = [l for l in pendentes if l not in bloqueados]
    if args.limite is not None:
        pendentes = pendentes[:args.limite]

    args.saida.mkdir(parents=True, exist_ok=True)
    for antigo in ("desfazer.sql", "revisao_gravados.md"):     # não reaproveitar saídas de outra execução
        (args.saida / antigo).unlink(missing_ok=True)
    cliente = ClienteWikimedia(args.saida / "cache.json")
    print(f"{len(linhas)} passeios na entrada, {ja_com_imagem} já com imagem, "
          f"{len(bloqueados)} bloqueados em {args.recusadas.name}; processando {len(pendentes)}.")

    resultados = []
    for i, linha in enumerate(pendentes, 1):
        nome = linha["nome"].strip()
        situacao, candidata, pontos, motivo = buscar(cliente, nome, recusadas.get(linha["codigo"].strip(), set()))
        resultados.append({"codigo": linha["codigo"].strip(), "nome": nome,
                           "categoria": (linha.get("categoria") or "").strip(),
                           "situacao": situacao, "candidata": candidata, "pontuacao": pontos, "motivo": motivo})
        detalhe = candidata["arquivo"] if candidata else motivo
        print(f"[{i}/{len(pendentes)}] {linha['codigo']} {nome}: {situacao} - {detalhe}")

    aceitos, duvidosos, sem = escrever_saidas(args.saida, nome_entrada, resultados, len(linhas), ja_com_imagem)
    print(f"\nAceitos: {aceitos} | Duvidosos: {duvidosos} | Sem resultado: {sem}")
    if args.supabase and args.gravar:
        gravados = gravar_aceitos(sb_url, sb_chave, resultados, args.maximo)
        adiados = max(0, aceitos - args.maximo)
        print(f"Gravados no Supabase: {len(gravados)} de {aceitos} aceitos"
              + (f" ({adiados} ficam para a próxima execução, limite {args.maximo})." if adiados else "."))
        if gravados:
            escrever_pos_gravacao(args.saida, gravados, adiados, args.maximo)
            print("Gerados desfazer.sql e revisao_gravados.md.")
    elif args.supabase:
        print("Modo simulação: nada gravado. Use --gravar para salvar os aceitos no Supabase.")
    print(f"Requisições à Wikimedia: {cliente.requisicoes} | respostas do cache: {cliente.do_cache}")
    print(f"Arquivos gerados em {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
