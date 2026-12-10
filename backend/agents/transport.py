"""Estimativas de rota canceláveis e tarifas determinísticas de ida e volta."""

import asyncio
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import datetime
import logging
import math
from threading import Lock
from time import monotonic, perf_counter
from weakref import WeakKeyDictionary, WeakValueDictionary

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
USER_AGENT = "BSBora-Academic-Project/1.0"
CACHE_MAXIMO = 1024
CACHE_VALIDADE_S = 3600
INTERVALO_NOMINATIM_S = 1.0
TIMEOUT_TENTATIVA_S = 20.0
MAX_TENTATIVAS = 3
STATUS_TRANSITORIOS = {408, 500, 502, 503, 504}


class ErroTransporte(RuntimeError):
    pass


@dataclass
class EtapaTransporte:
    duracao_ms: float | None = None
    situacao: str = "nao_executada"
    tentativas: int = 0
    cache_hit: bool = False
    fonte: str | None = None

    @contextmanager
    def medir(self):
        inicio = perf_counter()
        try:
            yield
        except asyncio.CancelledError:
            self.situacao = "cancelado"
            raise
        except TimeoutError:
            self.situacao = "timeout"
            raise
        except Exception:
            self.situacao = "falhou"
            raise
        else:
            self.situacao = "ok"
        finally:
            self.duracao_ms = round((perf_counter() - inicio) * 1000, 2)


class LimiteNominatim:
    """Espaça os inícios de requisições de todos os Planejadores do processo."""

    def __init__(self):
        self._lock = Lock()
        self._proxima = 0.0

    async def aguardar(self, prazo: float):
        while True:
            with self._lock:
                agora = monotonic()
                espera = self._proxima - agora
                if espera <= 0:
                    self._proxima = agora + INTERVALO_NOMINATIM_S
                    return
            if asyncio.get_running_loop().time() + espera >= prazo:
                raise TimeoutError
            await asyncio.sleep(espera)


_limite_publico = LimiteNominatim()
_consulta_de_mapas = ContextVar("consulta_de_mapas", default=False)


def _omitir_url_de_mapas(registro: logging.LogRecord) -> bool:
    # O logger do httpx imprime a URL em INFO, com endereço ou coordenadas.
    return not _consulta_de_mapas.get()


logging.getLogger("httpx").addFilter(_omitir_url_de_mapas)


async def _consultar(client, url, prazo, etapa, *, nominatim_publico=False, **kwargs):
    loop = asyncio.get_running_loop()
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        if nominatim_publico:
            await _limite_publico.aguardar(prazo)
        tempo = min(TIMEOUT_TENTATIVA_S, prazo - loop.time())
        if tempo <= 0:
            raise TimeoutError
        etapa.tentativas += 1
        token = _consulta_de_mapas.set(True)
        try:
            async with asyncio.timeout(tempo):
                resposta = await client.get(url, timeout=tempo, follow_redirects=False, **kwargs)
                resposta.raise_for_status()
            return resposta.json()
        except httpx.HTTPStatusError as erro:
            if erro.response.status_code not in STATUS_TRANSITORIOS:
                raise ErroTransporte("O provedor recusou a consulta.") from None
        except (httpx.TransportError, TimeoutError):
            pass
        except ValueError:
            raise ErroTransporte("Resposta de mapas inválida.") from None
        finally:
            _consulta_de_mapas.reset(token)

        espera = 0.2 * (2 ** (tentativa - 1))
        restante = prazo - loop.time()
        if restante <= 0:
            raise TimeoutError
        if tentativa == MAX_TENTATIVAS or restante <= espera:
            raise ErroTransporte("Provedor de mapas indisponível.") from None
        await asyncio.sleep(espera)


def coordenadas_validas_df(coord):
    """Retorna (lat, lon) se a coordenada for válida e estiver dentro do DF; caso contrário None."""
    if not isinstance(coord, (tuple, list)) or len(coord) != 2:
        return None
    lat_raw, lon_raw = coord[0], coord[1]
    if lat_raw is None or lon_raw is None or isinstance(lat_raw, bool) or isinstance(lon_raw, bool):
        return None
    try:
        lat = float(lat_raw)
        lon = float(lon_raw)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    if -16.5 <= lat <= -15.3 and -48.5 <= lon <= -47.1:
        return (lat, lon)
    return None


