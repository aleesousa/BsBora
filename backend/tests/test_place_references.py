import json
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import httpx
import pytest

from backend.assistant import validate_itinerary
from backend.cinema import CinemaSession
from backend.contracts import ChatRequest, Draft, SearchRequest, Tour
from backend.retrieval import search
from backend.tests.test_assistant import BODY, SETTINGS, TOUR, client_for, retrieval_payload
from backend.tests.test_cinema import ROW, pages, run
from backend.tests.test_grounding import place


@pytest.mark.parametrize('count', [1, 2, 3, 5])
def test_consulta_informativa_exibe_ate_tres_locais_reais_em_ordem_de_relevancia(count, monkeypatch):
    monkeypatch.setattr('backend.tests.test_assistant.SETTINGS', replace(SETTINGS, retrieval_match_count=6))
    tours = [{**TOUR, 'codigo': f'LOCAL-{i}', 'nome': f'Museu {i}'} for i in range(count)]
    captured = []
    with client_for(tours=tours, draft={'message': 'Veja os locais culturais encontrados.', 'itinerary': []},
                    capture=captured) as client:
        response = client.post('/api/chat', json={**BODY, 'message': 'Locais parecidos com um museu de arte'})
    assert response.status_code == 200, response.text
    result = response.json()
    references = result['place_references']
    assert [ref['codigo'] for ref in references] == [tour['codigo'] for tour in tours[:3]]
    assert references[0]['descricao'] == TOUR['descricao']
    assert references[0]['fonte_url'] == TOUR['fonte_url']
    assert references[0]['preco_maximo_centavos'] == 1500
    assert result['cinema_references'] == []
    context = json.loads(captured[0]['messages'][0]['content'].split('\n')[-1])
    assert [row['codigo'] for row in context['catalogo']] == [ref['codigo'] for ref in references]
    assert len(context['evidencias_busca']) == min(count, 3)


def test_dados_ausentes_nao_impedem_exibir_local_nem_viram_gratuidade():
    tour = Tour.model_validate({**TOUR, 'preco_maximo': None, 'adequado_criancas': None})
    result = validate_itinerary(Draft(message='Local consultado.', itinerary=[]), [tour], ChatRequest.model_validate(BODY))
    reference = result.place_references[0]
    assert reference.preco_maximo_centavos is None
    assert reference.horarios is None
    assert reference.endereco is None


def test_varios_horarios_e_filmes_do_mesmo_cinema_contam_como_um_local():
    rows = [ROW, {**ROW, 'id': str(UUID(int=2)), 'filme': 'Outro filme'},
            {**ROW, 'id': str(UUID(int=3)), 'data': (CinemaSession.model_validate(ROW).data + timedelta(days=1)).isoformat()},
            {**ROW, 'id': str(UUID(int=4)), 'cinema_nome': 'Outro cinema'}]
    tours = [CinemaSession.model_validate(row).as_tour() for row in rows]
    result = validate_itinerary(Draft(message='Cinemas consultados.', itinerary=[]), tours, ChatRequest.model_validate(BODY))
    assert [ref.cinema_nome for ref in result.place_references] == ['Cine Brasília', 'Outro cinema']
    assert len(result.cinema_references) == 2


def test_fontes_repetidas_do_mesmo_local_nao_duplicam_referencia():
    tours = [Tour.model_validate(TOUR), Tour.model_validate({**TOUR, 'codigo': 'OUTRA-FONTE'}),
             Tour.model_validate({**TOUR, 'codigo': 'OUTRO', 'nome': 'Outro museu'})]
    result = validate_itinerary(Draft(message='Locais.', itinerary=[]), tours, ChatRequest.model_validate(BODY))
    assert [ref.codigo for ref in result.place_references] == [TOUR['codigo'], 'OUTRO']


@pytest.mark.parametrize('message,fields,wrong,expected', [
    ('Qual a duração da visita ao Museu Nacional da República?', {}, 'A visita dura 1 hora.', 'não está informada'),
    ('Em quais dias o Museu Nacional da República funciona?', {'horarios': 'Qua a dom, 08:00 às 18:00'},
     'Funciona de segunda a domingo.', 'Qua a dom, 08:00 às 18:00'),
    ('Quanto custa o ingresso do Museu Nacional da República?', {'preco_minimo': 20, 'preco_maximo': 20},
     'O preço não está informado. Fonte: https://inventada.example', 'R$ 20,00'),
])
def test_chat_seleciona_o_local_e_substitui_fatos_inventados(message, fields, wrong, expected):
    tours = [place('OUTRO', 'Museu de Valores', duracao_estimada_minutos=60), place(**fields)]
    captured = []
    with client_for(tours=[tour.model_dump(mode='json') for tour in tours],
                    draft={'message': wrong, 'itinerary': []}, capture=captured) as client:
        response = client.post('/api/chat', json={**BODY, 'message': message})
    assert response.status_code == 200, response.text
    result = response.json()
    assert expected in result['message']
    assert wrong not in result['message']
    assert 'inventada.example' not in result['message']
    assert [ref['codigo'] for ref in result['place_references']] == ['PSS-011']
    context = json.loads(captured[0]['messages'][0]['content'].split('\n')[-1])
    assert [row['codigo'] for row in context['catalogo']] == ['PSS-011']


def test_continuacao_de_preco_usa_o_local_anterior_sem_prender_uma_nova_consulta():
    tours = [place(), place('CINE', 'Cine Brasília', preco_minimo=20, preco_maximo=20)]
    body = {**BODY, 'message': 'E o preço?',
            'history': [{'role': 'user', 'content': 'Onde fica o Museu Nacional da República?'}]}
    with client_for(tours=[tour.model_dump(mode='json') for tour in tours],
                    draft={'message': 'R$ 500,00', 'itinerary': []}) as client:
        response = client.post('/api/chat', json=body)
        another = client.post('/api/chat', json={**body, 'message': 'Quanto custa o Cine Brasília?'})
    assert response.status_code == 200
    assert 'Entrada gratuita' in response.json()['message']
    assert another.status_code == 200
    assert 'R$ 20,00' in another.json()['message']


@pytest.mark.parametrize('rule,expected', [
    ('Entrada de graça.', 'Entrada gratuita, conforme a regra de preço cadastrada.'),
    ('Entrada gratuita para crianças até 5 anos.', 'Entrada gratuita para crianças até 5 anos.'),
    ('Inteira R$ 20; meia R$ 10 conforme grupos elegíveis.', 'Inteira R$ 20; meia R$ 10'),
])
def test_chat_responde_com_regra_de_preco_recuperada_do_supabase_com_maximo_nulo(rule, expected):
    tour = place(preco_maximo=None, regras_preco=rule)
    captured = []
    with client_for(tours=[tour.model_dump(mode='json')],
                    draft={'message': 'Não há informação de preço. Fonte: https://inventada.example', 'itinerary': []},
                    capture=captured) as client:
        response = client.post('/api/chat', json={**BODY, 'message': 'O Museu Nacional da República é de graça?'})
    assert response.status_code == 200, response.text
    result = response.json()
    assert expected in result['message']
    assert 'não está confirmado' not in result['message']
    assert 'inventada.example' not in result['message']
    assert tour.fonte_url in result['message']
    assert result['place_references'][0]['preco_maximo_centavos'] is None
    context = json.loads(captured[0]['messages'][0]['content'].split('\n')[-1])
    assert context['catalogo'][0]['regras_preco'] == rule
    assert context['catalogo'][0]['preco_maximo'] is None


@pytest.mark.parametrize('message,cinema_count', [
    ('Quero gastar pouco', 0), ('Quais passeios são gratuitos?', 0), ('Quero natureza', 0),
    ('Quero cultura', 0), ('Quero cinema barato', 1), ('Quero ver comédia', 1),
    ('E o preço?', 1),
])
def test_catalogo_misto_nao_insere_cinema_sem_relacao_com_pedido(message, cinema_count):
    settings = replace(SETTINGS, catalog_tables=('passeios', 'sessoes_cinema'))
    def handle(request):
        if request.url.path == '/rest/v1/sessoes_cinema':
            return pages([ROW])(request)
        if request.url.path == '/api/tags':
            return httpx.Response(200, json={'models': [{'name': 'embeddinggemma:300m', 'digest': 'a' * 64}]})
        if request.url.path == '/api/embed':
            return httpx.Response(200, json={'embeddings': [[1.0] + [0.0] * 767]})
        assert request.url.path == '/rest/v1/rpc/buscar_passeios'
        return httpx.Response(200, json=retrieval_payload([TOUR]))
    request = SearchRequest(message=message, history=[{'role': 'user', 'content': 'Quero cinema'}])
    result = run(handle, lambda client: search(request, settings, client))
    assert sum(match.catalog_table == 'sessoes_cinema' for match in result.matches) == cinema_count
    assert result.matches[0].codigo == TOUR['codigo']