class MapasTransporte:
    def __init__(self):
        self._cache = OrderedDict()
        # A trava vive enquanto uma consulta ou os seus aguardantes estiverem ativos.
        self._consultas = WeakValueDictionary()

    async def _resolver(self, client, url, texto, coordenadas, prazo, etapa):
        with etapa.medir():
            if coordenadas is not None:
                etapa.fonte = "coordenadas"
                lat, lon = coordenadas
                return f"{lon},{lat}"

            etapa.fonte = "texto"
            endereco = texto.strip()
            chave = (url, endereco.casefold())
            trava = self._consultas.get(chave)
            if trava is None:
                trava = self._consultas[chave] = asyncio.Lock()
            async with trava:
                agora = monotonic()
                cache = self._cache.get(chave)
                if cache is not None and cache[0] > agora:
                    etapa.cache_hit = True
                    self._cache.move_to_end(chave)
                    return cache[1]

                dados = await _consultar(
                    client, url, prazo, etapa,
                    nominatim_publico=httpx.URL(url).host.rstrip(".") == "nominatim.openstreetmap.org",
                    params={"q": f"{endereco}, DF, Brasil", "format": "json", "limit": 1},
                    headers={"User-Agent": USER_AGENT},
                )
                if not dados:
                    raise ErroTransporte("Endereço não encontrado.")
                try:
                    lat, lon = float(dados[0]["lat"]), float(dados[0]["lon"])
                except (KeyError, TypeError, ValueError, IndexError, OverflowError):
                    raise ErroTransporte("Resposta de geocodificação inválida.") from None
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ErroTransporte("Resposta de geocodificação inválida.")

                ponto = f"{lon},{lat}"
                self._cache[chave] = (monotonic() + CACHE_VALIDADE_S, ponto)
                self._cache.move_to_end(chave)
                if len(self._cache) > CACHE_MAXIMO:
                    self._cache.popitem(last=False)
                return ponto

    async def buscar_rota_api(self, client, origem, destino, coord_origem, coord_destino, prazo, etapas, nominatim_url):
        coord_orig = await self._resolver(client, nominatim_url, origem, coord_origem, prazo, etapas["origem"])
        coord_dest = await self._resolver(client, nominatim_url, destino, coord_destino, prazo, etapas["destino"])
        etapa = etapas["osrm"]
        with etapa.medir():
            dados = await _consultar(
                client, f"{OSRM_URL}/{coord_orig};{coord_dest}", prazo, etapa, params={"overview": "false"},
            )
            try:
                if dados["code"] != "Ok":
                    raise ErroTransporte("Não foi possível calcular a rota.")
                rota = dados["routes"][0]
                return round(rota["distance"] / 1000, 2), round(rota["duration"] / 60, 0)
            except (KeyError, TypeError, IndexError):
                raise ErroTransporte("Resposta da API de rotas inválida.") from None


_mapas_por_cliente = WeakKeyDictionary()
_mapas_lock = Lock()


def mapas_do_cliente(client: httpx.AsyncClient) -> MapasTransporte:
    # Um cliente HTTP por lifespan. O cache sobrevive a instâncias do Planejador
    # sem reter o cliente depois que o servidor encerra.
    with _mapas_lock:
        mapas = _mapas_por_cliente.get(client)
        if mapas is None:
            mapas = _mapas_por_cliente[client] = MapasTransporte()
        return mapas


def calcular_onibus(pessoas, is_gratis):
    """
    Tarifa de ônibus: R$ 12,00 por pessoa (ida e volta).
    Aos domingos e feriados, é grátis (Programa Vai de Graça).
    """
    if is_gratis:
        return 0
    return 1200 * pessoas


def _custo_combustivel_por_veiculo(distancia_ida_km, categoria, combustivel, preco_litro_centavos, consumo_fallback):
    """Calcula ida e volta por veículo, com referências fixas se a base falhar."""
    try:
        from dados.scraper.combustivel_pbev_df import estimar_custo_combustivel_centavos

        custo, _, _ = estimar_custo_combustivel_centavos(
            distancia_ida_km, categoria_veiculo=categoria, combustivel=combustivel,
            preco_litro_centavos=preco_litro_centavos,
        )
        return custo
    except Exception:
        return round((distancia_ida_km * 2 / consumo_fallback) * 650)


def calcular_carro(distancia_ida_km, pessoas, categoria_veiculo="hatch_compacto",
                   combustivel="gasolina", preco_litro_centavos=None):
    custo_por_carro = _custo_combustivel_por_veiculo(
        distancia_ida_km, categoria_veiculo, combustivel, preco_litro_centavos, consumo_fallback=10,
    )
    return custo_por_carro * math.ceil(pessoas / 5)


def calcular_moto(distancia_ida_km, pessoas, combustivel="gasolina", preco_litro_centavos=None):
    custo_por_moto = _custo_combustivel_por_veiculo(
        distancia_ida_km, "moto", combustivel, preco_litro_centavos, consumo_fallback=30,
    )
    return custo_por_moto * math.ceil(pessoas / 2)


def calcular_uber(distancia_ida_km, pessoas):
    qtd_carros = math.ceil(pessoas / 4)
    distancia_total = distancia_ida_km * 2
    custo_uma_corrida = 500 + (round(distancia_total) * 200)
    return custo_uma_corrida * qtd_carros


def verificar_gratuidade(data_str):
    """Verifica se é domingo ou feriado."""
    try:
        data = datetime.datetime.strptime(data_str, "%Y-%m-%d").date()
    except ValueError:
        return False

    feriados = {"2026-11-20", "2026-12-25", "2027-01-01"}
    return data.weekday() == 6 or data_str in feriados


async def calcular_transporte(
    meio_de_transporte, pessoas, origem, destino, data_viagem, coord_destino=None, *,
    coord_origem=None, client: httpx.AsyncClient, prazo: float,
    etapas: dict[str, EtapaTransporte], nominatim_url: str = NOMINATIM_URL,
):
    """Estima o custo de ida e volta em centavos para o grupo. Distância e tempo são de ida."""
    coord_origem_valida = coordenadas_validas_df(coord_origem)
    if not (origem and str(origem).strip()) and coord_origem_valida is None:
        return {"erro": "Origem não informada. Por favor, diga de onde você está saindo."}

    coord_destino_valida = coordenadas_validas_df(coord_destino)
    usou_coord_destino = coord_destino_valida is not None
    if not (destino and str(destino).strip()) and not usou_coord_destino:
        return {"erro": "Destino não encontrado. Não foi possível localizar o endereço no cartaz ou no catálogo."}

    try:
        async with asyncio.timeout_at(prazo):
            distancia_ida_km, tempo_min = await mapas_do_cliente(client).buscar_rota_api(
                client, origem, destino, coord_origem_valida, coord_destino_valida, prazo, etapas, nominatim_url,
            )
    except ErroTransporte as erro:
        return {"erro": str(erro)}

    is_gratis = verificar_gratuidade(data_viagem)

    if meio_de_transporte == "onibus":
        custo_centavos = calcular_onibus(pessoas, is_gratis)
        aviso = "Tempo estimado baseado em rotas de carro."
    elif meio_de_transporte == "carro":
        custo_centavos = calcular_carro(distancia_ida_km, pessoas)
        aviso = None
    elif meio_de_transporte == "moto":
        custo_centavos = calcular_moto(distancia_ida_km, pessoas)
        aviso = None
    elif meio_de_transporte == "uber":
        custo_centavos = calcular_uber(distancia_ida_km, pessoas)
        aviso = None
    else:
        return {"erro": "Meio de transporte não suportado"}

    resultado = {
        "meio": meio_de_transporte,
        "distancia_ida_km": distancia_ida_km,
        "tempo_estimado_min": int(tempo_min), # Esse é o tempo SÓ DE IDA
        "custo_total_centavos": custo_centavos,
        "gratuidade_aplicada": is_gratis,
        "is_estimativa": True,
        "destino_origem": "coordenadas" if usou_coord_destino else "texto",
        "destino_por_coordenadas": usou_coord_destino,
        "aviso_interface": "O custo é uma estimativa baseada na rota e em valores de referência."
    }
    if aviso:
        resultado["aviso"] = aviso
    
    return resultado


def etapas_transporte() -> dict[str, EtapaTransporte]:
    return {nome: EtapaTransporte() for nome in ("origem", "destino", "osrm")}


async def _demonstrar():
    exemplos = [
        ("Carro", "carro", 2, "Taguatinga", "Plano Piloto", "2026-11-19"),
        ("Ônibus no feriado", "onibus", 2, "Ceilândia", "Plano Piloto", "2026-11-20"),
        ("Origem ausente", "uber", 2, "", "Plano Piloto", "2026-11-19"),
        ("Destino ausente", "carro", 2, "Taguatinga", "", "2026-11-19"),
        ("Ônibus em dia útil", "onibus", 1, "Ceilândia", "Plano Piloto", "2026-11-24"),
        ("Reuso de geocodificação", "carro", 2, "Taguatinga", "Plano Piloto", "2026-11-19"),
    ]
    async with httpx.AsyncClient(trust_env=False) as client:
        for nome, *argumentos in exemplos:
            prazo = asyncio.get_running_loop().time() + 10
            try:
                resultado = await calcular_transporte(*argumentos, client=client, prazo=prazo, etapas=etapas_transporte())
            except TimeoutError:
                resultado = {"erro": "Prazo do Transporte esgotado."}
            print(f"{nome}: {resultado}")


if __name__ == "__main__":
    asyncio.run(_demonstrar())
